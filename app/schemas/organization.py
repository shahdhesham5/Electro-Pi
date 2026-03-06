from datetime import datetime

from pydantic import BaseModel, EmailStr

from app.models.membership import Role


class OrgCreate(BaseModel):
    org_name: str


class OrgCreateResponse(BaseModel):
    org_id: str


class UserInvite(BaseModel):
    email: EmailStr
    role: Role = Role.member


class OrganizationSummary(BaseModel):
    """Organization with the current user's role in it."""

    org_id: str
    org_name: str
    role: Role
    joined_at: datetime

    class Config:
        from_attributes = True
