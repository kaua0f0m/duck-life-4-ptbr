@echo off
rem Gera dist\Instalar-DuckLife4-PTBR.exe (requer Python 3.11+ no PATH)
python -m venv .venv || goto :erro
.venv\Scripts\python -m pip install -r requirements.txt pyinstaller || goto :erro
.venv\Scripts\pyinstaller --noconfirm --clean --onefile --console --name Instalar-DuckLife4-PTBR ^
  --add-data "dados;dados" --paths . ^
  --collect-all UnityPy --collect-all fmod_toolkit --collect-all texture2ddecoder ^
  --collect-all astc_encoder --collect-all archspec --collect-all TypeTreeGeneratorAPI --collect-all lz4 instalar.py || goto :erro
echo.
echo Pronto: dist\Instalar-DuckLife4-PTBR.exe
exit /b 0
:erro
echo Falhou.
exit /b 1
