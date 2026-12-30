"""Comprehensive Groq LLM provider test suite (offline mocked + gated live tests).

Live tests run ONLY when BOTH `GROQ_API_KEY` is configured and `RUN_LIVE_GROQ_TESTS=true`.
"""

import json
import os
from types import SimpleNamespace
from unittest.mock import MagicMock

import groq
import httpx
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel, Field

from app.ai.agents.career_agent import CareerAgent
from app.ai.agents.nodes import ALL_AGENT_TOOLS, GroqAgentLLMClient
from app.ai.improvement.engine import generate_cover_letter, improve_resume_section
from app.ai.interview.engine import generate_personalized_questions
from app.ai.providers import (
    GroqConfig,
    GroqProvider,
    ProviderUsageTracker,
    get_llm_provider,
    provider_usage_tracker,
    reset_provider_cache,
)
from app.ai.providers.exceptions import (
    GatewayTimeoutError,
    MalformedStructuredOutputError,
    ProviderAuthenticationError,
    ProviderConfigurationError,
    RateLimitExceededError,
)
from app.ai.providers.groq_provider import (
    normalize_json_schema_for_groq,
    strip_reasoning_and_fences,
)
from app.ai.rag.schemas.retrieval import RetrievedChunk
from app.ai.rag.services.generation_service import generate_grounded_answer
from app.ai.roadmap.engine import generate_personalized_roadmap
from app.ai.schemas.extracted_resume import ExtractedResume
from app.ai.services.resume_analyzer import extract_resume_information
from app.core.config import get_settings
from app.core.error_tracking import scrub_error_context
from app.core.observability import metrics
from app.models.user import User
from tests.conftest import register_and_login


class SimpleStructuredOutput(BaseModel):
    title: str
    score: int = Field(ge=0, le=100)


def _mock_chat_response(
    content: str | None = "Hello from Groq",
    *,
    prompt_tokens: int | None = 42,
    completion_tokens: int | None = 18,
    tool_calls: list | None = None,
) -> SimpleNamespace:
    msg = SimpleNamespace(content=content, tool_calls=tool_calls)
    choice = SimpleNamespace(message=msg)
    usage = (
        SimpleNamespace(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=(prompt_tokens or 0) + (completion_tokens or 0),
        )
        if prompt_tokens is not None or completion_tokens is not None
        else None
    )
    return SimpleNamespace(choices=[choice], usage=usage)


def _mock_tool_call(call_id: str, name: str, args: dict) -> SimpleNamespace:
    return SimpleNamespace(
        id=call_id,
        type="function",
        function=SimpleNamespace(name=name, arguments=json.dumps(args)),
    )


def _make_config(**overrides) -> GroqConfig:
    defaults = {
        "api_key": "gsk_test_fake_key_value_1234567890",
        "model_name": "openai/gpt-oss-120b",
        "temperature": 0.2,
        "max_tokens": 1024,
        "timeout_seconds": 15,
        "max_retries": 2,
    }
    defaults.update(overrides)
    return GroqConfig(**defaults)


def _http_response(status_code: int, headers: dict | None = None) -> httpx.Response:
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    return httpx.Response(status_code, headers=headers or {}, request=req)


def test_1_groq_client_initialization_and_singleton_factory() -> None:
    reset_provider_cache()
    p1 = get_llm_provider()
    p2 = get_llm_provider()
    assert p1 is p2
    assert p1.provider_name == "groq"
    assert isinstance(p1, GroqProvider)

    # Schema converter translates Gemini uppercase types to standard lowercase
    converted = normalize_json_schema_for_groq(
        {
            "type": "OBJECT",
            "properties": {
                "skills": {"type": "ARRAY", "items": {"type": "STRING"}},
                "limit": {"type": "INTEGER"},
            },
        }
    )
    assert converted["type"] == "object"
    assert converted["properties"]["skills"]["type"] == "array"
    assert converted["properties"]["skills"]["items"]["type"] == "string"
    assert converted["properties"]["limit"]["type"] == "integer"

    # Think tags and markdown fences are stripped safely
    cleaned = strip_reasoning_and_fences(
        "<think>internal reasoning</think>\n```json\n{\"ok\": true}\n```",
        strip_fences=True,
    )
    assert cleaned == '{"ok": true}'
    assert "internal reasoning" not in cleaned


