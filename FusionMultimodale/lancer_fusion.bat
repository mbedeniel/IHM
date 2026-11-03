@echo off
rem Launches every agent of the multimodal fusion project on the Ivy bus.
rem   lancer_fusion.bat        real speech recognition (sra5)
rem   lancer_fusion.bat simu   speech simulator panel instead of sra5
cd /d "%~dp0"
set BUS=127.255.255.255:2010
set PY=%~dp0..\.venv\Scripts\python.exe
if not exist "%PY%" set PY=python

start "Palette" "%PY%" palette_fusion.py
start "NDollar" /D "%~dp0..\NDollarRecognizer" "%PY%" NDollarIvy.py
start "ppilot5" /D "%~dp0..\ppilot5" ppilot5.exe -b %BUS% -r ppilot5

if /I "%~1"=="simu" (
    start "Simulateur parole" "%PY%" simulateur_parole.py
) else (
    start "sra5" /D "%~dp0..\sra5" sra5.exe -b %BUS% -g grammaire_fusion.grxml -p on
)

rem The fusion engine runs in this console (Ctrl+C to stop).
"%PY%" moteur_fusion.py
