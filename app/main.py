"""API e site do Gerador de Vídeos com IA.

Rodar:  uvicorn app.main:app --reload
"""
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, trabalhos
from .google_ia import ErroIA
from .musica import treblo_configurado
from .roteiro import Roteiro, gerar_roteiro
from .trabalhos import Opcoes

app = FastAPI(title="Gerador de Vídeos com IA", version="1.0")
trabalhos.carregar_existentes()


def verificar_token(x_app_token: str | None = Header(default=None)) -> None:
    if config.APP_TOKEN and not secrets.compare_digest(x_app_token or "", config.APP_TOKEN):
        raise HTTPException(401, "Token inválido. Envie o cabeçalho X-App-Token.")


protegido = [Depends(verificar_token)]


class PedidoRoteiro(BaseModel):
    ideia: str = Field(min_length=3, max_length=2000)
    duracao_seg: int = Field(30, ge=10, le=120)
    estilo: str = Field("", max_length=300)
    formato: str = Field("9:16", pattern=r"^(9:16|16:9|1:1)$")


class PedidoVideo(BaseModel):
    roteiro: Roteiro
    opcoes: Opcoes = Opcoes()


class PedidoRapido(PedidoRoteiro):
    """Ideia → vídeo numa chamada só. Feito para n8n, Make ou Zapier."""
    opcoes: Opcoes = Opcoes()


@app.get("/api/status")
def status():
    return {
        "modo_demo": config.MODO_DEMO,
        "gemini": bool(config.GEMINI_API_KEY),
        "treblo": treblo_configurado(),
        "precisa_token": bool(config.APP_TOKEN),
        "max_cenas": config.MAX_CENAS,
    }


@app.post("/api/roteiro", dependencies=protegido)
def criar_roteiro(p: PedidoRoteiro) -> Roteiro:
    try:
        return gerar_roteiro(p.ideia, p.duracao_seg, p.estilo, p.formato)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except ErroIA as e:
        raise HTTPException(502, str(e)) from e


@app.post("/api/videos", dependencies=protegido, status_code=202)
def criar_video(p: PedidoVideo):
    try:
        t = trabalhos.criar(p.roteiro, p.opcoes)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"id": t.id, "status_url": f"/api/videos/{t.id}"}


@app.post("/api/videos/rapido", dependencies=protegido, status_code=202)
def criar_video_rapido(p: PedidoRapido):
    roteiro = criar_roteiro(p)
    p.opcoes.formato = p.formato
    t = trabalhos.criar(roteiro, p.opcoes)
    return {"id": t.id, "status_url": f"/api/videos/{t.id}", "roteiro": roteiro}


@app.get("/api/videos", dependencies=protegido)
def listar_videos():
    return [t.model_dump(exclude={"roteiro"}) | {"titulo": t.roteiro.titulo} for t in trabalhos.listar()]


@app.get("/api/videos/{id_}", dependencies=protegido)
def ver_video(id_: str):
    t = trabalhos.obter(id_)
    if not t:
        raise HTTPException(404, "Vídeo não encontrado.")
    return t


@app.get("/arquivos/{id_}/video.mp4")
def baixar(id_: str):
    t = trabalhos.obter(id_)
    if not t or t.status != "pronto":
        raise HTTPException(404, "Vídeo não encontrado.")
    return FileResponse(config.PASTA_DADOS / id_ / "video.mp4", media_type="video/mp4",
                        filename=f"{t.roteiro.titulo[:50]}.mp4")


app.mount("/", StaticFiles(directory=config.RAIZ / "static", html=True), name="site")
