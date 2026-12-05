"""Configuração lida das variáveis de ambiente (ou de um arquivo .env)."""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")


def _bool(nome: str, padrao: bool = False) -> bool:
    valor = os.getenv(nome)
    if valor is None:
        return padrao
    return valor.strip().lower() in {"1", "true", "sim", "yes", "on"}


# --- Google (Gemini, Imagen, Veo, TTS) ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODELO_TEXTO = os.getenv("GEMINI_MODELO_TEXTO", "gemini-2.5-flash")
MODELO_IMAGEM = os.getenv("GEMINI_MODELO_IMAGEM", "imagen-4.0-generate-001")
MODELO_VIDEO = os.getenv("GEMINI_MODELO_VIDEO", "veo-3.0-fast-generate-001")
MODELO_VOZ = os.getenv("GEMINI_MODELO_VOZ", "gemini-2.5-flash-preview-tts")
VOZ_PADRAO = os.getenv("GEMINI_VOZ", "Kore")

# --- Treblo (música) ---
TREBLO_API_KEY = os.getenv("TREBLO_API_KEY", "").strip()
TREBLO_API_URL = os.getenv("TREBLO_API_URL", "https://api.sonauto.ai/v1").rstrip("/")
# Caminhos da API. Confira na documentação do Treblo e ajuste se mudarem.
TREBLO_ROTA_CRIAR = os.getenv("TREBLO_ROTA_CRIAR", "/generations/v3")
TREBLO_ROTA_STATUS = os.getenv("TREBLO_ROTA_STATUS", "/generations/status/{id}")
TREBLO_ROTA_RESULTADO = os.getenv("TREBLO_ROTA_RESULTADO", "/generations/{id}")

# --- App ---
# Modo demonstração: não chama nenhuma IA paga; gera fundos, voz e música de teste.
MODO_DEMO = _bool("MODO_DEMO", padrao=not GEMINI_API_KEY)
# Se definido, toda chamada à API precisa do cabeçalho X-App-Token com este valor.
APP_TOKEN = os.getenv("APP_TOKEN", "").strip()
PASTA_DADOS = Path(os.getenv("PASTA_DADOS", RAIZ / "dados"))
MAX_CENAS = int(os.getenv("MAX_CENAS", "8"))
TRABALHOS_SIMULTANEOS = int(os.getenv("TRABALHOS_SIMULTANEOS", "2"))

PASTA_DADOS.mkdir(parents=True, exist_ok=True)
