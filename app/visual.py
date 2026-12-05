"""Etapa 2: imagem (Imagen) ou clipe de vídeo (Veo) para cada cena."""
import random
import time
from pathlib import Path

from . import config
from .ffmpeg import TAMANHOS, rodar
from .google_ia import ErroIA, cliente

TEMPO_MAX_VEO = 600  # segundos esperando um clipe do Veo


def gerar_visual(descricao: str, pasta: Path, indice: int, tipo: str, formato: str) -> tuple[Path, str]:
    """Devolve (arquivo, 'imagem' | 'video')."""
    if config.MODO_DEMO:
        return _imagem_demo(pasta, indice, formato), "imagem"
    if tipo == "video":
        return _video_veo(descricao, pasta, indice, formato), "video"
    return _imagem_imagen(descricao, pasta, indice, formato), "imagem"


def _proporcao_suportada(formato: str) -> str:
    return formato if formato in {"9:16", "16:9", "1:1"} else "9:16"


def _imagem_imagen(descricao: str, pasta: Path, indice: int, formato: str) -> Path:
    from google.genai import types

    try:
        resp = cliente().models.generate_images(
            model=config.MODELO_IMAGEM,
            prompt=descricao,
            config=types.GenerateImagesConfig(number_of_images=1, aspect_ratio=_proporcao_suportada(formato)),
        )
    except Exception as e:  # noqa: BLE001
        raise ErroIA(f"Imagen falhou na cena {indice + 1}: {e}") from e
    if not resp.generated_images:
        raise ErroIA(f"Imagen não devolveu imagem na cena {indice + 1} (talvez bloqueada pelo filtro de segurança).")
    destino = pasta / f"cena_{indice:02d}.png"
    destino.write_bytes(resp.generated_images[0].image.image_bytes)
    return destino


def _video_veo(descricao: str, pasta: Path, indice: int, formato: str) -> Path:
    from google.genai import types

    proporcao = "16:9" if formato == "16:9" else "9:16"
    c = cliente()
    try:
        operacao = c.models.generate_videos(
            model=config.MODELO_VIDEO,
            prompt=descricao,
            config=types.GenerateVideosConfig(number_of_videos=1, aspect_ratio=proporcao),
        )
        inicio = time.time()
        while not operacao.done:
            if time.time() - inicio > TEMPO_MAX_VEO:
                raise ErroIA(f"Veo demorou demais na cena {indice + 1}.")
            time.sleep(10)
            operacao = c.operations.get(operacao)
        if operacao.error:
            raise ErroIA(f"Veo falhou na cena {indice + 1}: {operacao.error}")
        videos = operacao.response.generated_videos if operacao.response else None
        if not videos:
            raise ErroIA(f"Veo não devolveu vídeo na cena {indice + 1} (talvez bloqueado pelo filtro de segurança).")
        dados = c.files.download(file=videos[0].video)
    except ErroIA:
        raise
    except Exception as e:  # noqa: BLE001
        raise ErroIA(f"Veo falhou na cena {indice + 1}: {e}") from e
    destino = pasta / f"cena_{indice:02d}.mp4"
    destino.write_bytes(dados if dados else videos[0].video.video_bytes)
    return destino


def _imagem_demo(pasta: Path, indice: int, formato: str) -> Path:
    """Fundo colorido em degradê, gerado localmente (sem custo)."""
    largura, altura = TAMANHOS.get(formato, TAMANHOS["9:16"])
    rng = random.Random(indice * 7919)
    cores = ["0x%02x%02x%02x" % tuple(rng.randint(30, 220) for _ in range(3)) for _ in range(2)]
    destino = pasta / f"cena_{indice:02d}.png"
    rodar(["-f", "lavfi", "-i", f"gradients=s={largura}x{altura}:c0={cores[0]}:c1={cores[1]}:seed={indice}",
           "-frames:v", "1", destino])
    return destino
