@echo off
chcp 65001 >nul
REM Drag a data folder onto this .bat to convert it.
REM Or copy this .bat into a data folder and double-click it.
if "%~1"=="" (
    python -m eeg2set --root "%~dp0"
) else (
    python -m eeg2set --root "%~1"
)
