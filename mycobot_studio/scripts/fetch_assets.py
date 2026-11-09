"""Download the large optional assets that are not kept in the repository.

    python scripts/fetch_assets.py                 # Piper English voice (bundled into the installers)
    python scripts/fetch_assets.py --twi           # also the offline Twi voice (MMS, CC BY-NC 4.0)
    python scripts/fetch_assets.py --twi --source  # into models/voices/, for running `py -3.13 server.py`

Files land in mycobot_studio/resources/voices/, where the build picks them up, or with --source in
models/voices/, where server.py (speech.py) looks for them. Licences:
  en_US-lessac-medium  Piper voice, see its MODEL_CARD on huggingface.co/rhasspy/piper-voices
  mms-tts-aka          Meta MMS-TTS Akan, CC BY-NC 4.0 (non-commercial only: do not put it in a sold product)
YOLOv5 weights are not fetched (AGPL-3.0): put yolov5s.onnx + coco.names in the user models folder yourself.
"""
import argparse
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VOICES = ROOT / "mycobot_studio" / "resources" / "voices"

PIPER_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/"
PIPER_FILES = ["en_US-lessac-medium.onnx", "en_US-lessac-medium.onnx.json"]
MMS_BASE = "https://huggingface.co/onnx-community/mms-tts-aka-ONNX/resolve/main/"
MMS_FILES = {"onnx/model.onnx": "model.onnx", "config.json": "config.json", "vocab.json": "vocab.json",
             "tokenizer_config.json": "tokenizer_config.json", "special_tokens_map.json": "special_tokens_map.json",
             "added_tokens.json": "added_tokens.json"}


def fetch(url, dest):
    if dest.exists() and dest.stat().st_size > 0:
        print("have", dest.relative_to(ROOT))
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    print("get ", url)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    tmp.replace(dest)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--twi", action="store_true", help="also fetch the MMS Twi voice (non-commercial licence)")
    ap.add_argument("--source", action="store_true", help="save into models/voices/ for running server.py from source")
    args = ap.parse_args()
    voices = ROOT / "models" / "voices" if args.source else VOICES
    for name in PIPER_FILES:
        fetch(PIPER_BASE + name, voices / name)
    if args.twi:
        for src, name in MMS_FILES.items():
            try:
                fetch(MMS_BASE + src, voices / "mms-tts-aka" / name)
            except Exception as e:
                print(f"skip {src}: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
