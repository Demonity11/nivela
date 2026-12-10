@echo off
rem Gera o Nivela.exe. Basta dar dois cliques (precisa do Python 3.12+ instalado).
setlocal
cd /d "%~dp0"

where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
%PY% --version >nul 2>nul
if errorlevel 1 (
  echo.
  echo  Python nao encontrado.
  echo  Instale o Python 3.12 ou mais novo em https://www.python.org/downloads/
  echo  e marque a opcao "Add python.exe to PATH" na primeira tela do instalador.
  echo  Depois feche esta janela e rode o gerar_exe.bat de novo.
  goto :fim
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/4] Criando ambiente virtual...
  %PY% -m venv .venv || goto :erro
)
set "VPY=.venv\Scripts\python.exe"

echo [2/4] Instalando dependencias (a primeira vez demora alguns minutos)...
"%VPY%" -m pip install --upgrade pip >nul
"%VPY%" -m pip install -e .[dev] || goto :erro

echo [3/4] Rodando os testes...
"%VPY%" -m pytest -q || goto :erro

echo [4/4] Gerando os executaveis...
"%VPY%" scripts\gerar_assets.py || goto :erro
"%VPY%" -m PyInstaller --noconfirm nivela.spec || goto :erro
"%VPY%" -m PyInstaller --noconfirm --onefile --windowed --name Nivela-portatil ^
  --icon assets\icone.ico --splash assets\splash.png ^
  --add-data "assets\icone.ico;assets" --hidden-import tzdata ^
  --paths src --exclude-module pytest src\nivela\__main__.py || goto :erro

echo.
echo  Pronto!
echo  - Versao rapida:   dist\Nivela\Nivela.exe  (leve a pasta inteira)
echo  - Arquivo unico:   dist\Nivela-portatil.exe
start "" explorer "dist"
goto :fim

:erro
echo.
echo  Falhou. Veja a mensagem acima (pode tirar um print e mandar no chat).

:fim
echo.
pause
