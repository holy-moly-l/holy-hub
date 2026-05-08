from __future__ import annotations

import ctypes
import hashlib
import html
import json
import os
import re
import subprocess
import tempfile
import threading
import wave
from array import array
from urllib import parse, request
from dataclasses import dataclass


SUPPORTED_AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".wma", ".aac", ".flac", ".ogg", ".oga", ".opus")
SUPPORTED_VIDEO_EXTENSIONS = (".mp4", ".m4v", ".mov", ".webm", ".mkv", ".avi")
ANALYSIS_SAMPLE_RATE = 12000
ANALYSIS_LEVELS_PER_SECOND = 30


@dataclass(frozen=True)
class MusicTrack:
    title: str
    path: str
    duration_ms: int = 0


@dataclass(frozen=True)
class OnlineMusicResult:
    title: str
    creator: str
    identifier: str
    file_name: str
    download_url: str
    details_url: str
    license_url: str
    source: str = "Internet Archive Audio"
    media_type: str = "audio"


ARCHIVE_SEARCH_URL = "https://archive.org/advancedsearch.php"
ARCHIVE_METADATA_URL = "https://archive.org/metadata"
ARCHIVE_DOWNLOAD_URL = "https://archive.org/download"
YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_VIDEO_URL = "https://www.youtube.com/watch"
YOUTUBE_RESULTS_URL = "https://www.youtube.com/results"
YOUTUBE_API_KEY_ENV = "YOUTUBE_API_KEY"
SOUNDCLOUD_API_URL = "https://api.soundcloud.com"
SOUNDCLOUD_TOKEN_ENV = "SOUNDCLOUD_OAUTH_TOKEN"
SOUNDCLOUD_ACCESS_TOKEN_ENV = "SOUNDCLOUD_ACCESS_TOKEN"
ARCHIVE_AUDIO_FORMAT_HINTS = (
    "vbr mp3",
    "mp3",
    "flac",
    "ogg vorbis",
    "wave",
    "24bit flac",
)
ARCHIVE_VIDEO_FORMAT_HINTS = (
    "mpeg4",
    "h.264",
    "h.265",
    "webm",
    "matroska",
    "quicktime",
)
ARCHIVE_SEARCH_SOURCES = {
    "archive_audio": {
        "label": "Архив: аудио",
        "media_type": "audio",
        "query": "mediatype:audio AND (licenseurl:*creativecommons* OR collection:opensource_audio OR collection:netlabels)",
        "format_hints": ARCHIVE_AUDIO_FORMAT_HINTS,
        "extensions": SUPPORTED_AUDIO_EXTENSIONS,
    },
    "archive_video": {
        "label": "Архив: видео",
        "media_type": "video",
        "query": "mediatype:movies AND (licenseurl:*creativecommons* OR collection:opensource_movies OR collection:prelinger)",
        "format_hints": ARCHIVE_VIDEO_FORMAT_HINTS,
        "extensions": SUPPORTED_VIDEO_EXTENSIONS,
    },
    "archive_live_music": {
        "label": "Live Music",
        "media_type": "audio",
        "query": "collection:etree",
        "format_hints": ARCHIVE_AUDIO_FORMAT_HINTS,
        "extensions": SUPPORTED_AUDIO_EXTENSIONS,
    },
    "archive_netlabels": {
        "label": "Netlabels",
        "media_type": "audio",
        "query": "collection:netlabels",
        "format_hints": ARCHIVE_AUDIO_FORMAT_HINTS,
        "extensions": SUPPORTED_AUDIO_EXTENSIONS,
    },
}
SEARCH_SOURCE_DEFINITIONS = {
    **ARCHIVE_SEARCH_SOURCES,
    "youtube": {
        "label": "YouTube",
        "media_type": "youtube",
    },
    "soundcloud": {
        "label": "SoundCloud",
        "media_type": "soundcloud",
    },
}
SEARCH_SOURCE_LABELS = {key: str(config["label"]) for key, config in SEARCH_SOURCE_DEFINITIONS.items()}


