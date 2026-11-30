import os

from google import genai
from google.genai import types


def ai_enabled() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def generate(prompt: str, instructions: str, *, json_output: bool = False) -> str:
    with genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(timeout=30_000),
    ) as client:
        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=instructions,
                response_mime_type="application/json" if json_output else "text/plain",
            ),
        )
    if not response.text:
        raise ValueError("Gemini returned an empty answer.")
    return response.text
