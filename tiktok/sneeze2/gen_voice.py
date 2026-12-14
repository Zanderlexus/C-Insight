"""'In this town... Sneeze Swap' Episode 2 narration (multi-voice, ElevenLabs)."""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("g2", os.path.join(HERE, "..", "episode2", "gen_voice.py"))
g2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g2)

g2.g1.VOICES.update({"milo": "TX3LPaxmHKxFdv7VOQHJ", "bea": "FGY2WhTYpPnrIDTdsKH5", "duke": "pNInz6obpgDQGcFmaJgB"})
g2.g1.STYLE.update({"bea": 0.7, "duke": 0.55, "milo": 0.45})
g2.HERE = HERE
CATCH = "Bless you... wait, who are you?!"
g2.SEGMENTS = [
    ("s1", "milo", "In this town... if you sneeze, you swap bodies with the closest person.", 0.3, False),
    ("s2", "milo", "Last week, I sneezed for the first time in three years. Right next to Bea.", 0.3, False),
    ("s3", "milo", "So now I have pigtails... and she has my hoodie.", 0.35, False),
    ("s4", "bea", CATCH, 0.45, True),
    ("s5", "milo", "The only way back is to sneeze again. Together. At the exact same time.", 0.35, False),
    ("s6", "milo", "So we tried a feather.", 0.25, False),
    ("s7", "milo", "Bea laughed so hard she fell into the fountain. No sneeze.", 0.4, False),
    ("s8", "milo", "We tried the dustiest book in the library.", 0.25, False),
    ("s9", "milo", "The librarian sneezed instead... and swapped with a mop. Now the mop says shh.", 0.4, False),
    ("s10", "milo", "We sniffed every flower in Grandma's garden.", 0.25, False),
    ("s11", "milo", "A bee flew up my nose. Well... Bea's nose. It's complicated.", 0.5, False),
    ("s12", "milo", "Then we heard it. Clip. Clop. Clip. Clop.", 0.3, False),
    ("s13", "milo", "It was the goat. Duke Pepper was still stuck inside... and he was furious.", 0.3, False),
    ("s14", "duke", "Give me my body back... or nobody in this town gets theirs.", 0.4, False),
    ("s15", "milo", "He kicked over a giant barrel of pepper. Enough for the whole town.", 0.3, False),
    ("s16", "milo", "The wind picked it up... and blew it straight at us.", 0.3, False),
    ("s17", "milo", "Bea grabbed my hand. Well, her hand. And we ran right into the cloud.", 0.3, False),
    ("s18", "milo", "Three... two... one...", 0.2, False),
    ("s19", "milo", "Achoo. We sneezed at the exact same time.", 0.35, False),
    ("s20", "milo", "I was me again. Bea was Bea again. And the last of the pepper blew right into the goat's face.", 0.3, False),
    ("s21", "milo", "Duke sneezed... right next to a scarecrow. Now he can't move at all.", 0.4, False),
    ("s22", "bea", CATCH, 0.6, True),
    ("s23", "milo", "We walked home happy. Then Bea looked in the mirror...", 0.35, False),
    ("s24", "bea", "Milo... why do I have a mustache?", 0.0, False),
]
g2.CHORUS_ID = "none"

if __name__ == "__main__":
    g2.main()
