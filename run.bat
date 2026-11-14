@echo off
setlocal
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONPATH=%~dp0src"
python -m depgraph %*
exit /b %errorlevel%
