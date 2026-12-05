"""API e site do Gerador de Vídeos com IA.

Rodar:  uvicorn app.main:app --reload
"""
import json
import secrets

from fastapi import Depends, FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from . import config, trabalhos
from .ffmpeg import tem_video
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


TAMANHO_MAX_CLIPE = 500 * 1024 * 1024  # 500 MB por clipe


@app.post("/api/videos/flow", dependencies=protegido, status_code=202)
async def criar_video_flow(request: Request, roteiro: str = Form(...), opcoes: str = Form("{}")):
    """Monta o vídeo com clipes feitos no Google Flow.

    Envie como multipart/form-data: `roteiro` (JSON), `opcoes` (JSON) e um arquivo
    `clipe_0`, `clipe_1`... para cada cena (o número é a posição da cena, a partir de 0).
    Cenas sem clipe recebem uma imagem do Imagen.
    """
    try:
        r = Roteiro.model_validate(json.loads(roteiro))
        o = Opcoes.model_validate(json.loads(opcoes) | {"visual": "flow"})
    except (ValueError, ValidationError) as e:
        raise HTTPException(400, f"Roteiro ou opções inválidos: {e}") from e

    try:
        t = trabalhos.preparar(r, o)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e

    try:
        recebidos = await _salvar_clipes(request, t)
    except HTTPException as e:
        trabalhos.cancelar(t, e.detail)
        raise

    trabalhos.iniciar(t)
    return {"id": t.id, "status_url": f"/api/videos/{t.id}", "clipes_recebidos": recebidos}


async def _salvar_clipes(request: Request, t: trabalhos.Trabalho) -> int:
    form = await request.form()
    recebidos = 0
    for i in range(len(t.roteiro.cenas)):
        arquivo = form.get(f"clipe_{i}")
        if arquivo is None or not hasattr(arquivo, "read"):
            continue
        destino = trabalhos.caminho_clipe_flow(t, i)
        tamanho = 0
        with destino.open("wb") as saida:
            while bloco := await arquivo.read(1024 * 1024):
                tamanho += len(bloco)
                if tamanho > TAMANHO_MAX_CLIPE:
                    saida.close()
                    destino.unlink(missing_ok=True)
                    raise HTTPException(413, f"O clipe da cena {i + 1} passa de 500 MB.")
                saida.write(bloco)
        if tamanho == 0:
            destino.unlink(missing_ok=True)
            continue
        if not tem_video(destino):
            destino.unlink(missing_ok=True)
            raise HTTPException(400, f"O arquivo da cena {i + 1} não é um vídeo válido.")
        recebidos += 1
    return recebidos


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
