from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field, model_validator


class LeadStatus(str, Enum):
    NEW = "new"
    QUALIFIED = "qualified"
    CONTACTED = "contacted"
    WAITING = "waiting"
    CONVERTED = "converted"
    REJECTED = "rejected"
    DO_NOT_CONTACT = "do_not_contact"


class DataSource(str, Enum):
    IMPRESSUM = "impressum"
    GOOGLE_PLACES = "google_places"
    CSV_IMPORT = "csv_import"
    MANUAL = "manual"
    LINKEDIN_EXPORT = "linkedin_export"


class LeadBase(BaseModel):
    company_name: str
    legal_form: Optional[str] = None
    industry: Optional[str] = None
    nace_code: Optional[str] = None
    description: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    linkedin_url: Optional[str] = None
    contact_name: Optional[str] = None
    contact_role: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    contact_email_source: Optional[str] = None
    street: Optional[str] = None
    postal_code: Optional[str] = None
    city: Optional[str] = None
    bundesland: Optional[str] = None
    country: str = "Deutschland"
    employee_count: Optional[int] = None
    employee_range: Optional[str] = None
    revenue_estimate: Optional[str] = None
    founding_year: Optional[int] = None
    handelsregister_number: Optional[str] = None
    ust_id: Optional[str] = None
    geschaeftsfuehrer: Optional[str] = None
    source: DataSource = DataSource.MANUAL
    source_url: Optional[str] = None
    status: LeadStatus = LeadStatus.NEW
    tags: List[str] = Field(default_factory=list)
    custom_fields: Dict = Field(default_factory=dict)
    gdpr_legal_basis: Optional[str] = None
    notes: Optional[str] = None


class LeadCreate(LeadBase):
    pass


class LeadUpdate(BaseModel):
    company_name: Optional[str] = None
    legal_form: Optional[str] = None
    industry: Optional[str] = None
    nace_code: Optional[str] = None
    description: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    linkedin_url: Optional[str] = None
    contact_name: Optional[str] = None
    contact_role: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    contact_email_source: Optional[str] = None
    street: Optional[str] = None
    postal_code: Optional[str] = None
    city: Optional[str] = None
    bundesland: Optional[str] = None
    country: Optional[str] = None
    employee_count: Optional[int] = None
    employee_range: Optional[str] = None
    revenue_estimate: Optional[str] = None
    founding_year: Optional[int] = None
    handelsregister_number: Optional[str] = None
    ust_id: Optional[str] = None
    geschaeftsfuehrer: Optional[str] = None
    status: Optional[LeadStatus] = None
    tags: Optional[List[str]] = None
    custom_fields: Optional[Dict] = None
    gdpr_legal_basis: Optional[str] = None
    notes: Optional[str] = None


class LeadResponse(LeadBase):
    id: int
    lead_score: float
    lead_channel: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    archived_at: Optional[datetime] = None
    last_enriched_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ArchiveBulkDeleteRequest(BaseModel):
    lead_ids: List[int] = Field(..., min_length=1)


class LeadBulkDeleteRequest(BaseModel):
    lead_ids: List[int] = Field(..., min_length=1, max_length=10_000)


class LeadFilter(BaseModel):
    search: Optional[str] = None
    """Shop/Landing: Branche(n) — Treffer wenn Begriff in industry, Firma, Beschreibung oder Such-Query vorkommt."""
    branche_terms: Optional[List[str]] = None
    lead_channel: Optional[str] = None
    bundesland: Optional[List[str]] = None
    city: Optional[List[str]] = None
    postal_code_prefix: Optional[str] = None
    industry: Optional[List[str]] = None
    exclude_industry: Optional[List[str]] = None
    nace_code: Optional[List[str]] = None
    source: Optional[List[DataSource]] = None
    status: Optional[List[LeadStatus]] = None
    tags: Optional[List[str]] = None
    lead_ids: Optional[List[int]] = None
    has_email: Optional[bool] = None
    has_phone: Optional[bool] = None
    has_website: Optional[bool] = None
    has_linkedin: Optional[bool] = None
    has_contact_email: Optional[bool] = None
    min_score: Optional[float] = None
    max_score: Optional[float] = None
    min_employees: Optional[int] = None
    max_employees: Optional[int] = None
    employee_range: Optional[List[str]] = None
    legal_form: Optional[List[str]] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None
    sort_by: str = "lead_score"
    sort_order: str = "desc"
    page: int = 1
    page_size: int = 50
    archive_only: bool = False
    exclude_archived: bool = True
    exclude_sales_pipeline: bool = True
    exclude_duplicates: bool = True


