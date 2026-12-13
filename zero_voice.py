#!/usr/bin/env python3
"""Zero Voice Assistant for Cardputer Zero (APPLaunch). Self-contained:
record -> Ember 1.1 (audio input, transcription+reply in one call)
-> AquesTalk Pi TTS -> play. API key from ~/.config/zero-voice/env.

Keys: SPACE long-press = record (only way), ESC = exit (only way;
cancels playback while playing), 4 = next history entry (cycles),
5 = clear history, F/X = scroll, OK(Enter) = replay selected,
8 = replay last, 6/7 = volume -/+.
"""
import base64, json, math, os, select, struct, subprocess, tempfile, time
import urllib.error, urllib.request, wave
from PIL import Image, ImageDraw, ImageFont

DEV = "/dev/input/cardputer-zero-internal"
FB = "/dev/fb0"
W, H = 320, 170
ENV = dict(os.environ, XDG_RUNTIME_DIR=f"/run/user/{os.getuid()}")
HIST = os.path.expanduser("~/zero-voice/history.log")
HIST_DIR = os.path.expanduser("~/zero-voice/history")
AQUESTALK = os.path.expanduser("~/zero-voice/aquestalkpi/bin64/AquesTalkPi")
ENV_FILE = os.path.expanduser("~/.config/zero-voice/env")
LINES_VISIBLE = 4

KEY = {"ESC": 1, "4": 5, "5": 6, "6": 7, "7": 8, "8": 9, "SPACE": 57,
       "ENTER": 28, "F": 33, "X": 45}
EV_KEY = 1
HOLD_SEC = 0.5
MAX_REC = 30

FONT_PATHS = ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
              "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
              "/usr/share/APPLaunch/share/font/DejaVuSans.ttf"]
def font(size):
    for p in FONT_PATHS:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

F_TITLE, F_BODY, F_MENU, F_BIG = font(20), font(15), font(13), font(30)

def config(name, default=None):
    try:
        with open(ENV_FILE, encoding="utf-8") as fh:
            for ln in fh:
                ln = ln.strip()
                if ln.startswith(name + "="):
                    return ln.split("=", 1)[1].strip() or default
    except OSError:
        pass
    return default

def api_key():
    return config("MODEL_API_KEY")

def wrap(d, text, fnt, max_w):
    text = " ".join(text.split())
    lines, cur = [], ""
    for ch in text:
        if d.textlength(cur + ch, font=fnt) > max_w and cur:
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines

