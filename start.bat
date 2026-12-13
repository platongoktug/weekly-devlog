@echo off
rem Double-click: first run asks for your projects folder, then builds this week's report
rem and opens it in your browser. Ilk calistirmada proje klasorunu sorar.
chcp 65001 >nul
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY (
  echo Python 3 bulunamadi / Python 3 not found. https://www.python.org/downloads/
  pause & exit /b 1
)
if not exist devlog.json %PY% scripts\devlog.py init || (pause & exit /b 1)
%PY% scripts\devlog.py --open %*
pause
