"""ATS-friendly DOCX and PDF exporters for approved ResumeVersion records."""

from pathlib import Path
from typing import Any
from uuid import uuid4

import pymupdf
from docx import Document as DocxDocument
from docx.shared import Pt

from app.core.exceptions import BadRequestError
from app.models.resume_version import ResumeVersion


def _build_export_lines(version: ResumeVersion, candidate_name: str | None = None) -> list[tuple[str, str]]:
    """Return ordered (style, text) blocks with clean ATS-friendly headings."""
    content: dict[str, Any] = version.generated_content or {}
    blocks: list[tuple[str, str]] = []

    header = candidate_name or version.title
    blocks.append(("title", header))

    if version.version_type == "cover_letter":
        if content.get("subject_line"):
            blocks.append(("meta", f"Subject: {content['subject_line']}"))
        blocks.append(("body", str(content.get("greeting") or "Dear Hiring Team,")))
        for para in content.get("body_paragraphs") or []:
            blocks.append(("body", str(para)))
        blocks.append(("body", str(content.get("closing") or "Sincerely,")))
        if candidate_name:
            blocks.append(("body", candidate_name))
        return blocks

    if version.version_type == "tailored_resume":
        if content.get("job_title"):
            company = f" — {content['company_name']}" if content.get("company_name") else ""
            blocks.append(("meta", f"Tailored for: {content['job_title']}{company}"))
        if content.get("summary"):
            blocks.append(("heading", "PROFESSIONAL SUMMARY"))
            blocks.append(("body", str(content["summary"])))
        if content.get("verified_skills_highlighted"):
            blocks.append(("heading", "TECHNICAL SKILLS"))
            blocks.append(("body", ", ".join(str(s) for s in content["verified_skills_highlighted"])))
        if content.get("experience"):
            blocks.append(("heading", "EXPERIENCE"))
            for exp in content["experience"]:
                title_line = " | ".join(
                    part for part in [exp.get("job_title"), exp.get("company"), exp.get("duration")] if part
                )
                blocks.append(("subheading", title_line))
                for bullet in exp.get("bullets") or []:
                    blocks.append(("bullet", str(bullet)))
        if content.get("projects"):
            blocks.append(("heading", "PROJECTS"))
            for proj in content["projects"]:
                blocks.append(("subheading", str(proj.get("project_name") or "Project")))
                if proj.get("description"):
                    blocks.append(("body", str(proj["description"])))
                if proj.get("technologies"):
                    blocks.append(("meta", f"Technologies: {', '.join(proj['technologies'])}"))
                for bullet in proj.get("bullets") or []:
                    blocks.append(("bullet", str(bullet)))
        if content.get("education"):
            blocks.append(("heading", "EDUCATION"))
            for edu in content["education"]:
                blocks.append(("body", str(edu)))
        if content.get("certifications"):
            blocks.append(("heading", "CERTIFICATIONS"))
            for cert in content["certifications"]:
                blocks.append(("body", str(cert)))
        return blocks

    if version.version_type == "summary":
        blocks.append(("heading", "PROFESSIONAL SUMMARIES"))
        for item in content.get("summaries") or []:
            blocks.append(("subheading", str(item.get("style", "")).replace("_", " ").title()))
            blocks.append(("body", str(item.get("summary_text") or "")))
        return blocks

    if version.version_type == "bullet_points":
        blocks.append(("heading", "IMPROVED RESUME BULLETS"))
        for item in content.get("bullets") or []:
            blocks.append(("bullet", str(item.get("improved") or "")))
        return blocks

    # section_improvement fallback
    section_label = (version.section_name or "IMPROVED SECTION").upper()
    blocks.append(("heading", section_label))
    blocks.append(("body", str(content.get("improved_content") or "")))
    return blocks


def _resolve_safe_export_path(export_dir: Path, extension: str) -> Path:
    export_dir.mkdir(parents=True, exist_ok=True)
    target = (export_dir / f"resume-export-{uuid4()}.{extension}").resolve()
    if not target.is_relative_to(export_dir.resolve()):
        raise BadRequestError("Invalid export storage path")
    return target


def export_version_to_docx(
    version: ResumeVersion,
    export_dir: Path,
    *,
    candidate_name: str | None = None,
) -> Path:
    """Render an approved ResumeVersion to a clean, ATS-friendly DOCX file."""
    doc = DocxDocument()
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)

    for style, text in _build_export_lines(version, candidate_name=candidate_name):
        if style == "title":
            p = doc.add_heading(text, level=0)
            p.paragraph_format.space_after = Pt(4)
        elif style == "heading":
            doc.add_heading(text, level=1)
        elif style == "subheading":
            p = doc.add_paragraph()
            run = p.add_run(text)
            run.bold = True
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(1)
        elif style == "meta":
            p = doc.add_paragraph()
            run = p.add_run(text)
            run.italic = True
            run.font.size = Pt(9.5)
        elif style == "bullet":
            doc.add_paragraph(text, style="List Bullet")
        else:
            doc.add_paragraph(text)

    out_path = _resolve_safe_export_path(export_dir, "docx")
    doc.save(str(out_path))
    return out_path


def export_version_to_pdf(
    version: ResumeVersion,
    export_dir: Path,
    *,
    candidate_name: str | None = None,
) -> Path:
    """Render an approved ResumeVersion to a text-selectable, ATS-friendly PDF via PyMuPDF."""
    pdf = pymupdf.open()
    page_width, page_height = 612, 792  # US Letter
    margin_x, margin_y = 54, 54
    usable_width = page_width - (2 * margin_x)

    page = pdf.new_page(width=page_width, height=page_height)
    cursor_y = margin_y

    def _ensure_space(needed: float) -> None:
        nonlocal page, cursor_y
        if cursor_y + needed > page_height - margin_y:
            page = pdf.new_page(width=page_width, height=page_height)
            cursor_y = margin_y

    def _write_wrapped(text: str, *, fontsize: float, fontname: str, indent: float = 0.0, spacing: float = 6.0) -> None:
        nonlocal cursor_y
        chars_per_line = max(25, int((usable_width - indent) / (fontsize * 0.52)))
        words = text.split()
        lines: list[str] = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if len(candidate) <= chars_per_line:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        if not lines:
            return

        line_height = fontsize * 1.38
        for idx, line in enumerate(lines):
            _ensure_space(line_height + 2)
            prefix_x = margin_x + indent
            page.insert_text(
                (prefix_x, cursor_y + fontsize),
                line,
                fontsize=fontsize,
                fontname=fontname,
                color=(0.1, 0.1, 0.1),
            )
            cursor_y += line_height
            if idx == len(lines) - 1:
                cursor_y += spacing

    for style, text in _build_export_lines(version, candidate_name=candidate_name):
        if style == "title":
            _write_wrapped(text, fontsize=16, fontname="hebo", spacing=8)
        elif style == "heading":
            cursor_y += 4
            _ensure_space(22)
            _write_wrapped(text, fontsize=11.5, fontname="hebo", spacing=4)
        elif style == "subheading":
            _write_wrapped(text, fontsize=10.5, fontname="hebo", spacing=2)
        elif style == "meta":
            _write_wrapped(text, fontsize=9.5, fontname="heit", spacing=4)
        elif style == "bullet":
            _write_wrapped(f"- {text}", fontsize=10, fontname="helv", indent=10, spacing=3)
        else:
            _write_wrapped(text, fontsize=10, fontname="helv", spacing=5)

    out_path = _resolve_safe_export_path(export_dir, "pdf")
    pdf.save(str(out_path))
    pdf.close()
    return out_path
