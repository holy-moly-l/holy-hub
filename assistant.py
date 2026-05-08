import asyncio
import datetime as dt
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import tempfile
import time
import webbrowser
import winsound
from urllib import error, request

import pyttsx3
import sounddevice as sd
from vosk import KaldiRecognizer, Model

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SAMPLE_RATE = 16000
BLOCK_SIZE = 4000
MODEL_ENV = "VOSK_MODEL_PATH"
WAKE_WORD = "пятница"
WAKE_WORD_ALIASES = (
    "пятница",
    "пятницу",
    "пятницы",
    "пятнице",
    "пятницей",
    "петница",
    "петницу",
    "пятниса",
    "петниса",
    "пясница",
    "песница",
    "пятнича",
    "петнича",
    "пятлица",
    "петлица",
)
OPENAI_API_KEY_ENV = "OPENAI_API_KEY"
OPENAI_MODEL_ENV = "OPENAI_MODEL"
OPENAI_BASE_URL_ENV = "OPENAI_BASE_URL"
OLLAMA_BASE_URL_ENV = "OLLAMA_BASE_URL"
OLLAMA_MODEL_ENV = "OLLAMA_MODEL"
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_AI_PROVIDER = "openai"
DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_OLLAMA_MODEL = "llama3.2:3b"
DEFAULT_TTS_RATE = 150
DEFAULT_TTS_VOLUME = 0.92
SPECIAL_TTS_OPTIONS = (
    ("Edge TTS - Svetlana Neural", "edge-tts:ru-RU-SvetlanaNeural"),
    ("Edge TTS - Dmitry Neural", "edge-tts:ru-RU-DmitryNeural"),
    ("Silero TTS - baya", "silero:baya"),
    ("Silero TTS - xenia", "silero:xenia"),
    ("Piper - русский голос", "piper:ru"),
)
AI_PROVIDERS = ("openai", "ollama")
MAX_SHELL_OUTPUT_CHARS = 1200
MAX_FILE_READ_BYTES = 120_000
MAX_FILE_CONTEXT_CHARS = 18_000
MAX_FILE_PREVIEW_CHARS = 1200
MAX_FILE_SEARCH_RESULTS = 6
MAX_FILE_SCAN_ITEMS = 12_000
MAX_WIDE_FILE_SCAN_ITEMS = 60_000
MAX_FILE_SEARCH_SECONDS = 4
MAX_WIDE_FILE_SEARCH_SECONDS = 10
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(os.path.dirname(__file__), "assistant_settings.json")
DEFAULT_MODEL_DIRS = [
    os.path.join("models", "vosk-model-small-ru-0.22"),
    os.path.join("models", "vosk-model-ru-0.42"),
]
IGNORED_SEARCH_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".mypy_cache",
    ".pytest_cache",
    ".sixth",
    ".venv",
    "$recycle.bin",
    "recovery",
    "system volume information",
    "windows",
    "__pycache__",
    "models",
    "node_modules",
}
TEXT_FILE_EXTENSIONS = {
    ".bat",
    ".cfg",
    ".cmd",
    ".conf",
    ".css",
    ".csv",
    ".env",
    ".html",
    ".ini",
    ".js",
    ".json",
    ".log",
    ".md",
    ".ps1",
    ".py",
    ".rtf",
    ".toml",
    ".ts",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}
EXECUTABLE_FILE_EXTENSIONS = {".exe", ".lnk", ".bat", ".cmd", ".ps1", ".url"}
APP_ALIASES = {
    "дота": {
        "queries": (
            r"common\dota 2 beta\game\bin\win64\dota2.exe",
            r"common\dota 2 beta\game\bin\win32\dota2.exe",
            "dota2.exe",
            "dota 2.exe",
            "dota 2",
            "dota2",
            "dota",
        ),
        "fallback_uri": "steam://rungameid/570",
        "display": "Dota 2",
    },
    "доту": {
        "queries": (
            r"common\dota 2 beta\game\bin\win64\dota2.exe",
            r"common\dota 2 beta\game\bin\win32\dota2.exe",
            "dota2.exe",
            "dota 2.exe",
            "dota 2",
            "dota2",
            "dota",
        ),
        "fallback_uri": "steam://rungameid/570",
        "display": "Dota 2",
    },
    "дотку": {
        "queries": (
            r"common\dota 2 beta\game\bin\win64\dota2.exe",
            r"common\dota 2 beta\game\bin\win32\dota2.exe",
            "dota2.exe",
            "dota 2.exe",
            "dota 2",
            "dota2",
            "dota",
        ),
        "fallback_uri": "steam://rungameid/570",
        "display": "Dota 2",
    },
    "dota": {
        "queries": (
            r"common\dota 2 beta\game\bin\win64\dota2.exe",
            r"common\dota 2 beta\game\bin\win32\dota2.exe",
            "dota2.exe",
            "dota 2.exe",
            "dota 2",
            "dota2",
            "dota",
        ),
        "fallback_uri": "steam://rungameid/570",
        "display": "Dota 2",
    },
    "dota 2": {
        "queries": (
            r"common\dota 2 beta\game\bin\win64\dota2.exe",
            r"common\dota 2 beta\game\bin\win32\dota2.exe",
            "dota2.exe",
            "dota 2.exe",
            "dota 2",
            "dota2",
            "dota",
        ),
        "fallback_uri": "steam://rungameid/570",
        "display": "Dota 2",
    },
    "телеграм": {
        "queries": ("Telegram.exe", "Telegram Desktop", "telegram"),
        "protocol_uri": "tg://",
        "before_launch": ("TgWsProxy_windows.exe", "TgWsProxy_windows", "TgWsProxy"),
        "before_display": "TgWsProxy_windows",
        "display": "Telegram",
    },
    "телеграмм": {
        "queries": ("Telegram.exe", "Telegram Desktop", "telegram"),
        "protocol_uri": "tg://",
        "before_launch": ("TgWsProxy_windows.exe", "TgWsProxy_windows", "TgWsProxy"),
        "before_display": "TgWsProxy_windows",
        "display": "Telegram",
    },
    "телеграмма": {
        "queries": ("Telegram.exe", "Telegram Desktop", "telegram"),
        "protocol_uri": "tg://",
        "before_launch": ("TgWsProxy_windows.exe", "TgWsProxy_windows", "TgWsProxy"),
        "before_display": "TgWsProxy_windows",
        "display": "Telegram",
    },
    "тг": {
        "queries": ("Telegram.exe", "Telegram Desktop", "telegram"),
        "protocol_uri": "tg://",
        "before_launch": ("TgWsProxy_windows.exe", "TgWsProxy_windows", "TgWsProxy"),
        "before_display": "TgWsProxy_windows",
        "display": "Telegram",
    },
    "телега": {
        "queries": ("Telegram.exe", "Telegram Desktop", "telegram"),
        "protocol_uri": "tg://",
        "before_launch": ("TgWsProxy_windows.exe", "TgWsProxy_windows", "TgWsProxy"),
        "before_display": "TgWsProxy_windows",
        "display": "Telegram",
    },
    "телегу": {
        "queries": ("Telegram.exe", "Telegram Desktop", "telegram"),
        "protocol_uri": "tg://",
        "before_launch": ("TgWsProxy_windows.exe", "TgWsProxy_windows", "TgWsProxy"),
        "before_display": "TgWsProxy_windows",
        "display": "Telegram",
    },
    "telegram": {
        "queries": ("Telegram.exe", "Telegram Desktop", "telegram"),
        "protocol_uri": "tg://",
        "before_launch": ("TgWsProxy_windows.exe", "TgWsProxy_windows", "TgWsProxy"),
        "before_display": "TgWsProxy_windows",
        "display": "Telegram",
    },
    "тереграм": {
        "queries": ("Telegram.exe", "Telegram Desktop", "telegram"),
        "protocol_uri": "tg://",
        "before_launch": ("TgWsProxy_windows.exe", "TgWsProxy_windows", "TgWsProxy"),
        "before_display": "TgWsProxy_windows",
        "display": "Telegram",
    },
    "тереграмм": {
        "queries": ("Telegram.exe", "Telegram Desktop", "telegram"),
        "protocol_uri": "tg://",
        "before_launch": ("TgWsProxy_windows.exe", "TgWsProxy_windows", "TgWsProxy"),
        "before_display": "TgWsProxy_windows",
        "display": "Telegram",
    },
    "тереграмма": {
        "queries": ("Telegram.exe", "Telegram Desktop", "telegram"),
        "protocol_uri": "tg://",
        "before_launch": ("TgWsProxy_windows.exe", "TgWsProxy_windows", "TgWsProxy"),
        "before_display": "TgWsProxy_windows",
        "display": "Telegram",
    },
    "дискорд": {
        "queries": ("Discord.exe", "Discord", "discord"),
        "protocol_uri": "discord://-/channels/@me",
        "display": "Discord",
    },
    "дискорда": {
        "queries": ("Discord.exe", "Discord", "discord"),
        "protocol_uri": "discord://-/channels/@me",
        "display": "Discord",
    },
    "дискомфорт": {
        "queries": ("Discord.exe", "Discord", "discord"),
        "protocol_uri": "discord://-/channels/@me",
        "display": "Discord",
    },
    "дискомфорта": {
        "queries": ("Discord.exe", "Discord", "discord"),
        "protocol_uri": "discord://-/channels/@me",
        "display": "Discord",
    },
    "дискомфорд": {
        "queries": ("Discord.exe", "Discord", "discord"),
        "protocol_uri": "discord://-/channels/@me",
        "display": "Discord",
    },
    "discord": {
        "queries": ("Discord.exe", "Discord", "discord"),
        "protocol_uri": "discord://-/channels/@me",
        "display": "Discord",
    },
}

