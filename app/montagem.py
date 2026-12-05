"""Etapa 5: o FFmpeg junta cenas, narração, legendas e música num MP4."""
from dataclasses import dataclass
from pathlib import Path

from .ffmpeg import FPS, TAMANHOS, duracao, rodar

FOLGA = 0.35  # segundos de respiro depois de cada narração
CODIF_VIDEO = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-r", str(FPS)]
CODIF_AUDIO = ["-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2"]


@dataclass
class CenaPronta:
    visual: Path
    tipo_visual: str  # "imagem" ou "video"
    narracao: Path
    texto: str
    folga: float = FOLGA


def montar_cena(cena: CenaPronta, destino: Path, formato: str) -> float:
    """Cria o trecho de uma cena (vídeo + voz). Devolve a duração em segundos."""
    largura, altura = TAMANHOS.get(formato, TAMANHOS["9:16"])
    dur = duracao(cena.narracao) + cena.folga
    cobrir = f"scale={largura}:{altura}:force_original_aspect_ratio=increase,crop={largura}:{altura}"

    if cena.tipo_visual == "video":
        entrada_video = ["-stream_loop", "-1", "-i", cena.visual]
        filtro_v = f"[0:v]{cobrir},fps={FPS},format=yuv420p[v]"
    else:
        quadros = int(dur * FPS) + 1
        # Efeito "Ken Burns": zoom lento na imagem parada.
        g_larg, g_alt = int(largura * 1.25) // 2 * 2, int(altura * 1.25) // 2 * 2
        entrada_video = ["-i", cena.visual]
        filtro_v = (
            f"[0:v]scale={g_larg}:{g_alt}:force_original_aspect_ratio=increase,crop={g_larg}:{g_alt},"
            f"zoompan=z='min(zoom+0.0008,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={quadros}:s={largura}x{altura}:fps={FPS},format=yuv420p[v]"
        )

    rodar([
        *entrada_video, "-i", cena.narracao,
        "-filter_complex", f"{filtro_v};[1:a]aresample=44100,apad[a]",
        "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}",
        *CODIF_VIDEO, *CODIF_AUDIO, destino,
    ])
    return dur


def _tempo_srt(seg: float) -> str:
    ms = int(round(seg * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def escrever_legendas(textos: list[str], duracoes: list[float], destino: Path, folgas: list[float] | None = None,
                      palavras_por_bloco: int = 6) -> None:
    """Divide cada narração em blocos curtos, distribuídos pelo tempo da cena."""
    linhas, n, inicio = [], 1, 0.0
    folgas = folgas or [FOLGA] * len(textos)
    for texto, dur, folga in zip(textos, duracoes, folgas):
        palavras = texto.split()
        blocos = [" ".join(palavras[i:i + palavras_por_bloco]) for i in range(0, len(palavras), palavras_por_bloco)]
        fala = max(dur - folga, 0.5)
        total = sum(len(b) for b in blocos) or 1
        t = inicio
        for bloco in blocos:
            fim = t + fala * len(bloco) / total
            linhas.append(f"{n}\n{_tempo_srt(t)} --> {_tempo_srt(fim)}\n{bloco}\n")
            n, t = n + 1, fim
        inicio += dur
    destino.write_text("\n".join(linhas), encoding="utf-8")


def montar_video(
    cenas: list[CenaPronta],
    pasta: Path,
    formato: str,
    musica: Path | None,
    legendas: bool,
    volume_musica: float = 0.15,
    ao_progresso=lambda i, total: None,
) -> Path:
    trechos, duracoes = [], []
    for i, cena in enumerate(cenas):
        trecho = pasta / f"trecho_{i:02d}.mp4"
        duracoes.append(montar_cena(cena, trecho, formato))
        trechos.append(trecho)
        ao_progresso(i + 1, len(cenas))

    lista = pasta / "trechos.txt"
    lista.write_text("".join(f"file '{t.name}'\n" for t in trechos), encoding="utf-8")
    juntos = pasta / "juntos.mp4"
    rodar(["-f", "concat", "-safe", "0", "-i", lista.name, "-c", "copy", juntos.name], cwd=pasta)

    total = sum(duracoes)
    entradas = ["-i", juntos.name]
    filtros = []
    saida_v, saida_a = "0:v", "0:a"

    if legendas:
        escrever_legendas([c.texto for c in cenas], duracoes, pasta / "legendas.srt", [c.folga for c in cenas])
        tamanho = 13 if formato == "9:16" else 18
        estilo = (f"Fontname=DejaVu Sans,Fontsize={tamanho},Bold=1,PrimaryColour=&H00FFFFFF,"
                  "OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=40")
        filtros.append(f"[0:v]subtitles=legendas.srt:force_style='{estilo}'[v]")
        saida_v = "[v]"

    if musica:
        entradas += ["-stream_loop", "-1", "-i", str(musica.resolve())]
        inicio_fade = max(total - 2.0, 0)
        filtros.append(
            f"[1:a]aresample=44100,volume={volume_musica},afade=t=in:d=1,afade=t=out:st={inicio_fade:.2f}:d=2[m];"
            "[0:a][m]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]"
        )
        saida_a = "[a]"

    final = pasta / "video.mp4"
    args = [*entradas]
    if filtros:
        args += ["-filter_complex", ";".join(filtros)]
    args += ["-map", saida_v, "-map", saida_a, "-t", f"{total:.3f}"]
    args += CODIF_VIDEO if saida_v != "0:v" else ["-c:v", "copy"]
    args += CODIF_AUDIO if saida_a != "0:a" else ["-c:a", "copy"]
    args += ["-movflags", "+faststart", final.name]
    rodar(args, cwd=pasta)
    return final
