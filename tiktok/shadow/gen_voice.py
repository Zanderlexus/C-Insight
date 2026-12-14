"""'In this town... your shadow does whatever it wants' narration (multi-voice, ElevenLabs)."""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("g2", os.path.join(HERE, "..", "episode2", "gen_voice.py"))
g2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g2)

g2.g1.VOICES.update({"finn": "bIHbv24MWmeRgasZH58o",    # Will
                     "ziggy": "cgSgspJ2msm6clMCkdW9",   # Jessica
                     "noon": "nPczCjzI2devNBz1zQrb"})   # Brian
g2.g1.STYLE.update({"finn": 0.45, "ziggy": 0.7, "noon": 0.55})
g2.HERE = HERE
CATCH = "My shadow did it!"
g2.SEGMENTS = [
    ("s1", "finn", "In this town... your shadow does whatever it wants.", 0.3, False),
    ("s2", "finn", "Mine is kind of a menace.", 0.35, False),
    ("s3", "finn", "I'm Finn. This is my little sister, Ziggy. Whenever something breaks, she says...", 0.15, False),
    ("s4", "ziggy", CATCH, 0.4, True),
    ("s5", "finn", "And honestly? Usually it did.", 0.4, False),
    ("s6", "finn", "At breakfast, my shadow ate my pancakes. I was still holding the fork.", 0.35, False),
    ("s7", "finn", "At school, my shadow raised its hand... and got every answer wrong.", 0.35, False),
    ("s8", "finn", "At the pool, my shadow did a cannonball. I got soaked. I was standing on the grass.", 0.5, False),
    ("s9", "finn", "Then one afternoon... it got really bright.", 0.3, False),
    ("s10", "finn", "A giant spotlight rose over the town hall. And under it stood Professor Noon.", 0.3, False),
    ("s11", "noon", "From now on... it is always noon. No more shadows.", 0.4, False),
    ("s12", "finn", "The light was so strong, every shadow in town shrank to nothing.", 0.3, False),
    ("s13", "finn", "No shade. No shadow puppets. Grandpa's dog wouldn't even come outside.", 0.35, False),
    ("s14", "finn", "And my shadow? Gone.", 0.4, False),
    ("s15", "finn", "Turns out... I kind of missed the menace.", 0.4, False),
    ("s16", "finn", "So Ziggy and I climbed the town hall with the biggest umbrella we could find.", 0.3, False),
    ("s17", "finn", "We opened it right in front of the spotlight.", 0.3, False),
    ("s18", "finn", "For one second... there was a shadow. A huge one.", 0.3, False),
    ("s19", "finn", "And every shadow in town jumped into it at once.", 0.3, False),
    ("s20", "finn", "Together, they pushed the spotlight right off the roof. Professor Noon ran home in the dark.", 0.45, False),
    ("s21", "ziggy", CATCH, 0.6, True),
    ("s22", "finn", "That night, my shadow was back. It even tucked me in.", 0.4, False),
    ("s23", "finn", "Then I turned off the light... and my shadow was still on the wall. Waving.", 0.0, False),
]
g2.CHORUS_ID = "none"

if __name__ == "__main__":
    g2.main()
