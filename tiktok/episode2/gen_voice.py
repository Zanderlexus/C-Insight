"""Episode 2 narration (multi-voice, ElevenLabs). Reuses the Episode 1 voice tools."""
import json
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "episode1"))
import gen_voice as g1  # noqa: E402

g1.VOICES["weatherman"] = "onwK4e9ZLuTAKqWW03F9"  # Daniel – steady broadcaster
SR, LEAD_IN = g1.SR, g1.LEAD_IN

SEGMENTS = [
    ("s1", "leo", "The next morning... the sky honked.", 0.3, False),
    ("s2", "leo", "Not once. Not twice. Every few seconds.", 0.25, False),
    ("s3", "leo", "Pip pointed up and yelled...", 0.15, False),
    ("s4", "pip", "That's a honker!", 0.45, True),
    ("s5", "leo", "Up there was a giant gray cloud... with a vacuum hose hanging down.", 0.25, False),
    ("s6", "leo", "It was sucking up every honk in town.", 0.3, False),
    ("s7", "leo", "And without honks... everybody started lying.", 0.3, False),
    ("s8", "leo", "The baker said his bread was fresh. It was from last summer.", 0.35, False),
    ("s9", "leo", "The weatherman said...", 0.15, False),
    ("s10", "weatherman", "Sunny all day!", 0.2, False),
    ("s11", "leo", "It was snowing on his head.", 0.35, False),
    ("s12", "leo", "Then my mom said...", 0.15, False),
    ("s13", "mom", "Broccoli tastes just like candy.", 0.25, False),
    ("s14", "pip", "That's a honker!", 0.3, True),
    ("s15", "leo", "But nobody could hear it. Not even a squeak.", 0.45, False),
    ("s16", "leo", "Then the cloud came down... and Victor Velvet was standing on top of it.", 0.3, False),
    ("s17", "victor", "From now on... lying is the law.", 0.5, False),
    ("s18", "leo", "The town went silent. Even the birds stopped singing.", 0.4, False),
    ("s19", "leo", "That's when I noticed Pip's cheeks... getting really, really big.", 0.25, False),
    ("s20", "leo", "He was holding in the loudest catchphrase of his life.", 0.3, False),
    ("s21", "pip", "Leo... cover your ears.", 0.45, False),
    ("s22", "pip", "That's... a... honker!", 0.5, True),
    ("s23", "leo", "The cloud cracked. And every honk it ever swallowed came out at once.", 0.3, False),
    ("s24", "leo", "It rained honks for an hour. And Victor fell... straight into the fountain.", 0.4, False),
    ("s25", "leo", "The whole town cheered...", 0.1, False),
    ("s26", "pip", "That's a honker!", 0.9, True),
    ("s27", "leo", "That night, Mom sat on my bed and said...", 0.2, False),
    ("s28", "mom", "Leo... there's something I never told you about your nose.", 0.0, False),
]
CHORUS_ID = "s26"


def main():
    t = LEAD_IN
    track = [np.zeros(int(LEAD_IN * SR), np.float32)]
    timeline = []
    for sid, spk, text, pause, catch in SEGMENTS:
        audio, al = g1.tts(spk, text)
        audio, cut = g1.trim(audio)
        audio = audio / (np.abs(audio).max() + 1e-9) * 0.9
        if sid == CHORUS_ID:
            mixd = audio.copy()
            for k, other in enumerate(g1.CHORUS + ["weatherman"]):
                a2, _ = g1.tts(other, text)
                a2, _ = g1.trim(a2)
                a2 = a2 / (np.abs(a2).max() + 1e-9) * 0.45
                off = int((0.03 + 0.025 * k) * SR)
                ln = min(len(mixd) - off, len(a2))
                if ln > 0:
                    mixd[off:off + ln] += a2[:ln]
            audio = mixd / (np.abs(mixd).max() + 1e-9) * 0.9
        words = [[w, round(t + s - cut, 3), round(t + e - cut, 3)] for w, s, e in g1.words_from(al)]
        dur = len(audio) / SR
        timeline.append(dict(id=sid, speaker=spk, text=text, start=round(t, 3), end=round(t + dur, 3), catch=catch,
                             words=words))
        track += [audio, np.zeros(int(pause * SR), np.float32)]
        t += dur + pause
        print(f"{sid:4} {spk:10} {t:6.2f}s  {text}")
    full = np.concatenate(track)
    with wave.open(os.path.join(HERE, "voice.wav"), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((np.clip(full, -1, 1) * 32767).astype(np.int16).tobytes())
    json.dump(dict(duration=round(t, 3), segments=timeline), open(os.path.join(HERE, "timeline.json"), "w"), indent=1)
    print("total", round(t, 2))


if __name__ == "__main__":
    main()
