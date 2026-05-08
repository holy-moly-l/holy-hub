from __future__ import annotations

import atexit
import array
import audioop
import json
import math
import os
import queue
import secrets
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any

from bridge import (  # noqa: E402
    JsonDict,
    PROJECT_ROOT,
    call_method,
    count_audio_files,
    default_music_download_dir,
    fail,
    get_music_library,
    get_assistant_status,
    install_assistant_import_shims,
    ok,
    read_assistant_settings_file,
    require_confirmed,
    to_jsonable,
)

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


STATEFUL_METHODS = {
    "assistant.getRuntimeStatus",
    "assistant.startListening",
    "assistant.stopListening",
    "assistant.toggleListening",
    "assistant.sendTextCommand",
    "music.getStatus",
    "music.getLibrary",
    "music.playTrack",
    "music.pauseResume",
    "music.nextTrack",
    "music.previousTrack",
    "music.seek",
    "music.setVolume",
    "music.setOutputDevice",
    "remote.getStatus",
    "remote.startMobileServer",
    "remote.stopMobileServer",
    "remote.startCloudflareTunnel",
    "remote.stopCloudflareTunnel",
    "remote.publishGitHubMobileLink",
    "remote.startVpsRelay",
    "remote.stopVpsRelay",
    "camera.start",
    "camera.stop",
    "camera.stopDrag",
    "camera.getStatus",
    "camera.updateConfig",
    "smartLights.getStatus",
    "smartLights.setPower",
    "smartLights.setBrightness",
    "smartLights.setTemperature",
    "smartLights.setColor",
    "smartLights.setMode",
    "smartLights.setScene",
    "smartLights.setAllPower",
    "smartLights.setAllBrightness",
    "smartLights.setAllTemperature",
    "smartLights.setAllColor",
    "smartLights.setAllMode",
    "smartLights.setAllScene",
}


def clamp_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        number = default
    return max(minimum, min(maximum, number))


