"""Cliente único do Google GenAI (Gemini, Imagen, Veo e voz)."""
from functools import lru_cache

from . import config


class ErroIA(RuntimeError):
    pass


@lru_cache(maxsize=1)
def cliente():
    if not config.GEMINI_API_KEY:
        raise ErroIA("GEMINI_API_KEY não configurada. Defina no .env ou use MODO_DEMO=true.")
    from google import genai

    return genai.Client(api_key=config.GEMINI_API_KEY)
