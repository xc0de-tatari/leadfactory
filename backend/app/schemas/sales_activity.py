from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class SalesActivityCreate(BaseModel):
    lead_id: int
    activity_type: str
    title: str
    body: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    occurred_at: Optional[datetime] = None


class CallLogCreate(BaseModel):
    lead_id: int
    outcome: str = Field(
        description="reached | voicemail | no_answer | wrong_number | callback | callback_done"
    )
    duration_seconds: Optional[int] = None
    notes: Optional[str] = None
    follow_up_at: Optional[datetime] = None


class SalesActivityResponse(BaseModel):
    id: int
    lead_id: int
    activity_type: str
    title: str
    body: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime
    created_at: datetime
    lead_company_name: Optional[str] = None

    model_config = {"from_attributes": True}
