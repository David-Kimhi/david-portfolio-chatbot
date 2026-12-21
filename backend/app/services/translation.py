from backend.utils import settings
from backend.utils.constants import HEB_RANGE, MODEL


TRANSLATE_SYSTEM_PROMPT = (
    "You are a careful, high-quality translation engine. "
    "You translate between Hebrew and English. "
    "Always output only the translated text, without explanations or markup."
)


def is_hebrew_text(text: str) -> bool:
    return bool(HEB_RANGE.search(text or ""))


def build_translation_prompt(text: str, target_lang: str) -> str:
    lang_name = "Hebrew" if target_lang == "he" else "English"
    return (
        f"Translate the following text to {lang_name}. "
        f"Keep the original meaning, be natural and fluent, "
        f"and don't add explanations.\n\n{text}"
    )


async def translate_text(text: str, target_lang: str) -> str:
    if not text or not text.strip():
        return text

    prompt = build_translation_prompt(text, target_lang)
    resp = await settings.get_async_openai().responses.create(
        model=MODEL,
        input=[
            {"role": "system", "content": TRANSLATE_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        max_output_tokens=600,
    )
    return resp.output_text.strip()
