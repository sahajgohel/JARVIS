@echo off
setlocal
cd /d "%~dp0"
title Jarvis 2.1 GUI Builder

echo ========================================
echo       JARVIS 2.1 - GUI EXE BUILDER
echo ========================================
echo.
py -3.12 --version >nul 2>nul
if errorlevel 1 (
  echo Python 3.12 was not found. Install Python 3.12 64-bit first.
  pause
  exit /b 1
)
py -3.12 -m pip install --upgrade pip
if errorlevel 1 goto failed
py -3.12 -m pip install pyinstaller pyttsx3 SpeechRecognition requests psutil PyAudio==0.2.14
if errorlevel 1 goto failed
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist Jarvis.spec del /q Jarvis.spec
echo.
echo Building GUI application...
py -3.12 -m PyInstaller --noconfirm --clean --onedir --windowed --name Jarvis --collect-all pyttsx3 --collect-all speech_recognition --hidden-import=psutil --hidden-import=requests --hidden-import=pyaudio Jarvis_GUI.py
if errorlevel 1 goto failed
echo.
echo BUILD COMPLETE!
echo Run: dist\Jarvis\Jarvis.exe
echo Keep the entire dist\Jarvis folder together.
echo Ollama must be installed and running separately.
pause
exit /b 0
:failed
echo.
echo BUILD FAILED. Take a screenshot of this window.
pause
exit /b 1
