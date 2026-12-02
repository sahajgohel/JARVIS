JARVIS 2.1 GUI

1. Install Python 3.12 64-bit (you can keep Python 3.15 installed too).
2. Make sure Ollama is installed and run: ollama pull llama3.2:latest
3. Extract this ZIP into a new folder.
4. Double-click build_jarvis_gui.bat.
5. Run dist\Jarvis\Jarvis.exe. Keep the entire dist\Jarvis folder.

Features:
- Desktop GUI with chat window and text input.
- Start/stop microphone button. Voice commands use the wake word "Jarvis".
- Every Jarvis response goes through one speech queue, including AI answers,
  command confirmations, errors and startup messages.
- Typed commands do not need a wake word.

Notes:
- Speech recognition uses Google's online recognition service and needs internet.
- Speech output uses Windows SAPI through pyttsx3.
- Ollama must be running locally at http://localhost:11434.
- The EXE is built on your PC; this package has not been tested on your Windows machine.
