"""Atualização pelo GitHub Releases.

Fluxo: lê o manifesto da última release (latest.json, baixado pelo site do GitHub,
sem a API e sem o limite de 60 consultas por hora da API) → se não houver manifesto,
consulta a API → compara versões → compara versões → baixa o arquivo certo para o modo
de instalação → confere tamanho e SHA-256 → grava um script PowerShell que espera o app fechar,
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
    from ..rede import contexto_ssl
    return urllib.request.urlopen(req, timeout=TIMEOUT, context=contexto_ssl())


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
    fim = {"pasta": "-windows.zip", "arquivo": "-portatil.exe", "android": ".apk"}.get(modo)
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


def _ps(texto) -> str:
    """Literal de texto para PowerShell (aspas simples, com ' dobrado)."""
    return "'" + str(texto).replace("'", "''") + "'"


def script_troca(modo: str, pid: int, origem: Path, destino: Path, exe_final: Path, log_path: Path) -> str:
    """Script PowerShell que espera o app fechar, troca os arquivos e reabre.

    modo "pasta":   origem = pasta nova extraída; destino = pasta instalada
    modo "arquivo": origem = .exe novo;            destino = .exe atual

    Roda sem janela. Registra cada passo no log; se falhar, mostra uma caixa de
    mensagem e reabre a versão que já estava instalada.
    """
    if modo == "pasta":
        troca = f"""
    Log 'Copiando _internal'
    $r = Start-Process -FilePath 'robocopy.exe' -Wait -PassThru -WindowStyle Hidden -ArgumentList @(
        ('"' + {_ps(origem / "_internal")} + '"'), ('"' + {_ps(destino / "_internal")} + '"'),
        '/MIR', '/R:5', '/W:1', '/NFL', '/NDL', '/NJH', '/NJS', '/NP')
    if ($r.ExitCode -ge 8) {{ throw "robocopy terminou com código $($r.ExitCode)" }}
    Log 'Copiando o executável'
    Repetir {{ Copy-Item -LiteralPath {_ps(origem / NOME_EXE)} -Destination {_ps(destino / NOME_EXE)} -Force }}"""
    else:
        troca = f"""
    Log 'Trocando o executável'
    Repetir {{ Move-Item -LiteralPath {_ps(origem)} -Destination {_ps(destino)} -Force }}"""
    return f"""$ErrorActionPreference = 'Stop'
$Log = {_ps(log_path)}
$Exe = {_ps(exe_final)}
function Log($m) {{ Add-Content -LiteralPath $Log -Value ((Get-Date -Format 'HH:mm:ss') + ' ' + $m) -Encoding UTF8 }}
function Repetir([scriptblock]$acao) {{
    for ($i = 1; $i -le 20; $i++) {{
        try {{ & $acao; return }} catch {{ if ($i -eq 20) {{ throw }}; Start-Sleep -Milliseconds 500 }}
    }}
}}
try {{
    Log 'Esperando o Nivela fechar (PID {pid})'
    try {{ Wait-Process -Id {pid} -Timeout 60 -ErrorAction Stop }} catch {{ Log 'Processo já fechado ou demorou' }}
    Start-Sleep -Milliseconds 500{troca}
    Log 'OK'
    Start-Process -FilePath $Exe
    exit 0
}} catch {{
    Log ('FALHOU: ' + $_.Exception.Message)
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show(
        "A atualização do Nivela não foi concluída. Seus dados não foram alterados.`n`n" +
        "Detalhe: $($_.Exception.Message)`n`nBaixe a versão nova na página do projeto no GitHub.",
        'Nivela', 'OK', 'Warning') | Out-Null
    if (Test-Path -LiteralPath $Exe) {{ Start-Process -FilePath $Exe }}
    exit 1
}}
"""


def preparar_troca(baixado: Path, modo: str, pasta_temp: Path) -> Path:
    """Gera o script da troca e devolve o caminho. O chamador executa e fecha o app."""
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
    script = pasta_temp / "atualizar.ps1"
    # BOM: o PowerShell 5.1 do Windows só lê acentos de arquivos UTF-8 com BOM
    script.write_text(script_troca(modo, os.getpid(), origem, destino, exe_final,
                                   pasta_temp / "atualizacao.log"), encoding="utf-8-sig")
    log.info("Script de atualização em %s", script)
    return script


def executar_troca(script: Path) -> None:
    """Dispara o PowerShell sem janela (o app deve fechar logo em seguida)."""
    import subprocess
    flags = 0
    if sys.platform == "win32":
        # Sem DETACHED_PROCESS: ele fazia cada comando abrir um console próprio e travar.
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                      "-WindowStyle", "Hidden", "-File", str(script)],
                     creationflags=flags, close_fds=True, cwd=str(script.parent))
