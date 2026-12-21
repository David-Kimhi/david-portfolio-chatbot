from typing import List, Optional

from pydantic import BaseModel


class AskReq(BaseModel):
    question: str
    context_embedding: Optional[List[float]] = None


class RelevanceReq(BaseModel):
    text: str
    context_embedding: Optional[List[float]] = None
