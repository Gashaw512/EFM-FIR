from datetime import datetime

from pydantic import BaseModel


class EvidenceRecord(BaseModel):
    evidence_ref: str
    original_filename: str
    detected_media_type: str
    file_size: int
    sha256: str
    uploaded_by: str
    uploaded_at: datetime
    linked_at: datetime
    scan_status: str
    lifecycle_status: str
    scan_message: str
