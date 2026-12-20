@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ERRORLEVEL="
set "BASH_ENV="
set "ENV="
set "SHELLOPTS="
set "BASHOPTS="
set "runtime=%~dp0runtime\bin"
if exist "%~dp0runtime\usr\bin\bash.exe" (
    set "runtime=%~dp0runtime\usr\bin"
    set "PATH=%~dp0runtime\python;%PATH%"
)
if not exist "%runtime%\bash.exe" set "runtime=%ProgramFiles%\Git\usr\bin"
if not exist "%runtime%\bash.exe" set "runtime=%LocalAppData%\Programs\Git\usr\bin"
if not exist "%runtime%\bash.exe" (
    >&2 echo bmcmgr: Bash runtime missing. Install Git for Windows.
    exit /b 6
)
set "PATH=%runtime%;%PATH%"
"%runtime%\bash.exe" --noprofile --norc -- "%~dp0bin/bmcmgr" %*
exit /b %ERRORLEVEL%
