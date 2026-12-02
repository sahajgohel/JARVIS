"""Jarvis 2.1 - Windows GUI voice assistant. Ollama + Llama 3.2."""
import datetime
import difflib
import os
import queue
import threading
import time
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

import psutil
import pyttsx3
import requests
import speech_recognition as sr

APP_NAME = "JARVIS 2.1"
OLLAMA_URL = "http://localhost:11434"
MODEL = "llama3.2:latest"
WAKE_WORD = "jarvis"
MAX_HISTORY_MESSAGES = 12
SYSTEM_PROMPT = (
    "You are Jarvis, a friendly Windows PC voice assistant. "
    "Keep answers concise and natural for spoken conversation. "
    "Avoid markdown tables and complicated formatting."
)
history = []
HOME = Path.home()
CUSTOM = {
    "notepad": "notepad.exe", "calculator": "calc.exe", "command prompt": "cmd.exe",
    "task manager": "taskmgr.exe", "downloads": str(HOME / "Downloads"),
    "documents": str(HOME / "Documents"), "desktop": str(HOME / "Desktop"),
    "pictures": str(HOME / "Pictures"), "music": str(HOME / "Music"),
    "spotify": "spotify:",
}
WEBSITES = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com",
    "gmail": "https://mail.google.com", "github": "https://github.com",
    "chatgpt": "https://chatgpt.com", "claude": "https://claude.ai",
}
CLOSE_MAP = {
    "notepad": "notepad.exe", "calculator": "calculatorapp.exe", "task manager": "taskmgr.exe",
    "spotify": "spotify.exe", "chrome": "chrome.exe", "edge": "msedge.exe",
    "firefox": "firefox.exe", "discord": "discord.exe", "vlc": "vlc.exe",
    "steam": "steam.exe", "word": "winword.exe", "excel": "excel.exe",
    "paint": "mspaint.exe", "file explorer": None,
}
PROTECTED = {
    "explorer.exe", "system", "csrss.exe", "winlogon.exe", "wininit.exe", "services.exe",
    "lsass.exe", "svchost.exe", "dwm.exe", "cmd.exe", "python.exe", "pythonw.exe",
    "powershell.exe", "windowsterminal.exe", "ollama.exe", "ollama app.exe",
}
START_MENU_DIRS = [
    os.path.join(os.environ.get("PROGRAMDATA", ""), r"Microsoft\Windows\Start Menu\Programs"),
    os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"),
]
APP_INDEX = {}

def build_app_index():
    found = {}
    for base in START_MENU_DIRS:
        if base and os.path.isdir(base):
            for root, _, files in os.walk(base):
                for filename in files:
                    if filename.lower().endswith(".lnk"):
                        found[filename[:-4].lower()] = os.path.join(root, filename)
    return found

def best_match(name, choices):
    name = name.lower().strip()
    if name in choices:
        return name
    for key in choices:
        if name in key or key in name:
            return key
    match = difflib.get_close_matches(name, list(choices), n=1, cutoff=0.65)
    return match[0] if match else None

