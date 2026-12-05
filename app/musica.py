"""Etapa 4: trilha sonora com o Treblo (antigo Sonauto).

A API do Treblo funciona em 3 passos: criar a música, consultar o status e
baixar o resultado. Os caminhos ficam em config.py (variáveis TREBLO_ROTA_*)
para poder ajustar sem mexer no código se a documentação mudar.
"""
import time
from pathlib import Path

import httpx

from . import config
from .ffmpeg import rodar

TEMPO_MAX_MUSICA = 600
STATUS_OK = {"SUCCESS", "COMPLETE", "COMPLETED", "DONE"}
STATUS_ERRO = {"FAILURE", "FAILED", "ERROR"}


class ErroMusica(RuntimeError):
    pass


def treblo_configurado() -> bool:
    return bool(config.TREBLO_API_KEY)


def gerar_musica(estilo: str, segundos: float, pasta: Path) -> Path | None:
    """Devolve o arquivo de música, ou None se não houver como gerar."""
    if config.MODO_DEMO:
        return _musica_demo(segundos, pasta)
    if not treblo_configurado():
        return None
    return _musica_treblo(estilo, pasta)


def _musica_treblo(estilo: str, pasta: Path) -> Path:
    cab = {"Authorization": f"Bearer {config.TREBLO_API_KEY}"}
    base = config.TREBLO_API_URL
    corpo = {
        "prompt": f"Instrumental background music for a short video. Style: {estilo}",
        "instrumental": True,
        "output_format": "mp3",
    }
    with httpx.Client(timeout=60) as http:
        r = http.post(base + config.TREBLO_ROTA_CRIAR, json=corpo, headers=cab)
        _checar(r, "criar a música")
        dados = r.json()
        tarefa = dados.get("task_id") or dados.get("id")
        if not tarefa:
            raise ErroMusica(f"Treblo não devolveu o id da tarefa: {dados}")

        inicio = time.time()
        while True:
            if time.time() - inicio > TEMPO_MAX_MUSICA:
                raise ErroMusica("Treblo demorou demais para gerar a música.")
            time.sleep(5)
            r = http.get(base + config.TREBLO_ROTA_STATUS.format(id=tarefa), headers=cab)
            _checar(r, "consultar o status")
            status = _ler_status(r)
            if status in STATUS_OK:
                break
            if status in STATUS_ERRO:
                raise ErroMusica(f"Treblo falhou ao gerar a música (status {status}).")

        r = http.get(base + config.TREBLO_ROTA_RESULTADO.format(id=tarefa), headers=cab)
        _checar(r, "buscar a música")
        resultado = r.json()
        caminhos = resultado.get("song_paths") or resultado.get("audio_urls") or []
        url = caminhos[0] if caminhos else resultado.get("audio_url")
        if not url:
            raise ErroMusica(f"Treblo não devolveu o link do áudio: {resultado}")

        audio = http.get(url, follow_redirects=True, timeout=120)
        _checar(audio, "baixar a música")
    destino = pasta / "musica.mp3"
    destino.write_bytes(audio.content)
    return destino


def _ler_status(r: httpx.Response) -> str:
    try:
        dados = r.json()
    except ValueError:
        return r.text.strip().strip('"').upper()
    if isinstance(dados, str):
        return dados.upper()
    return str(dados.get("status", "")).upper()


def _checar(r: httpx.Response, acao: str) -> None:
    if r.status_code >= 400:
        raise ErroMusica(f"Treblo recusou {acao} (HTTP {r.status_code}): {r.text[:300]}")


def _musica_demo(segundos: float, pasta: Path) -> Path:
    """Acorde suave gerado localmente, só para testar a mixagem."""
    destino = pasta / "musica.mp3"
    expr = "0.08*sin(2*PI*220*t)+0.06*sin(2*PI*277.18*t)+0.05*sin(2*PI*329.63*t)"
    rodar(["-f", "lavfi", "-i", f"aevalsrc={expr}:s=44100", "-t", f"{segundos + 1:.2f}",
           "-af", "tremolo=f=0.5:d=0.4", destino])
    return destino