def default_music_roots() -> list[str]:
    home = os.path.expanduser("~")
    roots = [
        os.path.join(home, "Music"),
        os.path.join(home, "Downloads"),
        os.path.join(home, "Desktop"),
    ]
    return [root for root in roots if os.path.isdir(root)]


def is_audio_file(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in SUPPORTED_AUDIO_EXTENSIONS


def track_title(path: str) -> str:
    return os.path.splitext(os.path.basename(path))[0]


def safe_filename(value: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned[:160] or "track"


def audio_cache_dir() -> str:
    base = os.getenv("LOCALAPPDATA") or tempfile.gettempdir()
    path = os.path.join(base, "Holy Hub", "audio-cache")
    os.makedirs(path, exist_ok=True)
    return path


def cached_wave_path(path: str, sample_rate: int = 44100) -> str:
    absolute_path = os.path.abspath(path)
    sample_rate = max(8000, int(sample_rate or 44100))
    try:
        stat = os.stat(absolute_path)
        fingerprint = f"{absolute_path}|{stat.st_size}|{stat.st_mtime_ns}|wav-v2|{sample_rate}"
    except OSError:
        fingerprint = f"{absolute_path}|wav-v2|{sample_rate}"
    digest = hashlib.sha1(fingerprint.encode("utf-8", errors="ignore")).hexdigest()[:12]
    name = safe_filename(track_title(path))[:80]
    return os.path.join(audio_cache_dir(), f"{name}-{digest}-{sample_rate}.wav")


def cached_levels_path(path: str) -> str:
    absolute_path = os.path.abspath(path)
    try:
        stat = os.stat(absolute_path)
        fingerprint = f"{absolute_path}|{stat.st_size}|{stat.st_mtime_ns}|levels-v1"
    except OSError:
        fingerprint = absolute_path
    digest = hashlib.sha1(fingerprint.encode("utf-8", errors="ignore")).hexdigest()[:12]
    name = safe_filename(track_title(path))[:80]
    return os.path.join(audio_cache_dir(), f"{name}-{digest}.levels.json")


def cached_duration_path(path: str) -> str:
    absolute_path = os.path.abspath(path)
    try:
        stat = os.stat(absolute_path)
        fingerprint = f"{absolute_path}|{stat.st_size}|{stat.st_mtime_ns}|duration-v1"
    except OSError:
        fingerprint = absolute_path
    digest = hashlib.sha1(fingerprint.encode("utf-8", errors="ignore")).hexdigest()[:12]
    name = safe_filename(track_title(path))[:80]
    return os.path.join(audio_cache_dir(), f"{name}-{digest}.duration.json")


def ffmpeg_executable() -> str:
    try:
        import imageio_ffmpeg  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("Нужен пакет imageio-ffmpeg для обработки Telegram/нестандартных аудиофайлов.") from exc
    return imageio_ffmpeg.get_ffmpeg_exe()


def transcode_audio_for_mci(path: str, sample_rate: int = 44100) -> str:
    sample_rate = max(8000, int(sample_rate or 44100))
    target_path = cached_wave_path(path, sample_rate)
    if os.path.isfile(target_path) and os.path.getsize(target_path) > 44:
        return target_path

    command = [
        ffmpeg_executable(),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        path,
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        str(sample_rate),
        "-ac",
        "2",
        target_path,
    ]
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        creationflags=creationflags,
        timeout=180,
        check=False,
    )
    if completed.returncode != 0 or not os.path.isfile(target_path):
        message = (completed.stderr or completed.stdout or "ffmpeg не смог преобразовать файл.").strip()
        raise RuntimeError(message)
    return target_path


def output_device_sample_rate(device_id: int | None) -> int:
    try:
        import sounddevice as sd  # type: ignore[import-not-found]

        device = sd.query_devices(device_id, "output") if device_id is not None else sd.query_devices(kind="output")
        sample_rate = int(float(device.get("default_samplerate", 44100)))
    except Exception:
        sample_rate = 44100
    return sample_rate if sample_rate > 0 else 44100


def audio_duration_ms(path: str) -> int:
    cache_path = cached_duration_path(path)
    if os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as cache_file:
                data = json.load(cache_file)
            return max(0, int(data.get("duration_ms", 0)))
        except (OSError, TypeError, ValueError, json.JSONDecodeError):
            pass

    duration = 0
    if path.lower().endswith(".wav"):
        try:
            with wave.open(path, "rb") as wave_file:
                duration = int(wave_file.getnframes() * 1000 / max(1, wave_file.getframerate()))
        except (OSError, wave.Error):
            duration = 0

    if duration <= 0:
        command = [
            ffmpeg_executable(),
            "-hide_banner",
            "-i",
            path,
        ]
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                creationflags=creationflags,
                timeout=8,
                check=False,
            )
            text = f"{completed.stderr}\n{completed.stdout}"
            match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)
            if match:
                hours = int(match.group(1))
                minutes = int(match.group(2))
                seconds = float(match.group(3))
                duration = int((hours * 3600 + minutes * 60 + seconds) * 1000)
        except Exception:
            duration = 0

    if duration > 0:
        try:
            with open(cache_path, "w", encoding="utf-8") as cache_file:
                json.dump({"duration_ms": duration}, cache_file)
        except OSError:
            pass
    return max(0, duration)


