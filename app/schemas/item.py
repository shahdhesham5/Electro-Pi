from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class ItemCreate(BaseModel):
    item_details: dict = {}
    org_id: str | None = None  # can be set from path


class ItemCreateResponse(BaseModel):
    item_id: str


class ItemResponse(BaseModel):
    id: str
    organization_id: str
    created_by_id: str
    item_details: dict
    created_at: datetime

    class Config:
        from_attributes = True