class LeadListResponse(BaseModel):
    items: List[LeadResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ExportPrepareRequest(BaseModel):
    """Welche Leads exportiert / in eine neue Gruppe kommen."""

    filters: Optional[LeadFilter] = None
    group_id: Optional[int] = None
    max_leads: int = Field(default=500, ge=1, le=60_000)


class ExportPrepareResponse(BaseModel):
    lead_ids: List[int]
    total_matched: int
    export_count: int


class ExportCsvBody(BaseModel):
    filters: LeadFilter = Field(default_factory=LeadFilter)


class StatsResponse(BaseModel):
    total_leads: int
    archived_leads: int = 0
    with_email: int
    without_email: int
    with_website_no_email: int
    enrich_pending: int
    enrich_attempted_no_email: int
    with_phone: int
    qualified: int
    avg_score: float
    by_bundesland: Dict[str, int]
    by_industry: Dict[str, int]
    by_source: Dict[str, int]


class ImpressumScanRequest(BaseModel):
    domains: List[str] = Field(..., min_length=1, max_length=500)
    tags: List[str] = Field(default_factory=list)
    gdpr_legal_basis: str = "Berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO) – B2B-Kontakt"


class GooglePlacesRequest(BaseModel):
    query: Optional[str] = Field(default=None, max_length=200, description="Einzelbranche (kompatibel mit bestehenden Clients)")
    queries: List[str] = Field(default_factory=list, max_length=10, description="1 bis 10 Branchen; ein gemeinsames Trefferziel")
    location: str = Field(default="Deutschland", description="Stadt oder Region")
    radius_km: int = Field(default=50, ge=1, le=100)
    max_results: int = Field(default=300, ge=1, le=60_000, description="Best-Effort-Ziel, keine Ergebnisgarantie; maximal 30 Google-Suchseiten je Lauf")
    @model_validator(mode="after")
    def normalize_queries(self):
        candidates = self.queries or ([self.query] if self.query else [])
        normalized = []
        for value in candidates:
            value = value.strip()
            if not 2 <= len(value) <= 200:
                raise ValueError("Jede Branche benötigt 2 bis 200 Zeichen")
            if value.casefold() not in {q.casefold() for q in normalized}:
                normalized.append(value)
        if not normalized:
            raise ValueError("Bitte mindestens eine Branche angeben")
        self.queries = normalized
        self.query = normalized[0]
        self.location = self.location.strip()
        if not self.location or len(self.location) > 200:
            raise ValueError("Bitte einen Ort oder eine Region mit maximal 200 Zeichen angeben")
        return self

    deep_search: bool = Field(default=True, description="Mehrere Synonym-Suchen für 100+ Ergebnisse")
    with_email: bool = Field(
        default=True,
        description="Google + Impressum in einem Lauf (E-Mail immer mit)",
    )
    enrich_impressum: bool = Field(default=True, description="Impressum-Anreicherung aktivieren")
    enrich_fields: List[str] = Field(
        default_factory=lambda: [
            "email", "phone", "company_name", "legal_form", "geschaeftsfuehrer",
            "street", "postal_code", "city", "bundesland",
            "handelsregister_number", "ust_id", "impressum_url",
        ],
        description="Welche Impressum-Felder in Leads übernommen werden",
    )
    use_playwright: bool = Field(default=True, description="Playwright-Fallback für JS-Websites")
    tags: List[str] = Field(default_factory=list)
    gdpr_legal_basis: str = "Berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO) – B2B-Kontakt"

    @model_validator(mode="after")
    def ensure_combined_email_pipeline(self) -> "GooglePlacesRequest":
        """Discover mit E-Mail = ein Job, kein separater Nachlauf."""
        if not self.with_email:
            return self
        self.enrich_impressum = True
        fields = list(self.enrich_fields or [])
        if "email" not in fields:
            fields.insert(0, "email")
        self.enrich_fields = fields
        return self


class EnrichEmailsRequest(BaseModel):
    only_without_email: bool = Field(default=True, description="Nur Leads ohne E-Mail anreichern")
    source: Optional[str] = Field(default=None, description="z.B. google_places")
    retry: bool = Field(default=False, description="Bereits durchsuchte Leads erneut versuchen")
    use_playwright: bool = Field(default=True, description="Playwright-Fallback für JS-Websites")
    playwright_only: bool = Field(
        default=False,
        description="Nur Playwright (für Retry nach httpx – überspringt HTTP-Scan)",
    )


class JobResponse(BaseModel):
    id: int
    job_type: str
    status: str
    progress: int
    total: int
    results_count: int
    config: Dict = Field(default_factory=dict)
    error_message: Optional[str]
    scheduled_start_at: Optional[datetime] = None
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}