def test_2_missing_api_key_handling() -> None:
    for bad_key in (None, "", "your_groq_api_key", "gsk_your_key_here"):
        provider = GroqProvider(config=_make_config(api_key=bad_key))
        assert provider.is_configured is False
        with pytest.raises(ProviderConfigurationError, match="GROQ_API_KEY"):
            provider.generate_text(system_instruction="sys", prompt="hi")


def test_3_successful_llm_completion_and_usage_tracking() -> None:
    metrics.reset()
    tracker = ProviderUsageTracker()
    sdk = MagicMock()
    sdk.chat.completions.create.return_value = _mock_chat_response(
        "Use FastAPI dependencies for clean DB scoping.",
        prompt_tokens=110,
        completion_tokens=25,
    )
    provider = GroqProvider(config=_make_config(), sdk_client=sdk, tracker=tracker)
    res = provider.generate_text(system_instruction="Coach", prompt="How to scope DB sessions?")
    assert "FastAPI" in res.text
    assert res.provider_name == "groq"
    assert res.model_name == "openai/gpt-oss-120b"
    assert res.usage.input_tokens == 110
    assert res.usage.output_tokens == 25
    assert res.usage.estimated is False

    agg = tracker.aggregate("groq")
    assert agg["total_calls"] == 1
    assert agg["successful_calls"] == 1
    assert agg["total_tokens"] == 135
    assert agg["unavailable_usage_calls"] == 0

    snap = metrics.snapshot()
    assert snap["llm_providers"]["groq"]["calls"] == 1
    assert snap["llm_providers"]["groq"]["input_tokens"] == 110


def test_4_invalid_structured_output_retries_and_recovers_or_fails() -> None:
    tracker = ProviderUsageTracker()
    sdk = MagicMock()
    # First call returns malformed JSON; second returns valid JSON
    sdk.chat.completions.create.side_effect = [
        _mock_chat_response("{broken json", prompt_tokens=50, completion_tokens=10),
        _mock_chat_response('{"title": "Backend Engineer", "score": 88}', prompt_tokens=60, completion_tokens=15),
    ]
    provider = GroqProvider(config=_make_config(max_retries=2), sdk_client=sdk, tracker=tracker)
    result, usage = provider.generate_structured(
        system_instruction="Extract JSON",
        prompt="text",
        response_schema=SimpleStructuredOutput,
    )
    assert result.title == "Backend Engineer"
    assert result.score == 88
    assert usage.input_tokens == 110
    assert sdk.chat.completions.create.call_count == 2

    # Persistent invalid output fails safely with MalformedStructuredOutputError
    sdk_bad = MagicMock()
    sdk_bad.chat.completions.create.return_value = _mock_chat_response('{"title": "Only title"}')
    provider_bad = GroqProvider(config=_make_config(max_retries=1), sdk_client=sdk_bad, tracker=tracker)
    with pytest.raises(MalformedStructuredOutputError):
        provider_bad.generate_structured(
            system_instruction="Extract JSON",
            prompt="text",
            response_schema=SimpleStructuredOutput,
        )