def draw(state, exchange=None, recording=False, scroll=0, thinking=False):
    bg = (150, 30, 30) if recording else (30, 60, 130) if thinking else (18, 20, 28)
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    if recording:
        d.text((W // 2 - 45, 55), "● 録音中", font=F_BIG, fill=(255, 255, 255))
        d.text((W // 2 - 85, 100), "SPACEを離すと送信", font=F_BODY, fill=(255, 220, 220))
    elif thinking:
        tw = d.textlength("Thinking...", font=F_BIG)
        d.text(((W - tw) / 2, 55), "Thinking...", font=F_BIG, fill=(255, 255, 255))
        d.text((W // 2 - 55, 100), "考えています", font=F_BODY, fill=(200, 220, 255))
    else:
        d.text((10, 6), "Zero Voice", font=F_TITLE, fill=(240, 240, 245))
        d.text((90, 10), state, font=F_BODY, fill=(140, 200, 255))
        y = 36
        if exchange:
            lines = wrap(d, exchange, F_BODY, W - 20)
            scroll = max(0, min(scroll, max(0, len(lines) - LINES_VISIBLE)))
            for ln in lines[scroll:scroll + LINES_VISIBLE]:
                d.text((10, y), ln, font=F_BODY, fill=(220, 220, 225))
                y += 19
            if len(lines) > LINES_VISIBLE:
                d.text((W - 52, 10), f"{scroll + 1}-{min(scroll + LINES_VISIBLE, len(lines))}/{len(lines)}",
                       font=F_MENU, fill=(140, 150, 170))
        else:
            d.text((10, y), "SPACE長押しで話しかけてください", font=F_BODY, fill=(220, 220, 225))
        d.text((10, H - 44), "SPACE長押し:録音開始   ESC:終了",
               font=F_MENU, fill=(160, 170, 190))
    # NavBar: icon buttons for keys 4-8, aligned under the physical keys
    d.rectangle([0, H - 24, W, H], fill=(30, 33, 44) if not recording else (110, 20, 20))
    icons = ["Hist>", "Clear", "Vol-", "Vol+", "Replay"]
    centers = [44, 103, 162, 220, 279]
    for i, ic in enumerate(icons):
        x = centers[i] - 29
        d.rounded_rectangle([x, H - 22, x + 58, H - 3], 5, fill=(52, 58, 74))
        tw = d.textlength(ic, font=F_MENU)
        d.text((x + (58 - tw) / 2, H - 19), ic, font=F_MENU, fill=(235, 235, 240))
    px = img.load()
    buf = bytearray(W * H * 2)
    i = 0
    for yy in range(H):
        for xx in range(W):
            r, g, b = px[xx, yy]
            v = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
            buf[i] = v & 0xFF; buf[i + 1] = v >> 8; i += 2
    with open(FB, "wb") as fh:
        fh.write(buf)

def beep(freq=880, dur=0.15):
    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "beep.wav")
        w = wave.open(path, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(b"".join(struct.pack("<h", int(10000 * math.sin(2 * math.pi * freq * i / 16000)))
                                for i in range(int(16000 * dur))))
        w.close()
        subprocess.run(["pw-play", path], env=ENV, capture_output=True)

def read_event(f):
    data = f.read(24)
    if len(data) < 24:
        return None
    _, _, typ, code, val = struct.unpack("qqHHi", data)
    return typ, code, val

def volume(delta):
    subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", delta],
                   env=ENV, capture_output=True)

def history():
    if not os.path.exists(HIST):
        return []
    with open(HIST, encoding="utf-8") as fh:
        return [ln.rstrip("\n") for ln in fh if ln.strip()]

def play_wav(f, path):
    """Play wav; ESC during playback cancels (does not exit)."""
    proc = subprocess.Popen(["pw-play", path], env=ENV,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while proc.poll() is None:
        r, _, _ = select.select([f], [], [], 0.2)
        if not r:
            continue
        ev = read_event(f)
        if ev and ev[0] == EV_KEY and ev[1] == KEY["ESC"] and ev[2] == 1:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
            return

def ask_ember(wav_path):
    """Send the recording to Ember; returns (utterance, reply)."""
    with open(wav_path, "rb") as fh:
        audio = base64.b64encode(fh.read()).decode()
    body = json.dumps({
        "model": "muse-ember-1.1",
        "reasoning": {"effort": "minimal"},
        "tools": [{"type": "web_search", "search_context_size": "low"}],
        "input": [
            {"role": "system", "content":
             f"あなたは{config('ASSISTANT_NAME', 'アシスタント')}。"
             f"{config('USER_NAME', '利用者')}の音声アシスタント。"
             "音声入力を聞き取り、まず1行目に「聞き取り:」に続けて発話の文字起こし、"
             "2行目以降に返答を書く。返答は音声で読み上げるので短く1〜3文、日本語。"
             "数字や時刻は読み上げやすい形にする。"
             "分からないことは分からないと言う。推測で断定しない。"},
            {"role": "user", "content": [
                {"type": "input_audio", "input_audio": {"data": audio, "format": "wav"}},
            ]},
        ],
    }).encode()
    req = urllib.request.Request(
        "https://api.meta.ai/v1/responses", data=body,
        headers={"Authorization": "Bearer " + api_key(),
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    # Only the last message is the answer; earlier ones are
    # pre-tool narration ("調べます" etc.) when web_search runs.
    text = ""
    for item in data.get("output", []):
        if item.get("type") != "message":
            continue
        msg = ""
        for part in item.get("content", []):
            if part.get("type") in ("output_text", "text"):
                msg += part.get("text", "")
        if msg.strip():
            text = msg
    text = text.strip()
    utterance, reply = "", text
    # The 聞き取り line may not be first when web_search runs.
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        if ln.startswith("聞き取り:") or ln.startswith("聞き取り："):
            utterance = ln.split(":", 1)[-1].split("：", 1)[-1].strip()
            reply = "\n".join(lines[i + 1:]).strip() or reply
            break
    return utterance, reply

def speak(f, text, wav_path):
    # AquesTalk takes the text as one argument; newlines and very
    # long text can break it, so flatten and cap.
    flat = " ".join(text.split())[:300]
    raw = wav_path + ".raw.wav"
    with open(raw, "wb") as fh:
        subprocess.run([AQUESTALK, flat], stdout=fh, capture_output=False)
    # Prepend 0.4s of silence: the sink clips the first syllable
    # while it opens.
    with wave.open(raw, "rb") as src:
        params = src.getparams()
        frames = src.readframes(src.getnframes())
    silence = b"\x00" * int(params.framerate * 0.4) * params.nchannels * params.sampwidth
    with wave.open(wav_path, "wb") as dst:
        dst.setparams(params)
        dst.writeframes(silence + frames)
    os.remove(raw)
    os.chmod(wav_path, 0o600)
    play_wav(f, wav_path)

def _talk(f, utt_path):
    if not api_key():
        beep(440, 0.3)
        draw("No API key", "APIキーが設定されていません")
        return None
    beep(880)
    draw("", recording=True)
    proc = subprocess.Popen(
        ["pw-record", "--rate", "16000", "--channels", "1", utt_path],
        env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    start = time.time()
    try:
        while time.time() - start < MAX_REC:
            r, _, _ = select.select([f], [], [], 0.5)
            if not r:
                continue
            ev = read_event(f)
            if ev and ev[0] == EV_KEY and ev[1] == KEY["SPACE"] and ev[2] == 0:
                break
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
    if time.time() - start < 0.4:
        return None
    beep(660, 0.1)
    draw("", thinking=True)
    utterance = reply = None
    last_err = None
    for attempt in range(3):
        try:
            utterance, reply = ask_ember(utt_path)
            break
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code not in (429, 500, 502, 503, 504):
                break
            time.sleep(1)
        except Exception as e:
            last_err = e
            time.sleep(1)
    if reply is None:
        beep(440, 0.3)
        draw("Error", f"Emberエラー: {type(last_err).__name__} {str(last_err)[:80]}")
        return None
    if not reply:
        reply = "聞こえました。"
    exchange = f"{utterance} → {reply}" if utterance else reply
    exchange = " ".join(exchange.split())
    draw("Speaking", exchange)
    os.makedirs(HIST_DIR, mode=0o700, exist_ok=True)
    os.chmod(HIST_DIR, 0o700)
    idx = len(history())
    wav_path = os.path.join(HIST_DIR, f"{idx}.wav")
    speak(f, reply, wav_path)
    fd = os.open(HIST, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as fh:
        fh.write(exchange + "\n")
    os.chmod(HIST, 0o600)
    draw("Ready", exchange)
    return exchange

def talk(f):
    # The raw recording lives in a private temporary directory and is
    # deleted on every exit path, including errors.
    with tempfile.TemporaryDirectory() as tmpdir:
        return _talk(f, os.path.join(tmpdir, "utt.wav"))

def main():
    hist = history()
    sel = len(hist) - 1
    scroll = 0
    draw("Ready" if api_key() else "No API key", hist[sel] if hist else None)
    with open(DEV, "rb", buffering=0) as f:
        while True:
            ev = read_event(f)
            if not ev or ev[0] != EV_KEY or ev[2] != 1:
                continue
            code = ev[1]
            if code == KEY["ESC"]:
                return
            elif code == KEY["4"]:  # next history entry, cycles
                if hist:
                    sel = (sel + 1) % len(hist)
                    scroll = 0
                draw(f"履歴 {sel + 1}/{len(hist)}", hist[sel] if hist else None)
            elif code == KEY["5"]:  # clear history
                if os.path.exists("/tmp/utt.wav"):  # legacy fixed path
                    os.remove("/tmp/utt.wav")
                if os.path.exists(HIST):
                    os.remove(HIST)
                if os.path.isdir(HIST_DIR):
                    for fn in os.listdir(HIST_DIR):
                        os.remove(os.path.join(HIST_DIR, fn))
                hist, sel, scroll = [], -1, 0
                draw("履歴消去", None)
            elif code == KEY["F"]:  # scroll up
                scroll = max(0, scroll - 1)
                draw("Ready", hist[sel] if hist else None, scroll=scroll)
            elif code == KEY["X"]:  # scroll down
                scroll += 1
                draw("Ready", hist[sel] if hist else None, scroll=scroll)
            elif code == KEY["ENTER"]:
                path = os.path.join(HIST_DIR, f"{sel}.wav") if hist else None
                if path and os.path.exists(path):
                    draw("Replay", hist[sel], scroll=scroll)
                    play_wav(f, path)
                    draw("Ready", hist[sel], scroll=scroll)
            elif code == KEY["8"]:
                if hist:
                    path = os.path.join(HIST_DIR, f"{len(hist) - 1}.wav")
                    if os.path.exists(path):
                        draw("Replay", hist[-1])
                        play_wav(f, path)
                        sel, scroll = len(hist) - 1, 0
                        draw("Ready", hist[sel])
            elif code == KEY["6"]:
                volume("-10%")
            elif code == KEY["7"]:
                volume("+10%")
            elif code == KEY["SPACE"]:
                down_at = time.time(); released = False
                while time.time() - down_at < HOLD_SEC:
                    r, _, _ = select.select([f], [], [], HOLD_SEC - (time.time() - down_at))
                    if not r:
                        break
                    ev2 = read_event(f)
                    if ev2 and ev2[0] == EV_KEY and ev2[1] == KEY["SPACE"] and ev2[2] == 0:
                        released = True; break
                if not released:
                    text = talk(f)
                    hist = history()
                    sel, scroll = len(hist) - 1, 0
                    if text is None:
                        draw("Ready", hist[sel] if hist else None)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        with open(os.path.expanduser("~/zero-voice/app_error.log"), "a") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S\n"))
            traceback.print_exc(file=fh)
        raise
