"""Generate the narration with ElevenLabs (key is injected by the environment proxy)."""
import base64, json, os, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
VOICE = "JBFqnCBsd6RMkjVDRZzb"  # George – warm storyteller
text = open(os.path.join(HERE, "story.txt")).read().strip()
body = {"text": text, "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3, "use_speaker_boost": True}}
req = urllib.request.Request(
    f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE}/with-timestamps?output_format=mp3_44100_128",
    data=json.dumps(body).encode(),
    headers={"Content-Type": "application/json", "xi-api-key": os.environ.get("ELEVENLABS_API_KEY", "proxy-injected")})
res = json.load(urllib.request.urlopen(req, timeout=300))
open(os.path.join(HERE, "voice.mp3"), "wb").write(base64.b64decode(res["audio_base64"]))
json.dump(res["alignment"], open(os.path.join(HERE, "alignment.json"), "w"))
print("ok", len(text), "chars")
