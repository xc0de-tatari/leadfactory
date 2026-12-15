from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.lead import LeadStatus

ReviewActionType = Literal[
    "remove_duplicates_batch",
    "archive_without_email",
    "delete_without_email",
]


class LeadImportPreviewResponse(BaseModel):
    filename: str
    row_count: int
    columns: List[str]
    sample_rows: List[Dict[str, Optional[str]]]
    suggested_mapping: Dict[str, Optional[str]]
    staging_token: str = Field(
        description="Token für /import/start — Datei muss nicht erneut hochgeladen werden",
    )


class LeadImportExecuteRequest(BaseModel):
    """JSON body field `payload` on multipart execute."""

    column_mapping: Dict[str, Optional[str]] = Field(
        description="Target field -> source column name from file"
    )
    status: LeadStatus = LeadStatus.NEW
    industry: Optional[str] = Field(None, max_length=200)
    destination: Literal["all", "existing_group", "new_group"] = "all"
    group_id: Optional[int] = None
    group_name: Optional[str] = Field(None, max_length=200)
    gdpr_legal_basis: str = (
        "Berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO) – B2B-Kontakt"
    )
    defer_group_assignment: bool = False
    row_count: Optional[int] = Field(
        None,
        description="Vom Preview-Schritt — spart erneutes Parsen beim Job-Start",
    )
    staging_token: Optional[str] = Field(
        None,
        description="Vom Preview-Schritt — spart erneuten Datei-Upload beim Job-Start",
    )
    filename: Optional[str] = Field(
        None,
        description="Originaldateiname vom Preview-Schritt",
    )


class LeadImportExecuteResponse(BaseModel):
    imported: int
    skipped: int
    duplicates_skipped: int = 0
    invalid_email_skipped: int = 0
    group_id: Optional[int] = None
    group_name: Optional[str] = None
    imported_lead_ids: List[int] = Field(default_factory=list)
    group_deferred: bool = False


class LeadImportMappedRow(BaseModel):
    company_name: Optional[str] = None
    contact_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    street: Optional[str] = None
    city: Optional[str] = None
    postal_code: Optional[str] = None


class LeadImportChunkMeta(BaseModel):
    filename: str
    status: LeadStatus = LeadStatus.NEW
    industry: Optional[str] = Field(None, max_length=200)
    destination: Literal["all", "existing_group", "new_group"] = "all"
    group_id: Optional[int] = None
    group_name: Optional[str] = Field(None, max_length=200)
    gdpr_legal_basis: str = (
        "Berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO) – B2B-Kontakt"
    )
    defer_group_assignment: bool = False
    row_count: int = Field(..., ge=1, le=50_000)


class LeadImportChunkRequest(BaseModel):
    session_id: Optional[str] = Field(None, max_length=32)
    chunk_index: int = Field(..., ge=0)
    total_chunks: int = Field(..., ge=1, le=500)
    rows: List[LeadImportMappedRow] = Field(..., min_length=1, max_length=300)
    meta: Optional[LeadImportChunkMeta] = None


class LeadImportChunkResponse(BaseModel):
    session_id: str
    chunk_index: int
    total_chunks: int
    done: bool
    imported: int
    skipped: int
    duplicates_skipped: int
    invalid_email_skipped: int
    group_id: Optional[int] = None
    group_name: Optional[str] = None
    imported_lead_ids: List[int] = Field(default_factory=list)
    group_deferred: bool = False


class LeadImportStageResponse(BaseModel):
    """Datei serverseitig zwischengespeichert — /import/start ohne erneuten Upload."""

    staging_token: str
    filename: str
    size_bytes: int


class LeadImportStartResponse(BaseModel):
    """Async import: Job-ID zum Polling (GET /api/jobs/{id})."""

    job_id: int
    status: str
    row_count: int
    filename: str


class ImportReviewTask(BaseModel):
    id: ReviewActionType
    title: str
    description: str
    count: int
    severity: Literal["warning", "info"] = "warning"


class LeadImportAnalyzeRequest(BaseModel):
    lead_ids: List[int] = Field(..., min_length=1)


class LeadImportAnalyzeResponse(BaseModel):
    lead_count: int
    active_lead_ids: List[int]
    without_email_ids: List[int]
    duplicate_groups: List[List[int]]
    duplicate_count: int
    tasks: List[ImportReviewTask]


class LeadImportReviewApplyRequest(BaseModel):
    lead_ids: List[int] = Field(..., min_length=1)
    action: ReviewActionType


class LeadImportReviewApplyResponse(BaseModel):
    affected: int
    remaining_lead_ids: List[int]
    removed: Optional[int] = None
    kept: Optional[int] = None


class LeadImportFinalizeRequest(BaseModel):
    lead_ids: List[int] = Field(default_factory=list)
    destination: Literal["all", "existing_group", "new_group"] = "all"
    group_id: Optional[int] = None
    group_name: Optional[str] = Field(None, max_length=200)


class LeadImportFinalizeResponse(BaseModel):
    group_id: Optional[int] = None
    group_name: Optional[str] = None
    assigned_count: int


class LeadDuplicateCleanupResponse(BaseModel):
    removed: int
    kept: int
