@echo off
REM Builds VoiceAgent-Setup.exe on your own Windows PC.
REM Needs: Python 3.10-3.12 (tick "Add to PATH") and Inno Setup 6 (https://jrsoftware.org/isdl.php)
cd /d "%~dp0"
python -m pip install --upgrade pip || goto :err
python -m pip install -r requirements.txt pyinstaller || goto :err
pyinstaller --noconfirm --onedir --console --name VoiceAgent --collect-submodules pyttsx3 --collect-all speech_recognition --hidden-import comtypes --hidden-import win32com.client agent.py || goto :err

set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% set ISCC="%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% set ISCC="%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if not exist %ISCC% (
  echo Inno Setup 6 not found. Install it from https://jrsoftware.org/isdl.php and run this again.
  pause & exit /b 1
)
%ISCC% installer.iss || goto :err
echo.
echo DONE: installer_output\VoiceAgent-Setup.exe
pause & exit /b 0
:err
echo Build failed.
pause & exit /b 1
