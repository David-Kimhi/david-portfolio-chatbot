from typing import Annotated, List, Optional

from pydantic import BaseModel, Field, FiniteFloat

# The conversation history as numbers. The browser sends back what the API gave it, so
# anything but exactly 384 real numbers (the size all-MiniLM-L6-v2 produces) is rejected.
Embedding = Annotated[List[FiniteFloat], Field(min_length=384, max_length=384)]


class PreviousTurn(BaseModel):
    """The last exchange, so a short reply like "yes" makes sense. Sent by the browser."""
    question: str = Field(default="", max_length=1000)
    answer_end: str = Field(default="", max_length=600)  # only the end: that's where the offer is
    suggestion: str = Field(default="", max_length=200)  # the grey suggested reply


class AskReq(BaseModel):
    question: str = Field(max_length=1000)  # the site limits typing to 200 characters
    context_embedding: Optional[Embedding] = None
    previous: Optional[PreviousTurn] = None


class RelevanceReq(BaseModel):
    text: str = Field(max_length=1000)
    context_embedding: Optional[Embedding] = None
