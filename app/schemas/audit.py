from datetime import datetime

from pydantic import BaseModel


class AuditLogOut(BaseModel):
    id: str
    organization_id: str
    user_id: str | None
    action: str
    details: dict | None
    created_at: datetime

    class Config:
        from_attributes = True


class AskRequest(BaseModel):
    question: str
    stream: bool = False


class AskResponse(BaseModel):
    answer: str
