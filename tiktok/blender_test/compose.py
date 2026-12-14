"""Finish the 3D test: upscale Blender frames to 1080x1920, add one-word captions + the shadow-story hook line + SFX.
Run after scene3d.py:  python3 compose.py  -> test3d.mp4
"""
import glob
import importlib.util
import json
import os
import subprocess
import wave

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SHADOW = os.path.join(HERE, "..", "shadow")
_spec = importlib.util.spec_from_file_location("sz", os.path.join(HERE, "..", "sneeze", "sneeze.py"))
sz = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sz)
from ep1 import hz, tone  # noqa: E402

W, H, FPS, SR = 1080, 1920, 30, 44100
OFFSET = 0.4                     # voice starts 0.4 s in
seg = json.load(open(os.path.join(SHADOW, "timeline.json")))["segments"][0]   # "In this town... your shadow does..."
sz.WORDS = [(w, st - seg["start"] + OFFSET, en - seg["start"] + OFFSET, False) for w, st, en in seg["words"]]


def audio(dur, path):
    n = int(dur * SR)
    out = np.zeros(n)

    def add(sig, t0, g):
        i0 = int(t0 * SR)
        e = min(n, i0 + len(sig))
        if e > i0:
            out[i0:e] += sig[: e - i0] * g

    with wave.open(os.path.join(SHADOW, "voice.wav")) as wf:
        sr = wf.getframerate()
        vo = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float64) / 32767
    clip = vo[int(seg["start"] * sr):int((seg["end"] + 0.1) * sr)]
    add(clip, OFFSET, 1.0)
    for t0 in (1.6, 2.4):                                   # sneaky pizzicato as the shadow steps away / waves
        for j, m in enumerate([62, 65, 62, 69]):
            add(tone(hz(m), 0.25, "sine", 18), t0 + j * 0.16, 0.06)
    for j in range(4):                                      # double-take "boing"
        add(tone(hz(72 + j * 3), 0.12, "square", 12), 3.0 + j * 0.05, 0.03)
    for j, m in enumerate([67, 71, 74, 79, 74, 71]):        # dance plucks
        add(tone(hz(m), 0.2, "sine", 15), 3.7 + j * 0.2, 0.05)
    out *= np.clip((dur - np.arange(n) / SR) / 0.4, 0, 1)
    out /= max(1.0, np.abs(out).max() / 0.95)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((np.stack([out, out], 1) * 32767).astype(np.int16).tobytes())


def main():
    frames = sorted(glob.glob(os.path.join(HERE, "frames", "[0-9]*.png")))
    dur = len(frames) / FPS
    wav, mp4 = os.path.join(HERE, "mix.wav"), os.path.join(HERE, "test3d.mp4")
    audio(dur, wav)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "20",
                           "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac",
                           "-b:a", "160k", "-shortest", "-movflags", "+faststart", mp4], stdin=subprocess.PIPE)
    for i, f in enumerate(frames):
        v = i / FPS
        img = Image.open(f).convert("RGBA").resize((W, H), Image.LANCZOS)
        sz.caption(img, v)
        arr = np.asarray(img.convert("RGB")).astype(np.float32)
        arr *= min(1.0, v / 0.3) * min(1.0, (dur - v) / 0.4)
        ff.stdin.write(np.clip(arr, 0, 255).astype(np.uint8).tobytes())
    ff.stdin.close()
    ff.wait()
    os.remove(wav)
    print("done:", mp4, round(dur, 2), "s")


if __name__ == "__main__":
    main()
