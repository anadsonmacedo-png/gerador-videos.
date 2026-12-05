"""Etapa 3: narração de cada cena com a voz do Gemini (TTS)."""
import wave
from pathlib import Path

from . import config
from .ffmpeg import duracao, rodar, tem_audio
from .google_ia import ErroIA, cliente

TAXA_TTS = 24000  # o TTS do Gemini devolve PCM 16-bit, mono, 24 kHz


def gerar_narracao(texto: str, pasta: Path, indice: int, voz: str | None = None) -> Path:
    destino = pasta / f"voz_{indice:02d}.wav"
    if config.MODO_DEMO:
        segundos = max(2.0, len(texto.split()) / 2.5)
        rodar(["-f", "lavfi", "-i", f"anullsrc=r={TAXA_TTS}:cl=mono", "-t", f"{segundos:.2f}", destino])
        return destino

    from google.genai import types

    try:
        resp = cliente().models.generate_content(
            model=config.MODELO_VOZ,
            contents=f"Narre em português do Brasil, com tom animado e natural: {texto}",
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voz or config.VOZ_PADRAO)
                    )
                ),
            ),
        )
        pcm = resp.candidates[0].content.parts[0].inline_data.data
    except Exception as e:  # noqa: BLE001
        raise ErroIA(f"A voz falhou na cena {indice + 1}: {e}") from e

    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA_TTS)
        w.writeframes(pcm)
    return destino


def audio_do_clipe(visual: Path, tipo: str, pasta: Path, indice: int, segundos_imagem: float = 5.0) -> Path:
    """Sem narração: usa o som do próprio clipe (o Flow/Veo gera áudio) com a duração dele.

    Se o clipe não tiver som, ou a cena for uma imagem, cria silêncio do tamanho certo.
    """
    destino = pasta / f"voz_{indice:02d}.wav"
    if tipo == "video":
        segundos = duracao(visual)
        if tem_audio(visual):
            rodar(["-i", visual, "-vn", "-ac", "1", "-ar", TAXA_TTS, "-t", f"{segundos:.3f}", destino])
            return destino
    else:
        segundos = segundos_imagem
    rodar(["-f", "lavfi", "-i", f"anullsrc=r={TAXA_TTS}:cl=mono", "-t", f"{segundos:.3f}", destino])
    return destino