TELEGRAM_ALIAS_KEYS = (
    "телеграм",
    "телеграмм",
    "телеграмма",
    "тг",
    "телега",
    "телегу",
    "telegram",
    "тереграм",
    "тереграмм",
    "тереграмма",
)
TELEGRAM_DESKTOP_QUERIES = (
    r"%AppData%\Telegram Desktop\Telegram.exe",
    r"%UserProfile%\Desktop\Telegram.lnk",
    r"Telegram Desktop\Telegram.exe",
    "Telegram.lnk",
    "Telegram.exe",
)
for telegram_key in TELEGRAM_ALIAS_KEYS:
    APP_ALIASES[telegram_key]["queries"] = TELEGRAM_DESKTOP_QUERIES
    APP_ALIASES[telegram_key]["protocol_uri"] = ""
SAFE_SHELL_PREFIXES = (
    "dir",
    "echo",
    "whoami",
    "hostname",
    "ipconfig",
    "tasklist",
    "systeminfo",
    "ver",
    "date /t",
    "time /t",
    "get-childitem",
    "get-date",
    "get-location",
)


def find_model_path() -> str | None:
    env_path = os.getenv(MODEL_ENV)
    if env_path and os.path.isdir(env_path):
        return env_path

    for candidate in DEFAULT_MODEL_DIRS:
        if os.path.isdir(candidate):
            return candidate

    return None


def load_local_env() -> None:
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if not os.path.isfile(env_path):
        return

    try:
        with open(env_path, "r", encoding="utf-8") as env_file:
            for raw_line in env_file:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except OSError:
        pass


def read_settings() -> dict:
    if not os.path.isfile(SETTINGS_FILE):
        return {}
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as settings_file:
            data = json.load(settings_file)
        if isinstance(data, dict):
            return data
    except (OSError, json.JSONDecodeError):
        return {}
    return {}


def write_settings(data: dict) -> None:
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as settings_file:
            json.dump(data, settings_file, ensure_ascii=False, indent=2)
    except OSError:
        pass