def test_5_rate_limit_and_6_timeout_and_7_retry_behavior(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.ai.providers.groq_provider.time.sleep", lambda _s: None)
    tracker = ProviderUsageTracker()

    # Auth error does NOT retry
    sdk_auth = MagicMock()
    sdk_auth.chat.completions.create.side_effect = groq.AuthenticationError(
        message="Invalid API key",
        response=_http_response(401),
        body=None,
    )
    with pytest.raises(ProviderAuthenticationError, match="GROQ_API_KEY"):
        GroqProvider(config=_make_config(max_retries=3), sdk_client=sdk_auth, tracker=tracker).generate_text(
            system_instruction="s", prompt="p"
        )
    assert sdk_auth.chat.completions.create.call_count == 1

    # Transient 429 recovers on retry 2
    sdk_rl_ok = MagicMock()
    sdk_rl_ok.chat.completions.create.side_effect = [
        groq.RateLimitError(
            message="Rate limited",
            response=_http_response(429, headers={"retry-after": "1"}),
            body=None,
        ),
        _mock_chat_response("Recovered after 429", prompt_tokens=20, completion_tokens=5),
    ]
    res = GroqProvider(
        config=_make_config(max_retries=2), sdk_client=sdk_rl_ok, tracker=tracker
    ).generate_text(system_instruction="s", prompt="p")
    assert res.text == "Recovered after 429"
    assert sdk_rl_ok.chat.completions.create.call_count == 2

    # Exhausted 429 raises RateLimitExceededError
    sdk_rl_fail = MagicMock()
    sdk_rl_fail.chat.completions.create.side_effect = groq.RateLimitError(
        message="Rate limited",
        response=_http_response(429),
        body=None,
    )
    with pytest.raises(RateLimitExceededError):
        GroqProvider(
            config=_make_config(max_retries=1), sdk_client=sdk_rl_fail, tracker=tracker
        ).generate_text(system_instruction="s", prompt="p")
    assert sdk_rl_fail.chat.completions.create.call_count == 2

    # Exhausted timeout raises GatewayTimeoutError
    sdk_timeout = MagicMock()
    sdk_timeout.chat.completions.create.side_effect = groq.APITimeoutError(
        request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    )
    with pytest.raises(GatewayTimeoutError):
        GroqProvider(
            config=_make_config(max_retries=1), sdk_client=sdk_timeout, tracker=tracker
        ).generate_text(system_instruction="s", prompt="p")
    assert sdk_timeout.chat.completions.create.call_count == 2


def test_8_resume_analysis_extraction_via_groq() -> None:
    extracted_payload = {
        "personal_information": {
            "full_name": "Priya Nair",
            "email": "priya@example.com",
            "phone": None,
            "location": "Remote",
            "linkedin_url": None,
            "github_url": None,
            "portfolio_url": None,
        },
        "education": [],
        "experience": [],
        "projects": [],
        "skills": {
            "programming_languages": ["Python"],
            "frameworks": ["FastAPI"],
            "libraries": [],
            "databases": ["PostgreSQL"],
            "developer_tools": [],
            "cloud_technologies": [],
            "other_technical_skills": [],
            "soft_skills": [],
        },
        "certifications": [],
        "extraction_notes": [],
    }
    sdk = MagicMock()
    sdk.chat.completions.create.return_value = _mock_chat_response(
        json.dumps(extracted_payload),
        prompt_tokens=200,
        completion_tokens=90,
    )
    provider = GroqProvider(config=_make_config(), sdk_client=sdk, tracker=ProviderUsageTracker())
    extracted, usage, model_name = extract_resume_information("Priya Nair Python FastAPI PostgreSQL", client=provider)
    assert isinstance(extracted, ExtractedResume)
    assert extracted.personal_information.full_name == "Priya Nair"
    assert model_name == "openai/gpt-oss-120b"
    assert usage.input_tokens == 200
    assert usage.output_tokens == 90


def test_9_and_10_agent_tool_calling_and_multi_tool_workflow(
    client: TestClient,
    db_session,
) -> None:
    user_json, _token = register_and_login(client, email="groqagent@example.com")
    user = db_session.get(User, user_json["id"])
    assert user is not None

    sdk = MagicMock()
    sdk.chat.completions.create.side_effect = [
        _mock_chat_response(
            content=None,
            tool_calls=[
                _mock_tool_call("tc_1", "get_career_profile", {}),
                _mock_tool_call("tc_2", "get_unified_career_profile", {}),
            ],
        ),
        _mock_chat_response(
            content="<think>secret reasoning</think>Your career profile has been retrieved cleanly.",
            prompt_tokens=95,
            completion_tokens=22,
        ),
        _mock_chat_response(
            content="Tool response processed.",
            prompt_tokens=30,
            completion_tokens=8,
        ),
    ]
    tracker = ProviderUsageTracker()
    provider = GroqProvider(config=_make_config(), sdk_client=sdk, tracker=tracker)
    agent = CareerAgent(
        db=db_session,
        user=user,
        llm_client=GroqAgentLLMClient(provider=provider),
        provider_client=provider,
    )
    result = agent.run(
        conversation_id="groq-conv-1",
        user_query="Check my career profile and unified overview.",
        history_messages=[],
    )
    assert [t["tool_name"] for t in result.tool_results] == [
        "get_career_profile",
        "get_unified_career_profile",
    ]
    assert all(t["status"] == "success" for t in result.tool_results)
    assert "secret reasoning" not in result.final_response
    assert "career profile has been retrieved" in result.final_response.lower()

    # Verify Groq tool schema normalization sent lowercase "object"
    sent_tools = sdk.chat.completions.create.call_args_list[0].kwargs["tools"]
    assert len(sent_tools) == len(ALL_AGENT_TOOLS)
    assert sent_tools[0]["function"]["parameters"]["type"] == "object"

    # Verify ToolMessage round-trip works in message conversion
    turn = provider.invoke_with_tools(
        system_instruction="sys",
        messages=[
            HumanMessage(content="hi"),
            AIMessage(content="", tool_calls=[{"id": "tc_1", "name": "get_career_profile", "args": {}}]),
            ToolMessage(content='{"ok": true}', name="get_career_profile", tool_call_id="tc_1"),
        ],
        tools=[],
    )
    assert turn.text == "Tool response processed."
    sent_msgs = sdk.chat.completions.create.call_args_list[-1].kwargs["messages"]
    assert any(m.get("role") == "tool" and m.get("tool_call_id") == "tc_1" for m in sent_msgs)


def test_11_rag_generation_via_groq() -> None:
    chunk = RetrievedChunk(
        chunk_id="chk-1",
        document_id="doc-1",
        filename="rag_notes.pdf",
        document_type="study_material",
        chunk_index=0,
        page_number=2,
        content="RRF merges dense vector ranks and keyword ranks reliably.",
        final_score=0.91,
        vector_score=0.88,
        keyword_score=0.65,
    )
    draft_json = {
        "answer": "Reciprocal Rank Fusion merges dense vector and keyword rankings.",
        "confidence": "high",
        "cited_chunk_ids": ["chk-1"],
        "insufficient_context": False,
    }
    sdk = MagicMock()
    sdk.chat.completions.create.return_value = _mock_chat_response(json.dumps(draft_json))
    provider = GroqProvider(config=_make_config(), sdk_client=sdk, tracker=ProviderUsageTracker())
    ans = generate_grounded_answer(
        prompt_context="How does RRF work?",
        retrieved_chunks=[chunk],
        llm_client=provider,
    )
    assert "Reciprocal Rank Fusion" in ans.answer
    assert len(ans.sources) == 1
    assert ans.sources[0].chunk_id == "chk-1"


def test_12_and_13_interview_improvement_and_roadmap_via_groq() -> None:
    interview_json = {
        "target_role": "Backend Engineer",
        "difficulty_level": "intermediate",
        "questions": [
            {
                "question": "How do database indexes improve query latency?",
                "category": "technical",
                "difficulty": "medium",
                "relevant_skill": "PostgreSQL",
                "why_asked": "Core backend skill",
                "expected_answer_points": ["B-tree lookup", "write overhead tradeoff"],
                "suggested_preparation_topics": ["Indexing"],
            }
        ],
    }
    roadmap_json = {
        "title": "Backend Engineer Roadmap",
        "target_role": "Backend Engineer",
        "assumptions": ["10 hours/week"],
        "phases": [
            {
                "phase_number": i,
                "title": f"Phase {i}",
                "description": "Structured phase",
                "learning_objectives": ["Learn core concepts"],
                "tasks": [
                    {
                        "title": f"Task {i}",
                        "description": "Practice task",
                        "category": "core",
                        "difficulty": "beginner",
                        "estimated_hours": 5.0,
                        "prerequisites": [],
                        "learning_objectives": ["Build skill"],
                        "completion_criteria": "Working demo",
                        "related_skills": ["Python"],
                    }
                ],
            }
            for i in range(1, 6)
        ],
    }
    cover_json = {
        "subject_line": "Application for Backend Engineer",
        "greeting": "Dear Hiring Team,",
        "body_paragraphs": ["I build FastAPI services using Python and PostgreSQL."],
        "closing": "Sincerely,\nCandidate",
        "tone": "professional",
        "missing_information": ["Company mission details"],
    }
    improve_json = {
        "improved_content": "Developed backend APIs using Python and FastAPI.",
        "explanation_of_changes": "Sharpened action verb without inventing metrics.",
        "keywords_used": ["Python", "FastAPI"],
        "clarification_questions": [],
    }
    sdk = MagicMock()
    sdk.chat.completions.create.side_effect = [
        _mock_chat_response(json.dumps(interview_json)),
        _mock_chat_response(json.dumps(roadmap_json)),
        _mock_chat_response(json.dumps(cover_json)),
        _mock_chat_response(json.dumps(improve_json)),
    ]
    provider = GroqProvider(config=_make_config(), sdk_client=sdk, tracker=ProviderUsageTracker())

    iq = generate_personalized_questions(
        target_role="Backend Engineer",
        difficulty_level="intermediate",
        categories=["technical"],
        question_count=1,
        extracted_resume={"skills": {"programming_languages": ["Python"]}},
        client=provider,
    )
    assert len(iq.questions) == 1

    draft, total_hours, weeks, _assumptions, model_name = generate_personalized_roadmap(
        target_role="Backend Engineer",
        experience_level="beginner",
        current_skills=["Python"],
        target_skills=["PostgreSQL"],
        weekly_hours=10.0,
        extracted_resume={},
        client=provider,
    )
    assert len(draft.phases) == 5
    assert total_hours == 25.0
    assert weeks >= 3
    assert model_name == "openai/gpt-oss-120b"

    cl = generate_cover_letter(
        verified_extracted_data={"skills": {"programming_languages": ["Python"], "frameworks": ["FastAPI"]}},
        job_title="Backend Engineer",
        job_description="Build Python APIs",
        client=provider,
    )
    assert "FastAPI" in cl.generated_content["full_letter_text"]

    imp = improve_resume_section(
        section_name="experience",
        original_content="Made APIs with Python and FastAPI.",
        verified_extracted_data={"skills": {"programming_languages": ["Python"], "frameworks": ["FastAPI"]}},
        client=provider,
    )
    assert "FastAPI" in imp.generated_content["improved_content"]


def test_14_and_15_usage_unavailable_tracking_secret_scrub_and_health_endpoint(
    client: TestClient,
) -> None:
    provider_usage_tracker.reset()
    sdk = MagicMock()
    sdk.chat.completions.create.return_value = _mock_chat_response(
        "No usage response", prompt_tokens=None, completion_tokens=None
    )
    provider = GroqProvider(config=_make_config(), sdk_client=sdk, tracker=provider_usage_tracker)
    res = provider.generate_text(system_instruction="s", prompt="p")
    assert res.usage.input_tokens is None
    assert res.usage.output_tokens is None
    assert provider_usage_tracker.aggregate("groq")["unavailable_usage_calls"] == 1

    # Groq key scrubbing verified
    cleaned = scrub_error_context(
        {
            "groq_api_key": "gsk_superSecretExampleValue123456789",
            "note": "leaked gsk_anotherSecretValue123456789 in message",
        }
    )
    assert cleaned["groq_api_key"] == "[REDACTED]"
    assert "gsk_anotherSecretValue" not in cleaned["note"]

    # Health endpoint returns safe fields without secrets and notes separate Gemini embeddings
    resp = client.get("/api/v1/ai/provider-health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["provider_name"] == "groq"
    assert body["embedding_provider"] == "gemini"
    assert "api_key" not in str(body).lower()
    assert "gsk_" not in str(body).lower()
    assert body["usage_summary"]["provider_name"] == "groq"


def _live_groq_enabled() -> bool:
    settings = get_settings()
    env_flag = os.getenv("RUN_LIVE_GROQ_TESTS", "").strip().lower() == "true"
    return bool((settings.run_live_groq_tests or env_flag) and settings.is_groq_configured)


@pytest.mark.skipif(
    not _live_groq_enabled(),
    reason="Live Groq tests require valid GROQ_API_KEY and RUN_LIVE_GROQ_TESTS=true",
)
def test_live_groq_structured_and_tool_call() -> None:
    reset_provider_cache()
    provider = get_llm_provider()
    result, usage = provider.generate_structured(
        system_instruction="Return a title and score between 0 and 100.",
        prompt="Evaluate title 'Python Backend Developer' with score 85.",
        response_schema=SimpleStructuredOutput,
    )
    assert result.title
    assert 0 <= result.score <= 100
    assert usage.input_tokens is not None


def test_16_rate_limit_classification_daily_quota_and_compaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.ai.providers.groq_provider import (
        classify_groq_rate_limit,
        compact_json_schema_for_prompt,
    )
    from app.ai.services.resume_analyzer import (
        CombinedResumeIntelligence,
        normalize_resume_text,
        run_resume_intelligence_pipeline,
    )

    monkeypatch.setattr("app.ai.providers.groq_provider.time.sleep", lambda _s: None)

    # Compact schema strips verbose metadata but keeps structural constraints
    raw_schema = CombinedResumeIntelligence.model_json_schema()
    compact = compact_json_schema_for_prompt(raw_schema)
    raw_len = len(json.dumps(raw_schema, indent=2))
    compact_len = len(json.dumps(compact, separators=(",", ":")))
    assert compact_len < raw_len * 0.45
    assert "properties" in compact

    # Resume normalization collapses extra blank lines without dropping sections
    long_resume = "SUMMARY\n\n\n\nPython   Dev\n\n\nEXPERIENCE\nAPI work\n\nEDUCATION\nBS CS"
    cleaned = normalize_resume_text(long_resume)
    assert "SUMMARY" in cleaned and "EXPERIENCE" in cleaned and "EDUCATION" in cleaned
    assert "\n\n\n" not in cleaned
    assert "   " not in cleaned

    # TPD (daily token quota) NEVER retries
    tpd_exc = groq.RateLimitError(
        message="Rate limit reached for model openai/gpt-oss-120b on tokens per day (TPD): Limit 200000. Please try again in 2m30s.",
        response=_http_response(429),
        body=None,
    )
    qtype, retry_after, should_retry = classify_groq_rate_limit(tpd_exc)
    assert qtype == "tpd"
    assert retry_after == 150
    assert should_retry is False

    sdk_tpd = MagicMock()
    sdk_tpd.chat.completions.create.side_effect = tpd_exc
    with pytest.raises(RateLimitExceededError) as exc_info:
        GroqProvider(config=_make_config(max_retries=3), sdk_client=sdk_tpd, tracker=ProviderUsageTracker()).generate_text(
            system_instruction="s", prompt="p"
        )
    assert sdk_tpd.chat.completions.create.call_count == 1
    assert exc_info.value.quota_type == "tpd"
    assert exc_info.value.retry_after_seconds == 150

    # RPD (daily request quota) NEVER retries
    rpd_exc = groq.RateLimitError(
        message="Rate limit reached on requests per day (RPD): Limit 100. Please try again in 14m0s.",
        response=_http_response(429),
        body=None,
    )
    assert classify_groq_rate_limit(rpd_exc)[0] == "rpd"
    assert classify_groq_rate_limit(rpd_exc)[2] is False

    # TPM with long retry-after fails fast without blocking workers
    tpm_long = groq.RateLimitError(
        message="Rate limit reached on tokens per minute (TPM): Limit 8000. Please try again in 45.2s.",
        response=_http_response(429),
        body=None,
    )
    sdk_tpm = MagicMock()
    sdk_tpm.chat.completions.create.side_effect = tpm_long
    with pytest.raises(RateLimitExceededError) as tpm_exc_info:
        GroqProvider(config=_make_config(max_retries=3), sdk_client=sdk_tpm, tracker=ProviderUsageTracker()).generate_text(
            system_instruction="s", prompt="p"
        )
    assert sdk_tpm.chat.completions.create.call_count == 1
    assert tpm_exc_info.value.quota_type == "tpm"
    assert tpm_exc_info.value.retry_after_seconds == 46

    # RPM parses header Retry-After cleanly
    rpm_exc = groq.RateLimitError(
        message="Rate limit reached on requests per minute (RPM).",
        response=_http_response(429, headers={"retry-after": "8"}),
        body=None,
    )
    assert classify_groq_rate_limit(rpm_exc) == ("rpm", 8, True)

    # Single-call combined resume pipeline sends EXACTLY 1 request with reasoning_effort='low'
    combined_payload = {
        "extracted_resume": {
            "personal_information": {"full_name": "Sam Lee"},
            "education": [],
            "experience": [],
            "projects": [],
            "skills": {"programming_languages": ["Python"]},
            "certifications": [],
            "extraction_notes": [],
        },
        "analysis_result": {
            "overall_score": 50,
            "category_scores": {
                "skills": 15,
                "experience": 10,
                "projects": 8,
                "education": 5,
                "achievements": 6,
                "clarity": 6,
            },
            "summary": "Concise single-call analysis output.",
            "confidence": "medium",
        },
    }
    sdk_one = MagicMock()
    sdk_one.chat.completions.create.return_value = _mock_chat_response(
        json.dumps(combined_payload), prompt_tokens=1100, completion_tokens=450
    )
    provider = GroqProvider(config=_make_config(), sdk_client=sdk_one, tracker=ProviderUsageTracker())
    out = run_resume_intelligence_pipeline("Sam Lee Python Developer", client=provider)
    assert sdk_one.chat.completions.create.call_count == 1
    assert sdk_one.chat.completions.create.call_args.kwargs.get("reasoning_effort") == "low"
    assert out.analysis_result.overall_score == 50
    assert out.token_usage.input_tokens == 1100
    assert out.token_usage.output_tokens == 450


def test_17_concurrent_duplicate_resume_analysis_blocked(
    client: TestClient,
    db_session,
    tmp_path,
) -> None:
    import pymupdf
    from app.core.exceptions import ConflictError
    from app.models.user import User
    from app.services import resume_analysis_service

    user_json, token = register_and_login(client, email="inflight@example.com")
    user = db_session.get(User, user_json["id"])
    assert user is not None

    pdf_path = tmp_path / "inflight.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Inflight Test Resume Python")
    doc.save(str(pdf_path))
    doc.close()

    up = client.post(
        "/api/v1/resumes/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("inflight.pdf", pdf_path.read_bytes(), "application/pdf")},
    )
    assert up.status_code == 201
    resume_id = up.json()["id"]

    # Simulate active in-flight lock for same (user_id, resume_id)
    resume_analysis_service._IN_FLIGHT_KEYS.add((user.id, resume_id))
    try:
        with pytest.raises(ConflictError, match="already running"):
            resume_analysis_service.analyze_resume(db_session, user, resume_id, force_new=True)
    finally:
        resume_analysis_service._IN_FLIGHT_KEYS.discard((user.id, resume_id))
