from typing import List, Optional

from pydantic import BaseModel, Field


class AskReq(BaseModel):
    question: str = Field(max_length=1000)  # the site limits typing to 200 characters
    context_embedding: Optional[List[float]] = None


class RelevanceReq(BaseModel):
    text: str = Field(max_length=1000)
    context_embedding: Optional[List[float]] = None
