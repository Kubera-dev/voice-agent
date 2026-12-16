"""
Voice-controlled computer-use agent.

Say:  "computer, open Chrome and search for biryani places near me"
Stop: "computer stop"      Quit: "computer quit"

Safety: slam the mouse into any screen corner to abort instantly (pyautogui failsafe).
"""
import base64
import io
import json
import os
import sys
import queue
import threading
import time

import anthropic
import mss  # noqa: F401  (kept for future multi-monitor support)
import pyautogui
import pyttsx3
import speech_recognition as sr

# ---------- config ----------
MODEL = os.getenv("AGENT_MODEL", "claude-sonnet-4-5")
TOOL_TYPE = os.getenv("AGENT_TOOL_TYPE", "computer_20250124")
BETA_FLAG = os.getenv("AGENT_BETA", "computer-use-2025-01-24")
WAKE_WORD = os.getenv("AGENT_WAKE_WORD", "computer").lower()
MAX_STEPS = 40
KEEP_SCREENSHOTS = 3
SPEAK = True

SYSTEM = (
    "You are controlling the user's own computer via screenshots, mouse and keyboard. "
    "Carry out the spoken request step by step. Take a screenshot after actions to verify results. "
    "Keep spoken-style replies very short. Do NOT delete files, send messages/emails, make purchases "
    "or change account settings unless the user's request explicitly asks for it. "
    "If something is unclear or risky, stop and ask in one short sentence."
)

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.3

APP_DIR = os.path.join(os.getenv("APPDATA", os.path.expanduser("~")), "VoiceAgent")
CONFIG_PATH = os.path.join(APP_DIR, "config.json")


