/**
 * TypeScript interfaces matching the live FastAPI backend Pydantic schemas.
 * Zero mock or hardcoded placeholder values belong in this module.
 */

export interface AuthUser {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  is_admin?: boolean;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface MessageResponse {
  status: string;
  message: string;
}

export interface ProviderHealthResponse {
  status: string;
  provider_name: string;
  configured: boolean;
  model_name: string;
  connection_status: string;
  last_success_at: string | null;
  last_request_status: string | null;
  embedding_provider: string;
  embedding_model: string;
  embedding_configured: boolean;
  embedding_note: string;
  usage_summary: {
    provider_name: string;
    total_calls: number;
    successful_calls: number;
    failed_calls: number;
    total_retries: number;
    avg_duration_ms: number;
    input_tokens: number;
    output_tokens: number;
    total_tokens: number;
  };
}

export interface ReadinessProbeResponse {
  status: string;
  checks: Record<string, string>;
}

// --- Resumes & Analysis ---

export interface ResumeRecord {
  id: string;
  original_filename: string;
  file_type: string;
  file_size: number;
  upload_status: string;
  created_at: string;
  updated_at: string;
}

export interface ResumeCategoryScores {
  skills: number;
  experience: number;
  projects: number;
  education: number;
  achievements: number;
  clarity: number;
}

export interface ExtractedResumeData {
  personal_information?: {
    full_name?: string | null;
    email?: string | null;
    phone?: string | null;
    location?: string | null;
    linkedin_url?: string | null;
    github_url?: string | null;
    portfolio_url?: string | null;
  };
  education?: Array<{
    degree?: string | null;
    institution?: string | null;
    field_of_study?: string | null;
    start_year?: string | null;
    end_year?: string | null;
    cgpa_or_percentage?: string | null;
  }>;
  experience?: Array<{
    company?: string | null;
    job_title?: string | null;
    duration?: string | null;
    responsibilities?: string[];
    achievements?: string[];
    technologies_used?: string[];
  }>;
  projects?: Array<{
    project_name?: string | null;
    description?: string | null;
    technologies?: string[];
    responsibilities?: string[];
    achievements?: string[];
    project_links?: string[];
  }>;
  skills?: {
    programming_languages?: string[];
    frameworks?: string[];
    libraries?: string[];
    databases?: string[];
    developer_tools?: string[];
    cloud_technologies?: string[];
    other_technical_skills?: string[];
    soft_skills?: string[];
  };
  certifications?: Array<{
    certificate_name?: string | null;
    issuing_organization?: string | null;
    date?: string | null;
  }>;
}

export interface ResumeAnalysisDetail {
  summary?: string;
  strengths?: Array<{ title: string; description: string; evidence?: string | null }>;
  weaknesses?: Array<{ title: string; description: string; suggestion?: string | null }>;
  technical_skills?: string[];
  missing_keywords?: string[];
  missing_information?: string[];
  ats_suggestions?: string[];
  formatting_suggestions?: string[];
  project_suggestions?: string[];
  experience_suggestions?: string[];
  recommended_actions?: string[];
  confidence?: string;
}

export interface ResumeAnalysisRecord {
  id: string;
  resume_id: string;
  overall_score: number | null;
  category_scores: ResumeCategoryScores | null;
  extracted_resume_data: ExtractedResumeData | null;
  analysis_result: ResumeAnalysisDetail | null;
  model_name: string;
  prompt_version: string;
  input_token_count: number | null;
  output_token_count: number | null;
  processing_status: string;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

// --- Resume Improvement & Versions ---

export interface ResumeVersionRecord {
  id: string;
  resume_id: string;
  parent_version_id: string | null;
  version_number: number;
  version_type: string;
  target_job_id: string | null;
  section_name: string | null;
  title: string;
  original_content: Record<string, unknown> | null;
  generated_content: Record<string, unknown>;
  change_summary: Record<string, unknown>;
  approval_status: "pending" | "approved" | "rejected";
  is_active: boolean;
  model_name: string;
  prompt_version: string;
  input_token_count: number | null;
  output_token_count: number | null;
  approved_at: string | null;
  rejected_at: string | null;
  rejection_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

// --- Jobs & Matching ---

export interface JobRecord {
  id: string;
  title: string;
  company_name: string;
  company_description: string | null;
  location: string;
  employment_type: string;
  experience_min: number | null;
  experience_max: number | null;
  salary_min: number | null;
  salary_max: number | null;
  description: string;
  responsibilities: string[];
  required_skills: string[];
  preferred_skills: string[];
  education_requirements: string | null;
  job_url: string | null;
  source: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface SavedJobRecord {
  id: string;
  job_id: string;
  created_at: string;
  job: JobRecord;
}

export interface JobMatchRecord {
  id: string;
  resume_id: string;
  job_id: string;
  overall_score: number;
  semantic_score: number;
  skill_score: number;
  experience_score: number;
  education_score: number;
  preference_score: number;
  matching_skills: string[];
  missing_skills: {
    required?: string[];
    preferred?: string[];
  };
  explanation: Record<string, unknown>;
  embedding_model: string;
  scoring_version: string;
  created_at: string;
  job: JobRecord | null;
}

export interface SkillGapApiResponse {
  resume_id: string;
  job_id: string;
  job_title: string;
  company_name: string;
  report: {
    matching_skills?: string[];
    missing_required_skills?: string[];
    missing_preferred_skills?: string[];
    priority_skills?: Array<{ skill: string; priority: string; reason?: string }>;
    recommendations?: string[];
  };
}

export interface SemanticSearchResponse {
  query: string;
  embedding_model: string;
  items: Array<{
    job: JobRecord;
    similarity_score: number;
    calibrated_score: number;
  }>;
  total: number;
  page: number;
  page_size: number;
}

// --- Assistant ---

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationMessage {
  id: string;
  role: "user" | "assistant" | "tool" | string;
  content: string;
  tool_name: string | null;
  created_at: string;
}

export interface ConversationDetail {
  conversation: ConversationSummary;
  messages: ConversationMessage[];
  total_messages: number;
  page: number;
  page_size: number;
}

export interface CareerContextRecord {
  target_role: string | null;
  career_interests: string[];
  preferred_location: string | null;
  preferred_employment_type: string | null;
  learning_goals: string[];
  experience_level: string | null;
  updated_at: string;
}

// --- RAG Knowledge Base ---

export interface KnowledgeDocumentRecord {
  id: string;
  original_filename: string;
  file_type: string;
  file_size: number;
  document_type: string;
  processing_status: string;
  total_pages: number | null;
  total_chunks: number | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface RetrievedChunkRecord {
  chunk_id: string;
  document_id: string;
  filename: string;
  document_type: string;
  chunk_index: number;
  page_number: number | null;
  content: string;
  vector_score: number | null;
  keyword_score: number | null;
  rrf_score: number | null;
  rerank_score: number | null;
  final_score: number;
}

export interface KnowledgeSearchResponse {
  query: string;
  mode: string;
  total: number;
  items: RetrievedChunkRecord[];
}

export interface KnowledgeChatSource {
  document_id: string;
  filename: string;
  chunk_id: string;
  page_number: number | null;
  relevance_score: number;
  supporting_excerpt: string;
}

export interface KnowledgeChatResponse {
  answer: string;
  has_sufficient_context: boolean;
  sources: KnowledgeChatSource[];
  limitations: string[];
}

export interface SearchHistoryItem {
  id: string;
  query: string;
  mode: string;
  result_count: number;
  created_at: string;
}

// --- Interviews ---

export interface InterviewSessionSummary {
  id: string;
  resume_id: string | null;
  job_id: string | null;
  target_role: string;
  company_name: string | null;
  interview_type: string;
  difficulty: string;
  current_difficulty: string;
  status: "active" | "completed" | "abandoned";
  max_questions: number;
  max_follow_up_depth: number;
  total_score: number | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface InterviewQuestionPublic {
  id: string;
  parent_question_id: string | null;
  question_order: number;
  follow_up_depth: number;
  is_follow_up: boolean;
  category: string;
  difficulty: string;
  question_text: string;
  relevant_skill: string | null;
  why_asked: string;
  suggested_prep_topics: string[];
  coding_metadata: Record<string, unknown> | null;
  expected_answer_points: string[] | null;
  answered: boolean;
  skipped?: boolean;
  answer_score: number | null;
  answer_text: string | null;
  evaluation: Record<string, unknown> | null;
  created_at: string;
}

export interface InterviewSessionDetail extends InterviewSessionSummary {
  questions: InterviewQuestionPublic[];
  has_report: boolean;
}

export interface FinalInterviewReport {
  session_id?: string;
  overall_score: number;
  technical_knowledge_score: number;
  problem_solving_score: number;
  communication_score: number;
  project_explanation_score: number;
  strong_areas: string[];
  weak_areas: string[];
  concepts_to_revise: string[];
  recommended_learning_topics: string[];
  personalized_preparation_plan: string[];
  scoring_explanation: string;
  disclaimer: string;
  questions_answered?: number;
  questions_skipped?: number;
}

export interface GeneratedQuestionItem {
  question: string;
  category: string;
  difficulty: string;
  relevant_skill: string | null;
  why_asked: string;
  expected_answer_points: string[];
  suggested_prep_topics: string[];
}

export interface GenerateQuestionsResponse {
  target_role: string;
  difficulty_level: string;
  questions: GeneratedQuestionItem[];
  disclaimer: string;
}

// --- Career Roadmap & Intelligence ---

export interface CareerGoalRecord {
  id: string;
  target_role: string;
  current_experience_level: string;
  current_skills: string[];
  target_skills: string[];
  weekly_hours: number;
  target_completion_date: string | null;
  preferred_language: string | null;
  learning_preferences: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface RoadmapTaskRecord {
  id: string;
  roadmap_id: string;
  phase_id: string;
  task_order: number;
  title: string;
  description: string;
  category: string;
  difficulty: string;
  estimated_hours: number;
  prerequisites: string[];
  learning_objectives: string[];
  completion_criteria: string;
  related_skills: string[];
  suggested_project: string | null;
  status: "pending" | "in_progress" | "completed" | "skipped";
  actual_hours_spent: number;
  notes: string | null;
}

export interface RoadmapPhaseRecord {
  id: string;
  phase_number: number;
  title: string;
  description: string;
  learning_objectives: string[];
  tasks: RoadmapTaskRecord[];
}

export interface CareerRoadmapSummary {
  id: string;
  goal_id: string;
  resume_id: string | null;
  job_id: string | null;
  title: string;
  target_role: string;
  version_number: number;
  is_active: boolean;
  weekly_hours_budget: number;
  total_estimated_hours: number;
  estimated_weeks: number;
  assumptions: string[];
  model_name: string;
  prompt_version: string;
  created_at: string;
  updated_at: string;
}

export interface CareerRoadmapDetail extends CareerRoadmapSummary {
  phases: RoadmapPhaseRecord[];
}

export interface LearningScheduleRecord {
  id: string;
  roadmap_id: string;
  task_id: string | null;
  scheduled_date: string;
  planned_hours: number;
  priority: string;
  is_rest_day: boolean;
  status: string;
}

export interface SkillProgressRecord {
  id: string;
  skill_name: string;
  initial_proficiency: string;
  self_reported_proficiency: string;
  ai_assessed_level: string | null;
  ai_evidence: string[];
  related_completed_tasks: string[];
  related_projects: string[];
  related_interview_avg_score: number | null;
  last_updated: string;
}

export interface ProgressOverviewResponse {
  roadmap_id: string;
  target_role: string;
  metrics: {
    overall_completion_percentage?: number;
    completed_tasks?: number;
    pending_tasks?: number;
    in_progress_tasks?: number;
    skipped_tasks?: number;
    total_tasks?: number;
    total_actual_hours?: number;
    total_estimated_hours?: number;
    weekly_hours_budget?: number;
    phase_progress?: Array<{
      phase_number: number;
      title: string;
      completion_percentage: number;
      completed_tasks: number;
      total_tasks: number;
    }>;
  };
}

export interface VerifiedResourceItem {
  title: string;
  resource_type: string;
  url: string;
  provider: string;
  difficulty: string;
  related_skill: string;
  relevance_reason: string;
  is_verified: boolean;
}

export interface UnifiedCareerProfile {
  user_id: string;
  full_name: string;
  verified_data: {
    has_resume: boolean;
    latest_resume_id: string | null;
    resume_overall_score: number | null;
    technical_skills: string[];
    soft_skills: string[];
    projects: string[];
    estimated_professional_years: number | null;
    completed_mock_interviews: number;
    average_interview_score: number | null;
    top_job_matches: Array<{
      job_id: string;
      overall_score: number;
      skill_score: number;
    }>;
    active_roadmap_id: string | null;
    roadmap_completed_tasks: number;
    roadmap_pending_tasks: number;
  };
  user_reported_data: Record<string, unknown>;
  summary_counts: {
    goals: number;
    job_matches: number;
    completed_interviews: number;
    tracked_skills: number;
  };
  data_completeness_notes: string[];
}

export interface CareerRecommendationRecord {
  id: string;
  goal_id: string | null;
  title: string;
  category: string;
  priority: string;
  reason: string;
  supporting_evidence: string[];
  suggested_action: string;
  estimated_effort: string;
  source: string;
  status: string;
  created_at: string;
}

// --- Live Youth4work Jobs ---

export interface LiveJobMatchBreakdown {
  match_percentage: number;
  matched_skills: string[];
  missing_skills: string[];
  experience_compatibility: string;
  score_breakdown: Record<string, number>;
  match_explanation: string;
}

export interface LiveJobItem {
  job_id: number;
  title: string;
  company: string;
  city: string | null;
  job_type: string | null;
  experience_years: string | null;
  salary_display: string | null;
  skills: string[];
  government: boolean;
  posted: string | null;
  url: string | null;
  source: string;
  saved: boolean;
  match: LiveJobMatchBreakdown | null;
}

export interface LiveJobSearchResponse {
  query: string;
  city: string | null;
  job_type: string | null;
  page: number;
  page_size: number;
  has_more: boolean;
  queries_used: string[];
  resume_id_used: string | null;
  items: LiveJobItem[];
  browse_all_url: string | null;
}

export interface LiveJobDetailResponse extends LiveJobItem {
  state: string | null;
  company_url: string | null;
  company_about: string | null;
  company_website: string | null;
  courses: string[];
  summary: string | null;
  description: string | null;
  apply_url: string | null;
  how_to_apply: string | null;
}

// --- Unified Multi-Provider Jobs (Youth4work + Jobicy) ---

export type JobProviderName = "youth4work" | "jobicy";
export type JobLifecycleStatus = "active" | "closed" | "unknown";
export type RemoteStatus = "remote_worldwide" | "remote_regional" | "onsite" | "unknown";

export interface UnifiedJobMatchBreakdown {
  match_percentage: number;
  matched_skills: string[];
  missing_skills: string[];
  preferred_skills: string[];
  experience_compatibility: string;
  location_compatibility: string;
  score_breakdown: Record<string, number>;
  match_explanation: string;
}

export interface UnifiedJobRecord {
  qualified_id: string;
  external_job_id: string;
  provider: JobProviderName;
  title: string;
  company: string;
  location: string | null;
  country: string | null;
  job_description: string | null;
  summary: string | null;
  job_url: string | null;
  application_url: string | null;
  salary: string | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  salary_period: string | null;
  job_type: string | null;
  job_level: string | null;
  industry: string[];
  skills: string[];
  published_date: string | null;
  expiry_date: string | null;
  remote_status: RemoteStatus;
  job_status: JobLifecycleStatus;
  fetched_at: string;
  company_logo: string | null;
  company_about: string | null;
  company_website: string | null;
  courses: string[];
  experience_years: string | null;
  experience_min: number | null;
  experience_max: number | null;
  how_to_apply: string | null;
  saved: boolean;
  match: UnifiedJobMatchBreakdown | null;
}

export interface ProviderStatusItem {
  provider: JobProviderName;
  display_name: string;
  status: "operational" | "degraded" | "unavailable";
  auth_required: boolean;
  count_returned: number;
  error_message: string | null;
  checked_at: string;
  attribution_url: string;
}

export interface UnifiedDiscoveryResponse {
  scope: "all" | "india" | "remote";
  query: string | null;
  page: number;
  page_size: number;
  total: number;
  has_more: boolean;
  duplicates_removed: number;
  closed_filtered: number;
  queries_used: Record<string, string[]>;
  resume_id_used: string | null;
  providers: ProviderStatusItem[];
  items: UnifiedJobRecord[];
  partial_failure: boolean;
  is_stale?: boolean;
  stale_providers?: string[];
  notice: string | null;
}
