"""Áudio e vídeo, pelo FFmpeg instalado no computador."""
import re
import shutil
import subprocess
import threading
from pathlib import Path

from converter import reservar

VIDEOS = (".mp4", ".mov", ".mkv", ".webm", ".avi", ".wmv", ".m4v")
AUDIOS = (".mp3", ".wav", ".m4a", ".flac", ".ogg", ".opus", ".aac", ".wma")

PAR = "scale=trunc(iw/2)*2:trunc(ih/2)*2"  # o H.264 exige medidas pares
MP4 = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-vf", PAR, "-c:a", "aac", "-movflags", "+faststart"]
SAIDAS = {
    "mp4": [*MP4, "-crf", "23"],
    "webm": ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-row-mt", "1", "-c:a", "libopus"],
    "mp3": ["-vn", "-c:a", "libmp3lame", "-q:a", "2"],
    "wav": ["-vn"],
    "m4a": ["-vn", "-c:a", "aac", "-b:a", "192k"],
}


class Cancelado(Exception):
    pass


_trava = threading.Lock()
_processo: subprocess.Popen | None = None  # a fila roda um por vez
_cancelado = _saindo = False


def novo_lote():
    global _cancelado
    _cancelado = False


def cancelar(saindo=False):
    """Para o FFmpeg atual e o resto do lote; ao sair do app, também os lotes seguintes."""
    global _cancelado, _saindo
    with _trava:
        _cancelado = True
        _saindo = _saindo or saindo
        if _processo:
            _processo.kill()


def conferir():
    if _cancelado or _saindo:
        raise Cancelado


def _segundos(h, m, s):
    return int(h) * 3600 + int(m) * 60 + float(s)


def _ffmpeg(origem: Path, destino: Path, opcoes, progresso):
    global _processo
    programa = shutil.which("ffmpeg")
    if not programa:
        raise ValueError("FFmpeg não encontrado; instale com: winget install Gyan.FFmpeg")
    # protocol_whitelist: um arquivo malicioso (lista de reprodução) não pode buscar nada na internet
    comando = [programa, "-nostdin", "-hide_banner", "-loglevel", "level+info", "-nostats", "-progress", "pipe:1",
               "-y", "-protocol_whitelist", "file,crypto,data,pipe", "-i", str(origem.resolve()), *opcoes,
               str(destino.resolve())]
    with _trava:  # cancelar não pode acontecer entre conferir e registrar o processo
        conferir()
        _processo = processo = subprocess.Popen(
            comando, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
    duracao, erro = 0, "interrompido"
    with processo:  # sem limite de tempo: vídeo longo demora mesmo
        for linha in processo.stdout:
            if not duracao and (m := re.search(r"Duration: (\d+):(\d+):([\d.]+)", linha)):
                duracao = _segundos(*m.groups())
            elif duracao and (m := re.match(r"out_time=(\d+):(\d+):([\d.]+)", linha)):
                progresso(min(99, int(100 * _segundos(*m.groups()) / duracao)))
            elif "[error]" in linha or "[fatal]" in linha:
                erro = linha.split("] ")[-1].strip()
    with _trava:
        _processo = None
        conferir()
    if processo.returncode:
        raise ValueError(f"o FFmpeg não converteu: {erro}")


def _gerar(origem: Path, extensao: str, opcoes, progresso, sufixo="") -> Path:
    destino = reservar(origem, extensao, sufixo)
    try:
        _ffmpeg(origem, destino, opcoes, progresso)
    except Exception:
        destino.unlink(missing_ok=True)  # não deixa arquivo pela metade
        raise
    return destino


def converter(origem: Path, extensao: str, progresso=lambda pct: None) -> Path:
    return _gerar(origem, extensao, SAIDAS[extensao], progresso)


def comprimir(origem: Path, progresso=lambda pct: None) -> Path:
    if origem.suffix.lower() in VIDEOS:
        destino = _gerar(origem, "mp4", [*MP4, "-crf", "30", "-b:a", "96k"], progresso, " comprimido")
    else:
        destino = _gerar(origem, "mp3", ["-vn", "-c:a", "libmp3lame", "-b:a", "96k"], progresso, " comprimido")
    if destino.stat().st_size >= origem.stat().st_size:
        destino.unlink()
        raise ValueError("já está comprimido; não ficaria menor")
    return destino
