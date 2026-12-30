"""Strict Pydantic v2 schema for Gemini-extracted resume information."""

from pydantic import BaseModel, ConfigDict, Field


class PersonalInformation(BaseModel):
    """Candidate contact and profile links supported strictly by the resume."""

    model_config = ConfigDict(extra="ignore")

    full_name: str | None = Field(default=None, description="Candidate full name if present.")
    email: str | None = Field(default=None, description="Email address if present.")
    phone: str | None = Field(default=None, description="Phone number if present.")
    location: str | None = Field(default=None, description="City/region/country if present.")
    linkedin_url: str | None = Field(default=None, description="LinkedIn URL if explicitly listed.")
    github_url: str | None = Field(default=None, description="GitHub URL if explicitly listed.")
    portfolio_url: str | None = Field(default=None, description="Portfolio or personal website URL.")


class EducationEntry(BaseModel):
    """Single education record extracted from resume text."""

    model_config = ConfigDict(extra="ignore")

    degree: str | None = Field(default=None, description="Degree or qualification name.")
    institution: str | None = Field(default=None, description="University, college, or school name.")
    field_of_study: str | None = Field(default=None, description="Major or specialization.")
    start_year: str | None = Field(default=None, description="Start year if stated.")
    end_year: str | None = Field(default=None, description="End/graduation year or 'Present'.")
    cgpa_or_percentage: str | None = Field(default=None, description="GPA, CGPA, or percentage if listed.")
    evidence: str | None = Field(default=None, description="Verbatim snippet supporting this entry.")


class ExperienceEntry(BaseModel):
    """Single professional work experience entry."""

    model_config = ConfigDict(extra="ignore")

    company: str | None = Field(default=None, description="Employer or organization name.")
    job_title: str | None = Field(default=None, description="Role or title stated in the resume.")
    duration: str | None = Field(default=None, description="Employment dates or duration text.")
    responsibilities: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    technologies_used: list[str] = Field(default_factory=list)
    evidence: str | None = Field(default=None, description="Supporting source text excerpt.")


class ProjectEntry(BaseModel):
    """Single personal, academic, or professional project entry."""

    model_config = ConfigDict(extra="ignore")

    project_name: str | None = Field(default=None, description="Name of the project.")
    description: str | None = Field(default=None, description="Summary faithful to the resume.")
    technologies: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    project_links: list[str] = Field(default_factory=list)
    evidence: str | None = Field(default=None, description="Supporting source text excerpt.")


class SkillGroups(BaseModel):
    """Categorized skills explicitly stated in the resume (no inferred skills)."""

    model_config = ConfigDict(extra="ignore")

    programming_languages: list[str] = Field(default_factory=list)
    frameworks: list[str] = Field(default_factory=list)
    libraries: list[str] = Field(default_factory=list)
    databases: list[str] = Field(default_factory=list)
    developer_tools: list[str] = Field(default_factory=list)
    cloud_technologies: list[str] = Field(default_factory=list)
    other_technical_skills: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)


class CertificationEntry(BaseModel):
    """Single certification entry extracted from the resume."""

    model_config = ConfigDict(extra="ignore")

    certificate_name: str | None = Field(default=None)
    issuing_organization: str | None = Field(default=None)
    date: str | None = Field(default=None)
    evidence: str | None = Field(default=None)


class ExtractedResume(BaseModel):
    """Complete structured representation extracted from untrusted resume text."""

    model_config = ConfigDict(extra="ignore")

    personal_information: PersonalInformation = Field(default_factory=PersonalInformation)
    education: list[EducationEntry] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    projects: list[ProjectEntry] = Field(default_factory=list)
    skills: SkillGroups = Field(default_factory=SkillGroups)
    certifications: list[CertificationEntry] = Field(default_factory=list)
    extraction_notes: list[str] = Field(
        default_factory=list,
        description="Notes about ambiguous, missing, or suspicious/ignored text.",
    )
