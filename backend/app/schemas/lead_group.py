from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class LeadGroupCreate(BaseModel):
    name: str
    saved_filter: Dict = Field(default_factory=dict)
    lead_ids: List[int] = Field(default_factory=list)


class LeadGroupUpdate(BaseModel):
    name: Optional[str] = None
    saved_filter: Optional[Dict] = None


class LeadGroupMembersUpdate(BaseModel):
    lead_ids: List[int] = Field(default_factory=list)


class LeadGroupStats(BaseModel):
    total: int
    qualified: int
    not_qualified: int


class LeadGroupResponse(BaseModel):
    id: int
    name: str
    saved_filter: Dict
    stats: LeadGroupStats
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LeadGroupDetailResponse(LeadGroupResponse):
    lead_ids: List[int] = Field(default_factory=list)


class LeadGroupDeleteResponse(BaseModel):
    group_name: str
    member_count: int
    leads_deleted: int
    leads_released: int