def analyze_audio_levels(path: str) -> list[float]:
    cache_path = cached_levels_path(path)
    if os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as cache_file:
                data = json.load(cache_file)
            levels = data.get("levels", [])
            if isinstance(levels, list):
                return [max(0.0, min(1.0, float(level))) for level in levels]
        except (OSError, TypeError, ValueError, json.JSONDecodeError):
            pass

    command = [
        ffmpeg_executable(),
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        path,
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(ANALYSIS_SAMPLE_RATE),
        "-f",
        "f32le",
        "pipe:1",
    ]
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    completed = subprocess.run(
        command,
        capture_output=True,
        creationflags=creationflags,
        timeout=180,
        check=False,
    )
    if completed.returncode != 0:
        message = completed.stderr.decode("utf-8", errors="replace").strip() or "Не смог проанализировать аудио."
        raise RuntimeError(message)

    samples_per_level = max(1, ANALYSIS_SAMPLE_RATE // ANALYSIS_LEVELS_PER_SECOND)
    bytes_per_level = samples_per_level * 4
    levels: list[float] = []
    raw_audio = completed.stdout
    for offset in range(0, len(raw_audio), bytes_per_level):
        chunk = raw_audio[offset : offset + bytes_per_level]
        usable = len(chunk) - (len(chunk) % 4)
        if usable <= 0:
            continue
        samples = array("f")
        samples.frombytes(chunk[:usable])
        if not samples:
            continue
        rms = (sum(sample * sample for sample in samples) / len(samples)) ** 0.5
        levels.append(float(rms))

    peak = max(levels, default=0.0)
    if peak > 0:
        normalizer = peak * 0.82
        levels = [max(0.0, min(1.0, (level / normalizer) ** 0.58)) for level in levels]

    try:
        with open(cache_path, "w", encoding="utf-8") as cache_file:
            json.dump({"levels": levels}, cache_file)
    except OSError:
        pass
    return levels


def list_music_tracks(roots: list[str] | None = None, limit: int = 600) -> list[MusicTrack]:
    tracks: list[MusicTrack] = []
    search_roots = roots or default_music_roots()
    seen: set[str] = set()

    for root in search_roots:
        if not os.path.isdir(root):
            continue
        for current_dir, dirnames, filenames in os.walk(root, topdown=True, onerror=lambda _err: None):
            dirnames[:] = [
                dirname
                for dirname in dirnames
                if dirname.lower() not in {"$recycle.bin", "__pycache__", ".git", ".venv", "node_modules"}
            ]
            for filename in filenames:
                path = os.path.abspath(os.path.join(current_dir, filename))
                key = os.path.normcase(path)
                if key in seen or not is_audio_file(path):
                    continue
                tracks.append(MusicTrack(title=track_title(path), path=path, duration_ms=audio_duration_ms(path)))
                seen.add(key)
                if len(tracks) >= limit:
                    return sorted(tracks, key=lambda track: track.title.lower())

    return sorted(tracks, key=lambda track: track.title.lower())


def http_json(url: str, timeout: int = 20) -> dict:
    with request.urlopen(url, timeout=timeout) as response:  # noqa: S310
        return json.loads(response.read().decode("utf-8", errors="replace"))


def soundcloud_oauth_token() -> str:
    token = (os.getenv(SOUNDCLOUD_TOKEN_ENV) or os.getenv(SOUNDCLOUD_ACCESS_TOKEN_ENV) or "").strip()
    if token:
        return token
    settings_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assistant_settings.json")
    try:
        with open(settings_path, "r", encoding="utf-8") as settings_file:
            settings = json.load(settings_file)
    except (OSError, json.JSONDecodeError):
        return ""
    if not isinstance(settings, dict):
        return ""
    return str(settings.get("soundcloud_oauth_token") or settings.get("soundcloud_access_token") or "").strip()


def soundcloud_auth_headers() -> dict[str, str]:
    token = soundcloud_oauth_token()
    if not token:
        raise RuntimeError(
            f"SoundCloud search needs an OAuth token in {SOUNDCLOUD_TOKEN_ENV} or {SOUNDCLOUD_ACCESS_TOKEN_ENV}."
        )
    return {
        "Accept": "application/json; charset=utf-8",
        "Authorization": f"OAuth {token}",
        "User-Agent": "HolyHub/1.0",
    }


def soundcloud_http_json(url: str, timeout: int = 20) -> dict | list:
    req = request.Request(url, headers=soundcloud_auth_headers())
    with request.urlopen(req, timeout=timeout) as response:  # noqa: S310
        return json.loads(response.read().decode("utf-8", errors="replace"))


def youtube_search_page_url(query: str) -> str:
    return f"{YOUTUBE_RESULTS_URL}?{parse.urlencode({'search_query': query.strip()})}"


def youtube_api_key() -> str:
    return os.getenv(YOUTUBE_API_KEY_ENV, "").strip()


def youtube_search_api_url(query: str, rows: int = 10) -> str:
    key = youtube_api_key()
    if not key:
        raise RuntimeError("Для поиска YouTube в списке нужен YOUTUBE_API_KEY в .env.")
    params = {
        "part": "snippet",
        "type": "video",
        "maxResults": str(max(1, min(25, rows))),
        "q": query.strip(),
        "key": key,
    }
    return f"{YOUTUBE_SEARCH_URL}?{parse.urlencode(params)}"


def search_youtube_videos(query: str, rows: int = 10) -> list[OnlineMusicResult]:
    cleaned = query.strip()
    if not cleaned:
        return []

    data = http_json(youtube_search_api_url(cleaned, rows=rows))
    items = data.get("items", [])
    if not isinstance(items, list):
        return []

    results: list[OnlineMusicResult] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        item_id = item.get("id", {})
        snippet = item.get("snippet", {})
        if not isinstance(item_id, dict) or not isinstance(snippet, dict):
            continue
        video_id = str(item_id.get("videoId", "")).strip()
        if not video_id:
            continue
        title = html.unescape(str(snippet.get("title", video_id)).strip() or video_id)
        channel = html.unescape(str(snippet.get("channelTitle", "")).strip())
        results.append(
            OnlineMusicResult(
                title=title,
                creator=channel,
                identifier=video_id,
                file_name="",
                download_url="",
                details_url=f"{YOUTUBE_VIDEO_URL}?{parse.urlencode({'v': video_id})}",
                license_url="",
                source="YouTube",
                media_type="youtube",
            )
        )
    return results


def soundcloud_search_url(query: str, rows: int = 10) -> str:
    params = {
        "q": query.strip(),
        "access": "playable",
        "limit": str(max(1, min(50, rows))),
        "linked_partitioning": "false",
    }
    return f"{SOUNDCLOUD_API_URL}/tracks?{parse.urlencode(params)}"


def soundcloud_user_name(track: dict) -> str:
    user = track.get("user")
    if isinstance(user, dict):
        return html.unescape(str(user.get("username") or user.get("permalink") or "").strip())
    return ""


def soundcloud_file_name(track: dict, title: str) -> str:
    raw_format = str(track.get("original_format") or "").strip().lower()
    extension = f".{raw_format}" if raw_format and f".{raw_format}" in SUPPORTED_AUDIO_EXTENSIONS else ".mp3"
    return f"{safe_filename(title)}{extension}"


def search_soundcloud_downloadable_tracks(query: str, rows: int = 10) -> list[OnlineMusicResult]:
    cleaned = query.strip()
    if not cleaned:
        return []

    data = soundcloud_http_json(soundcloud_search_url(cleaned, rows=max(rows * 3, rows)))
    if isinstance(data, dict):
        items = data.get("collection", [])
    else:
        items = data
    if not isinstance(items, list):
        return []

    results: list[OnlineMusicResult] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("downloadable") is not True:
            continue
        download_url = str(item.get("download_url") or "").strip()
        if not download_url:
            continue
        track_id = str(item.get("id") or "").strip()
        title = html.unescape(str(item.get("title") or track_id or "SoundCloud track").strip())
        creator = soundcloud_user_name(item)
        details_url = str(item.get("permalink_url") or "").strip()
        license_url = str(item.get("license") or "")
        results.append(
            OnlineMusicResult(
                title=title,
                creator=creator,
                identifier=track_id or details_url,
                file_name=soundcloud_file_name(item, title),
                download_url=download_url,
                details_url=details_url,
                license_url=license_url,
                source="SoundCloud",
                media_type="soundcloud",
            )
        )
        if len(results) >= rows:
            break
    return results


def archive_source_config(source: str) -> dict:
    return ARCHIVE_SEARCH_SOURCES.get(source, ARCHIVE_SEARCH_SOURCES["archive_audio"])


def archive_query_url(query: str, rows: int = 20, source: str = "archive_audio") -> str:
    config = archive_source_config(source)
    archive_query = f'({query}) AND {config["query"]}'
    params = [
        ("q", archive_query),
        ("fl[]", "identifier"),
        ("fl[]", "title"),
        ("fl[]", "creator"),
        ("fl[]", "licenseurl"),
        ("sort[]", "downloads desc"),
        ("rows", str(rows)),
        ("page", "1"),
        ("output", "json"),
    ]
    return f"{ARCHIVE_SEARCH_URL}?{parse.urlencode(params)}"


def choose_archive_media_file(identifier: str, source: str = "archive_audio") -> tuple[str, str] | None:
    config = archive_source_config(source)
    format_hints = tuple(str(item).lower() for item in config["format_hints"])
    extensions = tuple(str(item).lower() for item in config["extensions"])
    metadata = http_json(f"{ARCHIVE_METADATA_URL}/{parse.quote(identifier)}")
    files = metadata.get("files", [])
    if not isinstance(files, list):
        return None

    candidates: list[tuple[int, str]] = []
    for file_info in files:
        if not isinstance(file_info, dict):
            continue
        name = str(file_info.get("name", ""))
        file_format = str(file_info.get("format", "")).lower()
        extension = os.path.splitext(name)[1].lower()
        if not name:
            continue
        rank = None
        for index, hint in enumerate(format_hints):
            if hint in file_format:
                rank = index
                break
        if rank is None and extension in extensions:
            rank = 20
        if rank is not None:
            candidates.append((rank, name))

    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1].lower()))
    file_name = candidates[0][1]
    download_url = f"{ARCHIVE_DOWNLOAD_URL}/{parse.quote(identifier, safe='')}/{parse.quote(file_name, safe='')}"
    return file_name, download_url


