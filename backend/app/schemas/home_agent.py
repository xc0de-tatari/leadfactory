"""Home Control Panel — strukturierter KI-Joystick (vordefinierte Tasks)."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class HomeTaskStepField(BaseModel):
    key: str
    label: str
    input_type: Literal["text", "textarea", "number", "choice", "datetime"] = "text"
    placeholder: Optional[str] = None
    choices: Optional[List[str]] = None
    required: bool = True


class HomeTaskInfo(BaseModel):
    id: str
    title: str
    description: str
    icon: str
    category: Literal["discovery", "outreach", "sales", "pulse", "leads"]
    estimated_minutes: int = 3


class HomeTaskListResponse(BaseModel):
    tasks: List[HomeTaskInfo]
    openai_configured: bool
    openai_model: str = ""
    openai_model_fallback: str = ""


class HomeContextResponse(BaseModel):
    leads_total: int
    leads_with_email: int
    open_tasks: int
    overdue_tasks: int
    pipeline_waiting: int
    running_jobs: int
    active_campaigns: int
    unmatched_inbound: int


class HomeUpcomingItem(BaseModel):
    id: int
    kind: Literal["campaign", "job"]
    title: str
    scheduled_at: datetime
    status: str


class HomeUpcomingResponse(BaseModel):
    items: List[HomeUpcomingItem] = Field(default_factory=list)


class HomeWeatherResponse(BaseModel):
    city: str
    temperature_c: Optional[float] = None
    weather_label: str
    weather_code: Optional[int] = None


class AgentStartRequest(BaseModel):
    task_id: str


class AgentAdvanceRequest(BaseModel):
    """Werte für den aktuellen Schritt (ein Feld oder choice/confirm)."""

    field: Optional[str] = None
    value: Optional[Any] = None
    values: Optional[Dict[str, Any]] = None
    confirmed: Optional[bool] = None
    choice: Optional[str] = None


class AgentStepUI(BaseModel):
    type: Literal["message", "ask", "choice", "confirm", "result"]
    prompt: str
    fields: List[HomeTaskStepField] = Field(default_factory=list)
    choices: List[str] = Field(default_factory=list)
    hint: Optional[str] = None


class AgentSessionResponse(BaseModel):
    session_id: str
    task_id: str
    task_title: str
    status: Literal["active", "completed", "cancelled"]
    step_index: int
    step_total: int
    ui: AgentStepUI
    slots: Dict[str, Any] = Field(default_factory=dict)
    navigate_to: Optional[str] = None
    result: Optional[Dict[str, Any]] = None


class AgentPolishRequest(BaseModel):
    text: str
    kind: Literal["email", "general"] = "email"
    context: Optional[str] = None


class AgentPolishResponse(BaseModel):
    text: str
    used_openai: bool
    model_used: str = ""
