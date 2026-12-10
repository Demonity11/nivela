"""Atualização pelo GitHub Releases.

Fluxo: lê o manifesto da última release (latest.json, baixado pelo site do GitHub,
sem a API e sem o limite de 60 consultas por hora da API) → se não houver manifesto,
consulta a API → compara versões → compara versões → baixa o arquivo certo para o modo
de instalação → confere tamanho e SHA-256 → grava um .bat que espera o app fechar,
troca os arquivos e abre a versão nova. Os dados (em %APPDATA%) não são tocados.

Modos de instalação:
- "pasta":  build --onedir (Nivela.exe + _internal\\); usa o asset *-windows.zip
- "arquivo": build --onefile; usa o asset *-portatil.exe
- "codigo":  rodando com `python -m nivela`; só avisa (atualize com git pull)
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import sys
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from .. import REPOSITORIO, __version__

log = logging.getLogger(__name__)
TIMEOUT = 10
NOME_EXE = "Nivela.exe"


class ErroAtualizacao(Exception):
    pass


@dataclass
class Asset:
    nome: str
    url: str
    tamanho: int
    sha256: str | None = None


@dataclass
class Release:
    tag: str
    versao: tuple[int, ...]
    titulo: str
    notas: str
    pagina: str
    assets: list[Asset] = field(default_factory=list)


def parse_versao(texto: str) -> tuple[int, ...] | None:
    """'v1.2.3' -> (1, 2, 3). Pré-lançamentos ('1.2.0-beta') devolvem None (são ignorados)."""
    m = re.fullmatch(r"v?(\d+(?:\.\d+)*)", (texto or "").strip())
    if not m:
        return None
    partes = [int(x) for x in m.group(1).split(".")]
    while len(partes) < 3:
        partes.append(0)
    return tuple(partes)


def mais_nova(release: Release, atual: str = __version__) -> bool:
    va = parse_versao(atual)
    return va is not None and release.versao > va


def ler_release(dados: dict) -> Release | None:
    """Converte o JSON da API do GitHub. Rascunhos e pré-lançamentos são ignorados."""
    if dados.get("draft") or dados.get("prerelease"):
        return None
    versao = parse_versao(dados.get("tag_name", ""))
    if versao is None:
        return None
    assets = []
    for a in dados.get("assets") or []:
        dig = a.get("digest") or ""
        assets.append(Asset(
            nome=a.get("name", ""), url=a.get("browser_download_url", ""), tamanho=int(a.get("size") or 0),
            sha256=dig.split(":", 1)[1].lower() if dig.startswith("sha256:") else None))
    return Release(tag=dados["tag_name"], versao=versao, titulo=dados.get("name") or dados["tag_name"],
                   notas=dados.get("body") or "", pagina=dados.get("html_url") or "", assets=assets)


def _pedir(url: str, accept: str = "application/vnd.github+json"):
    req = urllib.request.Request(url, headers={
        "Accept": accept, "User-Agent": f"Nivela/{__version__}",
        "X-GitHub-Api-Version": "2022-11-28"})
    return urllib.request.urlopen(req, timeout=TIMEOUT)


NOME_MANIFESTO = "latest.json"


def ler_manifesto(dados: dict, repositorio: str = REPOSITORIO) -> Release | None:
    """Converte o latest.json publicado junto de cada release."""
    versao = parse_versao(dados.get("tag", ""))
    if versao is None:
        return None
    tag = dados["tag"]
    base = f"https://github.com/{repositorio}/releases/download/{tag}/"
    assets = [Asset(nome=a["nome"], url=base + a["nome"], tamanho=int(a.get("tamanho") or 0),
                    sha256=(a.get("sha256") or "").lower() or None)
              for a in dados.get("assets") or [] if a.get("nome")]
    return Release(tag=tag, versao=versao, titulo=dados.get("titulo") or tag, notas=dados.get("notas") or "",
                   pagina=dados.get("pagina") or f"https://github.com/{repositorio}/releases/tag/{tag}",
                   assets=assets)


def _ler_json(url: str, accept: str) -> dict:
    with _pedir(url, accept) as r:
        return json.loads(r.read().decode("utf-8"))


def buscar_ultima(repositorio: str = REPOSITORIO) -> Release | None:
    """Consulta a última release estável. Levanta ErroAtualizacao se não der para consultar."""
    try:
        dados = _ler_json(f"https://github.com/{repositorio}/releases/latest/download/{NOME_MANIFESTO}",
                          "application/octet-stream")
        return ler_manifesto(dados, repositorio)
    except urllib.error.HTTPError as e:
        if e.code != 404:  # 404 = release antiga, sem manifesto: tenta a API
            raise ErroAtualizacao(f"O GitHub respondeu com erro {e.code}. Tente mais tarde.") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErroAtualizacao("Sem conexão com o GitHub agora.") from e
    except ValueError:
        log.warning("Manifesto de atualização ilegível; tentando a API")
    try:
        return ler_release(_ler_json(f"https://api.github.com/repos/{repositorio}/releases/latest",
                                     "application/vnd.github+json"))
    except urllib.error.HTTPError as e:
        if e.code == 404:  # repositório sem nenhuma release ainda
            return None
        if e.code in (403, 429):
            raise ErroAtualizacao("O GitHub limitou as consultas da sua rede por agora (limite por hora). "
                                  "Tente mais tarde ou baixe pela página do projeto.") from None
        raise ErroAtualizacao(f"O GitHub respondeu com erro {e.code}.") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErroAtualizacao("Sem conexão com o GitHub agora.") from e


def modo_instalacao() -> str:
    if not getattr(sys, "frozen", False):
        return "codigo"
    exe = Path(sys.executable).resolve()
    meipass = Path(getattr(sys, "_MEIPASS", exe.parent)).resolve()
    return "pasta" if meipass == exe.parent or exe.parent in meipass.parents else "arquivo"


def asset_para(release: Release, modo: str) -> Asset | None:
    fim = {"pasta": "-windows.zip", "arquivo": "-portatil.exe"}.get(modo)
    if not fim:
        return None
    return next((a for a in release.assets if a.nome.lower().endswith(fim)), None)


def baixar(asset: Asset, pasta: Path, progresso=None) -> Path:
    """Baixa e confere tamanho e SHA-256. progresso(baixado, total) é chamado durante."""
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / asset.nome
    h = hashlib.sha256()
    baixado = 0
    try:
        with _pedir(asset.url, "application/octet-stream") as r, open(destino, "wb") as f:
            while True:
                bloco = r.read(256 * 1024)
                if not bloco:
                    break
                f.write(bloco)
                h.update(bloco)
                baixado += len(bloco)
                if progresso:
                    progresso(baixado, asset.tamanho)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErroAtualizacao("O download foi interrompido. Tente de novo mais tarde.") from e
    if asset.tamanho and baixado != asset.tamanho:
        raise ErroAtualizacao("O arquivo baixado veio incompleto.")
    if asset.sha256 and h.hexdigest() != asset.sha256:
        destino.unlink(missing_ok=True)
        raise ErroAtualizacao("O arquivo baixado não confere com a assinatura (SHA-256) da release.")
    return destino


def extrair_zip(arquivo: Path, pasta: Path) -> Path:
    """Extrai e devolve a pasta que contém o Nivela.exe."""
    with zipfile.ZipFile(arquivo) as z:
        for nome in z.namelist():  # proteção contra caminhos maliciosos no zip
            alvo = (pasta / nome).resolve()
            if pasta.resolve() not in alvo.parents and alvo != pasta.resolve():
                raise ErroAtualizacao("Pacote de atualização inválido.")
        z.extractall(pasta)
    achados = list(pasta.rglob(NOME_EXE))
    if not achados:
        raise ErroAtualizacao(f"O pacote não tem o {NOME_EXE}.")
    return achados[0].parent


def script_troca(modo: str, pid: int, origem: Path, destino: Path, exe_final: Path, log_path: Path) -> str:
    """Texto do .bat que espera o app fechar, troca os arquivos e reabre.

    modo "pasta":   origem = pasta nova extraída; destino = pasta instalada
    modo "arquivo": origem = .exe novo;            destino = .exe atual
    """
    linhas = [
        "@echo off",
        "chcp 65001 >nul",
        f'set "LOG={log_path}"',
        'echo Atualizando o Nivela... > "%LOG%"',
        ":espera",
        f'tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul',
        "if not errorlevel 1 (timeout /t 1 /nobreak >nul & goto espera)",
        "timeout /t 1 /nobreak >nul",
    ]
    if modo == "pasta":
        linhas += [
            f'robocopy "{origem / "_internal"}" "{destino / "_internal"}" /MIR /R:5 /W:1 /NFL /NDL /NJH /NJS >> "%LOG%"',
            "if errorlevel 8 goto falha",
            f'copy /Y "{origem / NOME_EXE}" "{destino / NOME_EXE}" >> "%LOG%"',
            "if errorlevel 1 goto falha",
        ]
    else:
        linhas += [
            "set /a TENT=0",
            ":troca",
            f'move /Y "{origem}" "{destino}" >> "%LOG%" 2>&1',
            "if not errorlevel 1 goto ok",
            "set /a TENT+=1",
            "if %TENT% LSS 10 (timeout /t 1 /nobreak >nul & goto troca)",
            "goto falha",
        ]
    linhas += [
        ":ok",
        'echo OK >> "%LOG%"',
        f'start "" "{exe_final}"',
        "exit /b 0",
        ":falha",
        'echo FALHOU >> "%LOG%"',
        'msg "%USERNAME%" "A atualização do Nivela falhou. Seus dados não foram alterados. '
        'Baixe a versão nova manualmente na página de releases." 2>nul',
        f'start "" "{exe_final}"',
        "exit /b 1",
    ]
    return "\r\n".join(linhas) + "\r\n"


def preparar_troca(baixado: Path, modo: str, pasta_temp: Path) -> Path:
    """Gera o .bat da troca e devolve o caminho. O chamador executa e fecha o app."""
    import os
    exe_atual = Path(sys.executable).resolve()
    if modo == "pasta":
        origem = extrair_zip(baixado, pasta_temp / "novo")
        destino = exe_atual.parent
        exe_final = destino / NOME_EXE
    elif modo == "arquivo":
        origem, destino, exe_final = baixado, exe_atual, exe_atual
    else:
        raise ErroAtualizacao("Rodando a partir do código: atualize com git pull.")
    teste = destino if destino.is_dir() else destino.parent
    if not os.access(teste, os.W_OK):
        raise ErroAtualizacao(f"Sem permissão para escrever em {teste}. Mova o app para uma pasta sua "
                              "(ex.: Documentos) ou baixe a versão nova manualmente.")
    script = pasta_temp / "atualizar.bat"
    script.write_text(script_troca(modo, os.getpid(), origem, destino, exe_final,
                                   pasta_temp / "atualizacao.log"), encoding="utf-8")
    return script


def executar_troca(script: Path) -> None:
    """Dispara o .bat desacoplado do app (o app deve fechar logo em seguida)."""
    import subprocess
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW
    subprocess.Popen(["cmd", "/c", str(script)], creationflags=flags, close_fds=True)