class JarvisGUI:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("820x610")
        self.root.minsize(650, 480)
        self.root.configure(bg="#0b1220")
        self.messages = queue.Queue()
        self.tts_queue = queue.Queue()
        self.listening = threading.Event()
        self.busy = threading.Event()
        self.recognizer = sr.Recognizer()
        self.recognizer.operation_timeout = 10
        self.engine_ready = False
        self._build_ui()
        threading.Thread(target=self._tts_worker, daemon=True).start()
        self.root.after(100, self._poll_messages)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.say("Jarvis online. How can I help?")
        self.set_status("Ready")

    def _build_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TButton", font=("Segoe UI", 10), padding=8)
        header = tk.Frame(self.root, bg="#111c30", padx=22, pady=18)
        header.pack(fill="x")
        tk.Label(header, text="J.A.R.V.I.S", fg="#70d6ff", bg="#111c30",
                 font=("Segoe UI", 22, "bold")).pack(anchor="w")
        tk.Label(header, text="Personal desktop assistant  •  Llama 3.2", fg="#a9b8cc",
                 bg="#111c30", font=("Segoe UI", 10)).pack(anchor="w", pady=(2, 0))
        self.status = tk.Label(header, text="Starting…", fg="#70d6ff", bg="#111c30",
                               font=("Segoe UI", 9, "bold"))
        self.status.pack(anchor="e")
        body = tk.Frame(self.root, bg="#0b1220", padx=18, pady=16)
        body.pack(fill="both", expand=True)
        self.chat = tk.Text(body, bg="#111c30", fg="#e8eef7", insertbackground="white",
                            relief="flat", wrap="word", font=("Segoe UI", 11), padx=14, pady=12,
                            state="disabled")
        self.chat.pack(fill="both", expand=True)
        self.chat.tag_configure("you", foreground="#70d6ff", font=("Segoe UI", 10, "bold"))
        self.chat.tag_configure("jarvis", foreground="#7ee0a3", font=("Segoe UI", 10, "bold"))
        self.chat.tag_configure("body", foreground="#e8eef7", spacing3=9)
        controls = tk.Frame(body, bg="#0b1220")
        controls.pack(fill="x", pady=(13, 0))
        self.entry = tk.Entry(controls, bg="#18263d", fg="white", insertbackground="white",
                              relief="flat", font=("Segoe UI", 11))
        self.entry.pack(side="left", fill="x", expand=True, ipady=11, padx=(0, 8))
        self.entry.bind("<Return>", lambda _e: self.send_text())
        ttk.Button(controls, text="Send", command=self.send_text).pack(side="left", padx=3)
        self.mic_button = ttk.Button(controls, text="Start microphone", command=self.toggle_listening)
        self.mic_button.pack(side="left", padx=3)
        ttk.Button(controls, text="Clear", command=self.clear_chat).pack(side="left", padx=3)
        footer = tk.Label(body, text="Voice mode listens for ‘Jarvis’ before a spoken command. Typed commands work without a wake word.",
                          bg="#0b1220", fg="#8494aa", font=("Segoe UI", 8))
        footer.pack(anchor="w", pady=(9, 0))

    def set_status(self, value):
        self.messages.put(("status", value))

    def _append_chat(self, speaker, text):
        self.chat.configure(state="normal")
        tag = "you" if speaker == "You" else "jarvis"
        self.chat.insert("end", f"{speaker}\n", tag)
        self.chat.insert("end", f"{text}\n\n", "body")
        self.chat.see("end")
        self.chat.configure(state="disabled")

    def _poll_messages(self):
        try:
            while True:
                item = self.messages.get_nowait()
                if item[0] == "status":
                    self.status.configure(text=item[1])
                elif item[0] == "chat":
                    self._append_chat(item[1], item[2])
                elif item[0] == "mic":
                    self.mic_button.configure(text=item[1])
        except queue.Empty:
            pass
        self.root.after(100, self._poll_messages)

    def say(self, text):
        """The one output path: every Jarvis message is displayed and queued for speech."""
        text = str(text).strip()
        if not text:
            return
        self.messages.put(("chat", "Jarvis", text))
        self.tts_queue.put(text)

    def _tts_worker(self):
        engine = None
        while True:
            text = self.tts_queue.get()
            if text is None:
                break
            try:
                if engine is None:
                    engine = pyttsx3.init("sapi5")
                    engine.setProperty("rate", 175)
                    engine.setProperty("volume", 1.0)
                engine.say(text)
                engine.runAndWait()
            except Exception as exc:
                self.messages.put(("status", f"Speech error: {exc}"))
                try:
                    if engine:
                        engine.stop()
                    engine = pyttsx3.init("sapi5")
                    engine.setProperty("rate", 175)
                    engine.setProperty("volume", 1.0)
                    engine.say(text)
                    engine.runAndWait()
                except Exception as retry_exc:
                    self.messages.put(("status", f"TTS unavailable: {retry_exc}"))
            finally:
                self.tts_queue.task_done()

    def send_text(self):
        text = self.entry.get().strip()
        if not text or self.busy.is_set():
            return
        self.entry.delete(0, "end")
        self.messages.put(("chat", "You", text))
        threading.Thread(target=self.handle, args=(text.lower(),), daemon=True).start()

    def toggle_listening(self):
        if self.listening.is_set():
            self.listening.clear()
            self.messages.put(("mic", "Start microphone"))
            self.set_status("Microphone stopped")
        else:
            self.listening.set()
            self.messages.put(("mic", "Stop microphone"))
            self.set_status("Listening for wake word: Jarvis")
            threading.Thread(target=self._listen_loop, daemon=True).start()

    def _listen_loop(self):
        while self.listening.is_set():
            try:
                with sr.Microphone() as source:
                    self.recognizer.adjust_for_ambient_noise(source, duration=0.35)
                    audio = self.recognizer.listen(source, timeout=3, phrase_time_limit=8)
                heard = self.recognizer.recognize_google(audio).lower().strip()
                if WAKE_WORD in heard:
                    command = heard.split(WAKE_WORD, 1)[1].strip(" ,.!?")
                    if not command:
                        self.say("Yes? I'm listening.")
                        continue
                    self.messages.put(("chat", "You", command))
                    self.handle(command)
            except (sr.WaitTimeoutError, sr.UnknownValueError):
                continue
            except sr.RequestError:
                self.set_status("Speech recognition needs an internet connection")
                time.sleep(2)
            except Exception as exc:
                self.set_status(f"Microphone error: {exc}")
                time.sleep(2)

    def handle(self, command):
        if self.busy.is_set():
            self.say("One moment, I'm still working on the previous request.")
            return
        self.busy.set()
        self.set_status("Working…")
        try:
            if command.startswith("open "):
                self.open_target(command[5:].strip())
            elif command.startswith(("close ", "kill ")):
                self.close_target(command.split(" ", 1)[1].strip())
            elif command in ("what time is it", "what's the time", "what is the time", "time"):
                self.say(datetime.datetime.now().strftime("It is %I:%M %p"))
            elif command in ("what's the date", "what is the date", "what is today's date", "date", "what day is it"):
                self.say(datetime.datetime.now().strftime("Today is %A, %d %B %Y"))
            elif command.startswith("search for "):
                query = command[len("search for "):].strip()
                webbrowser.open("https://www.google.com/search?q=" + requests.utils.quote(query))
                self.say(f"Searching the web for {query}.")
            elif command in ("forget everything", "reset conversation", "new conversation"):
                history.clear()
                self.say("Okay, I've cleared our conversation.")
            elif command in ("exit", "quit", "goodbye"):
                self.say("Goodbye.")
                self.root.after(900, self.close)
            elif command in ("shutdown", "shut down", "shutdown computer"):
                self.say("I won't shut down your computer from a voice command. Please use Windows if you want to do that.")
            else:
                self.ask_ai(command)
        except Exception as exc:
            self.say("Sorry, something went wrong while handling that request.")
            self.set_status(f"Error: {exc}")
        finally:
            self.busy.clear()
            self.set_status("Listening for Jarvis" if self.listening.is_set() else "Ready")

    def open_target(self, name):
        if not name:
            self.say("What should I open?")
            return
        key = best_match(name, WEBSITES)
        if key:
            webbrowser.open(WEBSITES[key])
            self.say(f"Opening {key}.")
            return
        key = best_match(name, CUSTOM)
        if key:
            os.startfile(CUSTOM[key])
            self.say(f"Opening {key}.")
            return
        key = best_match(name, APP_INDEX)
        if key:
            os.startfile(APP_INDEX[key])
            self.say(f"Opening {key}.")
            return
        self.say(f"I couldn't find {name} on this computer.")

    def close_target(self, name):
        key = best_match(name, CLOSE_MAP)
        if key:
            exe = CLOSE_MAP[key]
            if exe is None:
                self.say(f"I won't close {key} because it could disrupt your desktop.")
                return
        else:
            running = {}
            for proc in psutil.process_iter(["name"]):
                pname = (proc.info.get("name") or "").lower()
                if pname:
                    running[pname[:-4] if pname.endswith(".exe") else pname] = pname
            match = best_match(name, running)
            if not match:
                self.say(f"I couldn't find {name} running.")
                return
            exe = running[match]
            key = match
        if exe.lower() in PROTECTED:
            self.say(f"I won't close {key}; it's a protected Windows process.")
            return
        count = 0
        for proc in psutil.process_iter(["name"]):
            try:
                if (proc.info.get("name") or "").lower() == exe.lower():
                    proc.terminate()
                    count += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        self.say(f"Closed {key}." if count else f"{key} isn't running.")

    def ask_ai(self, prompt):
        history.append({"role": "user", "content": prompt})
        del history[:-MAX_HISTORY_MESSAGES]
        try:
            response = requests.post(
                f"{OLLAMA_URL}/api/chat",
                json={"model": MODEL, "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + history,
                      "stream": False, "options": {"num_predict": 180}}, timeout=120)
            response.raise_for_status()
            answer = response.json()["message"]["content"].strip()
            if not answer:
                answer = "I don't have an answer for that."
            history.append({"role": "assistant", "content": answer})
            self.say(answer)
        except requests.exceptions.ConnectionError:
            history.pop()
            self.say("My AI brain isn't running. Please start Ollama and try again.")
        except requests.exceptions.Timeout:
            history.pop()
            self.say("That took too long. Please try again.")
        except requests.exceptions.HTTPError as exc:
            history.pop()
            code = exc.response.status_code if exc.response is not None else "unknown"
            self.say(f"Ollama returned error {code}. Check that Llama 3.2 is installed.")
        except Exception as exc:
            if history and history[-1].get("role") == "user":
                history.pop()
            self.say("I received an unexpected response from my AI brain.")
            self.set_status(f"AI error: {exc}")

    def clear_chat(self):
        history.clear()
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")
        self.say("Conversation cleared.")

    def close(self):
        self.listening.clear()
        self.tts_queue.put(None)
        self.root.destroy()

def main():
    global APP_INDEX
    try:
        APP_INDEX = build_app_index()
    except Exception:
        APP_INDEX = {}
    root = tk.Tk()
    JarvisGUI(root)
    root.mainloop()

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        with open("jarvis_error.log", "w", encoding="utf-8") as log:
            log.write(repr(exc))
        raise
