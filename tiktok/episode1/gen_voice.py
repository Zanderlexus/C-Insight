"""Generate the multi-voice narration for Episode 1 with ElevenLabs.

Writes voice.wav (mono 44.1 kHz) and timeline.json (segments with global word timings).
The API key is injected by the environment proxy; no key is stored here.
"""
import base64
import json
import os
import subprocess
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100
LEAD_IN = 0.3

VOICES = {
    "leo": "TX3LPaxmHKxFdv7VOQHJ",      # Liam
    "pip": "cgSgspJ2msm6clMCkdW9",      # Jessica
    "victor": "N2lVS1w4EtoT3dr4eOWO",   # Callum
    "mom": "EXAVITQu4vr4xnSDxMaL",      # Sarah
    "teacher": "XrExE9yKIg1WjnnlVkGX",  # Matilda
    "grandpa": "pqHfZKP75CvOlQylNhV4",  # Bill
}
STYLE = {"pip": 0.65, "victor": 0.55, "leo": 0.45}

# (id, speaker, text, pause after in seconds, catchphrase?)
SEGMENTS = [
    ("s1", "leo", "In this town... if you lie, your nose honks.", 0.3, False),
    ("s2", "leo", "Like a clown horn. Every single time.", 0.3, False),
    ("s3", "leo", "I'm Leo. And I have never honked. Not once.", 0.3, False),
    ("s4", "leo", "This is my best friend, Pip. He's tiny... and he's very loud.", 0.25, False),
    ("s5", "leo", "Every time someone lies, Pip yells...", 0.15, False),
    ("s6", "pip", "That's a honker!", 0.4, True),
    ("s7", "leo", "This morning, Mom looked at my new haircut and said...", 0.15, False),
    ("s8", "mom", "I love it.", 0.25, False),
    ("s9", "leo", "Honk.", 0.15, False),
    ("s10", "pip", "That's a honker!", 0.4, True),
    ("s11", "leo", "At school, my teacher said...", 0.15, False),
    ("s12", "teacher", "This test will be super easy.", 0.3, False),
    ("s13", "leo", "Honk... honk... honk. Half the class fainted.", 0.45, False),
    ("s14", "leo", "Then Grandpa said...", 0.15, False),
    ("s15", "grandpa", "I'm not sleeping... I'm just resting my eyes.", 0.3, False),
    ("s16", "leo", "His honk was so loud... it set off every car alarm on the street.", 0.5, False),
    ("s17", "pip", "That's a honker!", 0.6, True),
    ("s18", "leo", "But then... a long purple car rolled into town.", 0.35, False),
    ("s19", "leo", "Out stepped Victor Velvet. With a silver clip on his nose... and a smile way too big.", 0.3, False),
    ("s20", "victor", "Vote for me. Free ice cream... forever.", 0.4, False),
    ("s21", "leo", "No honk. Not even a tiny one.", 0.6, False),
    ("s22", "leo", "The whole town cheered. Except Pip. Pip was sniffing the air.", 0.25, False),
    ("s23", "pip", "Leo... he smells like a liar.", 0.35, False),
    ("s24", "leo", "So I grabbed the pepper from the hot dog stand... and Pip blew it right in his face.", 0.3, False),
    ("s25", "leo", "Victor sneezed... and the nose clip flew off.", 0.3, False),
    ("s26", "leo", "Every lie he ever told came out at once. He honked so hard... he blasted into the sky like a rocket.", 0.7, False),
    ("s27", "leo", "The whole town shouted...", 0.1, False),
    ("s28", "pip", "That's a honker!", 0.9, True),
    ("s29", "leo", "But that night... far above the clouds... something honked back.", 0.0, False),
]
CHORUS = ["leo", "mom", "grandpa", "teacher"]  # extra voices layered under the last catchphrase


def tts(speaker, text):
    body = {"text": text, "model_id": "eleven_multilingual_v2",
            "voice_settings": {"stability": 0.4, "similarity_boost": 0.8, "style": STYLE.get(speaker, 0.35),
                               "use_speaker_boost": True}}
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{VOICES[speaker]}/with-timestamps?output_format=mp3_44100_128",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "xi-api-key": os.environ.get("ELEVENLABS_API_KEY", "proxy-injected")})
    res = json.load(urllib.request.urlopen(req, timeout=300))
    mp3 = base64.b64decode(res["audio_base64"])
    pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "-", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         input=mp3, capture_output=True, check=True).stdout
    return np.frombuffer(pcm, np.float32).copy(), res["alignment"]


def words_from(al):
    out, cur, st, pe = [], "", 0.0, 0.0
    for c, b, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if c.isspace():
            if cur:
                out.append([cur, st, pe])
                cur = ""
            continue
        if not cur:
            st = b
        cur += c
        pe = e
    if cur:
        out.append([cur, st, pe])
    return out


def trim(audio):
    """Cut leading/trailing silence; return audio and the seconds cut from the start."""
    idx = np.where(np.abs(audio) > 0.01)[0]
    if len(idx) == 0:
        return audio, 0.0
    a, b = max(0, idx[0] - int(0.02 * SR)), min(len(audio), idx[-1] + int(0.06 * SR))
    return audio[a:b], a / SR


def main():
    t = LEAD_IN
    track = [np.zeros(int(LEAD_IN * SR), np.float32)]
    timeline = []
    for sid, spk, text, pause, catch in SEGMENTS:
        audio, al = tts(spk, text)
        audio, cut = trim(audio)
        audio = audio / (np.abs(audio).max() + 1e-9) * 0.9
        if sid == "s28":  # crowd chorus under Pip
            mixd = audio.copy()
            for k, other in enumerate(CHORUS):
                a2, _ = tts(other, text)
                a2, _ = trim(a2)
                a2 = a2 / (np.abs(a2).max() + 1e-9) * 0.5
                off = int((0.03 + 0.025 * k) * SR)
                ln = min(len(mixd) - off, len(a2))
                if ln > 0:
                    mixd[off:off + ln] += a2[:ln]
            audio = mixd / (np.abs(mixd).max() + 1e-9) * 0.9
        words = [[w, round(t + s - cut, 3), round(t + e - cut, 3)] for w, s, e in words_from(al)]
        dur = len(audio) / SR
        timeline.append(dict(id=sid, speaker=spk, text=text, start=round(t, 3), end=round(t + dur, 3),
                             catch=catch, words=words))
        track.append(audio)
        track.append(np.zeros(int(pause * SR), np.float32))
        t += dur + pause
        print(f"{sid:4} {spk:8} {t:6.2f}s  {text}")
    full = np.concatenate(track)
    pcm16 = (np.clip(full, -1, 1) * 32767).astype(np.int16)
    import wave
    with wave.open(os.path.join(HERE, "voice.wav"), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm16.tobytes())
    json.dump(dict(duration=round(t, 3), segments=timeline), open(os.path.join(HERE, "timeline.json"), "w"), indent=1)
    print("total", round(t, 2), "s")


if __name__ == "__main__":
    main()
