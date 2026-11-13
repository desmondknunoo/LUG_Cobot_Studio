"""Text to speech for myCobot Studio.

Engines
  piper     offline, open-weight ONNX voices (default: models/voices/en_US-lessac-medium.onnx). English.
  mms       offline Twi voice: Meta's MMS-TTS Akan model (models/voices/mms-tts-aka/model.onnx, from
            huggingface.co/onnx-community/mms-tts-aka-ONNX, licence CC BY-NC 4.0: non-commercial use).
            It speaks Twi text; English phrases are first turned into Twi with the editable word list
            `twi_phrases` in speech.json (or with GhanaNLP's translator when a key is saved).
  ghananlp  GhanaNLP's Khaya API (needs an API key from https://translation.ghananlp.org): translates the
            English phrase and speaks it in Twi (tw), Ewe (ee), Ga (gaa), Dagbani (dag), Hausa (ha), ...

The language setting picks the engine: "en" -> piper, "tw" -> mms (or ghananlp if `twi_engine` is
"ghananlp"), anything else -> ghananlp. Settings live in speech.json in the user data folder (app_paths.py).

Voices are looked up in the user folder's models/ (and models/voices/), then in the bundled
resources/voices/. Playback: winsound on Windows, afplay on macOS, paplay / aplay / ffplay on Linux.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.request
import wave

from mycobot_studio.speech.offline_twi import OfflineTwi, VOICES as TWI_VOICES

from mycobot_studio import app_paths

GHANA_LANGS = {"tw": "Twi", "ee": "Ewe", "gaa": "Ga", "dag": "Dagbani", "ha": "Hausa",
               "fat": "Fante", "ki": "Kikuyu", "yo": "Yoruba", "ee-gh": "Ewe"}


def _voice_dirs():
    models = app_paths.user_subdir("models")
    return [models / "voices", models, app_paths.BUNDLED_VOICES_DIR]


def _voice_path(voice):
    """<voice>.onnx for Piper: first match in the voice folders (default: the bundled one)."""
    for d in _voice_dirs():
        p = d / (voice + ".onnx")
        if p.exists():
            return str(p)
    return str(app_paths.BUNDLED_VOICES_DIR / (voice + ".onnx"))


def _mms_dir():
    for d in _voice_dirs():
        if (d / "mms-tts-aka" / "model.onnx").exists():
            return str(d / "mms-tts-aka")
    return str(app_paths.user_subdir("models") / "voices" / "mms-tts-aka")


def _cache_dir():
    return str(app_paths.user_subdir("speech_cache"))

# English -> Twi words used to announce picks offline. Edit them in speech.json ("twi_phrases");
# they are a starting point, please have a Twi speaker check them. Words mapped to "" are left out
# ("red cube" -> "kɔkɔɔ"). Whole phrases can be added too ("good morning": "maakye").
TWI_PHRASES = {
    "red": "kɔkɔɔ", "green": "ahabammono", "blue": "bruu", "cyan": "bruu", "yellow": "akokɔsrade",
    "white": "fitaa", "black": "tuntum",
    "triangle": "ahinasa", "square": "ahinanan", "rectangle": "ahinanan tenten", "circle": "kurukuruwa",
    "cube": "", "card": "", "the": "", "qr": "", "code": "", "number": "",
    "0": "hwee", "1": "baako", "2": "mmienu", "3": "mmiɛnsa", "4": "ɛnan", "5": "enum",
    "6": "nsia", "7": "nson", "8": "nwɔtwe", "9": "nkron", "10": "du",
    "one": "baako", "two": "mmienu", "three": "mmiɛnsa", "four": "ɛnan", "five": "enum",
    "hello": "akwaaba", "welcome": "akwaaba", "thank you": "medaase",
    # Not mapped on purpose: "no", "a", "yes" -- "no" and "a" are common Twi words ("fa no" = take it),
    # so mapping them would garble Twi typed straight into a 'say' block.
}

DEFAULTS = {"enabled": True, "announce_picks": True, "language": "en",
            "piper_voice": "en_US-lessac-medium", "ghananlp_key": "",
            "twi_engine": "mms", "twi_phrases": TWI_PHRASES,
            "ghananlp_translate_url": "https://translation-api.ghananlp.org/v1/translate",
            "ghananlp_tts_url": "https://translation-api.ghananlp.org/tts/v1/tts"}


class Speech:
    def __init__(self, log=print, config_path=None):
        self.log = log
        self.path = str(config_path or app_paths.user_file("speech.json", "speech.json"))
        self.cfg = dict(DEFAULTS)
        try:
            with open(self.path, encoding="utf-8") as f:
                self.cfg.update(json.load(f))
        except (OSError, ValueError):
            pass
        self._offline_twi = OfflineTwi([
            os.path.join(os.path.dirname(self.path), "models", "voices"),
            app_paths.BUNDLED_VOICES_DIR,
            app_paths.PACKAGE_DIR.parent / "models" / "voices",
        ])
        self._voice = None
        self._mms = None                 # (onnxruntime session, vocab) once loaded
        self._synth_lock = threading.Lock()
        self._lock = threading.Lock()
        # Everything said, so the GUI can show it as chat bubbles (Twi and the other languages are hard to
        # catch by ear alone). Each entry: n, t, lang, lang_name, text (what was asked), spoken (what was said).
        self.said = []
        self._said_seq = 0
        self._said_lock = threading.Lock()

    # ---------------------------------------------------------------- settings
    def save(self, new=None):
        if new:
            for k in DEFAULTS:
                if k in new:
                    self.cfg[k] = new[k]
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.cfg, f, indent=2)
        return self.status()

    def status(self):
        s = {k: v for k, v in self.cfg.items() if k != "ghananlp_key"}
        s["ghananlp_key_set"] = bool(self.cfg.get("ghananlp_key"))
        s["languages"] = {"en": "English (Piper, offline)", **{k: f"{v} (GhanaNLP)" for k, v in GHANA_LANGS.items()}}
        s["twi_voices"] = TWI_VOICES
        s["twi_voice_available"] = self._offline_twi.available()
        voice = TWI_VOICES.get(s["twi_engine"], TWI_VOICES["mms"])
        s["languages"]["tw"] = f"Twi ({voice})"
        s["mms_voice_installed"] = os.path.exists(os.path.join(_mms_dir(), "model.onnx"))
        return s

    @property
    def language(self):
        return self.cfg.get("language", "en")

    def set_language(self, lang):
        lang = (lang or "en").strip().lower()
        self.cfg["language"] = lang
        self.save()
        self.log(f"Speech language: {lang}")

    # ---------------------------------------------------------------- speaking
    def say(self, text, lang=None, wait=True):
        """Speak `text`. Returns the spoken text (translated for Ghanaian languages) or "" if nothing was said."""
        text = (text or "").strip()
        if not text or not self.cfg.get("enabled", True):
            return ""
        lang = (lang or self.language or "en").lower()
        engine = self.cfg.get("twi_engine", "mms")
        try:
            if lang == "en":
                wav = self._piper_wav(text)
                spoken = text
            elif lang == "tw" and engine in ("nano", "stable"):
                spoken = self.to_twi(text, offline=True)
                if not spoken.strip():
                    return ""
                wav = self._cache_name(f"tw_{engine}", spoken)
                with self._synth_lock:
                    if not os.path.isfile(wav):
                        self._offline_twi.synthesize(engine, spoken, wav)
            elif lang == "tw" and engine == "mms":
                spoken, wav = self._mms_wav(text)
            else:
                spoken, wav = self._ghananlp_wav(text, lang)
        except Exception as e:
            self.log(f"Speech failed ({lang}): {e}")
            # No voice, but the words can still be shown: that is the point of the chat panel.
            shown = self._text_only(text, lang)
            if shown:
                self._record(text, shown, lang, voice=False)
            return ""
        self._record(text, spoken, lang)       # before playing, so the words appear as the voice starts
        if wav:
            self._play(wav, wait)
        return spoken

    def _text_only(self, text, lang):
        """The words `say` would have spoken, without synthesising them ("" if even that is unavailable)."""
        try:
            if lang == "en":
                return text
            if lang == "tw" and self.cfg.get("twi_engine", "mms") in ("mms", "nano", "stable"):
                return self.to_twi(text, offline=self.cfg.get("twi_engine") in ("nano", "stable"))
            return self._ghananlp_translate(text, lang)
        except Exception:
            return ""

    def _record(self, text, spoken, lang, voice=True):
        names = {"en": "English", **GHANA_LANGS}
        with self._said_lock:
            self._said_seq += 1
            self.said.append({"n": self._said_seq, "t": time.strftime("%H:%M:%S"), "lang": lang,
                              "lang_name": names.get(lang, lang), "text": text, "spoken": spoken or text,
                              "voice": voice})
            del self.said[:-200]

    def said_since(self, since=0):
        """Lines spoken after sequence number `since` (oldest first)."""
        with self._said_lock:
            return [e for e in self.said if e["n"] > since]

    def _play(self, wav, wait):
        with self._lock:
            if sys.platform.startswith("win"):
                import winsound
                winsound.PlaySound(wav, winsound.SND_FILENAME | (0 if wait else winsound.SND_ASYNC))
                return
            cmd = _player_command(wav)
            if cmd is None:
                raise RuntimeError("no audio player found (install pulseaudio-utils, alsa-utils or ffmpeg)")
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if wait:
                proc.wait()

    @staticmethod
    def _cache_name(prefix, text):
        key = re.sub(r"[^a-z0-9]+", "_", text.lower())[:60]
        return os.path.join(_cache_dir(), f"{prefix}_{key}.wav")

    # ---------------------------------------------------------------- piper (offline)
    def _piper_wav(self, text):
        out = self._cache_name(self.cfg["piper_voice"], text)
        if os.path.exists(out):
            return out
        if self._voice is None:
            from piper import PiperVoice
            model = _voice_path(self.cfg["piper_voice"])
            if not os.path.exists(model):
                raise FileNotFoundError(f"Piper voice missing: {model} (run scripts/fetch_assets.py, or put "
                                        f"{self.cfg['piper_voice']}.onnx + .onnx.json in {app_paths.user_subdir('models')})")
            self._voice = PiperVoice.load(model)
        with wave.open(out, "wb") as w:
            self._voice.synthesize_wav(text, w)
        return out

    # ---------------------------------------------------------------- MMS Twi (offline)
    def to_twi(self, text, *, offline=False):
        """English -> Twi for announcements: a whole-phrase match, else word by word from `twi_phrases`.

        Words not in the list are kept as they are, so Twi typed into a 'say' block passes straight through.
        With a GhanaNLP key saved, the online translator is used instead (falls back to the list offline)."""
        if not offline and self.cfg.get("ghananlp_key"):
            try:
                return self._ghananlp_translate(text, "tw")
            except Exception as e:
                self.log(f"GhanaNLP translate failed, using the word list: {e}")
        table = {k.lower(): v for k, v in (self.cfg.get("twi_phrases") or {}).items()}
        phrase = text.strip().lower()
        if phrase in table:
            return table[phrase]
        if offline:
            return re.sub(r"[ \t]+", " ", re.sub(r"[\w'ʼ]+",
                          lambda match: table.get(match[0].lower(), match[0]), text)).strip()
        words = []
        for w in re.findall(r"[\w'ʼ]+|\d+", phrase):
            t = table.get(w, w)
            if t:
                words.append(t)
        return " ".join(words)

    def _mms_load(self):
        if self._mms is None:
            import onnxruntime
            mms_dir = _mms_dir()
            model = os.path.join(mms_dir, "model.onnx")
            if not os.path.exists(model):
                raise FileNotFoundError(f"MMS Twi voice missing: {model} (scripts/fetch_assets.py --twi, "
                                        "or download onnx-community/mms-tts-aka-ONNX into that folder)")
            with open(os.path.join(mms_dir, "vocab.json"), encoding="utf-8") as f:
                vocab = json.load(f)
            sess = onnxruntime.InferenceSession(model, providers=["CPUExecutionProvider"])
            self._mms = (sess, vocab)
            self.log("MMS Twi voice loaded")
        return self._mms

    @staticmethod
    def _mms_ids(text, vocab):
        """VitsTokenizer for mms-tts-aka: lowercase, drop tone marks, keep known characters, blanks (id 0) between."""
        text = unicodedata.normalize("NFD", text.lower())
        text = "".join(c for c in text if not unicodedata.combining(c))
        text = unicodedata.normalize("NFC", text).replace("Ɛ", "ɛ").replace("Ɔ", "ɔ")
        text = re.sub(r"\s+", " ", "".join(c for c in text if c in vocab)).strip()
        if not text:
            return []
        ids = [0]
        for c in text:
            ids += [vocab[c], 0]
        return ids

    def _mms_wav(self, text):
        twi = self.to_twi(text)
        if not twi.strip():
            raise RuntimeError(f"nothing to say in Twi for {text!r}")
        digest = hashlib.md5(twi.encode("utf-8")).hexdigest()[:8]
        out = self._cache_name(f"mms_tw_{digest}", twi)
        if twi != text:
            self.log(f"Twi: {text!r} -> {twi!r}")
        if os.path.exists(out):
            return twi, out
        import numpy as np
        with self._synth_lock:
            sess, vocab = self._mms_load()
            ids = self._mms_ids(twi, vocab)
            if not ids:
                raise RuntimeError(f"no Twi letters the voice knows in {twi!r}")
            arr = np.array([ids], dtype=np.int64)
            audio = sess.run(["waveform"], {"input_ids": arr, "attention_mask": np.ones_like(arr)})[0][0]
        pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2").tobytes()
        with wave.open(out, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(pcm)
        return twi, out

    # ---------------------------------------------------------------- GhanaNLP (online)
    def _ghananlp_translate(self, text, lang):
        key = self.cfg.get("ghananlp_key", "")
        if not key:
            raise RuntimeError("no GhanaNLP API key")
        headers = {"Content-Type": "application/json", "Cache-Control": "no-cache", "Ocp-Apim-Subscription-Key": key}
        body = json.dumps({"in": text, "lang": f"en-{lang}"}).encode("utf-8")
        req = urllib.request.Request(self.cfg["ghananlp_translate_url"], data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read().decode("utf-8", "replace")
        try:
            translated = json.loads(raw)
            if isinstance(translated, dict):
                translated = translated.get("translatedText") or translated.get("out") or raw
        except ValueError:
            translated = raw.strip().strip('"')
        return str(translated).strip()

    def _ghananlp_wav(self, text, lang):
        key = self.cfg.get("ghananlp_key", "")
        if not key:
            raise RuntimeError("no GhanaNLP API key: set it in the Speech panel (free key from translation.ghananlp.org)")
        headers = {"Content-Type": "application/json", "Cache-Control": "no-cache", "Ocp-Apim-Subscription-Key": key}
        # 1) English -> target language
        body = json.dumps({"in": text, "lang": f"en-{lang}"}).encode("utf-8")
        req = urllib.request.Request(self.cfg["ghananlp_translate_url"], data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read().decode("utf-8", "replace")
        try:
            translated = json.loads(raw)
            if isinstance(translated, dict):
                translated = translated.get("translatedText") or translated.get("out") or raw
        except ValueError:
            translated = raw.strip().strip('"')
        translated = str(translated).strip()
        self.log(f"GhanaNLP {lang}: {text!r} -> {translated!r}")
        # 2) speak it
        out = self._cache_name(f"ghananlp_{lang}", translated)
        if not os.path.exists(out):
            body = json.dumps({"text": translated, "language": lang}).encode("utf-8")
            req = urllib.request.Request(self.cfg["ghananlp_tts_url"], data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=30) as r:
                audio = r.read()
                ctype = r.headers.get("Content-Type", "")
            if audio[:4] == b"RIFF":
                with open(out, "wb") as f:
                    f.write(audio)
            else:
                # mp3 or other: convert with ffmpeg if present, else give up
                tmp = out[:-4] + (".mp3" if "mpeg" in ctype or audio[:3] == b"ID3" else ".bin")
                with open(tmp, "wb") as f:
                    f.write(audio)
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, out], check=True)
        return translated, out


def _player_command(wav):
    if sys.platform == "darwin":
        return ["afplay", wav]
    for player, args in (("paplay", []), ("aplay", ["-q"]), ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"])):
        if shutil.which(player):
            return [player, *args, wav]
    return None


def pick_phrase(label, mode):
    """What to say before picking something, e.g. 'red cube', 'triangle card', 'QR cube number 2'."""
    label = (label or "").strip()
    if mode == "color":
        return f"{label} cube"
    if mode == "shape":
        return f"{label} card"
    if mode == "qr":
        m = re.match(r"qr\s+(\d+)$", label)
        if m:
            return f"QR cube number {m.group(1)}"
        return "QR code " + label[3:].strip() if label.startswith("qr ") else label
    if mode == "image":
        return label
    return label
