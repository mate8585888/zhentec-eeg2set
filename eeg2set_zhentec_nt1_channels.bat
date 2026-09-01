@echo off
chcp 65001 >nul
setlocal

REM Stage 2: drag a data folder onto this file.
REM With no argument, process the folder containing this BAT and its subfolders.
REM Pass EEGLAB as the second argument or set the EEGLAB_ROOT environment variable.
if "%~1"=="" (
    set "TARGET_ROOT=%~dp0"
) else (
    set "TARGET_ROOT=%~1"
)

if not "%~2"=="" set "EEGLAB_ROOT=%~2"
set "MATLAB_TOOL_DIR=%~dp0matlab"

if not defined EEGLAB_ROOT (
    echo Error: EEGLAB_ROOT is not set.
    echo Usage: %~nx0 "DATA_FOLDER" "EEGLAB_FOLDER"
    exit /b 1
)

where matlab >nul 2>&1
if errorlevel 1 (
    echo Error: MATLAB was not found on PATH.
    exit /b 1
)

if not exist "%EEGLAB_ROOT%\eeglab.m" (
    echo Error: EEGLAB was not found at %EEGLAB_ROOT%.
    exit /b 1
)

matlab -batch "addpath('%EEGLAB_ROOT%'); eeglab('nogui'); addpath('%MATLAB_TOOL_DIR%'); summary=batch_zhentec_nt1_channels('%TARGET_ROOT%'); if summary.total == 0, error('eeg2set:ZhenTecNT1:NoFiles','No *_convert.set files were found.'); end; if summary.failed > 0, error('eeg2set:ZhenTecNT1:BatchFailed','One or more files failed and were left unchanged.'); end"
set "EXIT_CODE=%ERRORLEVEL%"

exit /b %EXIT_CODE%