class VoiceAssistant:
    _piper_voice_cache: dict[str, object] = {}
    _silero_model_cache: dict[str, object] = {}

    def __init__(self, on_say=None) -> None:
        self.on_say = on_say
        self.tts = pyttsx3.init()
        self.tts_voice_id = ""
        self.tts_rate = DEFAULT_TTS_RATE
        self.tts_volume = DEFAULT_TTS_VOLUME
        self.mute_tts = False
        self._tts_queue: queue.Queue[str] = queue.Queue()
        self._tts_thread = threading.Thread(target=self._tts_worker, daemon=True)
        self.configure_tts()
        self._tts_thread.start()

    def configure_tts(self) -> None:
        settings = read_settings()
        voice_id = str(settings.get("tts_voice_id", "")).strip()
        if not voice_id:
            voice_id = self.default_voice_id()

        if voice_id:
            try:
                self.tts.setProperty("voice", voice_id)
            except Exception:
                pass
        self.tts_voice_id = voice_id

        self.tts_rate = self.clamp_int(settings.get("tts_rate", DEFAULT_TTS_RATE), 120, 190)
        self.tts_volume = self.clamp_float(settings.get("tts_volume", DEFAULT_TTS_VOLUME), 0.2, 1.0)
        self.tts.setProperty("rate", self.tts_rate)
        self.tts.setProperty("volume", self.tts_volume)

    def default_voice_id(self) -> str:
        for voice in self.tts.getProperty("voices"):
            desc = f"{voice.id} {voice.name}".lower()
            if "ru" in desc or "russian" in desc:
                return str(voice.id)
        voices = self.tts.getProperty("voices")
        return str(voices[0].id) if voices else ""

    @staticmethod
    def clamp_int(value, minimum: int, maximum: int) -> int:  # type: ignore[no-untyped-def]
        try:
            number = int(value)
        except (TypeError, ValueError):
            number = DEFAULT_TTS_RATE
        return max(minimum, min(maximum, number))

    @staticmethod
    def clamp_float(value, minimum: float, maximum: float) -> float:  # type: ignore[no-untyped-def]
        try:
            number = float(value)
        except (TypeError, ValueError):
            number = DEFAULT_TTS_VOLUME
        return max(minimum, min(maximum, number))

    def get_voice_options(self) -> list[tuple[str, str]]:
        options: list[tuple[str, str]] = list(SPECIAL_TTS_OPTIONS)
        for index, voice in enumerate(self.tts.getProperty("voices")):
            name = str(getattr(voice, "name", f"Голос {index + 1}"))
            voice_id = str(getattr(voice, "id", ""))
            if voice_id:
                options.append((f"System - {name}", voice_id))
        return options

    def get_tts_settings(self) -> dict:
        settings = read_settings()
        return {
            "tts_voice_id": str(settings.get("tts_voice_id", self.default_voice_id())),
            "tts_rate": self.clamp_int(settings.get("tts_rate", DEFAULT_TTS_RATE), 120, 190),
            "tts_volume": self.clamp_float(settings.get("tts_volume", DEFAULT_TTS_VOLUME), 0.2, 1.0),
        }

    def update_tts_settings(self, voice_id: str, rate: int, volume: float, persist: bool = True) -> None:
        if voice_id:
            try:
                self.tts.setProperty("voice", voice_id)
            except Exception:
                pass
        self.tts_voice_id = voice_id
        safe_rate = self.clamp_int(rate, 120, 190)
        safe_volume = self.clamp_float(volume, 0.2, 1.0)
        self.tts_rate = safe_rate
        self.tts_volume = safe_volume
        self.tts.setProperty("rate", safe_rate)
        self.tts.setProperty("volume", safe_volume)
        if persist:
            settings = read_settings()
            settings["tts_voice_id"] = voice_id
            settings["tts_rate"] = safe_rate
            settings["tts_volume"] = safe_volume
            write_settings(settings)

    def say(self, text: str) -> None:
        print(f"[Ассистент] {text}")
        if self.on_say:
            self.on_say(text)
        if not self.mute_tts:
            self._tts_queue.put(text)

    def _tts_worker(self) -> None:
        while True:
            text = self._tts_queue.get()
            try:
                if not self.speak_special_tts(text):
                    self.tts.say(text)
                    self.tts.runAndWait()
            except Exception:
                pass

    def speak_special_tts(self, text: str) -> bool:
        voice_id = str(getattr(self, "tts_voice_id", "") or "")
        if voice_id.startswith("edge-tts:"):
            return self.speak_edge_tts(text, voice_id.split(":", 1)[1])
        if voice_id.startswith("piper:"):
            return self.speak_piper_tts(text)
        if voice_id.startswith("silero:"):
            return self.speak_silero_tts(text, voice_id.split(":", 1)[1] or "baya")
        return False

    def special_tts_speed_factor(self) -> float:
        configured_rate = float(getattr(self, "tts_rate", DEFAULT_TTS_RATE) or DEFAULT_TTS_RATE)
        factor = (configured_rate / float(DEFAULT_TTS_RATE)) * 1.08
        return max(0.92, min(1.38, factor))

    def special_tts_volume_percent(self) -> str:
        configured_volume = float(getattr(self, "tts_volume", DEFAULT_TTS_VOLUME) or DEFAULT_TTS_VOLUME)
        delta = int(round((configured_volume - 1.0) * 100))
        return f"{delta:+d}%"

    def edge_tts_rate_percent(self) -> str:
        delta = int(round((self.special_tts_speed_factor() - 1.0) * 100))
        return f"{delta:+d}%"

    def retime_wav_file(self, path: str, speed_factor: float) -> str:
        if abs(speed_factor - 1.0) < 0.04:
            return path
        temp_path = ""
        try:
            import wave

            with wave.open(path, "rb") as source:
                params = source.getparams()
                frames = source.readframes(params.nframes)

            new_rate = max(8000, min(96000, int(params.framerate * speed_factor)))
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_path = temp_file.name
            with wave.open(temp_path, "wb") as destination:
                destination.setnchannels(params.nchannels)
                destination.setsampwidth(params.sampwidth)
                destination.setframerate(new_rate)
                destination.writeframes(frames)
            return temp_path
        except Exception:
            if temp_path:
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
            return path

    def play_wav_file(self, path: str, speed_factor: float = 1.0) -> bool:
        playback_path = self.retime_wav_file(path, speed_factor)
        try:
            winsound.PlaySound(playback_path, winsound.SND_FILENAME)
            return True
        except Exception:
            return False
        finally:
            if playback_path != path:
                try:
                    os.remove(playback_path)
                except OSError:
                    pass

    def speak_edge_tts(self, text: str, voice: str) -> bool:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as media:
            media_path = media.name
        try:
            import edge_tts  # type: ignore[import-not-found]

            async def synthesize() -> None:
                communicate = edge_tts.Communicate(
                    text=text,
                    voice=voice,
                    rate=self.edge_tts_rate_percent(),
                    volume=self.special_tts_volume_percent(),
                )
                await communicate.save(media_path)

            asyncio.run(synthesize())
            if not os.path.isfile(media_path) or os.path.getsize(media_path) <= 44:
                return False
            return self.play_wav_file(media_path)
        except Exception:
            return False
        finally:
            try:
                os.remove(media_path)
            except OSError:
                pass

    def find_piper_model(self) -> str:
        roots = [
            os.path.join(os.path.dirname(__file__), "models", "piper"),
            os.path.join(os.path.dirname(__file__), "tools", "piper"),
        ]
        for root in roots:
            if not os.path.isdir(root):
                continue
            for current_root, _dirs, files in os.walk(root):
                for name in files:
                    if name.lower().endswith(".onnx"):
                        return os.path.join(current_root, name)
        return ""

    def speak_piper_tts(self, text: str) -> bool:
        model_path = self.find_piper_model()
        if not model_path:
            return False
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as media:
            media_path = media.name
        try:
            import wave
            from piper.config import SynthesisConfig  # type: ignore[import-not-found]
            from piper import PiperVoice  # type: ignore[import-not-found]

            voice = self._piper_voice_cache.get(model_path)
            if voice is None:
                voice = PiperVoice.load(model_path)
                self._piper_voice_cache[model_path] = voice
            speed_factor = self.special_tts_speed_factor()
            synth_config = SynthesisConfig(
                length_scale=max(0.72, min(1.1, 1.0 / speed_factor)),
                volume=self.tts_volume,
            )
            with wave.open(media_path, "wb") as wav_file:
                voice.synthesize_wav(text, wav_file, syn_config=synth_config)

            if not os.path.isfile(media_path) or os.path.getsize(media_path) <= 44:
                return False
            return self.play_wav_file(media_path)
        except Exception:
            return False
        finally:
            try:
                os.remove(media_path)
            except OSError:
                pass

    def speak_silero_tts(self, text: str, speaker: str) -> bool:
        try:
            import torch  # type: ignore[import-not-found]
        except Exception:
            return False
        silero_repo = self.find_silero_repo()
        if not silero_repo:
            return False
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as media:
            media_path = media.name
        try:
            device = torch.device("cpu")
            model = self._silero_model_cache.get(silero_repo)
            if model is None:
                model, _example_text = torch.hub.load(
                    repo_or_dir=silero_repo,
                    model="silero_tts",
                    language="ru",
                    speaker="v4_ru",
                    source="local",
                    trust_repo=True,
                )
                self._silero_model_cache[silero_repo] = model
            model.to(device)
            model.save_wav(text=text, speaker=speaker, sample_rate=48000, audio_path=media_path)
            if not os.path.isfile(media_path) or os.path.getsize(media_path) <= 44:
                return False
            return self.play_wav_file(media_path, speed_factor=self.special_tts_speed_factor())
        except Exception:
            return False
        finally:
            try:
                os.remove(media_path)
            except OSError:
                pass

    def find_silero_repo(self) -> str:
        roots = [
            os.path.join(os.path.dirname(__file__), "models", "silero-models"),
            os.path.join(os.path.dirname(__file__), "tools", "silero-models"),
        ]
        for root in roots:
            if os.path.isdir(root):
                return root
        return ""