def choose_archive_audio_file(identifier: str) -> tuple[str, str] | None:
    return choose_archive_media_file(identifier, "archive_audio")


def search_online_music(query: str, rows: int = 20, source: str = "archive_audio") -> list[OnlineMusicResult]:
    cleaned = query.strip()
    if not cleaned:
        return []
    if source == "youtube":
        return search_youtube_videos(cleaned, rows=min(rows, 10))
    if source == "soundcloud":
        return search_soundcloud_downloadable_tracks(cleaned, rows=min(rows, 10))

    config = archive_source_config(source)
    data = http_json(archive_query_url(cleaned, rows=rows, source=source))
    docs = data.get("response", {}).get("docs", [])
    if not isinstance(docs, list):
        return []

    results: list[OnlineMusicResult] = []
    for doc in docs:
        if not isinstance(doc, dict):
            continue
        identifier = str(doc.get("identifier", "")).strip()
        title = str(doc.get("title", identifier)).strip() or identifier
        creator_raw = doc.get("creator", "")
        if isinstance(creator_raw, list):
            creator = ", ".join(str(item) for item in creator_raw[:2])
        else:
            creator = str(creator_raw or "").strip()
        license_raw = doc.get("licenseurl", "")
        if isinstance(license_raw, list):
            license_url = str(license_raw[0]) if license_raw else ""
        else:
            license_url = str(license_raw or "")
        if not identifier:
            continue
        chosen_file = choose_archive_media_file(identifier, source)
        if not chosen_file:
            continue
        file_name, download_url = chosen_file
        results.append(
            OnlineMusicResult(
                title=title,
                creator=creator,
                identifier=identifier,
                file_name=file_name,
                download_url=download_url,
                details_url=f"https://archive.org/details/{parse.quote(identifier, safe='')}",
                license_url=license_url,
                source=str(config["label"]),
                media_type=str(config["media_type"]),
            )
        )
    return results


