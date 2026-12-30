"""Resume metadata Pydantic schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ResumeResponse(BaseModel):
    """Safe resume metadata response (internal file paths are never exposed)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    file_type: str
    file_size: int
    upload_status: str
    created_at: datetime
    updated_at: datetime
