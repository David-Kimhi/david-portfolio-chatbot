from enum import Enum

from pydantic import BaseModel, Field


class TargetLang(str, Enum):
    he = "he"
    en = "en"


class TranslateReq(BaseModel):
    text: str = Field(max_length=20000)  # a long answer is about 4000 characters
    target_lang: TargetLang
