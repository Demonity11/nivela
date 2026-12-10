import hashlib
import io
import zipfile

import pytest

from nivela.services import atualizacao as A

JSON = {
    "tag_name": "v0.3.0", "name": "Nivela v0.3.0", "body": "## Novidades\n- gráficos",
    "html_url": "https://github.com/Demonity11/nivela/releases/tag/v0.3.0",
    "draft": False, "prerelease": False,
    "assets": [
        {"name": "Nivela-v0.3.0-windows.zip", "browser_download_url": "https://x/zip", "size": 10,
         "digest": "sha256:ABCDEF"},
        {"name": "Nivela-v0.3.0-portatil.exe", "browser_download_url": "https://x/exe", "size": 20},
    ],
}


def test_versoes():
    assert A.parse_versao("v1.2.3") == (1, 2, 3)
    assert A.parse_versao("0.2") == (0, 2, 0)
    assert A.parse_versao("v1.0.0-beta") is None
    r = A.ler_release(JSON)
    assert A.mais_nova(r, "0.2.0") and not A.mais_nova(r, "0.3.0") and not A.mais_nova(r, "0.10.0")


def test_ler_release_e_assets():
    r = A.ler_release(JSON)
    assert r.versao == (0, 3, 0) and r.assets[0].sha256 == "abcdef"
    assert A.asset_para(r, "pasta").nome.endswith("windows.zip")
    assert A.asset_para(r, "arquivo").nome.endswith("portatil.exe")
    assert A.asset_para(r, "codigo") is None
    assert A.ler_release(dict(JSON, prerelease=True)) is None
    assert A.ler_release(dict(JSON, draft=True)) is None


def test_modo_codigo():
    assert A.modo_instalacao() == "codigo"


def test_download_confere_hash(tmp_path, monkeypatch):
    conteudo = b"conteudo da release"

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(A, "_pedir", lambda url, accept=None: Resp(conteudo))
    bom = A.Asset("x.zip", "u", len(conteudo), hashlib.sha256(conteudo).hexdigest())
    assert A.baixar(bom, tmp_path).read_bytes() == conteudo
    with pytest.raises(A.ErroAtualizacao, match="SHA-256"):
        A.baixar(A.Asset("y.zip", "u", len(conteudo), "0" * 64), tmp_path)
    with pytest.raises(A.ErroAtualizacao, match="incompleto"):
        A.baixar(A.Asset("z.zip", "u", 999), tmp_path)


def test_extrair_zip(tmp_path):
    z = tmp_path / "p.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("Nivela/Nivela.exe", "exe")
        f.writestr("Nivela/_internal/a.dll", "dll")
    pasta = A.extrair_zip(z, tmp_path / "novo")
    assert (pasta / "_internal" / "a.dll").exists()
    mau = tmp_path / "mau.zip"
    with zipfile.ZipFile(mau, "w") as f:
        f.writestr("../fora.txt", "x")
    with pytest.raises(A.ErroAtualizacao):
        A.extrair_zip(mau, tmp_path / "novo2")


def test_scripts(tmp_path):
    pasta = tmp_path / "O'Brien app"   # aspas simples no caminho não podem quebrar o script
    s = A.script_troca("pasta", 123, tmp_path / "novo", pasta, pasta / "Nivela.exe", tmp_path / "log.txt")
    assert "Wait-Process -Id 123" in s and "robocopy.exe" in s and "/MIR" in s
    assert "O''Brien app" in s and "O'Brien" not in s.replace("O''Brien", "")
    assert s.index("Wait-Process") < s.index("robocopy") < s.index("Copy-Item") < s.index("Start-Process -FilePath $Exe")
    assert "MessageBox" in s and "tasklist" not in s
    s2 = A.script_troca("arquivo", 9, tmp_path / "n.exe", tmp_path / "v.exe", tmp_path / "v.exe", tmp_path / "l")
    assert "Move-Item" in s2 and "robocopy" not in s2


def test_manifesto():
    r = A.ler_manifesto({"tag": "v0.3.1", "notas": "x", "assets": [
        {"nome": "Nivela-v0.3.1-windows.zip", "tamanho": 5, "sha256": "ABC"}]}, "dono/nivela")
    assert r.versao == (0, 3, 1) and r.assets[0].sha256 == "abc"
    assert r.assets[0].url == "https://github.com/dono/nivela/releases/download/v0.3.1/Nivela-v0.3.1-windows.zip"
    assert A.asset_para(r, "pasta") is r.assets[0]


def test_busca_usa_manifesto_e_cai_para_api(monkeypatch):
    import urllib.error
    chamadas = []

    def falso(url, accept):
        chamadas.append(url)
        if url.endswith("latest.json"):
            raise urllib.error.HTTPError(url, 404, "nao", {}, None)
        return JSON
    monkeypatch.setattr(A, "_ler_json", falso)
    assert A.buscar_ultima("d/n").tag == "v0.3.0" and len(chamadas) == 2

    def limite(url, accept):
        raise urllib.error.HTTPError(url, 404 if url.endswith("latest.json") else 403, "x", {}, None)
    monkeypatch.setattr(A, "_ler_json", limite)
    with pytest.raises(A.ErroAtualizacao, match="limitou"):
        A.buscar_ultima("d/n")
