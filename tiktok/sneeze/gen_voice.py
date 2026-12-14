"""'In this town... Sneeze Swap' narration (multi-voice, ElevenLabs). Reuses the Episode 1 voice tools."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "episode2"))
sys.path.insert(0, os.path.join(HERE, "..", "episode1"))
import gen_voice as g1  # noqa: E402  (episode1 tools; episode2's file shares the name, so load explicitly)
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("g2", os.path.join(HERE, "..", "episode2", "gen_voice.py"))
g2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g2)

g2.g1.VOICES.update({"milo": "TX3LPaxmHKxFdv7VOQHJ",   # Liam
                     "bea": "FGY2WhTYpPnrIDTdsKH5",    # Laura – quirky
                     "duke": "pNInz6obpgDQGcFmaJgB",   # Adam – dominant
                     "mayor": "pqHfZKP75CvOlQylNhV4"}) # Bill
g2.g1.STYLE.update({"bea": 0.7, "duke": 0.55, "milo": 0.45})
g2.g1.CHORUS[:] = ["milo", "mom", "mayor", "teacher"]
g2.HERE = HERE
CATCH = "Bless you... wait, who are you?!"
g2.SEGMENTS = [
    ("s1", "milo", "In this town... if you sneeze, you swap bodies with the closest person.", 0.3, False),
    ("s2", "milo", "Yeah. It's a problem.", 0.35, False),
    ("s3", "milo", "I'm Milo. I haven't sneezed in three years.", 0.3, False),
    ("s4", "milo", "This is my best friend, Bea. Every time someone swaps, she yells...", 0.15, False),
    ("s5", "bea", CATCH, 0.45, True),
    ("s6", "milo", "On Monday, the mailman sneezed next to a baby.", 0.3, False),
    ("s7", "milo", "Now the baby delivers the mail. And the mailman cries for milk.", 0.3, False),
    ("s8", "bea", CATCH, 0.4, True),
    ("s9", "milo", "On Tuesday, my teacher sneezed next to a cat.", 0.3, False),
    ("s10", "milo", "She spent the whole math class knocking pencils off the desk.", 0.4, False),
    ("s11", "milo", "On Wednesday, Grandpa sneezed at his own birthday party.", 0.3, False),
    ("s12", "milo", "Now Grandma has a beard. And Grandpa has a really nice purse.", 0.3, False),
    ("s13", "bea", CATCH, 0.6, True),
    ("s14", "milo", "Then a giant black truck rolled into town. It said pepper on the side.", 0.3, False),
    ("s15", "milo", "Out stepped Duke Pepper. He had a pepper cannon... and a very bad plan.", 0.3, False),
    ("s16", "duke", "Everybody sneeze... and give me your mayor.", 0.4, False),
    ("s17", "milo", "He fired. The whole square sneezed at once.", 0.4, False),
    ("s18", "milo", "When the dust cleared... the mayor was smiling Duke's crooked smile.", 0.3, False),
    ("s19", "milo", "And the real mayor was stuck in Duke's body. In handcuffs.", 0.45, False),
    ("s20", "milo", "I had one chance. I grabbed the pepper cannon... and turned it around.", 0.3, False),
    ("s21", "milo", "Bea pushed the real mayor right next to him.", 0.25, False),
    ("s22", "milo", "Achoo. They swapped back. And Duke sneezed again... right next to a goat.", 0.4, False),
    ("s23", "bea", CATCH, 0.7, True),
    ("s24", "milo", "Everybody cheered. Then my nose started to tickle.", 0.4, False),
    ("s25", "milo", "And for the first time in three years... I sneezed.", 0.0, False),
]
g2.CHORUS_ID = "none"

if __name__ == "__main__":
    g2.main()
