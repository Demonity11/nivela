# Build do Nivela para Android (Kivy + python-for-android).
# Quem roda é o workflow .github/workflows/android.yml, que antes copia src/nivela para cá
# e gera o ícone. Para rodar à mão (Linux): veja docs/ANDROID.md.
[app]
title = Nivela
package.name = nivela
package.domain = io.github.demonity11
source.dir = .
source.include_exts = py,png,sql,json
source.exclude_dirs = bin,.buildozer,__pycache__,nivela/ui,recipes
version.regex = __version__ = ['"](.*)['"]
version.filename = %(source.dir)s/nivela/__init__.py
requirements = python3,kivy==2.3.1,sqlite3,openssl,tzdata,certifi
icon.filename = %(source.dir)s/icone.png
presplash.filename = %(source.dir)s/splash.png
android.presplash_color = #1E2533
# celular e tablet, em pé e deitado (a tela centraliza o conteúdo em telas largas)
orientation = portrait, landscape, portrait-reverse, landscape-reverse
fullscreen = 0
android.permissions = INTERNET,ACCESS_NETWORK_STATE,REQUEST_INSTALL_PACKAGES
android.api = 34
android.minapi = 24
# fixa as build-tools: sem isso o buildozer tenta uma versão "rc" que o sdkmanager não acha
android.build_tools_version = 34.0.0
# arm64: praticamente todo celular e tablet atual (inclui Galaxy Tab S9 FE+)
android.archs = arm64-v8a
android.accept_sdk_license = True
android.allow_backup = True
android.release_artifact = apk

# receita local do Kivy sem "requests" (ver recipes/kivy/__init__.py)
p4a.local_recipes = ./recipes

[buildozer]
log_level = 2
warn_on_root = 0