def download_online_music(result: OnlineMusicResult, destination_dir: str) -> str:
    os.makedirs(destination_dir, exist_ok=True)
    extension = os.path.splitext(result.file_name)[1] or ".mp3"
    base_name = safe_filename(f"{result.creator} - {result.title}" if result.creator else result.title)
    target_path = os.path.join(destination_dir, f"{base_name}{extension}")
    counter = 2
    while os.path.exists(target_path):
        target_path = os.path.join(destination_dir, f"{base_name} ({counter}){extension}")
        counter += 1

    with request.urlopen(result.download_url, timeout=60) as response:  # noqa: S310
        with open(target_path, "wb") as output_file:
            while True:
                chunk = response.read(1024 * 128)
                if not chunk:
                    break
                output_file.write(chunk)
    return target_path


def download_soundcloud_music(result: OnlineMusicResult, destination_dir: str) -> str:
    os.makedirs(destination_dir, exist_ok=True)
    extension = os.path.splitext(result.file_name)[1] or ".mp3"
    base_name = safe_filename(f"{result.creator} - {result.title}" if result.creator else result.title)
    target_path = os.path.join(destination_dir, f"{base_name}{extension}")
    counter = 2
    while os.path.exists(target_path):
        target_path = os.path.join(destination_dir, f"{base_name} ({counter}){extension}")
        counter += 1

    req = request.Request(result.download_url, headers=soundcloud_auth_headers())
    with request.urlopen(req, timeout=60) as response:  # noqa: S310
        with open(target_path, "wb") as output_file:
            while True:
                chunk = response.read(1024 * 128)
                if not chunk:
                    break
                output_file.write(chunk)
    return target_path


