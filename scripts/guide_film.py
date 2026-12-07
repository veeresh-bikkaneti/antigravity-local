"""Build the first-run helper film: one annotated card per step, spoken by Zira.

Writes site/public/media/brag.mp4, brag.jpg and brag.vtt.
Scratch wavs and frames stay in .ai-context/guide-film/ (gitignored).
The spoken lines are the captions. On-screen titles can say more.

Run: python scripts/guide_film.py
"""
import os
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agl.platform import process  # noqa: E402
MEDIA = ROOT / "site" / "public" / "media"
SCRATCH = ROOT / ".ai-context" / "guide-film"
W, H = 1280, 720
BG = (28, 20, 12)
AMBER = (255, 161, 31)
CREAM = (255, 244, 224)
MUTED = (196, 168, 130)
CARD = (54, 36, 22)
BAND = (18, 12, 8)
PAD = 0.25

# Spoken text is the caption contract. Keep it identical in site/index.html.
CUES = [
    {
        "title": "Start here",
        "chip": "Nine short notes",
        "line": "Welcome to Homeport. This is a short guide to the first run, one step at a time.",
    },
    {
        "title": "PowerShell",
        "chip": ".\\run.bat",
        "line": "Look at the prompt. If the line starts with PS, you are in PowerShell. Type .\\run.bat there.",
    },
    {
        "title": "Command Prompt",
        "chip": "run.bat",
        "line": "If the line is C:\\ with no PS, you are in Command Prompt. Type run.bat, with no dot and no slash.",
    },
    {
        "title": "One command",
        "chip": "clone, then run.bat",
        "line": (
            "Clone the project, then run that one command. The first run goes quiet while it "
            "installs packages. That quiet stretch is normal."
        ),
    },
    {
        "title": "Ollama and Homeport",
        "chip": "a page address",
        "line": "Next, Ollama has to answer. When it does, Homeport prints a page address. That page is about your model.",
    },
    {
        "title": "Keep your model",
        "chip": "Enter keeps the row",
        "line": "The model menu is your choice. Press Enter to keep the highlighted row. A download starts only after you type y.",
    },
    {
        "title": "The context window",
        "chip": "4,096 tokens",
        "line": "Then you see the context window. A window of 4,096 tokens is common. A long job can use /steps.",
    },
    {
        "title": "The You > prompt",
        "chip": "You >",
        "line": (
            "The run ends at a You > prompt. If a tool cannot load, one plain line says so, "
            "and the prompt still arrives."
        ),
    },
    {
        "title": "Chat is not search",
        "chip": "python run.py --serve",
        "line": "Chat at You >. The command python run.py --serve opens Memory search. That page is not chat.",
    },
]


def _font(size, bold=False):
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    return ImageFont.truetype(rf"C:\Windows\Fonts\{name}", size)


def _wrap(draw, text, font, width):
    lines, cur = [], ""
    for word in text.split():
        trial = word if not cur else f"{cur} {word}"
        if draw.textlength(trial, font=font) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def render_card(cue, index, path):
    image = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 18, H), fill=AMBER)
    kicker = _font(22, bold=True)
    title = _font(72, bold=True)
    chip_font = _font(40, bold=True)
    label = _font(22, bold=True)
    body = _font(32)
    draw.text((64, 48), "HOMEPORT HELPER", font=kicker, fill=AMBER)
    step = f"STEP {index} OF {len(CUES)}"
    draw.text((W - 64 - draw.textlength(step, font=kicker), 48), step, font=kicker, fill=CREAM)
    draw.text((64, 110), cue["title"], font=title, fill=CREAM)
    chip = cue["chip"]
    chip_w = draw.textlength(chip, font=chip_font)
    box = (64, 250, 64 + chip_w + 64, 340)
    draw.rounded_rectangle(box, radius=16, fill=CARD, outline=AMBER, width=3)
    draw.text((80, 258), "ON THIS STEP", font=label, fill=AMBER)
    draw.text((80, 286), chip, font=chip_font, fill=CREAM)
    draw.rectangle((0, H - 168, W, H), fill=BAND)
    lines = _wrap(draw, cue["line"], body, W - 128)
    y = H - 148
    for line in lines:
        draw.text((64, y), line, font=body, fill=CREAM)
        y += 40
    image.save(path)


def _stamp(seconds):
    ms = int(round(seconds * 1000))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{ms:03d}"


def write_vtt(spans, path):
    blocks = ["WEBVTT", ""]
    start = 0.0
    for n, (line, length) in enumerate(spans, start=1):
        blocks.append(str(n))
        blocks.append(f"{_stamp(start)} --> {_stamp(start + length)}")
        blocks.append(line)
        blocks.append("")
        start += length
    path.write_text("\n".join(blocks), encoding="utf-8")
    return start


def _say(text):
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def _duration(path):
    out = process.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        text=True,
    )
    return float(out.strip())


def speak(text, wav):
    note = SCRATCH / "line.txt"
    note.write_text(text, encoding="utf-8")
    script = r"""
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech
$t = [IO.File]::ReadAllText($env:GUIDE_LINE, [Text.Encoding]::UTF8)
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SelectVoice("Microsoft Zira Desktop")
$s.Rate = -1
$s.SetOutputToWaveFile($env:GUIDE_WAV)
$s.Speak($t)
$s.Dispose()
"""
    env = os.environ.copy()
    env["GUIDE_LINE"] = str(note)
    env["GUIDE_WAV"] = str(wav)
    process.run(["powershell.exe", "-NoProfile", "-Command", script], check=True, env=env)


def build():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        sys.exit("ffmpeg and ffprobe must be on PATH")
    SCRATCH.mkdir(parents=True, exist_ok=True)
    spans = []
    segments = []
    for index, cue in enumerate(CUES, start=1):
        frame = SCRATCH / f"frame-{index:02d}.png"
        wav = SCRATCH / f"cue-{index:02d}.wav"
        seg = SCRATCH / f"seg-{index:02d}.mp4"
        render_card(cue, index, frame)
        speak(cue["line"], wav)
        length = _duration(wav) + PAD
        process.check_call([
            "ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-i", str(frame),
            "-i", str(wav), "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-af", "apad", "-t", f"{length:.3f}",
            "-movflags", "+faststart", str(seg),
        ])
        spans.append((cue["line"], _duration(seg)))
        segments.append(seg)
        _say(f"step {index}: {spans[-1][1]:.2f}s")
    listing = SCRATCH / "list.txt"
    listing.write_text("".join(f"file '{seg.as_posix()}'\n" for seg in segments), encoding="utf-8")
    mp4 = MEDIA / "brag.mp4"
    process.check_call([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
        "-c", "copy", "-movflags", "+faststart", str(mp4),
    ])
    Image.open(SCRATCH / "frame-01.png").convert("RGB").save(MEDIA / "brag.jpg", quality=90)
    total = write_vtt(spans, MEDIA / "brag.vtt")
    _say(f"DURATION {total:.2f}")
    _say(f"BYTES {mp4.stat().st_size}")
    _say(f"Wrote {mp4}")


if __name__ == "__main__":
    build()
