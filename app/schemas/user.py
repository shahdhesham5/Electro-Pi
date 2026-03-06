from datetime import datetime

from pydantic import BaseModel, EmailStr

from app.models.membership import Role


class UserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    created_at: datetime
    role: Role | None = None  # role in context of an org

    class Config:
        from_attributes = True
