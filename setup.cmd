@echo off
setlocal
cd /d "%~dp0"
set "UV_CACHE_DIR=%CD%\.uv-cache"
set "UV_PYTHON_INSTALL_DIR=%CD%\.python"
set "UV_NATIVE_TLS=true"
where uv.exe >nul 2>&1
if errorlevel 1 goto python
uv venv --allow-existing --managed-python --python 3.12 .venv || goto fail
uv pip install --python .venv\Scripts\python.exe -r requirements.txt || goto fail
goto model
:python
where py.exe >nul 2>&1
if errorlevel 1 goto missing
py -3.12 -m venv .venv || goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
:model
.venv\Scripts\python.exe -m sona.models tiny || goto fail
.venv\Scripts\python.exe -m sona.models base || goto fail
echo Sonaform is ready. Open Sona.cmd to transcribe a recording.
exit /b 0
:missing
echo Install uv or Python 3.12 x64 with the py launcher, then run setup.cmd.
:fail
echo Setup did not finish. Review the message above and try again.
pause
exit /b 1
