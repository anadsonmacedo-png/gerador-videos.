"""Etapa 1: o Gemini transforma a ideia em roteiro dividido em cenas."""
import json

from pydantic import BaseModel, Field

from . import config
from .google_ia import ErroIA, cliente


class Cena(BaseModel):
    narracao: str = Field(description="Texto falado nesta cena, em linguagem natural.")
    descricao_visual: str = Field(
        description="Prompt em inglês para o Google Flow/Veo (ou Imagen): um plano de ~8 s com assunto, ação, "
        "câmera, luz e estilo visual."
    )


class Roteiro(BaseModel):
    titulo: str
    estilo_musical: str = Field(description="Estilo da trilha sonora, em inglês (ex.: 'upbeat lo-fi, warm piano').")
    cenas: list[Cena]


PALAVRAS_POR_SEGUNDO = 2.5


def gerar_roteiro(ideia: str, duracao_seg: int = 30, estilo: str = "", formato: str = "9:16") -> Roteiro:
    ideia = ideia.strip()
    if not ideia:
        raise ValueError("Escreva uma ideia para o vídeo.")
    n_cenas = max(2, min(config.MAX_CENAS, round(duracao_seg / 6)))

    if config.MODO_DEMO:
        return _roteiro_demo(ideia, n_cenas)

    from google.genai import types

    palavras = int(duracao_seg * PALAVRAS_POR_SEGUNDO)
    prompt = f"""Você é roteirista de vídeos curtos para redes sociais.
Crie o roteiro de um vídeo sobre: {ideia}
- Duração total: cerca de {duracao_seg} segundos (no máximo {palavras} palavras de narração no total).
- Exatamente {n_cenas} cenas. A primeira cena prende a atenção; a última fecha com uma chamada para ação.
- Narração em português do Brasil, frases curtas e naturais para serem faladas.
- descricao_visual: prompt em inglês pronto para colar no Google Flow (Veo), descrevendo um plano de cerca de
  8 segundos: assunto, ação, movimento de câmera, luz e estilo. Repita em toda cena o mesmo estilo visual e a mesma
  descrição dos personagens/objetos principais, para as cenas combinarem. Formato {formato}. Sem texto na imagem.
- Estilo desejado: {estilo or 'escolha o que combina com o tema'}."""

    try:
        resposta = cliente().models.generate_content(
            model=config.MODELO_TEXTO,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=Roteiro,
                temperature=0.9,
            ),
        )
    except Exception as e:  # noqa: BLE001
        raise ErroIA(f"Gemini não conseguiu criar o roteiro: {e}") from e

    if getattr(resposta, "parsed", None):
        roteiro = resposta.parsed
    else:
        roteiro = Roteiro.model_validate(json.loads(resposta.text))
    roteiro.cenas = roteiro.cenas[: config.MAX_CENAS]
    return roteiro


def _roteiro_demo(ideia: str, n_cenas: int) -> Roteiro:
    frases = [
        f"Você já parou para pensar em {ideia}?",
        "Aqui vai algo que pouca gente sabe.",
        "Preste atenção neste detalhe importante.",
        "É assim que tudo se conecta.",
        "E o resultado surpreende.",
        "Agora você já sabe o essencial.",
        "Guarde esta dica para depois.",
        "Siga para ver mais vídeos como este!",
    ]
    cenas = [
        Cena(narracao=frases[i % len(frases)], descricao_visual=f"cinematic shot about {ideia}, scene {i + 1}")
        for i in range(n_cenas - 1)
    ]
    cenas.append(Cena(narracao=frases[-1], descricao_visual=f"closing shot about {ideia}"))
    return Roteiro(titulo=f"Vídeo: {ideia[:60]}", estilo_musical="calm lo-fi, soft piano", cenas=cenas)
