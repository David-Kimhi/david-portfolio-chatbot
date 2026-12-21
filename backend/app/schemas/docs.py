from typing import Dict

from pydantic import BaseModel, Field


class IngestItem(BaseModel):
    id: str
    text: str
    header: str = ""
    meta: Dict[str, str] = Field(default_factory=dict)


class UpdateItem(BaseModel):
    text: str
    header: str = ""
    meta: Dict[str, str] = Field(default_factory=dict)