class RawWaveAudioPlayer:
    def __init__(self, device_id: int | None = None) -> None:
        self.path = ""
        self.wave_file: wave.Wave_read | None = None
        self.stream = None
        self.device_id = device_id
        self.volume = 0.75
        self.paused = False
        self.stopped = True
        self.lock = threading.RLock()
        self.frame_rate = 44100
        self.frame_count = 0
        self.channels = 2
        self.sample_width = 2

    def open(self, path: str) -> None:
        self.close()
        try:
            import sounddevice as sd  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("Нужен пакет sounddevice для громкости подготовленных Telegram-треков.") from exc

        wave_file = wave.open(path, "rb")
        self.path = path
        self.wave_file = wave_file
        self.frame_rate = wave_file.getframerate()
        self.frame_count = wave_file.getnframes()
        self.channels = wave_file.getnchannels()
        self.sample_width = wave_file.getsampwidth()
        if self.sample_width != 2:
            wave_file.close()
            self.wave_file = None
            raise RuntimeError("Подготовленный WAV должен быть PCM 16-bit.")

        self.stream = sd.RawOutputStream(
            samplerate=self.frame_rate,
            channels=self.channels,
            dtype="int16",
            device=self.device_id,
            callback=self._callback,
            blocksize=1024,
        )
        self.stopped = True
        self.paused = False
        self.stream.start()

    def _callback(self, outdata, frames, _time_info, _status) -> None:  # type: ignore[no-untyped-def]
        byte_count = frames * self.channels * self.sample_width
        with self.lock:
            if not self.wave_file or self.paused or self.stopped:
                outdata[:] = b"\x00" * byte_count
                return

            data = self.wave_file.readframes(frames)
            if len(data) < byte_count:
                data += b"\x00" * (byte_count - len(data))
                self.stopped = True

            if self.volume < 0.995:
                samples = array("h")
                samples.frombytes(data)
                gain = self.volume
                for index, sample in enumerate(samples):
                    samples[index] = max(-32768, min(32767, int(sample * gain)))
                data = samples.tobytes()
            outdata[:] = data

    def play(self) -> None:
        with self.lock:
            if self.wave_file and self.stopped and self.position_ms() >= max(0, self.length_ms() - 300):
                self.wave_file.setpos(0)
            self.stopped = False
            self.paused = False

    def pause(self) -> None:
        with self.lock:
            self.paused = True

    def resume(self) -> None:
        with self.lock:
            self.paused = False
            self.stopped = False

    def stop(self) -> None:
        with self.lock:
            self.stopped = True
            self.paused = False
            if self.wave_file:
                self.wave_file.setpos(0)

    def seek(self, milliseconds: int) -> None:
        with self.lock:
            if not self.wave_file:
                return
            frame = int(max(0, milliseconds) * self.frame_rate / 1000)
            self.wave_file.setpos(max(0, min(frame, self.frame_count)))
            if not self.paused:
                self.stopped = False

    def set_volume(self, value: int) -> None:
        with self.lock:
            self.volume = max(0.0, min(1.0, value / 1000))

    def mode(self) -> str:
        with self.lock:
            if self.stopped:
                return "stopped"
            if self.paused:
                return "paused"
            return "playing"

    def position_ms(self) -> int:
        if not self.wave_file:
            return 0
        with self.lock:
            return int(self.wave_file.tell() * 1000 / max(1, self.frame_rate))

    def length_ms(self) -> int:
        return int(self.frame_count * 1000 / max(1, self.frame_rate))

    def close(self) -> None:
        stream = self.stream
        self.stream = None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass
        with self.lock:
            if self.wave_file:
                self.wave_file.close()
            self.wave_file = None
            self.path = ""
            self.stopped = True
            self.paused = False