class AIAgent:
    def __init__(self) -> None:
        self.provider = DEFAULT_AI_PROVIDER
        self.api_key = ""
        self.model = DEFAULT_OPENAI_MODEL
        self.base_url = DEFAULT_OPENAI_BASE_URL
        self.ollama_model = DEFAULT_OLLAMA_MODEL
        self.ollama_base_url = DEFAULT_OLLAMA_BASE_URL
        self.reload_settings()

    @property
    def enabled(self) -> bool:
        if self.provider == "ollama":
            return True
        return bool(self.api_key)

    def reload_settings(self) -> None:
        settings = read_settings()
        provider = str(settings.get("ai_provider", DEFAULT_AI_PROVIDER)).strip().lower()
        if provider not in AI_PROVIDERS:
            provider = DEFAULT_AI_PROVIDER
        self.provider = provider

        self.api_key = (
            str(settings.get("openai_api_key", "")).strip()
            or os.getenv(OPENAI_API_KEY_ENV, "").strip()
        )
        self.model = (
            str(settings.get("openai_model", "")).strip()
            or os.getenv(OPENAI_MODEL_ENV, DEFAULT_OPENAI_MODEL).strip()
            or DEFAULT_OPENAI_MODEL
        )
        self.base_url = (
            str(settings.get("openai_base_url", "")).strip()
            or os.getenv(OPENAI_BASE_URL_ENV, DEFAULT_OPENAI_BASE_URL).strip()
            or DEFAULT_OPENAI_BASE_URL
        ).rstrip("/")
        self.ollama_model = (
            str(settings.get("ollama_model", "")).strip()
            or os.getenv(OLLAMA_MODEL_ENV, DEFAULT_OLLAMA_MODEL).strip()
            or DEFAULT_OLLAMA_MODEL
        )
        self.ollama_base_url = (
            str(settings.get("ollama_base_url", "")).strip()
            or os.getenv(OLLAMA_BASE_URL_ENV, DEFAULT_OLLAMA_BASE_URL).strip()
            or DEFAULT_OLLAMA_BASE_URL
        ).rstrip("/")

    def update_settings(
        self,
        provider: str,
        api_key: str,
        model: str,
        base_url: str,
        ollama_model: str,
        ollama_base_url: str,
    ) -> None:
        settings = read_settings()
        chosen_provider = provider.strip().lower()
        if chosen_provider not in AI_PROVIDERS:
            chosen_provider = DEFAULT_AI_PROVIDER
        settings["ai_provider"] = chosen_provider
        settings["openai_api_key"] = api_key.strip()
        settings["openai_model"] = model.strip() or DEFAULT_OPENAI_MODEL
        settings["openai_base_url"] = (base_url.strip() or DEFAULT_OPENAI_BASE_URL).rstrip("/")
        settings["ollama_model"] = ollama_model.strip() or DEFAULT_OLLAMA_MODEL
        settings["ollama_base_url"] = (ollama_base_url.strip() or DEFAULT_OLLAMA_BASE_URL).rstrip("/")
        write_settings(settings)
        self.reload_settings()

    def get_settings(self) -> dict:
        settings = read_settings()
        return {
            "ai_provider": str(settings.get("ai_provider", self.provider)),
            "openai_api_key": str(settings.get("openai_api_key", self.api_key)),
            "openai_model": str(settings.get("openai_model", self.model)),
            "openai_base_url": str(settings.get("openai_base_url", self.base_url)),
            "ollama_model": str(settings.get("ollama_model", self.ollama_model)),
            "ollama_base_url": str(settings.get("ollama_base_url", self.ollama_base_url)),
        }

    def answer(self, user_text: str) -> str:
        messages = [
            {"role": "system", "content": self._system_prompt()},
            {"role": "user", "content": user_text},
        ]
        return self._answer_messages(messages)

    def answer_about_file(self, user_text: str, file_path: str, content: str, truncated: bool) -> str:
        suffix = "\n\nВажно: файл был длинным, ниже дана только первая часть." if truncated else ""
        visible_content = content[:MAX_FILE_CONTEXT_CHARS]
        if len(content) > MAX_FILE_CONTEXT_CHARS:
            suffix = "\n\nВажно: файл был длинным, ниже дана только первая часть."
        messages = [
            {
                "role": "system",
                "content": (
                    f"{self._system_prompt()} "
                    "Ты можешь анализировать только то содержимое файла, которое передано в сообщении. "
                    "Не выдумывай строки и факты, которых нет в файле. "
                    "Если пользователь просит прочитать файл, дай краткое резюме и назови ключевые места."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Запрос пользователя: {user_text}\n"
                    f"Файл: {file_path}{suffix}\n\n"
                    "Содержимое файла:\n"
                    "```text\n"
                    f"{visible_content}\n"
                    "```"
                ),
            },
        ]
        return self._answer_messages(messages, temperature=0.2)

    def _system_prompt(self) -> str:
        return (
            "Ты голосовой помощник 'holy assistant: Пятница'. "
            "Отвечай на русском, коротко и по делу, максимум 3-4 предложения."
        )

    def _answer_messages(self, messages: list[dict[str, str]], temperature: float = 0.4) -> str:
        if self.provider == "ollama":
            return self._answer_ollama_messages(messages, temperature)

        return self._answer_openai_messages(messages, temperature)

    def _answer_openai_messages(self, messages: list[dict[str, str]], temperature: float) -> str:
        if not self.enabled:
            return (
                "OpenAI ключ не задан. В настройках выберите Ollama (бесплатно) "
                "или укажите OpenAI API ключ."
            )

        payload = {
            "model": self.model,
            "temperature": temperature,
            "messages": messages,
        }

        req = request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with request.urlopen(req, timeout=20) as response:
                data = json.loads(response.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"].strip()
            return content or "Не получил текст ответа от ИИ."
        except error.HTTPError as exc:
            try:
                details = exc.read().decode("utf-8", errors="ignore")
            except Exception:
                details = ""
            return f"Ошибка ИИ API: HTTP {exc.code}. {details[:220]}".strip()
        except Exception as exc:  # pylint: disable=broad-except
            return f"Ошибка при обращении к ИИ: {exc}"

    def _answer_ollama_messages(self, messages: list[dict[str, str]], temperature: float) -> str:
        payload = {
            "model": self.ollama_model,
            "stream": False,
            "messages": messages,
            "options": {"temperature": temperature},
        }
        req = request.Request(
            f"{self.ollama_base_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=45) as response:
                data = json.loads(response.read().decode("utf-8"))
            content = data.get("message", {}).get("content", "").strip()
            if content:
                return content
            return "Ollama не вернул текст ответа."
        except error.HTTPError as exc:
            try:
                details = exc.read().decode("utf-8", errors="ignore")
            except Exception:
                details = ""
            return f"Ollama HTTP {exc.code}: {details[:220]}".strip()
        except Exception as exc:  # pylint: disable=broad-except
            return (
                "Не удалось обратиться к Ollama. "
                f"Проверьте, что Ollama запущен на {self.ollama_base_url}. Ошибка: {exc}"
            )


load_local_env()
AI_AGENT = AIAgent()


def capture_phrase(recognizer: KaldiRecognizer) -> str:
    audio_queue: queue.Queue[bytes] = queue.Queue()

    def callback(indata, frames, time, status):  # type: ignore[no-untyped-def]
        if status:
            print(f"[Audio] {status}", file=sys.stderr)
        audio_queue.put(bytes(indata))

    with sd.RawInputStream(
        samplerate=SAMPLE_RATE,
        blocksize=BLOCK_SIZE,
        dtype="int16",
        channels=1,
        callback=callback,
    ):
        while True:
            data = audio_queue.get()
            if recognizer.AcceptWaveform(data):
                result = json.loads(recognizer.Result())
                return result.get("text", "").strip()


def open_notepad() -> bool:
    try:
        subprocess.Popen(["notepad.exe"], shell=False)
        return True
    except OSError:
        return False


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


SPEECH_COMMAND_REPLACEMENTS = (
    ("ви пи эн", "впн"),
    ("ви пиен", "впн"),
    ("випи эн", "впн"),
    ("випиэн", "впн"),
    ("вепеэн", "впн"),
    ("в п н", "впн"),
    ("на калонки", "на колонки"),
    ("на калонке", "на колонке"),
    ("через калонки", "через колонки"),
    ("звук на калонки", "звук на колонки"),
    ("калонки", "колонки"),
    ("калонке", "колонке"),
    ("калонку", "колонку"),
    ("наусники", "наушники"),
    ("наусниках", "наушниках"),
    ("наусник", "наушник"),
    ("наушнек", "наушник"),
    ("гарнетур", "гарнитур"),
    ("мусыку", "музыку"),
    ("мусыка", "музыка"),
    ("мусику", "музыку"),
    ("мусика", "музыка"),
    ("музику", "музыку"),
    ("музика", "музыка"),
    ("гломкость", "громкость"),
    ("громкось", "громкость"),
    ("громкасть", "громкость"),
    ("гломче", "громче"),
    ("громси", "громче"),
    ("погломче", "погромче"),
    ("погромси", "погромче"),
    ("прибавь гломкость", "прибавь громкость"),
    ("дабавь громкость", "добавь громкость"),
    ("дабавь звук", "добавь звук"),
    ("убафь громкость", "убавь громкость"),
    ("убавь гломкость", "убавь громкость"),
    ("уменши громкость", "уменьши громкость"),
    ("увелись громкость", "увеличь громкость"),
    ("тисе", "тише"),
    ("тишеь", "тише"),
    ("патише", "потише"),
    ("потисе", "потише"),
    ("зделай тише", "сделай тише"),
    ("сделай тисе", "сделай тише"),
    ("лубим", "любим"),
    ("лубимые", "любимые"),
    ("любимие", "любимые"),
    ("изблан", "избран"),
    ("исбран", "избран"),
    ("лаик", "лайк"),
    ("лаикни", "лайкни"),
    ("лайг", "лайк"),
    ("нлавится", "нравится"),
    ("нлавитса", "нравится"),
    ("тлек", "трек"),
    ("тлека", "трека"),
    ("тлеки", "треки"),
    ("следусая", "следующая"),
    ("следушая", "следующая"),
    ("следущая", "следующая"),
    ("слядующая", "следующая"),
    ("следущий", "следующий"),
    ("следусий", "следующий"),
    ("следуший", "следующий"),
    ("следущии", "следующий"),
    ("назат", "назад"),
    ("плошлая", "прошлая"),
    ("плошлый", "прошлый"),
    ("пауза", "пауза"),
    ("пауса", "пауза"),
    ("поставь паусу", "поставь паузу"),
    ("продольжи", "продолжи"),
    ("продлжи", "продолжи"),
    ("вклюси", "включи"),
    ("вклющи", "включи"),
    ("включы", "включи"),
    ("выклюси", "выключи"),
    ("выклющи", "выключи"),
    ("выключы", "выключи"),
    ("запусти", "запусти"),
    ("запуски", "запусти"),
    ("влуби", "вруби"),
    ("влубы", "вруби"),
    ("вылуби", "выруби"),
    ("вырубы", "выруби"),
    ("плофиль", "профиль"),
    ("плофил", "профиль"),
    ("профил", "профиль"),
    ("лежим", "режим"),
    ("лезим", "режим"),
    ("режым", "режим"),
    ("лабочий", "рабочий"),
    ("лабочии", "рабочий"),
    ("лабочий профиль", "рабочий профиль"),
    ("лаботы", "работы"),
    ("лабота", "работа"),
    ("лаботу", "работу"),
    ("игла", "игра"),
    ("иглы", "игры"),
    ("иглу", "игру"),
    ("игловой", "игровой"),
    ("заплет", "запрет"),
    ("сапрет", "запрет"),
    ("заплед", "запрет"),
    ("активилуй", "активируй"),
    ("деактивилуй", "деактивируй"),
    ("атключи", "отключи"),
    ("отклюси", "отключи"),
    ("удали", "удали"),
    ("убели", "убери"),
    ("кателый час", "который час"),
    ("каторый час", "который час"),
    ("сколько влемени", "сколько времени"),
    ("влемя", "время"),
    ("блаузер", "браузер"),
    ("блаузэр", "браузер"),
    ("ютуп", "ютуб"),
    ("ютюб", "ютуб"),
    ("гугаль", "гугл"),
    ("гугол", "гугл"),
    ("блакнот", "блокнот"),
    ("найди", "найди"),
    ("поищи", "поищи"),
    ("загугли", "загугли"),
)


def normalize_speech_command(text: str) -> str:
    normalized = normalize(text).replace("ё", "е")
    padded = f" {normalized} "
    for source, target in SPEECH_COMMAND_REPLACEMENTS:
        padded = padded.replace(f" {source} ", f" {target} ")
    return normalize(padded)


def find_wake_word(text: str) -> str:
    normalized = normalize_speech_command(text)
    for alias in sorted(WAKE_WORD_ALIASES, key=len, reverse=True):
        if alias in normalized:
            return alias
    return ""


def contains_wake_word(text: str) -> bool:
    return bool(find_wake_word(text))


def extract_command_from_wake_phrase(text: str) -> str:
    normalized = normalize_speech_command(text)
    wake_word = find_wake_word(normalized)
    if not wake_word:
        return ""
    return normalize_speech_command(normalized.split(wake_word, 1)[1])


def extract_shell_command(text: str) -> str:
    normalized = normalize(text)
    prefixes = ("выполни команду ", "выполни в powershell ", "выполни ")
    for prefix in prefixes:
        if normalized.startswith(prefix):
            return normalized.removeprefix(prefix).strip()
    return ""


def is_safe_shell_command(command: str) -> bool:
    lowered = command.strip().lower()
    if not lowered:
        return False
    if any(token in lowered for token in [";", "&&", "||", "|", ">", "<", "`"]):
        return False
    return lowered.startswith(SAFE_SHELL_PREFIXES)


def run_shell_command(command: str) -> str:
    if not is_safe_shell_command(command):
        return (
            "Эту команду выполнять небезопасно. "
            "Разрешены только базовые команды: dir, whoami, ipconfig, tasklist, systeminfo, get-date и похожие."
        )

    try:
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=12,
            check=False,
            creationflags=CREATE_NO_WINDOW,
        )
    except Exception as exc:  # pylint: disable=broad-except
        return f"Ошибка выполнения команды: {exc}"

    output = (completed.stdout or "").strip()
    err = (completed.stderr or "").strip()
    merged = output if output else err
    if not merged:
        merged = "Команда выполнена, но без вывода."

    if len(merged) > MAX_SHELL_OUTPUT_CHARS:
        merged = merged[:MAX_SHELL_OUTPUT_CHARS] + "... (обрезано)"

    if completed.returncode != 0:
        return f"Команда завершилась с кодом {completed.returncode}: {merged}"
    return f"Готово. Результат: {merged}"


def add_existing_roots(candidates: list[str], roots: list[str], seen: set[str]) -> None:
    for candidate in candidates:
        if not candidate:
            continue
        path = os.path.abspath(os.path.expandvars(os.path.expanduser(candidate)))
        key = os.path.normcase(path)
        if os.path.isdir(path) and key not in seen:
            roots.append(path)
            seen.add(key)


def get_windows_drive_roots() -> list[str]:
    roots: list[str] = []
    for code in range(ord("A"), ord("Z") + 1):
        root = f"{chr(code)}:\\"
        if os.path.isdir(root):
            roots.append(root)
    return roots


def get_steam_library_roots() -> list[str]:
    candidates = [
        os.path.join(os.getenv("ProgramFiles(x86)", ""), "Steam"),
        os.path.join(os.getenv("ProgramFiles", ""), "Steam"),
        os.path.expandvars(r"%LocalAppData%\Steam"),
    ]
    roots: list[str] = []
    seen: set[str] = set()

    def add_library(path: str) -> None:
        steamapps = os.path.join(path, "steamapps")
        key = os.path.normcase(steamapps)
        if os.path.isdir(steamapps) and key not in seen:
            roots.append(steamapps)
            seen.add(key)

    for candidate in candidates:
        steam_root = os.path.abspath(candidate)
        add_library(steam_root)
        library_file = os.path.join(steam_root, "steamapps", "libraryfolders.vdf")
        if not os.path.isfile(library_file):
            continue
        try:
            with open(library_file, "r", encoding="utf-8", errors="ignore") as file:
                content = file.read()
        except OSError:
            continue
        for raw_path in re.findall(r'"path"\s+"([^"]+)"', content):
            add_library(raw_path.replace("\\\\", "\\"))

    return roots


def get_common_app_roots() -> list[str]:
    home = os.path.expanduser("~")
    candidates = [
        os.path.expandvars(r"%AppData%\Microsoft\Windows\Start Menu\Programs"),
        os.path.expandvars(r"%ProgramData%\Microsoft\Windows\Start Menu\Programs"),
        os.path.expandvars(r"%LocalAppData%\Programs"),
        os.path.join(home, "Desktop"),
        os.path.join(home, "AppData", "Roaming", "Microsoft", "Windows", "Start Menu", "Programs"),
    ]
    roots: list[str] = []
    seen: set[str] = set()
    add_existing_roots(candidates + get_steam_library_roots(), roots, seen)
    return roots


def get_file_search_roots(wide: bool = False, app_search: bool = False) -> list[str]:
    home = os.path.expanduser("~")
    candidates = [
        PROJECT_DIR,
        os.getcwd(),
        os.path.join(home, "Desktop"),
        os.path.join(home, "Documents"),
        os.path.join(home, "Downloads"),
    ]
    if app_search:
        candidates.extend(get_common_app_roots())
    if wide:
        candidates.extend(get_windows_drive_roots())

    roots: list[str] = []
    seen: set[str] = set()
    add_existing_roots(candidates, roots, seen)
    return roots


def clean_file_reference(query: str) -> str:
    cleaned = query.strip().strip("\"'`")
    cleaned = re.sub(r"^(файл|документ|папку|папка|каталог|директорию|приложение|программу|игру)\s+", "", cleaned)
    cleaned = cleaned.replace(" пожалуйста", "").replace("пожалуйста ", "")
    for suffix in (" в проекте", " на компьютере", " у меня", " пожалуйста"):
        if cleaned.endswith(suffix):
            cleaned = cleaned[: -len(suffix)]
    return cleaned.strip().strip("\"'`")


def get_app_alias(query: str) -> dict | None:
    key = clean_file_reference(query).lower()
    return APP_ALIASES.get(key)


def get_file_query_variants(query: str, app_search: bool = False) -> list[str]:
    cleaned = clean_file_reference(query)
    alias = get_app_alias(cleaned) if app_search else None
    variants = list(alias["queries"]) if alias else [cleaned]

    if app_search:
        extra: list[str] = []
        for variant in variants:
            if not os.path.splitext(variant)[1]:
                extra.append(f"{variant}.exe")
                extra.append(f"{variant}.lnk")
        variants.extend(extra)

    result: list[str] = []
    seen: set[str] = set()
    for variant in variants:
        key = variant.lower()
        if variant and key not in seen:
            result.append(variant)
            seen.add(key)
    return result


def looks_like_file_reference(query: str) -> bool:
    cleaned = clean_file_reference(query)
    if not cleaned:
        return False
    if cleaned in {"проект", "проекта", "папка проекта"}:
        return True
    if any(separator in cleaned for separator in ("\\", "/")):
        return True
    return bool(os.path.splitext(cleaned)[1])


def is_executable_path(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in EXECUTABLE_FILE_EXTENSIONS


def is_matching_path_kind(path: str, include_dirs: bool) -> bool:
    if os.path.isfile(path):
        return True
    return include_dirs and os.path.isdir(path)


def direct_file_candidates(
    query: str,
    include_dirs: bool,
    roots: list[str],
    executable_only: bool = False,
) -> list[str]:
    candidates: list[str] = []
    for variant in get_file_query_variants(query, app_search=executable_only):
        expanded = os.path.expandvars(os.path.expanduser(variant))
        candidates.append(expanded)
        if not os.path.isabs(expanded):
            for root in roots:
                candidates.append(os.path.join(root, expanded))

    matches: list[str] = []
    seen: set[str] = set()
    for candidate in candidates:
        path = os.path.abspath(candidate)
        key = os.path.normcase(path)
        if key in seen or not is_matching_path_kind(path, include_dirs):
            continue
        if executable_only and os.path.isfile(path) and not is_executable_path(path):
            continue
        matches.append(path)
        seen.add(key)
    return matches


def score_file_match(path: str, query: str, executable_only: bool = False) -> int | None:
    name = os.path.basename(path).lower()
    stem = os.path.splitext(name)[0]
    target = os.path.basename(query).lower()
    target_stem = os.path.splitext(target)[0]
    extension = os.path.splitext(name)[1]

    if name == target:
        return 0
    if stem == target or stem == target_stem:
        return 1
    if executable_only and extension in {".exe", ".lnk"} and stem.replace(" ", "") == target_stem.replace(" ", ""):
        return 1
    if name.startswith(target) or stem.startswith(target):
        return 2
    if target in name or target_stem in stem:
        return 3

    words = [word for word in re.split(r"\s+", target_stem) if len(word) > 1]
    if words and all(word in name for word in words):
        return 4
    return None


def find_file_matches(
    query: str,
    include_dirs: bool = False,
    wide: bool = False,
    app_search: bool = False,
    executable_only: bool = False,
) -> list[str]:
    cleaned = clean_file_reference(query)
    if not cleaned:
        return []

    if include_dirs and cleaned in {"проект", "проекта", "папка проекта"}:
        return [PROJECT_DIR]

    roots = get_file_search_roots(wide=wide, app_search=app_search)
    variants = get_file_query_variants(cleaned, app_search=app_search or executable_only)
    direct_matches = direct_file_candidates(cleaned, include_dirs, roots, executable_only=executable_only)
    scored: list[tuple[int, int, str]] = [(0, len(path), path) for path in direct_matches]
    seen = {os.path.normcase(path) for path in direct_matches}
    if direct_matches and (app_search or executable_only or os.path.isabs(cleaned) or any(sep in cleaned for sep in ("\\", "/"))):
        scored.sort(key=lambda item: (item[0], item[1], item[2].lower()))
        return [path for _score, _length, path in scored[:MAX_FILE_SEARCH_RESULTS]]

    scanned = 0
    scan_limit = MAX_WIDE_FILE_SCAN_ITEMS if wide or app_search else MAX_FILE_SCAN_ITEMS
    started_at = time.monotonic()
    time_limit = MAX_WIDE_FILE_SEARCH_SECONDS if wide or app_search else MAX_FILE_SEARCH_SECONDS

    for root in roots:
        for current_dir, dirnames, filenames in os.walk(root, topdown=True, onerror=lambda _err: None):
            dirnames[:] = [
                dirname
                for dirname in dirnames
                if dirname.lower() not in IGNORED_SEARCH_DIRS and not dirname.startswith("$")
            ]

            names = list(filenames)
            if include_dirs:
                names.extend(dirnames)

            for name in names:
                path = os.path.join(current_dir, name)
                if not is_matching_path_kind(path, include_dirs):
                    continue
                if executable_only and os.path.isfile(path) and not is_executable_path(path):
                    continue
                key = os.path.normcase(path)
                if key in seen:
                    continue
                scores = [
                    score_file_match(path, variant, executable_only=executable_only)
                    for variant in variants
                ]
                valid_scores = [score for score in scores if score is not None]
                score = min(valid_scores) if valid_scores else None
                if score is None:
                    continue
                scored.append((score, len(path), path))
                seen.add(key)

            scanned += len(filenames) + len(dirnames)
            if scanned >= scan_limit or time.monotonic() - started_at >= time_limit:
                break
        if scanned >= scan_limit or time.monotonic() - started_at >= time_limit:
            break

    scored.sort(key=lambda item: (item[0], item[1], item[2].lower()))
    return [path for _score, _length, path in scored[:MAX_FILE_SEARCH_RESULTS]]


def resolve_file_reference(
    query: str,
    include_dirs: bool = False,
    wide: bool = True,
    app_search: bool = False,
    executable_only: bool = False,
) -> tuple[str | None, list[str]]:
    matches = find_file_matches(
        query,
        include_dirs=include_dirs,
        app_search=app_search,
        executable_only=executable_only,
    )
    if not matches and wide:
        matches = find_file_matches(
            query,
            include_dirs=include_dirs,
            wide=True,
            app_search=app_search,
            executable_only=executable_only,
        )
    if not matches:
        return None, []
    return matches[0], matches


def short_path(path: str) -> str:
    try:
        relative = os.path.relpath(path, PROJECT_DIR)
        if not relative.startswith(".."):
            return relative
    except ValueError:
        pass
    return path


def open_local_path(path: str) -> None:
    if hasattr(os, "startfile"):
        os.startfile(path)  # type: ignore[attr-defined]
        return

    opener = "open" if sys.platform == "darwin" else "xdg-open"
    subprocess.Popen([opener, path], shell=False)  # noqa: S603


def open_launch_target(target: str) -> None:
    if re.match(r"^[a-z][a-z0-9+.-]*://", target, flags=re.IGNORECASE):
        webbrowser.open(target)
        return
    open_local_path(target)


def unique_paths(paths: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for path in paths:
        key = os.path.normcase(path)
        if key not in seen:
            result.append(path)
            seen.add(key)
    return result


def open_file_or_folder(query: str, include_dirs: bool = False) -> str:
    cleaned = clean_file_reference(query)
    if not cleaned:
        return "Скажите имя файла или папки, которую нужно открыть."

    path, matches = resolve_file_reference(cleaned, include_dirs=include_dirs, wide=True)
    if not path:
        kind = "папку" if include_dirs else "файл"
        return f"Не нашёл {kind}: {cleaned}."

    try:
        open_local_path(path)
    except OSError as exc:
        return f"Не смог открыть {short_path(path)}: {exc}"

    prefix = "Нашёл несколько совпадений, открыл самое похожее: " if len(matches) > 1 else "Открываю "
    return f"{prefix}{short_path(path)}."


def find_app_matches(query: str, allow_wide: bool = True) -> list[str]:
    cleaned = clean_file_reference(query)
    matches = find_file_matches(
        cleaned,
        include_dirs=False,
        app_search=True,
        executable_only=True,
    )
    if not matches and allow_wide:
        matches = find_file_matches(
            cleaned,
            include_dirs=False,
            wide=True,
            app_search=True,
            executable_only=True,
        )
    return unique_paths(matches)


def launch_first_available_app(queries: tuple[str, ...] | list[str]) -> tuple[bool, str | None, str | None]:
    for query in queries:
        matches = find_app_matches(query)
        if not matches:
            continue
        path = matches[0]
        try:
            open_launch_target(path)
        except OSError as exc:
            return False, path, str(exc)
        return True, path, None
    return False, None, None


def open_protocol_app(alias: dict) -> str:
    display = str(alias.get("display", "приложение"))
    before_display = str(alias.get("before_display", "дополнительное приложение"))
    before_queries = alias.get("before_launch") or ()
    launch_queries = alias.get("queries") or ()
    proxy_started = False
    proxy_error = ""

    if before_queries:
        proxy_started, proxy_path, proxy_error = launch_first_available_app(tuple(before_queries))
        if proxy_started:
            time.sleep(0.8)
        elif proxy_path and proxy_error:
            proxy_error = f"Нашёл {short_path(proxy_path)}, но не смог запустить: {proxy_error}"
        else:
            proxy_error = f"Не нашёл {before_display}."

    protocol_uri = str(alias.get("protocol_uri", ""))
    if protocol_uri:
        webbrowser.open(protocol_uri)

    if before_queries and proxy_started:
        if protocol_uri:
            return f"Запускаю {before_display}, затем открываю {display}."
    if launch_queries:
        target_started, target_path, target_error = launch_first_available_app(tuple(launch_queries))
        if target_started:
            if before_queries and proxy_started:
                return f"Запускаю {before_display}, затем открываю {display}: {short_path(target_path or '')}."
            return f"Открываю {display}: {short_path(target_path or '')}."
        if target_path and target_error:
            return f"Нашёл {short_path(target_path)}, но не смог открыть {display}: {target_error}"
        if not protocol_uri:
            return f"Не нашёл {display}."
    if before_queries and proxy_error:
        return f"{proxy_error} Открываю {display} через протокол."
    return f"Открываю {display} через протокол."


def open_app_or_file(query: str) -> str:
    cleaned = clean_file_reference(query)
    if not cleaned:
        return "Скажите, что нужно открыть."

    alias = get_app_alias(cleaned)
    if alias and (alias.get("protocol_uri") or alias.get("before_launch")):
        return open_protocol_app(alias)

    matches = find_app_matches(cleaned, allow_wide=not bool(alias and alias.get("fallback_uri")))
    if matches:
        path = matches[0]
        try:
            open_launch_target(path)
        except OSError as exc:
            return f"Нашёл {short_path(path)}, но не смог открыть: {exc}"

        prefix = "Нашёл несколько совпадений, запускаю самое похожее: " if len(matches) > 1 else "Запускаю "
        return f"{prefix}{short_path(path)}."

    if alias and alias.get("fallback_uri"):
        webbrowser.open(str(alias["fallback_uri"]))
        return f"Не нашёл exe-файл, поэтому запускаю {alias['display']} через Steam."

    if looks_like_file_reference(cleaned):
        return open_file_or_folder(cleaned, include_dirs=True)

    return f"Не нашёл приложение или файл: {cleaned}."


def locate_file(query: str) -> str:
    cleaned = clean_file_reference(query)
    if not cleaned:
        return "Скажите имя файла, который нужно найти."

    matches = find_file_matches(cleaned, include_dirs=True)
    if not matches:
        matches = find_file_matches(cleaned, include_dirs=True, wide=True, app_search=True)
    if not matches:
        return f"Не нашёл файл или папку: {cleaned}."

    shown = "; ".join(short_path(path) for path in matches[:3])
    if len(matches) > 3:
        shown += f"; и ещё {len(matches) - 3}"
    return f"Нашёл: {shown}."


def read_text_file(path: str) -> tuple[str, bool, str | None]:
    if not os.path.isfile(path):
        return "", False, "Это не файл, читать могу только файлы с текстом."

    extension = os.path.splitext(path)[1].lower()
    if extension and extension not in TEXT_FILE_EXTENSIONS:
        return (
            "",
            False,
            "Я могу открыть этот файл, но читать пока умею только текстовые файлы: txt, md, py, json, log и похожие.",
        )

    try:
        with open(path, "rb") as file:
            raw = file.read(MAX_FILE_READ_BYTES + 1)
    except OSError as exc:
        return "", False, f"Не смог прочитать файл: {exc}"

    truncated = len(raw) > MAX_FILE_READ_BYTES
    raw = raw[:MAX_FILE_READ_BYTES]
    if b"\x00" in raw[:4096]:
        return "", False, "Файл похож на бинарный, поэтому я могу только открыть его, но не читать как текст."

    for encoding in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            content = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        content = raw.decode("utf-8", errors="replace")

    content = content.strip()
    if not content:
        return "", truncated, "Файл пустой или в нём нет читаемого текста."
    return content, truncated, None


def answer_file_question(user_text: str, query: str) -> str:
    cleaned = clean_file_reference(query)
    if not cleaned:
        return "Скажите имя файла, который нужно прочитать или разобрать."

    path, matches = resolve_file_reference(cleaned, include_dirs=False)
    if not path:
        return f"Не нашёл файл: {cleaned}."

    content, truncated, read_error = read_text_file(path)
    if read_error:
        return read_error

    choice_note = "Нашёл несколько совпадений, беру самое похожее. " if len(matches) > 1 else ""
    if AI_AGENT.enabled:
        return choice_note + AI_AGENT.answer_about_file(user_text, path, content, truncated)

    preview = content[:MAX_FILE_PREVIEW_CHARS]
    if len(content) > MAX_FILE_PREVIEW_CHARS or truncated:
        preview += "... (обрезано)"
    return (
        f"{choice_note}ИИ не настроен, поэтому показываю начало файла {short_path(path)}: "
        f"{preview}"
    )


def handle_file_command(text: str) -> str | None:
    read_prefixes = (
        "прочитай файл ",
        "прочитай документ ",
        "покажи содержимое файла ",
        "что в файле ",
        "объясни файл ",
        "проанализируй файл ",
        "суммируй файл ",
        "перескажи файл ",
        "разбери файл ",
    )
    for prefix in read_prefixes:
        if text.startswith(prefix):
            return answer_file_question(text, text.removeprefix(prefix))

    if text.startswith("прочитай "):
        query = text.removeprefix("прочитай ")
        if looks_like_file_reference(query) or find_file_matches(query, include_dirs=False):
            return answer_file_question(text, query)

    folder_prefixes = ("открой папку ", "открой каталог ", "открой директорию ")
    for prefix in folder_prefixes:
        if text.startswith(prefix):
            return open_file_or_folder(text.removeprefix(prefix), include_dirs=True)

    locate_prefixes = ("найди файл ", "найди документ ", "где файл ", "где находится файл ")
    for prefix in locate_prefixes:
        if text.startswith(prefix):
            return locate_file(text.removeprefix(prefix))

    file_prefixes = ("открой файл ", "открой документ ", "запусти файл ", "покажи файл ")
    for prefix in file_prefixes:
        if text.startswith(prefix):
            return open_file_or_folder(text.removeprefix(prefix), include_dirs=False)

    app_prefixes = (
        "запусти игру ",
        "открой игру ",
        "запусти приложение ",
        "открой приложение ",
        "запусти программу ",
        "открой программу ",
        "запусти ",
    )
    for prefix in app_prefixes:
        if text.startswith(prefix):
            return open_app_or_file(text.removeprefix(prefix))

    if text in {"открой проект", "открой папку проекта"}:
        return open_file_or_folder("проект", include_dirs=True)

    if text.startswith("открой "):
        query = text.removeprefix("открой ")
        return open_app_or_file(query)

    return None


def assistant_capabilities_summary() -> str:
    return (
        "Я умею включать и останавливать музыку, переключать треки, "
        "делать тише, громче и ставить громкость по числу. "
        "Ещё могу переключать наушники и колонки, включать рабочий или игровой режим, "
        "включать и выключать впн и запрет, открывать телеграм, дискорд, сайты и приложения, "
        "управлять лампочками SmartLife, менять цвет и яркость света, "
        "искать в интернете, читать файлы и отвечать на обычные вопросы."
    )


def handle_command(command: str, assistant: VoiceAssistant) -> bool:
    text = normalize_speech_command(command)

    if not text:
        return True

    if any(exit_word in text for exit_word in ["выход", "стоп", "пока", "завершить", "хватит", "отключись", "закройся"]):
        assistant.say("Останавливаюсь. До связи.")
        return False

    if any(marker in text for marker in ("время", "который час", "сколько времени")):
        now = dt.datetime.now().strftime("%H:%M")
        assistant.say(f"Сейчас {now}.")
        return True

    if any(marker in text for marker in ("дата", "число", "какой сегодня день", "сегодняшний день")):
        today = dt.datetime.now().strftime("%d.%m.%Y")
        assistant.say(f"Сегодня {today}.")
        return True

    if any(
        marker in text
        for marker in (
            "что ты умеешь",
            "что умеешь",
            "что ты можешь",
            "что можешь",
            "какие команды",
            "твои команды",
            "помощь",
            "помоги",
        )
    ):
        assistant.say(assistant_capabilities_summary())
        return True

    try:
        from smart_lights_commands import handle_smart_light_command

        light_response = handle_smart_light_command(text)
    except Exception as exc:  # noqa: BLE001 - light control should not break the assistant loop.
        light_response = f"Не удалось обработать команду света: {exc}"
    if light_response:
        assistant.say(light_response)
        return True

    open_words = ("открой", "запусти", "покажи", "перейди")

    if any(word in text for word in open_words) and any(site in text for site in ("ютуб", "youtube")):
        webbrowser.open("https://www.youtube.com")
        assistant.say("Открываю YouTube.")
        return True

    if any(word in text for word in open_words) and any(site in text for site in ("гугл", "google")):
        webbrowser.open("https://www.google.com")
        assistant.say("Открываю Google.")
        return True

    if any(word in text for word in open_words) and "браузер" in text:
        webbrowser.open("https://www.google.com")
        assistant.say("Открываю браузер.")
        return True

    if any(word in text for word in open_words) and "блокнот" in text:
        if open_notepad():
            assistant.say("Открываю блокнот.")
        else:
            assistant.say("Не смог открыть блокнот.")
        return True

    file_response = handle_file_command(text)
    if file_response:
        assistant.say(file_response)
        return True

    search_prefix = next((prefix for prefix in ("найди ", "поищи ", "загугли ", "найди в интернете ") if text.startswith(prefix)), "")
    if search_prefix:
        query = text.removeprefix(search_prefix).strip()
        if query:
            url = "https://www.google.com/search?q=" + query.replace(" ", "+")
            webbrowser.open(url)
            assistant.say(f"Ищу: {query}.")
        else:
            assistant.say("Скажите, что искать.")
        return True

    shell_command = extract_shell_command(text)
    if shell_command:
        assistant.say(run_shell_command(shell_command))
        return True

    assistant.say(AI_AGENT.answer(text))
    return True


def main() -> None:
    model_path = find_model_path()
    assistant = VoiceAssistant()

    if not model_path:
        assistant.say(
            "Не найден Vosk-модель для русского языка. "
            "Скачайте модель и положите в папку models. "
            "Инструкция в README."
        )
        return

    print(f"[System] Using model: {model_path}")
    model = Model(model_path)
    recognizer = KaldiRecognizer(model, SAMPLE_RATE)

    assistant.say("Голосовой ассистент запущен. Жду кодовое слово для активации.")
    print("[System] Для выхода скажите: Пятница и затем выход, стоп или пока.")

    keep_running = True
    armed = False
    while keep_running:
        print("[System] Слушаю...")
        try:
            phrase = capture_phrase(recognizer)
        except Exception as exc:  # pylint: disable=broad-except
            assistant.say(f"Ошибка микрофона: {exc}")
            break

        if phrase:
            print(f"[Вы] {phrase}")
            inline_command = extract_command_from_wake_phrase(phrase)

            if armed:
                keep_running = handle_command(phrase, assistant)
                armed = False
                continue

            if inline_command:
                keep_running = handle_command(inline_command, assistant)
                continue

            if WAKE_WORD in normalize(phrase):
                armed = True
                print("[System] Wake word detected. Waiting for command...")


if __name__ == "__main__":
    main()
