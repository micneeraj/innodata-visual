"""Generate every voice-over line with edge-tts and record durations to submission/build/v2/audio/durations.json."""
import asyncio, json, pathlib, subprocess, sys
import edge_tts
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from v2_script import ACTS
OUT = pathlib.Path(__file__).resolve().parent / "build/v2/audio"
OUT.mkdir(parents=True, exist_ok=True)
VOICE, RATE = "en-US-JennyNeural", "-5%"

async def make(key, text):
    path = OUT / f"{key}.mp3"
    await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(path))
    return path

def dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout)

async def main():
    durations = {}
    for act, lines in ACTS.items():
        for i, text in enumerate(lines):
            key = f"{act}_{i}"
            p = await make(key, text)
            durations[key] = round(dur(p), 2)
    (OUT / "durations.json").write_text(json.dumps(durations, indent=2), encoding="utf-8")
    return durations

if __name__ == "__main__":
    d = asyncio.run(main())
    for k, v in d.items():
        print(k, v)
    print("total narration", round(sum(d.values()), 2))
