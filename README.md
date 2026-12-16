# Voice Agent for Windows

## Get VoiceAgent-Setup.exe (pick ONE)

### Option A: Build it in the cloud (no tools on your PC)
1. Create a free GitHub account, make a new repository, and upload everything in this folder
   (including the hidden `.github` folder).
2. Open the repo > Actions tab > "Build Windows installer" > Run workflow.
3. When it finishes (about 5 minutes), open the run and download the `VoiceAgent-Setup` artifact. Unzip it.

### Option B: Build it on your PC
1. Install Python 3.12 (tick "Add python.exe to PATH") and Inno Setup 6.
2. Double-click `build_installer.bat`.
3. Your installer appears at `installer_output\VoiceAgent-Setup.exe`.

## Install and use
1. Run VoiceAgent-Setup.exe. Windows SmartScreen may warn because the app is not code-signed:
   click "More info" > "Run anyway".
2. On first launch, paste your Anthropic API key (get one at console.anthropic.com).
   It is saved in %APPDATA%\VoiceAgent\config.json. Delete that file to change the key.
3. Allow microphone access: Settings > Privacy & security > Microphone.
4. Say: "computer, open Notepad and type hello".
   "computer stop" halts a task, "computer quit" exits. Mouse into a screen corner = emergency stop.
