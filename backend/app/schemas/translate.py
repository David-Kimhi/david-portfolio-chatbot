from enum import Enum

from pydantic import BaseModel


class TargetLang(str, Enum):
    he = "he"
    en = "en"


class TranslateReq(BaseModel):
    text: str
    target_lang: TargetLang