def format_time(milliseconds: int) -> str:
    seconds = max(0, int(milliseconds) // 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def read_settings() -> JsonDict:
    return read_assistant_settings_file()


def write_settings(settings: JsonDict) -> None:
    settings_path = PROJECT_ROOT / "assistant_settings.json"
    temp_path = settings_path.with_suffix(f"{settings_path.suffix}.tmp")
    with temp_path.open("w", encoding="utf-8", newline="\n") as settings_file:
        json.dump(settings, settings_file, ensure_ascii=False, indent=2, sort_keys=True)
        settings_file.write("\n")
    os.replace(temp_path, settings_path)


class HolyHubRuntime:
    def __init__(self) -> None:
        self.music_player: Any | None = None
        self.music_tracks: list[JsonDict] = []
        self.music_current_index: int | None = None
        self.music_volume = 72
        self.output_devices = self.discover_output_devices()
        self.output_device_label = next(iter(self.output_devices), "System")
        self.mobile_music_server: Any | None = None
        self.cloudflare_tunnel: Any | None = None
        self.vps_music_relay: Any | None = None
        self.camera_gesture_manager: Any | None = None
        self.mobile_friday_reply_id = 0
        self.mobile_friday_reply_text = ""
        self.command_voice_assistant: Any | None = None
        self.music_visualizer_step = 0
        self.music_visualizer_ripples: list[JsonDict] = []
        self.music_analysis_cache: dict[str, list[float]] = {}
        self.music_analysis_pending: set[str] = set()
        self.music_analysis_errors: dict[str, str] = {}
        self.music_analysis_lock = threading.Lock()
        self.favorite_indexes: set[int] = set()
        self.started_at = time.time()
        self.assistant_voice_thread: threading.Thread | None = None
        self.assistant_level_thread: threading.Thread | None = None
        self.assistant_voice_stop = threading.Event()
        self.assistant_voice_lock = threading.Lock()
        self.assistant_voice_running = False
        self.assistant_voice_armed = False
        self.assistant_voice_started_at = 0.0
        self.assistant_voice_last_error = ""
        self.assistant_voice_last_heard = ""
        self.assistant_voice_last_reply = ""
        self.assistant_voice_microphone = ""
        self.assistant_voice_messages: list[JsonDict] = []
        self.assistant_voice_levels: list[float] = [0.0] * 24
        self.assistant_voice_audio_level = 0.0

    def close(self) -> None:
        self.assistant_voice_stop.set()
        if self.vps_music_relay:
            self.vps_music_relay.stop()
            self.vps_music_relay = None
        if self.cloudflare_tunnel:
            self.cloudflare_tunnel.stop()
            self.cloudflare_tunnel = None
        if self.mobile_music_server:
            self.mobile_music_server.stop()
            self.mobile_music_server = None
        if self.music_player:
            self.music_player.close()
            self.music_player = None
        if self.camera_gesture_manager:
            self.camera_gesture_manager.stop()
            self.camera_gesture_manager = None

    def call(self, method: str, payload: JsonDict) -> Any:
        handlers = {
            "assistant.getRuntimeStatus": self.assistant_runtime_status,
            "assistant.startListening": self.assistant_start_listening,
            "assistant.stopListening": self.assistant_stop_listening,
            "assistant.toggleListening": self.assistant_toggle_listening,
            "music.getStatus": self.music_status,
            "assistant.sendTextCommand": self.assistant_send_text_command,
            "music.getLibrary": self.music_library,
            "music.playTrack": self.music_play_track,
            "music.pauseResume": self.music_pause_resume,
            "music.nextTrack": self.music_next_track,
            "music.previousTrack": self.music_previous_track,
            "music.seek": self.music_seek,
            "music.setVolume": self.music_set_volume,
            "music.setOutputDevice": self.music_set_output_device,
            "remote.getStatus": self.remote_status,
            "remote.startMobileServer": self.remote_start_mobile_server,
            "remote.stopMobileServer": self.remote_stop_mobile_server,
            "remote.startCloudflareTunnel": self.remote_start_cloudflare_tunnel,
            "remote.stopCloudflareTunnel": self.remote_stop_cloudflare_tunnel,
            "remote.publishGitHubMobileLink": self.remote_publish_github_mobile_link,
            "remote.startVpsRelay": self.remote_start_vps_relay,
            "remote.stopVpsRelay": self.remote_stop_vps_relay,
            "camera.start": self.camera_start,
            "camera.stop": self.camera_stop,
            "camera.stopDrag": self.camera_stop_drag,
            "camera.getStatus": self.camera_status,
            "camera.updateConfig": self.camera_update_config,
            "smartLights.getStatus": self.smart_lights_status,
            "smartLights.setPower": self.smart_lights_set_power,
            "smartLights.setBrightness": self.smart_lights_set_brightness,
            "smartLights.setTemperature": self.smart_lights_set_temperature,
            "smartLights.setColor": self.smart_lights_set_color,
            "smartLights.setMode": self.smart_lights_set_mode,
            "smartLights.setScene": self.smart_lights_set_scene,
            "smartLights.setAllPower": self.smart_lights_set_all_power,
            "smartLights.setAllBrightness": self.smart_lights_set_all_brightness,
            "smartLights.setAllTemperature": self.smart_lights_set_all_temperature,
            "smartLights.setAllColor": self.smart_lights_set_all_color,
            "smartLights.setAllMode": self.smart_lights_set_all_mode,
            "smartLights.setAllScene": self.smart_lights_set_all_scene,
        }
        return handlers[method](payload)

    def ensure_camera_gesture_manager(self) -> Any:
        if self.camera_gesture_manager is None:
            from camera_gesture_manager import CameraGestureManager

            self.camera_gesture_manager = CameraGestureManager()
        return self.camera_gesture_manager

    def assistant_send_text_command(self, payload: JsonDict) -> JsonDict:
        from assistant import AI_AGENT, VoiceAssistant, handle_command, normalize_speech_command
        from smart_lights_commands import handle_smart_light_command

        text = str(payload.get("text") or payload.get("command") or "").strip()
        if not text:
            raise ValueError("assistant.sendTextCommand requires text.")

        def on_say(reply_text: str) -> None:
            self.assistant_record_message("assistant", str(reply_text), "ok")

        if self.command_voice_assistant is None:
            self.command_voice_assistant = VoiceAssistant(on_say=on_say)
        else:
            self.command_voice_assistant.on_say = on_say
            self.command_voice_assistant.configure_tts()

        started_at = time.time()
        normalized = normalize_speech_command(text)
        self.assistant_record_message("user", text, "ok")

        light_reply = handle_smart_light_command(text)
        if light_reply is not None:
            self.command_voice_assistant.say(light_reply)
            self.mobile_friday_reply_id += 1
            self.mobile_friday_reply_text = light_reply
            return {
                "accepted": True,
                "normalized": normalized,
                "keepRunning": True,
                "messages": [light_reply],
                "reply": light_reply,
                "durationMs": int((time.time() - started_at) * 1000),
            }

        AI_AGENT.reload_settings()
        keep_running = handle_command(text, self.command_voice_assistant) if not bool(payload.get("dryRun")) else True
        reply = str(self.assistant_voice_last_reply or "")
        if reply:
            self.mobile_friday_reply_id += 1
            self.mobile_friday_reply_text = reply
        recent_assistant_messages = [
            str(item.get("text") or "")
            for item in self.assistant_voice_messages[-8:]
            if item.get("role") == "assistant" and item.get("text")
        ]
        return {
            "accepted": True,
            "normalized": normalized,
            "keepRunning": keep_running,
            "messages": recent_assistant_messages,
            "reply": reply,
            "durationMs": int((time.time() - started_at) * 1000),
        }

    def assistant_status(self, _: JsonDict) -> JsonDict:
        status = dict(get_assistant_status({}))
        with self.assistant_voice_lock:
            voice_running = self.assistant_voice_running
            last_error = self.assistant_voice_last_error
            last_heard = self.assistant_voice_last_heard
            last_reply = self.assistant_voice_last_reply
            armed = self.assistant_voice_armed
            started_at = self.assistant_voice_started_at
            microphone = self.assistant_voice_microphone
            recent_messages = list(self.assistant_voice_messages[-8:])
            levels = list(self.assistant_voice_levels)
            audio_level = float(self.assistant_voice_audio_level)
        status["listening"] = voice_running
        runtime = dict(status.get("runtime") or {})
        runtime.update(
            {
                "voiceLoopAttached": True,
                "voiceLoopRunning": voice_running,
                "armed": armed,
                "lastError": last_error,
                "lastHeard": last_heard,
                "lastReply": last_reply,
                "microphone": microphone,
                "audioLevel": audio_level,
                "visualizerLevels": levels,
                "uptimeSeconds": round(max(0.0, time.time() - started_at), 3) if voice_running and started_at else 0.0,
                "recentMessages": recent_messages,
                "note": "Voice loop is controlled by the runtime bridge and shared across Friday UI surfaces.",
            }
        )
        status["runtime"] = runtime
        return status

    def assistant_runtime_status(self, _: JsonDict) -> JsonDict:
        with self.assistant_voice_lock:
            voice_running = self.assistant_voice_running
            last_error = self.assistant_voice_last_error
            last_heard = self.assistant_voice_last_heard
            last_reply = self.assistant_voice_last_reply
            armed = self.assistant_voice_armed
            started_at = self.assistant_voice_started_at
            microphone = self.assistant_voice_microphone
            recent_messages = list(self.assistant_voice_messages[-8:])
            levels = list(self.assistant_voice_levels)
            audio_level = float(self.assistant_voice_audio_level)
        return {
            "listening": voice_running,
            "runtime": {
                "voiceLoopAttached": True,
                "voiceLoopRunning": voice_running,
                "armed": armed,
                "lastError": last_error,
                "lastHeard": last_heard,
                "lastReply": last_reply,
                "microphone": microphone,
                "audioLevel": audio_level,
                "visualizerLevels": levels,
                "uptimeSeconds": round(max(0.0, time.time() - started_at), 3) if voice_running and started_at else 0.0,
                "recentMessages": recent_messages,
                "note": "Voice loop is controlled by the runtime bridge and shared across Friday UI surfaces.",
            },
        }

    def assistant_start_listening(self, _: JsonDict) -> JsonDict:
        with self.assistant_voice_lock:
            thread = self.assistant_voice_thread
            if thread and thread.is_alive() and self.assistant_voice_running:
                return self.assistant_status({})
            self.assistant_voice_stop = threading.Event()
            self.assistant_voice_running = True
            self.assistant_voice_armed = False
            self.assistant_voice_started_at = time.time()
            self.assistant_voice_last_error = ""
            self.assistant_voice_last_heard = ""
            self.assistant_voice_last_reply = ""
            self.assistant_voice_messages = []
            self.assistant_voice_microphone = self.resolve_microphone_label()
            self.assistant_voice_levels = [0.0] * 24
            self.assistant_voice_audio_level = 0.0
            self.assistant_level_thread = threading.Thread(target=self.assistant_level_worker, name="holyhub-assistant-meter", daemon=True)
            self.assistant_level_thread.start()
            self.assistant_voice_thread = threading.Thread(target=self.assistant_voice_worker, name="holyhub-assistant-voice", daemon=True)
            self.assistant_voice_thread.start()
        return self.assistant_status({})

    def assistant_stop_listening(self, _: JsonDict) -> JsonDict:
        self.assistant_voice_stop.set()
        with self.assistant_voice_lock:
            self.assistant_voice_running = False
            self.assistant_voice_armed = False
            self.assistant_voice_levels = [0.0] * 24
            self.assistant_voice_audio_level = 0.0
        return self.assistant_status({})

    def assistant_toggle_listening(self, _: JsonDict) -> JsonDict:
        if self.assistant_voice_running:
            return self.assistant_stop_listening({})
        return self.assistant_start_listening({})

    def resolve_microphone_index(self) -> int | None:
        raw_value = str(read_settings().get("microphone_device_id") or "").strip()
        if not raw_value:
            return None
        try:
            selected_index = int(raw_value)
        except ValueError:
            return None
        try:
            import sounddevice as sd  # type: ignore[import-not-found]

            selected_device = sd.query_devices(selected_index)
            selected_name = str(selected_device.get("name", "") or "").strip().lower()
            hostapis = sd.query_hostapis()
            candidates: list[tuple[int, int]] = []
            for index, device in enumerate(sd.query_devices()):
                if int(device.get("max_input_channels", 0)) <= 0:
                    continue
                device_name = str(device.get("name", "") or "").strip().lower()
                if device_name != selected_name:
                    continue
                hostapi_index = int(device.get("hostapi", -1))
                hostapi_name = str(hostapis[hostapi_index]["name"]) if 0 <= hostapi_index < len(hostapis) else ""
                priority = {
                    "Windows WASAPI": 0,
                    "Windows WDM-KS": 1,
                    "Windows DirectSound": 2,
                    "MME": 3,
                }.get(hostapi_name, 10)
                candidates.append((priority, index))
            if candidates:
                candidates.sort()
                return candidates[0][1]
        except Exception:
            pass
        return selected_index

    def resolve_microphone_label(self) -> str:
        index = self.resolve_microphone_index()
        if index is None:
            return "System default"
        try:
            import sounddevice as sd  # type: ignore[import-not-found]

            device = sd.query_devices(index)
            name = str(device.get("name", f"Input {index}") or f"Input {index}").strip()
            return f"{index}: {name}"
        except Exception:
            return str(index)

    def assistant_record_message(self, role: str, text: str, tone: str = "info") -> None:
        if not text:
            return
        with self.assistant_voice_lock:
            self.assistant_voice_messages.append(
                {
                    "id": secrets.token_hex(6),
                    "role": role,
                    "text": text,
                    "time": time.strftime("%H:%M"),
                    "tone": tone,
                }
            )
            self.assistant_voice_messages = self.assistant_voice_messages[-20:]
            if role == "assistant":
                self.assistant_voice_last_reply = text

    def assistant_voice_worker(self) -> None:
        install_assistant_import_shims()
        try:
            import sounddevice as sd  # type: ignore[import-not-found]
            from assistant import AI_AGENT, KaldiRecognizer, Model, SAMPLE_RATE, VoiceAssistant, extract_command_from_wake_phrase, find_model_path, find_wake_word, handle_command
        except Exception as exc:  # noqa: BLE001
            with self.assistant_voice_lock:
                self.assistant_voice_running = False
                self.assistant_voice_last_error = f"Assistant runtime import failed: {exc}"
            return

        model_path = find_model_path()
        if not model_path:
            with self.assistant_voice_lock:
                self.assistant_voice_running = False
                self.assistant_voice_last_error = "Vosk model not found."
            return

        audio_queue: queue.Queue[bytes] = queue.Queue()
        device_index = self.resolve_microphone_index()
        resample_state: Any = None
        stream_samplerate = SAMPLE_RATE
        try:
            if device_index is not None:
                device_info = sd.query_devices(device_index)
                stream_samplerate = int(round(float(device_info.get("default_samplerate") or SAMPLE_RATE)))
        except Exception:
            stream_samplerate = SAMPLE_RATE

        def on_say(text: str) -> None:
            self.assistant_record_message("assistant", str(text), "ok")

        def callback(indata: Any, _frames: Any, _time_info: Any, status: Any) -> None:
            nonlocal resample_state
            if status:
                with self.assistant_voice_lock:
                    self.assistant_voice_last_error = f"Audio: {status}"
            try:
                raw_bytes = bytes(indata.tobytes() if hasattr(indata, "tobytes") else bytes(indata))
            except Exception:
                raw_bytes = b""
            if stream_samplerate != SAMPLE_RATE:
                try:
                    converted, resample_state = audioop.ratecv(raw_bytes, 2, 1, stream_samplerate, SAMPLE_RATE, resample_state)
                    audio_queue.put(converted)
                    return
                except Exception:
                    pass
            audio_queue.put(raw_bytes)

        try:
            AI_AGENT.reload_settings()
            recognizer = KaldiRecognizer(Model(model_path), SAMPLE_RATE)
            voice_assistant = VoiceAssistant(on_say=on_say)
            self.assistant_record_message("system", "Голосовой режим запущен. Скажи кодовое слово, потом команду.", "info")
            keep_running = True
            armed = False
            with sd.InputStream(
                samplerate=stream_samplerate,
                blocksize=max(2048, int(stream_samplerate / 4)),
                dtype="int16",
                channels=1,
                callback=callback,
                device=device_index,
            ):
                while not self.assistant_voice_stop.is_set() and keep_running:
                    try:
                        data = audio_queue.get(timeout=0.25)
                    except queue.Empty:
                        continue
                    if not recognizer.AcceptWaveform(data):
                        continue
                    result = json.loads(recognizer.Result())
                    phrase = str(result.get("text", "") or "").strip()
                    if not phrase:
                        continue
                    with self.assistant_voice_lock:
                        self.assistant_voice_last_heard = phrase
                        self.assistant_voice_armed = armed
                    self.assistant_record_message("user", phrase, "ok")
                    inline_command = extract_command_from_wake_phrase(phrase)
                    if armed:
                        AI_AGENT.reload_settings()
                        voice_assistant.configure_tts()
                        keep_running = handle_command(phrase, voice_assistant)
                        armed = False
                    elif inline_command:
                        AI_AGENT.reload_settings()
                        voice_assistant.configure_tts()
                        keep_running = handle_command(inline_command, voice_assistant)
                    elif find_wake_word(phrase):
                        armed = True
                        with self.assistant_voice_lock:
                            self.assistant_voice_armed = True
                        self.assistant_record_message("system", "Кодовое слово услышано. Жду команду.", "info")
                    with self.assistant_voice_lock:
                        self.assistant_voice_armed = armed
        except Exception as exc:  # noqa: BLE001
            with self.assistant_voice_lock:
                self.assistant_voice_last_error = str(exc)
            self.assistant_record_message("system", f"Ошибка голосового режима: {exc}", "error")
        finally:
            with self.assistant_voice_lock:
                self.assistant_voice_running = False
                self.assistant_voice_armed = False
                self.assistant_voice_levels = [0.0] * 24
                self.assistant_voice_audio_level = 0.0

    def assistant_level_worker(self) -> None:
        try:
            import sounddevice as sd  # type: ignore[import-not-found]
        except Exception as exc:  # noqa: BLE001
            with self.assistant_voice_lock:
                if not self.assistant_voice_last_error:
                    self.assistant_voice_last_error = f"Audio meter import failed: {exc}"
            return

        device_index = self.resolve_microphone_index()
        stream_samplerate = 44100
        try:
            if device_index is not None:
                device_info = sd.query_devices(device_index)
                stream_samplerate = int(round(float(device_info.get("default_samplerate") or 44100)))
        except Exception:
            stream_samplerate = 44100

        def callback(indata: Any, _frames: Any, _time_info: Any, status: Any) -> None:
            if status:
                with self.assistant_voice_lock:
                    self.assistant_voice_last_error = f"Audio meter: {status}"
            try:
                raw_bytes = bytes(indata.tobytes() if hasattr(indata, "tobytes") else bytes(indata))
                flat_samples = indata.reshape(-1) if hasattr(indata, "reshape") else array.array("h", raw_bytes)
                bucket_count = 24
                bucket_size = max(1, len(flat_samples) // bucket_count)
                levels: list[float] = []
                for index in range(bucket_count):
                    start = index * bucket_size
                    end = min(len(flat_samples), start + bucket_size)
                    bucket = flat_samples[start:end]
                    peak = 0.0
                    total = 0.0
                    for sample in bucket:
                        normalized = min(1.0, abs(int(sample)) / 32768.0)
                        peak = max(peak, normalized)
                        total += normalized * normalized
                    rms = math.sqrt(total / max(1, len(bucket)))
                    envelope = peak * 9.5 + rms * 13.0
                    shaped = max(0.0, min(1.0, math.pow(envelope, 0.72)))
                    levels.append(shaped)
                audio_level = max(levels, default=0.0)
                with self.assistant_voice_lock:
                    previous = self.assistant_voice_levels
                    self.assistant_voice_levels = [
                        max(0.0, min(1.0, (previous[index] if index < len(previous) else 0.0) * 0.24 + levels[index] * 0.76))
                        for index in range(bucket_count)
                    ]
                    self.assistant_voice_audio_level = max(0.0, min(1.0, self.assistant_voice_audio_level * 0.18 + audio_level * 0.82))
            except Exception:
                return

        try:
            with sd.InputStream(
                samplerate=stream_samplerate,
                blocksize=max(1024, int(stream_samplerate / 18)),
                dtype="int16",
                channels=1,
                callback=callback,
                device=device_index,
            ):
                while not self.assistant_voice_stop.is_set():
                    time.sleep(0.1)
        except Exception as exc:  # noqa: BLE001
            with self.assistant_voice_lock:
                if not self.assistant_voice_last_error:
                    self.assistant_voice_last_error = f"Audio meter failed: {exc}"

    def ensure_player(self) -> Any:
        if self.music_player is None:
            from music_player_manager import MciMusicPlayer

            self.music_player = MciMusicPlayer()
            self.music_player.set_output_device(self.output_devices.get(self.output_device_label))
        return self.music_player

    def discover_output_devices(self) -> dict[str, int | None]:
        devices: dict[str, int | None] = {"System": None}
        try:
            import sounddevice as sd  # type: ignore[import-not-found]

            for index, device in enumerate(sd.query_devices()):
                if int(device.get("max_output_channels", 0)) <= 0:
                    continue
                name = str(device.get("name", f"Device {index}")).strip()
                if name and name not in devices:
                    devices[name[:96]] = index
        except Exception:
            pass
        return devices

    def refresh_music_library(self, payload: JsonDict | None = None) -> list[JsonDict]:
        tracks = get_music_library(payload or {"limit": 600})
        for index, track in enumerate(tracks):
            track["index"] = index
            track.setdefault("id", os.path.normcase(os.path.abspath(str(track.get("path", "")))))
            track["favorite"] = index in self.favorite_indexes
        self.music_tracks = tracks
        if self.music_current_index is not None and self.music_current_index >= len(tracks):
            self.music_current_index = None
        return tracks

    def current_track(self) -> JsonDict | None:
        if self.music_current_index is None:
            return None
        if not self.music_tracks:
            self.refresh_music_library()
        if 0 <= self.music_current_index < len(self.music_tracks):
            return self.music_tracks[self.music_current_index]
        return None

    def music_mode(self) -> str:
        player = self.music_player
        if not player or not player.is_open:
            return "stopped"
        return str(player.mode() or ("paused" if player.paused else "playing")).lower()

    def music_status(self, _: JsonDict) -> JsonDict:
        if not self.music_tracks:
            self.refresh_music_library()
        track = self.current_track()
        player = self.music_player
        position = player.position_ms() if player and player.is_open else 0
        duration = player.length_ms() if player and player.is_open else int(track.get("duration_ms", 0) if track else 0)
        mode = self.music_mode()
        return {
            "ready": True,
            "playerAttached": True,
            "state": mode,
            "currentTrack": track,
            "positionMs": position,
            "durationMs": duration,
            "volume": self.music_volume,
            "outputDevice": self.output_device_label,
            "outputDevices": list(self.output_devices.keys()),
            "library": {"ok": True, "data": count_audio_files(), "error": None},
            "visualizer": self.mobile_music_visualizer_snapshot(position),
            "runtimeUptimeSeconds": round(time.time() - self.started_at, 3),
        }

    def music_library(self, payload: JsonDict) -> list[JsonDict]:
        return self.refresh_music_library(payload)

    def select_track(self, payload: JsonDict) -> tuple[int, JsonDict]:
        if not self.music_tracks:
            self.refresh_music_library()
        raw_index = payload.get("index")
        if raw_index is not None:
            index = clamp_int(raw_index, -1, -1, max(0, len(self.music_tracks) - 1))
            if 0 <= index < len(self.music_tracks):
                return index, self.music_tracks[index]

        wanted_path = os.path.normcase(os.path.abspath(str(payload.get("path") or payload.get("id") or "")))
        for index, track in enumerate(self.music_tracks):
            track_path = os.path.normcase(os.path.abspath(str(track.get("path", ""))))
            track_id = str(track.get("id", ""))
            if wanted_path and wanted_path in {track_path, track_id}:
                return index, track
        raise ValueError("Track is not in the local music library allowlist.")

    def play_index(self, index: int) -> JsonDict:
        if not self.music_tracks:
            self.refresh_music_library()
        if not (0 <= index < len(self.music_tracks)):
            raise ValueError("Track index is out of range.")
        track = self.music_tracks[index]
        path = str(track.get("path") or "")
        if not path or not os.path.isfile(path):
            raise FileNotFoundError("Selected track file is not available.")
        player = self.ensure_player()
        player.play(path)
        player.set_volume(self.music_volume * 10)
        self.music_current_index = index
        return self.music_status({})

    def music_play_track(self, payload: JsonDict) -> JsonDict:
        index, _track = self.select_track(payload)
        return self.play_index(index)

    def music_pause_resume(self, _: JsonDict) -> JsonDict:
        player = self.ensure_player()
        if not player.is_open:
            index = self.music_current_index if self.music_current_index is not None else 0
            return self.play_index(index)
        if player.paused or player.mode().lower() == "paused":
            player.resume()
        else:
            player.pause()
        return self.music_status({})

    def music_next_track(self, _: JsonDict) -> JsonDict:
        if not self.music_tracks:
            self.refresh_music_library()
        if not self.music_tracks:
            raise ValueError("Music library is empty.")
        index = self.music_current_index if self.music_current_index is not None else -1
        return self.play_index((index + 1) % len(self.music_tracks))

    def music_previous_track(self, _: JsonDict) -> JsonDict:
        if not self.music_tracks:
            self.refresh_music_library()
        if not self.music_tracks:
            raise ValueError("Music library is empty.")
        index = self.music_current_index if self.music_current_index is not None else 0
        return self.play_index((index - 1) % len(self.music_tracks))

    def music_seek(self, payload: JsonDict) -> JsonDict:
        player = self.ensure_player()
        if not player.is_open:
            return self.music_status({})
        duration = max(1, player.length_ms())
        raw = payload.get("positionMs", payload.get("position_ms", payload.get("position", 0)))
        position = clamp_int(raw, 0, 0, max(duration, 1))
        if "position" in payload:
            try:
                percent = float(payload.get("position") or 0)
            except (TypeError, ValueError):
                percent = 0
            if percent <= 100:
                position = int(duration * max(0.0, min(100.0, percent)) / 100)
        player.seek(position)
        return self.music_status({})

    def music_set_volume(self, payload: JsonDict) -> JsonDict:
        self.music_volume = clamp_int(payload.get("value", payload.get("volume", self.music_volume)), self.music_volume, 0, 100)
        if self.music_player and self.music_player.is_open:
            self.music_player.set_volume(self.music_volume * 10)
        return self.music_status({})

    def music_set_output_device(self, payload: JsonDict) -> JsonDict:
        label = str(payload.get("device") or payload.get("label") or self.output_device_label)
        if label not in self.output_devices:
            raise ValueError("Output device is not in the runtime allowlist.")
        previous_path = ""
        previous_position = 0
        was_paused = False
        if self.music_player and self.music_player.is_open:
            previous_path = self.music_player.current_path
            previous_position = self.music_player.position_ms()
            was_paused = self.music_player.paused
        self.output_device_label = label
        player = self.ensure_player()
        player.set_output_device(self.output_devices[label])
        if previous_path:
            player.play(previous_path)
            player.seek(previous_position)
            player.set_volume(self.music_volume * 10)
            if was_paused:
                player.pause()
        return self.music_status({})

    def mobile_music_library_snapshot(self) -> list[JsonDict]:
        return [
            {
                "id": index,
                "title": str(track.get("title") or ""),
                "duration_ms": int(track.get("duration_ms") or track.get("durationMs") or 0),
                "favorite": index in self.favorite_indexes,
            }
            for index, track in enumerate(self.refresh_music_library())
        ]

    def mobile_music_status_snapshot(self) -> JsonDict:
        status = self.music_status({})
        track = status.get("currentTrack") or {}
        return {
            "current_index": self.music_current_index,
            "title": track.get("title", "") if isinstance(track, dict) else "",
            "state": status["state"],
            "playing": status["state"] == "playing",
            "paused": status["state"] == "paused",
            "position_ms": status["positionMs"],
            "length_ms": status["durationMs"],
            "position_text": format_time(int(status["positionMs"])),
            "length_text": format_time(int(status["durationMs"])),
            "volume": self.music_volume,
            "output_device": self.output_device_label,
            "output_devices": list(self.output_devices.keys()),
            "favorite": self.music_current_index in self.favorite_indexes if self.music_current_index is not None else False,
            "playback_target": "pc",
            "friday_reply": {
                "id": self.mobile_friday_reply_id,
                "text": self.mobile_friday_reply_text,
            },
            "visualizer": status["visualizer"],
        }

    def mobile_music_visualizer_snapshot(self, position_ms: int) -> JsonDict:
        self.music_visualizer_step += 1
        track = self.current_track()
        path = str(track.get("path") or "") if isinstance(track, dict) else ""
        duration_ms = 0
        if isinstance(track, dict):
            duration_ms = int(track.get("duration_ms") or track.get("durationMs") or 0)
        if self.music_player and self.music_player.is_open:
            duration_ms = max(duration_ms, self.music_player.length_ms())

        analyzed_levels = self.music_analysis_levels(path)
        if analyzed_levels:
            levels_per_second = 30.0
            center = int(max(0, position_ms) / 1000 * levels_per_second)
            snapshot = self.level_window(analyzed_levels, center, 84)
            track_levels = self.downsample_levels(analyzed_levels, 1200)
            track_levels_per_second = len(track_levels) / max(1.0, duration_ms / 1000) if duration_ms else levels_per_second
            return {
                "levels": snapshot,
                "trackLevels": track_levels,
                "levelsPerSecond": track_levels_per_second,
                "rawLevelsPerSecond": levels_per_second,
                "pulse": max(snapshot, default=0.0),
                "ripples": self.music_visualizer_ripples[-8:],
                "positionMs": position_ms,
                "durationMs": duration_ms,
                "source": "audio-analysis",
                "pending": False,
                "error": self.music_analysis_errors.get(os.path.normcase(os.path.abspath(path))),
            }

        active = self.music_mode() == "playing"
        baseline = 0.11 if active else 0.06
        levels = []
        for index in range(84):
            wave = math.sin(self.music_visualizer_step * 0.2 + index * 0.45) * 0.055
            ripple = math.sin(self.music_visualizer_step * 0.11 + index * 0.13) * 0.035
            levels.append(max(0.0, min(1.0, baseline + wave + ripple)))
        return {
            "levels": levels,
            "pulse": max(levels, default=baseline),
            "ripples": self.music_visualizer_ripples[-8:],
            "positionMs": position_ms,
            "durationMs": duration_ms,
            "source": "pending-analysis" if path else "fallback",
            "pending": bool(path),
            "error": self.music_analysis_errors.get(os.path.normcase(os.path.abspath(path))) if path else None,
        }

    def music_analysis_levels(self, path: str) -> list[float] | None:
        if not path or not os.path.isfile(path):
            return None
        key = os.path.normcase(os.path.abspath(path))
        with self.music_analysis_lock:
            cached = self.music_analysis_cache.get(key)
            if cached is not None:
                return cached
            if key in self.music_analysis_pending:
                return None
            self.music_analysis_pending.add(key)

        def analyze() -> None:
            try:
                from music_player_manager import analyze_audio_levels

                levels = analyze_audio_levels(path)
                with self.music_analysis_lock:
                    self.music_analysis_cache[key] = levels
                    self.music_analysis_errors.pop(key, None)
            except Exception as exc:  # noqa: BLE001 - visualizer must never break playback status.
                with self.music_analysis_lock:
                    self.music_analysis_errors[key] = str(exc)
            finally:
                with self.music_analysis_lock:
                    self.music_analysis_pending.discard(key)

        threading.Thread(target=analyze, daemon=True).start()
        return None

    @staticmethod
    def level_window(levels: list[float], start: int, count: int) -> list[float]:
        if not levels:
            return []
        start = max(0, min(start, max(0, len(levels) - 1)))
        end = min(len(levels), start + count)
        window = levels[start:end]
        if len(window) < count:
            window.extend([0.0] * (count - len(window)))
        return [max(0.0, min(1.0, float(level))) for level in window]

    @staticmethod
    def downsample_levels(levels: list[float], target_count: int) -> list[float]:
        if len(levels) <= target_count:
            return [max(0.0, min(1.0, float(level))) for level in levels]
        bucket_size = len(levels) / target_count
        downsampled: list[float] = []
        for index in range(target_count):
            start = int(index * bucket_size)
            end = max(start + 1, int((index + 1) * bucket_size))
            bucket = levels[start:end]
            downsampled.append(max(bucket) if bucket else 0.0)
        return [max(0.0, min(1.0, float(level))) for level in downsampled]

    def mobile_music_play_index(self, index: int) -> None:
        self.play_index(index)

    def mobile_music_control(self, action: str) -> None:
        action = action.strip().lower()
        if action in {"toggle", "play_pause", "pause"}:
            self.music_pause_resume({})
        elif action in {"next", "forward"}:
            self.music_next_track({})
        elif action in {"previous", "prev", "back"}:
            self.music_previous_track({})

    def mobile_music_set_volume(self, value: int) -> None:
        self.music_set_volume({"value": value})

    def mobile_music_seek(self, position_ms: int) -> None:
        self.music_seek({"positionMs": position_ms})

    def mobile_music_set_output_device(self, label: str) -> None:
        self.music_set_output_device({"device": label})

    def mobile_music_visualizer_interaction(self, action: str, x_ratio: float, y_ratio: float) -> None:
        self.music_visualizer_ripples.append(
            {
                "action": action[:24],
                "x": max(0.0, min(1.0, float(x_ratio))),
                "y": max(0.0, min(1.0, float(y_ratio))),
                "at": time.time(),
            }
        )
        self.music_visualizer_ripples = self.music_visualizer_ripples[-12:]

    def mobile_music_toggle_favorite(self, index: int | None = None) -> None:
        selected = index if index is not None and index >= 0 else self.music_current_index
        if selected is None:
            return
        if selected in self.favorite_indexes:
            self.favorite_indexes.remove(selected)
        else:
            self.favorite_indexes.add(selected)

    def mobile_friday_command(self, text: str) -> None:
        self.mobile_friday_reply_id += 1
        self.mobile_friday_reply_text = f"Command received by Electron runtime: {text[:120]}"

    def mobile_music_sync_pc_to_server(self, *_args: Any) -> None:
        return

    def mobile_music_sync_server_to_pc(self, *_args: Any) -> None:
        return

    def ensure_mobile_server(self) -> Any:
        if self.mobile_music_server is None:
            from mobile_music_server import MobileMusicServer

            self.mobile_music_server = MobileMusicServer(self)
        return self.mobile_music_server

    def ensure_cloudflare(self) -> Any:
        if self.cloudflare_tunnel is None:
            from cloudflare_tunnel import CloudflareQuickTunnel

            self.cloudflare_tunnel = CloudflareQuickTunnel(PROJECT_ROOT / "tools")
        return self.cloudflare_tunnel

    def remote_status(self, _: JsonDict) -> JsonDict:
        settings = read_settings()
        server = self.mobile_music_server
        tunnel = self.cloudflare_tunnel
        relay = self.vps_music_relay
        local_url = server.url if server else ""
        cloudflare_url = tunnel.url if tunnel and tunnel.is_running() else ""
        raw_url = str(settings.get("github_mobile_raw_url", "") or "")
        html_url = str(settings.get("github_mobile_html_url", "") or "")
        return {
            "mobileServer": {
                "attached": True,
                "running": bool(server and server.port),
                "localUrl": local_url,
                "url": local_url,
                "urls": server.urls if server else [],
                "pairCode": server.pair_code if server else "",
                "port": server.port if server else "",
                "connectedClients": 0,
            },
            "cloudflareTunnel": {
                "attached": True,
                "running": bool(tunnel and tunnel.is_running()),
                "publicUrl": cloudflare_url,
                "url": cloudflare_url,
                "lastOutput": tunnel.last_output() if tunnel else "",
                "lastError": "",
            },
            "githubMobileLink": {
                "configured": bool(settings.get("github_mobile_token") or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")),
                "gistId": str(settings.get("github_mobile_gist_id", "") or ""),
                "rawUrl": raw_url,
                "htmlUrl": html_url,
            },
            "vpsRelay": {
                "attached": True,
                "running": bool(relay and relay.is_running()),
                "serverUrl": relay.server_url if relay else str(settings.get("vps_relay_url", "") or ""),
                "defaultServerUrl": self.default_relay_url(),
                "lastOkTime": time.strftime("%H:%M:%S", time.localtime(relay.last_ok_at)) if relay and relay.last_ok_at else "",
                "lastError": relay.last_error if relay else "",
            },
        }

    def default_relay_url(self) -> str:
        from vps_music_relay import DEFAULT_RELAY_SERVER_URL

        return DEFAULT_RELAY_SERVER_URL

    def remote_start_mobile_server(self, payload: JsonDict) -> JsonDict:
        require_confirmed(payload, "remote.startMobileServer")
        server = self.ensure_mobile_server()
        server.start()
        return self.remote_status({})

    def remote_stop_mobile_server(self, payload: JsonDict) -> JsonDict:
        require_confirmed(payload, "remote.stopMobileServer")
        if self.mobile_music_server:
            self.mobile_music_server.stop()
            self.mobile_music_server = None
        return self.remote_status({})

    def remote_start_cloudflare_tunnel(self, payload: JsonDict) -> JsonDict:
        require_confirmed(payload, "remote.startCloudflareTunnel")
        server = self.ensure_mobile_server()
        server.start()
        tunnel = self.ensure_cloudflare()
        public_url = tunnel.start(f"http://127.0.0.1:{server.port}")
        settings = read_settings()
        settings["github_mobile_url"] = public_url
        write_settings(settings)
        return self.remote_status({})

    def remote_stop_cloudflare_tunnel(self, payload: JsonDict) -> JsonDict:
        require_confirmed(payload, "remote.stopCloudflareTunnel")
        if self.cloudflare_tunnel:
            self.cloudflare_tunnel.stop()
        return self.remote_status({})

    def remote_publish_github_mobile_link(self, payload: JsonDict) -> JsonDict:
        require_confirmed(payload, "remote.publishGitHubMobileLink")
        from github_mobile_link import GitHubMobileLink, create_or_update_mobile_link_gist, now_stamp

        server = self.ensure_mobile_server()
        server.start()
        settings = read_settings()
        token = str(settings.get("github_mobile_token") or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
        url = (
            str(settings.get("github_mobile_url") or "").strip()
            or (self.cloudflare_tunnel.url if self.cloudflare_tunnel and self.cloudflare_tunnel.is_running() else "")
            or server.url
        )
        gist_id = str(settings.get("github_mobile_gist_id") or "").strip()
        result = create_or_update_mobile_link_gist(token, gist_id, GitHubMobileLink(url=url, code=server.pair_code, updated_at=now_stamp()))
        settings["github_mobile_gist_id"] = result.gist_id
        settings["github_mobile_raw_url"] = result.raw_url
        settings["github_mobile_html_url"] = result.html_url
        settings["github_mobile_url"] = url
        write_settings(settings)
        return {
            "gistId": result.gist_id,
            "htmlUrl": result.html_url,
            "rawUrl": result.raw_url,
            "url": url,
            "pairCode": server.pair_code,
        }

    def remote_start_vps_relay(self, payload: JsonDict) -> JsonDict:
        require_confirmed(payload, "remote.startVpsRelay")
        from vps_music_relay import DEFAULT_RELAY_SECRET, VpsMusicRelayClient

        server = self.ensure_mobile_server()
        server.start()
        settings = read_settings()
        server_url = str(settings.get("vps_relay_url") or self.default_relay_url()).strip()
        secret = str(settings.get("vps_relay_secret") or DEFAULT_RELAY_SECRET or secrets.token_urlsafe(24)).strip()
        settings["vps_relay_url"] = server_url
        settings["vps_relay_secret"] = secret
        write_settings(settings)
        self.vps_music_relay = VpsMusicRelayClient(self, server_url, secret)
        self.vps_music_relay.start()
        return self.remote_status({})

    def remote_stop_vps_relay(self, payload: JsonDict) -> JsonDict:
        require_confirmed(payload, "remote.stopVpsRelay")
        if self.vps_music_relay:
            self.vps_music_relay.stop()
            self.vps_music_relay = None
        return self.remote_status({})

    def camera_start(self, payload: JsonDict) -> JsonDict:
        return self.ensure_camera_gesture_manager().start(payload)

    def camera_stop(self, _: JsonDict) -> JsonDict:
        if self.camera_gesture_manager is None:
            return self.ensure_camera_gesture_manager().get_status()
        return self.camera_gesture_manager.stop()

    def camera_stop_drag(self, _: JsonDict) -> JsonDict:
        return self.ensure_camera_gesture_manager().stop_drag_mode()

    def camera_status(self, _: JsonDict) -> JsonDict:
        return self.ensure_camera_gesture_manager().get_status()

    def smart_lights_settings(self) -> JsonDict:
        settings = read_settings()
        return {
            "endpoint": settings.get("smartlife_endpoint") or settings.get("tuya_endpoint") or "https://openapi.tuyaeu.com",
            "access_id": settings.get("smartlife_access_id") or settings.get("tuya_access_id") or "",
            "access_secret": settings.get("smartlife_access_secret") or settings.get("tuya_access_secret") or "",
            "devices": settings.get("smartlife_devices") or settings.get("tuya_devices") or [],
            "sensor_devices": settings.get("smartlife_sensor_devices") or settings.get("tuya_sensor_devices") or [],
        }

    def smart_lights_client_and_devices(self) -> tuple[Any, list[Any]]:
        from smart_lights_manager import TuyaCloudClient, parse_devices

        settings = self.smart_lights_settings()
        devices = parse_devices(settings.get("devices"))
        client = TuyaCloudClient(
            access_id=str(settings.get("access_id") or ""),
            access_secret=str(settings.get("access_secret") or ""),
            endpoint=str(settings.get("endpoint") or ""),
        )
        return client, devices

    def smart_lights_status(self, _: JsonDict) -> JsonDict:
        from smart_lights_manager import device_status, parse_devices, smart_sensor_status

        client, devices = self.smart_lights_client_and_devices()
        settings = self.smart_lights_settings()
        sensor_devices = parse_devices(settings.get("sensor_devices"))
        configured = client.configured() and bool(devices or sensor_devices)
        result: JsonDict = {
            "configured": configured,
            "endpoint": client.endpoint,
            "deviceCount": len(devices),
            "sensorCount": len(sensor_devices),
            "devices": [],
            "sensors": [],
            "error": "",
        }
        if not configured:
            result["error"] = "SmartLife/Tuya credentials or device IDs are not configured."
            return result

        lights = []
        errors = []
        for device in devices:
            try:
                lights.append(device_status(client, device))
            except Exception as exc:  # noqa: BLE001 - one offline light should not hide others.
                errors.append({"id": device.id, "name": device.name, "message": str(exc)})
                lights.append(
                    {
                        "id": device.id,
                        "name": device.name,
                        "online": False,
                        "power": False,
                        "brightness": None,
                        "temperature": None,
                        "error": str(exc),
                    }
                )
        result["devices"] = lights

        sensors = []
        for device in sensor_devices:
            try:
                sensors.append(smart_sensor_status(client, device))
            except Exception as exc:  # noqa: BLE001 - one offline sensor should not hide others.
                errors.append({"id": device.id, "name": device.name, "message": str(exc)})
                sensors.append(
                    {
                        "id": device.id,
                        "name": device.name,
                        "online": False,
                        "temperature": None,
                        "humidity": None,
                        "battery": None,
                        "unit": "°C",
                        "error": str(exc),
                    }
                )
        result["sensors"] = sensors
        result["errors"] = errors
        if errors:
            result["error"] = errors[0]["message"]
        return result

    def smart_lights_find_device(self, payload: JsonDict) -> tuple[Any, Any]:
        client, devices = self.smart_lights_client_and_devices()
        wanted = str(payload.get("id") or payload.get("deviceId") or "").strip()
        if not wanted:
            raise ValueError("Smart light action requires device id.")
        for device in devices:
            if device.id == wanted:
                return client, device
        raise ValueError("Smart light device is not in the configured allowlist.")

    def smart_lights_apply_to_all(self, command_factory: Any) -> JsonDict:
        from smart_lights_manager import device_info, send_commands_with_retry

        client, devices = self.smart_lights_client_and_devices()
        if not client.configured() or not devices:
            raise ValueError("SmartLife/Tuya credentials or device IDs are not configured.")

        errors: list[JsonDict] = []
        client.token()
        for device in devices:
            try:
                info = device_info(client, device)
                if info and not bool(info.get("online")):
                    raise RuntimeError("Device is offline in Tuya Cloud.")
                command_batches = command_factory(device)
                if not isinstance(command_batches, list):
                    raise ValueError("Smart light command factory must return a list.")
                if command_batches and isinstance(command_batches[0], dict):
                    command_batches = [command_batches]
                for commands in command_batches:
                    send_commands_with_retry(client, device, commands)
                    time.sleep(0.22)
                time.sleep(0.18)
            except Exception as exc:  # noqa: BLE001 - collect every device failure instead of stopping the group.
                errors.append({"id": device.id, "name": device.name, "ok": False, "message": str(exc)})
                time.sleep(0.18)

        time.sleep(0.55)
        status = self.smart_lights_status({})
        status["syncErrors"] = errors
        if errors:
            status["error"] = "; ".join(f"{error['name']}: {error['message']}" for error in errors)
        return status

    def smart_lights_set_power(self, payload: JsonDict) -> JsonDict:
        from smart_lights_manager import send_commands

        client, device = self.smart_lights_find_device(payload)
        send_commands(client, device, [{"code": device.power_code, "value": bool(payload.get("value"))}])
        return self.smart_lights_status({})

    def smart_lights_set_brightness(self, payload: JsonDict) -> JsonDict:
        from smart_lights_manager import percent_to_tuya, send_commands

        client, device = self.smart_lights_find_device(payload)
        send_commands(client, device, [{"code": device.brightness_code, "value": percent_to_tuya(payload.get("value"))}])
        return self.smart_lights_status({})

    def smart_lights_set_temperature(self, payload: JsonDict) -> JsonDict:
        from smart_lights_manager import percent_to_tuya, send_commands

        client, device = self.smart_lights_find_device(payload)
        send_commands(client, device, [{"code": device.temperature_code, "value": percent_to_tuya(payload.get("value"))}])
        return self.smart_lights_status({})

    def smart_lights_set_color(self, payload: JsonDict) -> JsonDict:
        from smart_lights_manager import color_payload, send_commands

        client, device = self.smart_lights_find_device(payload)
        commands = [
            {"code": device.power_code, "value": True},
            {"code": device.mode_code, "value": "colour"},
            {"code": device.color_code, "value": color_payload(payload.get("color") or payload.get("value"), payload.get("brightness"))},
        ]
        send_commands(client, device, commands)
        return self.smart_lights_status({})

    def smart_lights_set_mode(self, payload: JsonDict) -> JsonDict:
        from smart_lights_manager import normalize_mode, send_commands

        client, device = self.smart_lights_find_device(payload)
        mode = normalize_mode(payload.get("mode") or payload.get("value"))
        commands = [
            {"code": device.power_code, "value": True},
            {"code": device.mode_code, "value": mode},
        ]
        send_commands(client, device, commands)
        return self.smart_lights_status({})

    def smart_lights_set_scene(self, payload: JsonDict) -> JsonDict:
        from smart_lights_manager import scene_payload, send_commands

        client, device = self.smart_lights_find_device(payload)
        commands = [
            {"code": device.power_code, "value": True},
            {"code": device.mode_code, "value": "scene"},
            {"code": device.scene_code, "value": scene_payload(payload.get("scene") or payload.get("value"))},
        ]
        send_commands(client, device, commands)
        return self.smart_lights_status({})

    def smart_lights_set_all_power(self, payload: JsonDict) -> JsonDict:
        value = bool(payload.get("value"))
        return self.smart_lights_apply_to_all(lambda device: [{"code": device.power_code, "value": value}])

    def smart_lights_set_all_brightness(self, payload: JsonDict) -> JsonDict:
        from smart_lights_manager import percent_to_tuya

        value = percent_to_tuya(payload.get("value"))
        return self.smart_lights_apply_to_all(lambda device: [{"code": device.brightness_code, "value": value}])

    def smart_lights_set_all_temperature(self, payload: JsonDict) -> JsonDict:
        from smart_lights_manager import percent_to_tuya

        value = percent_to_tuya(payload.get("value"))
        return self.smart_lights_apply_to_all(lambda device: [{"code": device.temperature_code, "value": value}])

    def smart_lights_set_all_color(self, payload: JsonDict) -> JsonDict:
        from smart_lights_manager import color_payload

        color = color_payload(payload.get("color") or payload.get("value"), payload.get("brightness"))
        return self.smart_lights_apply_to_all(
            lambda device: [
                [{"code": device.power_code, "value": True}],
                [{"code": device.mode_code, "value": "colour"}],
                [{"code": device.color_code, "value": color}],
            ]
        )

    def smart_lights_set_all_mode(self, payload: JsonDict) -> JsonDict:
        from smart_lights_manager import normalize_mode

        mode = normalize_mode(payload.get("mode") or payload.get("value"))
        return self.smart_lights_apply_to_all(
            lambda device: [
                [{"code": device.power_code, "value": True}],
                [{"code": device.mode_code, "value": mode}],
            ]
        )

    def smart_lights_set_all_scene(self, payload: JsonDict) -> JsonDict:
        from smart_lights_manager import scene_payload

        scene = scene_payload(payload.get("scene") or payload.get("value"))
        return self.smart_lights_apply_to_all(
            lambda device: [
                [{"code": device.power_code, "value": True}],
                [{"code": device.mode_code, "value": "scene"}],
                [{"code": device.scene_code, "value": scene}],
            ]
        )

    def camera_update_config(self, payload: JsonDict) -> JsonDict:
        return self.ensure_camera_gesture_manager().update_config(payload)


RUNTIME = HolyHubRuntime()
atexit.register(RUNTIME.close)
READ_BRIDGE_MODE = os.environ.get("HOLY_HUB_BRIDGE_ROLE") == "read"
PRINT_LOCK = threading.Lock()


def start_runtime_services() -> None:
    if READ_BRIDGE_MODE:
        return
    try:
        RUNTIME.assistant_start_listening({})
    except Exception as exc:  # noqa: BLE001
        with RUNTIME.assistant_voice_lock:
            RUNTIME.assistant_voice_running = False
            RUNTIME.assistant_voice_armed = False
            RUNTIME.assistant_voice_last_error = f"Autostart failed: {exc}"


def call_runtime_method(method: str, payload: JsonDict | None = None) -> JsonDict:
    if READ_BRIDGE_MODE and method in STATEFUL_METHODS:
        return fail("METHOD_NOT_ALLOWED", f"Stateful method '{method}' is not available on the read bridge.", method)
    if method in STATEFUL_METHODS:
        try:
            return ok(to_jsonable(RUNTIME.call(method, payload or {})), method)
        except Exception as exc:  # noqa: BLE001
            return fail(exc.__class__.__name__, str(exc), method, {"traceback": traceback.format_exc(limit=8)})
    return call_method(method, payload or {})


def handle_request_line(raw_line: str) -> tuple[Any, JsonDict]:
    try:
        request = json.loads(raw_line)
        if not isinstance(request, dict):
            raise ValueError("Runtime request must be a JSON object.")
        request_id = request.get("id")
        method = str(request.get("method") or "")
        payload = request.get("payload") if isinstance(request.get("payload"), dict) else {}
        return request_id, call_runtime_method(method, payload)
    except Exception as exc:  # noqa: BLE001
        return None, fail(exc.__class__.__name__, str(exc), "runtime.unknown", {"traceback": traceback.format_exc(limit=8)})


def write_response(request_id: Any, response: JsonDict) -> None:
    with PRINT_LOCK:
        print(json.dumps({"id": request_id, "response": response}, ensure_ascii=False, separators=(",", ":")), flush=True)


def handle_read_request(raw_line: str) -> None:
    request_id, response = handle_request_line(raw_line)
    write_response(request_id, response)


def serve() -> int:
    start_runtime_services()
    for raw_line in sys.stdin:
        raw_line = raw_line.strip()
        if not raw_line:
            continue
        if READ_BRIDGE_MODE:
            threading.Thread(target=handle_read_request, args=(raw_line,), daemon=True).start()
            continue
        request_id, response = handle_request_line(raw_line)
        write_response(request_id, response)
    return 0


if __name__ == "__main__":
    raise SystemExit(serve())
