"""Instala um APK baixado usando o PackageInstaller do Android (via pyjnius).

Fluxo: abre uma sessão de instalação, escreve o APK nela e confirma. O Android devolve à nossa
Activity um Intent com STATUS_PENDING_USER_ACTION; abrimos a tela de confirmação que vem nele,
e o usuário toca em "Atualizar". Não precisa de FileProvider.
"""
from __future__ import annotations

ACAO = "io.github.demonity11.nivela.INSTALACAO"
STATUS_PENDENTE = -1          # PackageInstaller.STATUS_PENDING_USER_ACTION
STATUS_OK = 0                 # PackageInstaller.STATUS_SUCCESS
_avisar_falha = None          # callback da tentativa atual
_ligado = False


def _jni():
    from jnius import autoclass
    return autoclass, autoclass("org.kivy.android.PythonActivity").mActivity


def no_android() -> bool:
    try:
        import android  # noqa: F401
        return True
    except ImportError:
        return False


def pode_instalar() -> bool:
    """Se o usuário já permitiu 'instalar apps desta fonte' para o Nivela."""
    autoclass, act = _jni()
    if autoclass("android.os.Build$VERSION").SDK_INT >= 26:
        return bool(act.getPackageManager().canRequestPackageInstalls())
    return True


def abrir_permissao() -> None:
    """Abre a tela do Android para permitir instalar apps a partir do Nivela."""
    autoclass, act = _jni()
    Intent = autoclass("android.content.Intent")
    Uri = autoclass("android.net.Uri")
    Settings = autoclass("android.provider.Settings")
    act.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                             Uri.parse("package:" + act.getPackageName())))


def instalar(caminho: str, ao_falhar) -> None:
    """Escreve o APK numa sessão do PackageInstaller e pede a confirmação ao usuário.

    ao_falhar(mensagem) é chamado (fora da thread da interface) se o Android recusar.
    """
    import os

    from android import activity  # módulo do python-for-android
    from jnius import cast
    autoclass, act = _jni()
    PendingIntent = autoclass("android.app.PendingIntent")
    Intent = autoclass("android.content.Intent")
    SessionParams = autoclass("android.content.pm.PackageInstaller$SessionParams")
    sdk = autoclass("android.os.Build$VERSION").SDK_INT

    global _avisar_falha, _ligado
    _avisar_falha = ao_falhar

    def ao_receber(intent):
        if intent is None or intent.getAction() != ACAO:
            return
        status = intent.getIntExtra("android.content.pm.extra.STATUS", -999)
        if status == STATUS_PENDENTE:
            confirmar = cast("android.content.Intent", intent.getParcelableExtra("android.intent.extra.INTENT"))
            confirmar.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            act.startActivity(confirmar)
        elif status != STATUS_OK:
            _avisar_falha(intent.getStringExtra("android.content.pm.extra.STATUS_MESSAGE")
                      or f"O Android não instalou a atualização (código {status}).")

    if not _ligado:   # liga uma vez só; tentativas seguintes só trocam o _avisar_falha
        activity.bind(on_new_intent=ao_receber)
        _ligado = True

    pi = act.getPackageManager().getPackageInstaller()
    params = SessionParams(SessionParams.MODE_FULL_INSTALL)
    sessao_id = pi.createSession(params)
    sessao = pi.openSession(sessao_id)
    saida = sessao.openWrite("nivela.apk", 0, os.path.getsize(caminho))
    with open(caminho, "rb") as f:
        while True:
            bloco = f.read(512 * 1024)
            if not bloco:
                break
            saida.write(bloco, 0, len(bloco))
    sessao.fsync(saida)
    saida.close()

    volta = Intent(act, act.getClass())
    volta.setAction(ACAO)
    flags = PendingIntent.FLAG_UPDATE_CURRENT
    if sdk >= 31:
        flags |= PendingIntent.FLAG_MUTABLE   # o sistema precisa preencher o status no Intent
    pendente = PendingIntent.getActivity(act, 0, volta, flags)
    sessao.commit(pendente.getIntentSender())
    sessao.close()


def abrir_link(url: str) -> None:
    import webbrowser
    webbrowser.open(url)
