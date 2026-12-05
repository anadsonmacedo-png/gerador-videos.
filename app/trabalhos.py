"""Fila de trabalhos: cada vídeo é gerado em segundo plano, passo a passo."""
import json
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel, Field

from . import config
from .ffmpeg import duracao
from .montagem import FOLGA, CenaPronta, montar_video
from .musica import gerar_musica
from .roteiro import Roteiro
from .visual import gerar_visual
from .voz import audio_do_clipe, gerar_narracao


class Opcoes(BaseModel):
    formato: str = Field("9:16", pattern=r"^(9:16|16:9|1:1)$")
    # flow = clipes feitos por você no Google Flow e enviados ao app
    visual: str = Field("imagem", pattern=r"^(imagem|video|flow)$")
    narracao: bool = True  # False: usa o som dos próprios clipes (o Flow/Veo já gera áudio)
    musica: bool = True
    legendas: bool = True
    voz: str | None = None
    volume_musica: float = Field(0.15, ge=0, le=1)


class Trabalho(BaseModel):
    id: str
    criado_em: float
    status: str = "na_fila"  # na_fila | gerando | pronto | erro
    etapa: str = "Na fila"
    progresso: int = 0
    roteiro: Roteiro
    opcoes: Opcoes
    avisos: list[str] = []
    erro: str | None = None
    video_url: str | None = None
    duracao_seg: float | None = None


_trabalhos: dict[str, Trabalho] = {}
_trava = threading.Lock()
_executor = ThreadPoolExecutor(max_workers=config.TRABALHOS_SIMULTANEOS)


def _pasta(id_: str) -> Path:
    return config.PASTA_DADOS / id_


def _salvar(t: Trabalho) -> None:
    with _trava:
        _trabalhos[t.id] = t
        (_pasta(t.id) / "trabalho.json").write_text(t.model_dump_json(indent=2), encoding="utf-8")


def _atualizar(t: Trabalho, **campos) -> None:
    for k, v in campos.items():
        setattr(t, k, v)
    _salvar(t)


def carregar_existentes() -> None:
    """Relê os trabalhos salvos em disco (útil depois de reiniciar o servidor)."""
    for arq in config.PASTA_DADOS.glob("*/trabalho.json"):
        try:
            t = Trabalho.model_validate(json.loads(arq.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001
            continue
        if t.status in {"na_fila", "gerando"}:
            t.status, t.erro, t.etapa = "erro", "O servidor reiniciou durante a geração.", "Interrompido"
        _trabalhos[t.id] = t


def preparar(roteiro: Roteiro, opcoes: Opcoes) -> Trabalho:
    """Cria o trabalho e a pasta dele, sem começar (para receber os clipes do Flow antes)."""
    if not roteiro.cenas:
        raise ValueError("O roteiro precisa de pelo menos uma cena.")
    roteiro.cenas = roteiro.cenas[: config.MAX_CENAS]
    t = Trabalho(id=uuid.uuid4().hex[:12], criado_em=time.time(), roteiro=roteiro, opcoes=opcoes)
    _pasta(t.id).mkdir(parents=True, exist_ok=True)
    _salvar(t)
    return t


def caminho_clipe_flow(t: Trabalho, indice: int) -> Path:
    return _pasta(t.id) / f"flow_{indice:02d}.mp4"


def cancelar(t: Trabalho, motivo: str) -> None:
    _atualizar(t, status="erro", etapa="Erro", erro=motivo)


def iniciar(t: Trabalho) -> Trabalho:
    _executor.submit(_executar, t)
    return t


def criar(roteiro: Roteiro, opcoes: Opcoes) -> Trabalho:
    return iniciar(preparar(roteiro, opcoes))


def obter(id_: str) -> Trabalho | None:
    return _trabalhos.get(id_)


def listar() -> list[Trabalho]:
    return sorted(_trabalhos.values(), key=lambda t: t.criado_em, reverse=True)


def _visual_da_cena(t: Trabalho, i: int, descricao: str) -> tuple[Path, str]:
    if t.opcoes.visual == "flow":
        clipe = caminho_clipe_flow(t, i)
        if clipe.exists():
            return clipe, "video"
        # Cena sem clipe enviado: usa uma imagem do Imagen no lugar.
        t.avisos.append(f"Cena {i + 1} sem clipe do Flow: usei uma imagem.")
        return gerar_visual(descricao, _pasta(t.id), i, "imagem", t.opcoes.formato)
    return gerar_visual(descricao, _pasta(t.id), i, t.opcoes.visual, t.opcoes.formato)


def _executar(t: Trabalho) -> None:
    pasta = _pasta(t.id)
    cenas = t.roteiro.cenas
    n = len(cenas)
    try:
        nomes = {"flow": "cenas (clipes do Flow)", "video": "clipes (Veo)", "imagem": "imagens das cenas"}
        _atualizar(t, status="gerando", etapa=f"Preparando as {nomes[t.opcoes.visual]}", progresso=2)
        visuais: list = [None] * n
        feitos = 0
        with ThreadPoolExecutor(max_workers=3) as pool:
            futuros = {pool.submit(_visual_da_cena, t, i, c.descricao_visual): i for i, c in enumerate(cenas)}
            for fut, i in futuros.items():
                visuais[i] = fut.result()
                feitos += 1
                _atualizar(t, progresso=2 + int(43 * feitos / n))

        _atualizar(t, etapa="Gravando a narração" if t.opcoes.narracao else "Separando o som dos clipes")
        narracoes = []
        for i, cena in enumerate(cenas):
            if t.opcoes.narracao:
                narracoes.append(gerar_narracao(cena.narracao, pasta, i, t.opcoes.voz))
            else:
                narracoes.append(audio_do_clipe(visuais[i][0], visuais[i][1], pasta, i))
            _atualizar(t, progresso=45 + int(17 * (i + 1) / n))
        total = sum(duracao(a) for a in narracoes)

        musica = None
        if t.opcoes.musica:
            _atualizar(t, etapa="Compondo a música (Treblo)", progresso=62)
            try:
                musica = gerar_musica(t.roteiro.estilo_musical, total, pasta)
                if musica is None:
                    t.avisos.append("Sem música: TREBLO_API_KEY não configurada.")
            except Exception as e:  # noqa: BLE001  a música é opcional: segue sem ela
                t.avisos.append(f"Sem música: {e}")

        _atualizar(t, etapa="Montando o vídeo", progresso=70)
        folga = FOLGA if t.opcoes.narracao else 0.0
        prontas = [
            CenaPronta(visual=v[0], tipo_visual=v[1], narracao=a, texto=c.narracao, folga=folga)
            for v, a, c in zip(visuais, narracoes, cenas)
        ]
        final = montar_video(
            prontas, pasta, t.opcoes.formato, musica, t.opcoes.legendas, t.opcoes.volume_musica,
            ao_progresso=lambda i, tot: _atualizar(t, progresso=70 + int(25 * i / tot)),
        )
        _atualizar(
            t, status="pronto", etapa="Pronto", progresso=100,
            video_url=f"/arquivos/{t.id}/{final.name}", duracao_seg=round(duracao(final), 1),
        )
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        _atualizar(t, status="erro", etapa="Erro", erro=str(e))
