from datetime import date
from typing import Literal, Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class CancellationSubmission(BaseModel):
    request_id: UUID
    full_name: str = Field(..., min_length=2, max_length=160)
    email: EmailStr = Field(..., max_length=320)
    contract_reference: str = Field(..., min_length=3, max_length=200)
    cancellation_type: Literal['ordinary', 'extraordinary'] = 'ordinary'
    reason: Optional[str] = Field(None, max_length=2000)
    requested_end_date: Optional[date] = None
    website: str = Field('', max_length=0)  # honeypot; no CAPTCHA/login barrier

    @field_validator('full_name', 'contract_reference', 'reason', mode='before')
    @classmethod
    def clean(cls, value, info):
        if isinstance(value, str):
            value = value.strip()
            allowed_controls = '\n\r\t' if info.field_name == 'reason' else ''
            if any(ord(c) < 32 and c not in allowed_controls for c in value):
                raise ValueError('Ungültige Steuerzeichen')
        return value

    @model_validator(mode='after')
    def reason_required(self):
        if self.cancellation_type == 'extraordinary' and not (self.reason or '').strip():
            raise ValueError('Bitte den Grund der außerordentlichen Kündigung angeben')
        return self
