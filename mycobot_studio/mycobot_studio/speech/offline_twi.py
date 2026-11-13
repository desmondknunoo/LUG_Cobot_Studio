"""Local Twi voices shared by the source and packaged Studio servers."""

import array
from importlib.util import find_spec
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import subprocess
import sys
import wave


VOICES = {
    "nano": "Nano-twi (Asante, offline)",
    "stable": "Stable Twi · twi-6 (offline)",
    "mms": "Meta MMS (offline)",
    "ghananlp": "GhanaNLP Khaya (online)",
}


class OfflineTwi:
    def __init__(self, voice_dirs):
        self.voice_dirs = tuple(Path(path) for path in voice_dirs)
        self._nano = None

    def _model_dir(self, name, required):
        for root in self.voice_dirs:
            candidate = root / "twi-candidates" / name
            if all((candidate / filename).is_file() for filename in required):
                return candidate
        return None

    def nano_dir(self):
        return self._model_dir("nano-twi", (
            "twi_ep045_steps4.onnx", "vocos-22khz-univ.onnx", "tokens.txt", "espeak-ng-data/phondata",
        ))

    def stable_dir(self):
        return self._model_dir("stable-twi-tts", ("model.onnx", "config.json", "tokens.txt", "voices.json"))

    def available(self):
        try:
            sherpa_compatible = version("sherpa-onnx").split(".", 1)[0] == "1"
        except PackageNotFoundError:
            sherpa_compatible = False
        return {
            "nano": bool(self.nano_dir() and sherpa_compatible and find_spec("sherpa_onnx")),
            "stable": bool(self.stable_dir() and find_spec("stable_twi_tts") and find_spec("ghana_g2p")),
        }

    def synthesize(self, engine, text, out):
        path = Path(out)
        partial = path.with_suffix(".partial.wav")
        try:
            if engine == "nano":
                self._synthesize_nano(text, partial)
            else:
                self._synthesize_stable(text, partial)
            with wave.open(str(partial), "rb") as audio:
                if not audio.getnframes():
                    raise RuntimeError("The Twi voice produced empty audio")
            partial.replace(path)
        finally:
            partial.unlink(missing_ok=True)

    def _synthesize_nano(self, text, out):
        model = self.nano_dir()
        if model is None:
            raise FileNotFoundError("Extract the nano-twi bundle into models/voices/twi-candidates")
        if self._nano is None:
            if not self.available()["nano"]:
                raise RuntimeError("Nano-twi needs sherpa-onnx>=1.12,<2 for its eSpeak phonemizer")
            import sherpa_onnx as sherpa

            matcha = sherpa.OfflineTtsMatchaModelConfig(
                acoustic_model=str(model / "twi_ep045_steps4.onnx"),
                vocoder=str(model / "vocos-22khz-univ.onnx"),
                tokens=str(model / "tokens.txt"),
                data_dir=str(model / "espeak-ng-data"),
            )
            runtime = sherpa.OfflineTtsModelConfig(matcha=matcha, num_threads=2, provider="cpu")
            self._nano = sherpa.OfflineTts(sherpa.OfflineTtsConfig(model=runtime))
        audio = self._nano.generate(text, sid=0, speed=1.0)
        pcm = array.array("h", (int(max(-1, min(1, sample)) * 32767) for sample in audio.samples))
        if sys.byteorder != "little":
            pcm.byteswap()
        with wave.open(str(out), "wb") as wav:
            wav.setparams((1, 2, audio.sample_rate, 0, "NONE", "not compressed"))
            wav.writeframes(pcm.tobytes())

    def _synthesize_stable(self, text, out):
        model = self.stable_dir()
        if model is None:
            raise FileNotFoundError("Stable Twi model files are missing from models/voices/twi-candidates")
        result = subprocess.run(
            [sys.executable, "-X", "utf8", "-c", "from stable_twi_tts.cli import _entry; _entry()",
             "--model", str(model), "--voice", "twi-6", "--text", text, "--out", str(out)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "Stable Twi synthesis failed")
