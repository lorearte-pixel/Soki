@echo off
cd /d "%~dp0"
if not exist .venv\Lib\site-packages\pypdfium2 (
  echo Prima volta: preparo Soki, serve internet...
  where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
  .venv\Scripts\python.exe -m pip install -q -r requirements.txt || (pause & exit /b 1)
)
start "" .venv\Scripts\pythonw.exe -m soki.app