def get_api_key():
    """Env var -> saved config -> ask once with a popup and save it."""
    key = os.getenv("ANTHROPIC_API_KEY")
    if key:
        return key.strip()
    try:
        with open(CONFIG_PATH) as f:
            key = json.load(f).get("api_key")
        if key:
            return key.strip()
    except Exception:
        pass
    import tkinter as tk
    from tkinter import simpledialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    key = simpledialog.askstring(
        "Voice Agent setup", "Paste your Anthropic API key (starts with sk-ant-):",
        show="*", parent=root)
    root.destroy()
    if not key:
        sys.exit("No API key provided.")
    os.makedirs(APP_DIR, exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump({"api_key": key.strip()}, f)
    return key.strip()


client = anthropic.Anthropic(api_key=get_api_key())
recognizer = sr.Recognizer()
stop_flag = threading.Event()
tasks: "queue.Queue[str]" = queue.Queue()
busy = threading.Event()
tts_lock = threading.Lock()

# ---------- screen scaling ----------
LW, LH = pyautogui.size()  # logical size that pyautogui clicks in
_s = min(1280 / LW, 800 / LH, 1.0)
TW, TH = int(LW * _s), int(LH * _s)  # size shown to the model


def to_screen(x, y):
    return int(x * LW / TW), int(y * LH / TH)


def screenshot_b64():
    img = pyautogui.screenshot().resize((TW, TH))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.standard_b64encode(buf.getvalue()).decode()


# ---------- speech out ----------
def say(text):
    text = (text or "").strip()
    if not text:
        return
    print(f"🤖 {text}")
    if SPEAK:
        with tts_lock:
            try:
                eng = pyttsx3.init()
                eng.say(text)
                eng.runAndWait()
            except Exception:
                pass


# ---------- key name mapping (xdotool style -> pyautogui) ----------
KEYMAP = {
    "return": "enter", "super": "win", "super_l": "win", "meta": "win", "cmd": "command",
    "control": "ctrl", "page_down": "pagedown", "page_up": "pageup", "escape": "esc",
    "backspace": "backspace", "prior": "pageup", "next": "pagedown", "bksp": "backspace",
}


def norm_key(k):
    k = k.strip().lower()
    return KEYMAP.get(k, k)


# ---------- action executor ----------
def run_action(inp):
    a = inp["action"]
    coord = inp.get("coordinate")
    if coord:
        x, y = to_screen(*coord)

    if a == "screenshot":
        pass
    elif a == "mouse_move":
        pyautogui.moveTo(x, y, duration=0.2)
    elif a in ("left_click", "right_click", "middle_click", "double_click", "triple_click"):
        if coord:
            pyautogui.moveTo(x, y, duration=0.2)
        if a == "left_click":
            pyautogui.click()
        elif a == "right_click":
            pyautogui.rightClick()
        elif a == "middle_click":
            pyautogui.middleClick()
        elif a == "double_click":
            pyautogui.doubleClick()
        else:
            pyautogui.tripleClick()
    elif a == "left_click_drag":
        sx, sy = to_screen(*inp.get("start_coordinate", coord))
        pyautogui.moveTo(sx, sy, duration=0.2)
        pyautogui.dragTo(x, y, duration=0.5, button="left")
    elif a == "left_mouse_down":
        pyautogui.mouseDown()
    elif a == "left_mouse_up":
        pyautogui.mouseUp()
    elif a == "type":
        pyautogui.write(inp["text"], interval=0.02)
    elif a == "key":
        keys = [norm_key(k) for k in inp["text"].split("+")]
        pyautogui.hotkey(*keys) if len(keys) > 1 else pyautogui.press(keys[0])
    elif a == "hold_key":
        key = norm_key(inp["text"])
        pyautogui.keyDown(key)
        time.sleep(float(inp.get("duration", 1)))
        pyautogui.keyUp(key)
    elif a == "scroll":
        if coord:
            pyautogui.moveTo(x, y, duration=0.1)
        amt = int(inp.get("scroll_amount", 3)) * 100
        d = inp.get("scroll_direction", "down")
        if d in ("up", "down"):
            pyautogui.scroll(amt if d == "up" else -amt)
        else:
            pyautogui.hscroll(amt if d == "right" else -amt)
    elif a == "wait":
        time.sleep(float(inp.get("duration", 1)))
    elif a == "cursor_position":
        px, py = pyautogui.position()
        return [{"type": "text", "text": f"X={int(px*TW/LW)},Y={int(py*TH/LH)}"}]
    else:
        return [{"type": "text", "text": f"Unsupported action: {a}"}]

    time.sleep(0.8)  # let the UI settle
    return [{"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                         "data": screenshot_b64()}}]


def prune_old_screenshots(messages):
    seen = 0
    for m in reversed(messages):
        if m["role"] != "user" or not isinstance(m["content"], list):
            continue
        for block in m["content"]:
            if isinstance(block, dict) and block.get("type") == "tool_result":
                inner = block.get("content")
                if isinstance(inner, list) and any(i.get("type") == "image" for i in inner):
                    seen += 1
                    if seen > KEEP_SCREENSHOTS:
                        block["content"] = [{"type": "text", "text": "[older screenshot removed]"}]


# ---------- agent loop ----------
def run_task(task):
    busy.set()
    stop_flag.clear()
    say("On it.")
    tool = {"type": TOOL_TYPE, "name": "computer",
            "display_width_px": TW, "display_height_px": TH}
    messages = [{"role": "user", "content": task}]
    try:
        for _ in range(MAX_STEPS):
            if stop_flag.is_set():
                say("Stopped.")
                return
            resp = client.beta.messages.create(
                model=MODEL, max_tokens=2048, system=SYSTEM,
                tools=[tool], messages=messages, betas=[BETA_FLAG],
            )
            messages.append({"role": "assistant", "content": resp.content})
            results = []
            for b in resp.content:
                if b.type == "text":
                    say(b.text)
                elif b.type == "tool_use":
                    if stop_flag.is_set():
                        say("Stopped.")
                        return
                    try:
                        out = run_action(b.input)
                    except pyautogui.FailSafeException:
                        say("Failsafe triggered. Stopping.")
                        return
                    except Exception as e:  # report error back to the model
                        out = [{"type": "text", "text": f"Error: {e}"}]
                    results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})
            if not results:
                say("Done.")
                return
            messages.append({"role": "user", "content": results})
            prune_old_screenshots(messages)
        say("I hit my step limit. Tell me to continue if needed.")
    except Exception as e:
        say(f"Something went wrong: {e}")
    finally:
        busy.clear()


def worker():
    while True:
        task = tasks.get()
        if task is None:
            return
        run_task(task)


# ---------- voice input ----------
def on_audio(rec, audio):
    try:
        text = rec.recognize_google(audio).lower().strip()
    except (sr.UnknownValueError, sr.RequestError):
        return
    print(f"🎤 {text}")
    if WAKE_WORD not in text:
        return
    cmd = text.split(WAKE_WORD, 1)[1].strip(" ,.")
    if cmd in ("stop", "cancel", "abort"):
        stop_flag.set()
    elif cmd in ("quit", "exit", "shut down"):
        say("Goodbye.")
        stop_flag.set()
        tasks.put(None)
        os._exit(0)
    elif cmd:
        if busy.is_set():
            say("I'm busy. Say computer stop first.")
        else:
            tasks.put(cmd)


def main():
    threading.Thread(target=worker, daemon=True).start()
    mic = sr.Microphone()
    with mic as source:
        print("Calibrating for background noise...")
        recognizer.adjust_for_ambient_noise(source, duration=1.5)
    recognizer.pause_threshold = 1.0
    recognizer.listen_in_background(mic, on_audio, phrase_time_limit=15)
    say(f"Ready. Say '{WAKE_WORD}' followed by what you want me to do.")
    while True:
        time.sleep(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except SystemExit:
        raise
    except Exception as e:
        print(f"\nFatal error: {e}")
        input("Press Enter to close...")
