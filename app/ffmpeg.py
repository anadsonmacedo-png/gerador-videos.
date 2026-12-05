"""Funções pequenas para chamar o FFmpeg/FFprobe."""
import json
import subprocess
from pathlib import Path

TAMANHOS = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080)}
FPS = 30


class ErroFFmpeg(RuntimeError):
    pass


def rodar(args: list, cwd: Path | None = None) -> None:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if proc.returncode != 0:
        raise ErroFFmpeg(f"FFmpeg falhou: {proc.stderr.strip()[-800:]}")


def duracao(caminho: Path) -> float:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(caminho)],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise ErroFFmpeg(f"Não consegui ler a duração de {caminho.name}")
    return float(json.loads(proc.stdout)["format"]["duration"])