class MciMusicPlayer:
    def __init__(self) -> None:
        self.alias = "holy_hub_music"
        self.current_path = ""
        self.playback_path = ""
        self.is_open = False
        self.paused = False
        self.used_transcoded_copy = False
        self.raw_player: RawWaveAudioPlayer | None = None
        self.output_device_id: int | None = None
        self._winmm = ctypes.WinDLL("winmm")

    def _command(self, command: str, raise_on_error: bool = True) -> str:
        buffer = ctypes.create_unicode_buffer(512)
        result = self._winmm.mciSendStringW(command, buffer, len(buffer), None)
        if result and raise_on_error:
            error_buffer = ctypes.create_unicode_buffer(512)
            self._winmm.mciGetErrorStringW(result, error_buffer, len(error_buffer))
            raise RuntimeError(error_buffer.value or f"MCI error {result}")
        return buffer.value

    def close(self) -> None:
        if self.raw_player:
            self.raw_player.close()
            self.raw_player = None
        if self.is_open:
            self._command(f"close {self.alias}", raise_on_error=False)
        self.is_open = False
        self.paused = False
        self.current_path = ""
        self.playback_path = ""
        self.used_transcoded_copy = False

    def _open_mci(self, path: str) -> None:
        quoted_path = path.replace('"', "")
        self._command(f'open "{quoted_path}" alias {self.alias}')
        self.is_open = True

    def set_output_device(self, device_id: int | None) -> None:
        self.output_device_id = device_id

    def open(self, path: str) -> None:
        self.close()
        self.current_path = path
        if self.output_device_id is None:
            try:
                self._open_mci(path)
                self.playback_path = path
                self.used_transcoded_copy = False
                self.paused = False
                return
            except RuntimeError:
                self._command(f"close {self.alias}", raise_on_error=False)
                self.is_open = False

        try:
            converted_path = transcode_audio_for_mci(path, output_device_sample_rate(self.output_device_id))
            self.raw_player = RawWaveAudioPlayer(self.output_device_id)
            self.raw_player.open(converted_path)
        except Exception as converted_error:
            self._command(f"close {self.alias}", raise_on_error=False)
            self.is_open = False
            self.current_path = ""
            raise RuntimeError(
                "Windows MCI не смог открыть файл напрямую, и автоконвертация тоже не удалась: "
                f"{converted_error}"
            ) from converted_error

        self.playback_path = converted_path
        self.used_transcoded_copy = True
        self.is_open = True
        self.paused = False

    def play(self, path: str | None = None) -> None:
        if path:
            self.open(path)
        if not self.is_open:
            raise RuntimeError("Трек не выбран.")
        if self.raw_player:
            self.raw_player.play()
        else:
            self._command(f"play {self.alias}")
        self.paused = False

    def pause(self) -> None:
        if not self.is_open:
            return
        if self.raw_player:
            self.raw_player.pause()
        else:
            self._command(f"pause {self.alias}", raise_on_error=False)
        self.paused = True

    def resume(self) -> None:
        if not self.is_open:
            return
        if self.raw_player:
            self.raw_player.resume()
        else:
            self._command(f"resume {self.alias}", raise_on_error=False)
        self.paused = False

    def stop(self) -> None:
        if not self.is_open:
            return
        if self.raw_player:
            self.raw_player.stop()
        else:
            self._command(f"stop {self.alias}", raise_on_error=False)
            self._command(f"seek {self.alias} to start", raise_on_error=False)
        self.paused = False

    def seek(self, milliseconds: int) -> None:
        if not self.is_open:
            return
        if self.raw_player:
            self.raw_player.seek(milliseconds)
            self.paused = self.raw_player.paused
            return
        position = max(0, int(milliseconds))
        was_paused = self.paused
        self._command(f"seek {self.alias} to {position}", raise_on_error=False)
        if not was_paused:
            self._command(f"play {self.alias}", raise_on_error=False)
        self.paused = was_paused

    def set_volume(self, value: int) -> None:
        if not self.is_open:
            return
        volume = max(0, min(1000, int(value)))
        if self.raw_player:
            self.raw_player.set_volume(volume)
        else:
            self._command(f"setaudio {self.alias} volume to {volume}", raise_on_error=False)

    def status(self, item: str) -> str:
        if not self.is_open:
            return ""
        if self.raw_player:
            if item == "mode":
                return self.raw_player.mode()
            if item == "position":
                return str(self.raw_player.position_ms())
            if item == "length":
                return str(self.raw_player.length_ms())
            return ""
        return self._command(f"status {self.alias} {item}", raise_on_error=False)

    def mode(self) -> str:
        return self.status("mode")

    def position_ms(self) -> int:
        try:
            return int(self.status("position") or 0)
        except ValueError:
            return 0

    def length_ms(self) -> int:
        try:
            return int(self.status("length") or 0)
        except ValueError:
            return 0


def format_time(milliseconds: int) -> str:
    seconds = max(0, milliseconds // 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"
