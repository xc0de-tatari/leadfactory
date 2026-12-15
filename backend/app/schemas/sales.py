from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class SalesTaskCreate(BaseModel):
    lead_id: int
    parent_id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    due_at: Optional[datetime] = None
    priority: str = "medium"
    status: str = "todo"


class SalesTaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = None
    due_at: Optional[datetime] = None
    priority: Optional[str] = None
    status: Optional[str] = None


class SalesTaskResponse(BaseModel):
    id: int
    lead_id: int
    parent_id: Optional[int]
    title: str
    description: Optional[str]
    due_at: Optional[datetime]
    priority: str
    status: str
    created_at: datetime
    updated_at: datetime
    subtasks: List["SalesTaskResponse"] = []
    lead_company_name: Optional[str] = None

    model_config = {"from_attributes": True}


class SalesAppointmentCreate(BaseModel):
    lead_id: int
    title: str = Field(..., min_length=1, max_length=500)
    starts_at: datetime
    ends_at: Optional[datetime] = None
    location: Optional[str] = None
    notes: Optional[str] = None
    status: str = "scheduled"


class SalesAppointmentUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    location: Optional[str] = None
    notes: Optional[str] = None
    status: Optional[str] = None


class SalesAppointmentResponse(BaseModel):
    id: int
    lead_id: int
    title: str
    starts_at: datetime
    ends_at: Optional[datetime]
    location: Optional[str]
    notes: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime
    lead_company_name: Optional[str] = None

    model_config = {"from_attributes": True}


class SalesStatsResponse(BaseModel):
    open_tasks: int
    overdue_tasks: int
    today_appointments: int
    pipeline_waiting: int
    pipeline_qualified: int
    pipeline_contacted: int
    pipeline_converted: int


SalesTaskResponse.model_rebuild()
