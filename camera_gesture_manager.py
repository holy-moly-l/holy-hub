from __future__ import annotations

import base64
import threading
import time
import traceback
from dataclasses import asdict, dataclass
from typing import Any

from gesture_action_router import GestureActionRouter


@dataclass
class CameraConfig:
    camera_index: int = 0
    enabled_actions: bool = False
    cooldown_ms: int = 1000
    sensitivity: float = 0.16
    confidence_threshold: float = 0.58
    preview_width: int = 960
    capture_width: int = 1280
    capture_height: int = 720
    target_fps: int = 90
    process_width: int = 480
    drag_sensitivity: float = 2.6
    protect_self_window: bool = False
    two_finger_hold_ms: int = 500
    drag_timeout_ms: int = 1000
    maximize_cooldown_ms: int = 2200
    face_tracking_enabled: bool = True
    gaze_sensitivity: float = 1.15
    face_focus_enabled: bool = True
    face_focus_hold_ms: int = 450
    face_focus_cooldown_ms: int = 1600
    volume_gesture_enabled: bool = True
    volume_gesture_cooldown_ms: int = 800
    volume_gesture_steps: int = 3
    monitor_power_enabled: bool = True
    face_absence_timeout_ms: int = 10000


@dataclass
class GestureSample:
    x: float
    y: float
    at: float


FINGER_TIPS = (4, 8, 12, 16, 20)
FINGER_PIPS = (3, 6, 10, 14, 18)


def _empty_status() -> dict[str, Any]:
    return {
        "enabled": False,
        "running": False,
        "cameraStatus": "disabled",
        "frameWidth": 0,
        "frameHeight": 0,
        "captureFps": 0.0,
        "processingFps": 0.0,
        "hands": [],
        "lastGesture": "",
        "lastAction": None,
        "cooldownRemainingMs": 0,
        "confidence": 0.0,
        "error": "",
        "previewJpeg": "",
        "mode": "gesture",
        "windowDrag": {
            "activeWindowTitle": "",
            "activeWindowHwnd": None,
            "dx": 0,
            "dy": 0,
            "sensitivity": 2.6,
            "error": "",
            "protectSelfWindow": False,
            "actionsEnabled": False,
            "holdMs": 0,
            "neededHoldMs": 500,
            "reason": "",
            "startError": "",
            "dragCooldownRemainingMs": 0,
        },
        "faceTracking": {
            "enabled": True,
            "detected": False,
            "faceCenterX": 0.0,
            "faceCenterY": 0.0,
            "yawScore": 0.0,
            "screenX": 0.5,
            "direction": "unknown",
            "lookedMonitor": None,
            "monitors": [],
            "reason": "not_started",
            "focusEnabled": True,
            "focusStableMs": 0,
            "focusCooldownRemainingMs": 0,
            "lastFocusAction": None,
            "faceMissingMs": 0,
            "monitorPowerEnabled": True,
            "monitorsOff": False,
            "lastMonitorPowerAction": None,
        },
        "gestureControl": {
            "volumeGestureEnabled": True,
            "lastVolumeGesture": "",
            "lastVolumeAction": None,
            "volumeCooldownRemainingMs": 0,
            "circleProgress": 0,
        },
        "futureModes": {
            "window_drag": {
                "implemented": True,
                "states": ["two_finger_hold", "window_drag_armed", "window_drag_active", "window_drag_end"],
            }
        },
    }


class CameraGestureManager:
    def __init__(self) -> None:
        self.config = CameraConfig()
        self.router = GestureActionRouter()
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._capture: Any | None = None
        self._status = _empty_status()
        self._samples: list[GestureSample] = []
        self._last_gesture_at = 0.0
        self._last_preview_at = 0.0
        self._last_preview_jpeg = ""
        self._drag_mode = "gesture"
        self._two_finger_since: float | None = None
        self._two_finger_anchor: tuple[float, float] | None = None
        self._drag_hwnd: int | None = None
        self._drag_window_title = ""
        self._drag_initial_rect: dict[str, int] | None = None
        self._drag_anchor: tuple[float, float] | None = None
        self._drag_last_seen_at = 0.0
        self._drag_last_move_at = 0.0
        self._drag_dx = 0
        self._drag_dy = 0
        self._drag_error = ""
        self._drag_reason = ""
        self._drag_hold_ms = 0
        self._drag_block_until = 0.0
        self._face_focus_direction_since: float | None = None
        self._face_focus_last_direction = ""
        self._face_focus_block_until = 0.0
        self._face_focus_stable_ms = 0
        self._face_focus_last_action: dict[str, Any] | None = None
        self._circle_samples: list[GestureSample] = []
        self._last_volume_at = 0.0
        self._last_volume_gesture = ""
        self._last_volume_action: dict[str, Any] | None = None
        self._circle_progress = 0
        self._face_missing_since: float | None = None
        self._monitors_off = False
        self._last_monitor_power_action: dict[str, Any] | None = None

    def start(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        self.update_config(payload or {})
        with self._lock:
            if self._thread and self._thread.is_alive():
                return self.get_status()
            self._finish_window_drag("stopped_by_user")
            self._stop_event.clear()
            self._status.update(
                {
                    "enabled": True,
                    "running": False,
                    "cameraStatus": "starting",
                    "error": "",
                    "lastGesture": "",
                    "lastAction": None,
                    "mode": self._drag_mode,
                    "windowDrag": self._window_drag_status(),
                }
            )
            self._thread = threading.Thread(target=self._run, name="HolyHubCameraGesture", daemon=True)
            self._thread.start()
        return self.get_status()

    def stop(self) -> dict[str, Any]:
        self._stop_event.set()
        thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=2.0)
        self._release_capture()
        with self._lock:
            self._thread = None
            self._samples = []
            self._finish_window_drag("stopped_by_user")
            self._status.update(
                {
                    "enabled": False,
                    "running": False,
                    "cameraStatus": "disabled",
                    "hands": [],
                    "previewJpeg": "",
                    "cooldownRemainingMs": 0,
                    "mode": self._drag_mode,
                    "windowDrag": self._window_drag_status(),
                }
            )
            self._last_preview_jpeg = ""
            self._last_preview_at = 0.0
        return self.get_status()

    def is_running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def update_config(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if "cameraIndex" in payload or "camera_index" in payload:
                self.config.camera_index = _clamp_int(payload.get("cameraIndex", payload.get("camera_index")), 0, 0, 8)
            if "enabledActions" in payload or "enabled_actions" in payload:
                self.config.enabled_actions = bool(payload.get("enabledActions", payload.get("enabled_actions")))
            if "cooldownMs" in payload or "cooldown_ms" in payload:
                self.config.cooldown_ms = _clamp_int(payload.get("cooldownMs", payload.get("cooldown_ms")), 1000, 1000, 5000)
            if "sensitivity" in payload:
                self.config.sensitivity = _clamp_float(payload.get("sensitivity"), 0.16, 0.05, 0.5)
            if "confidenceThreshold" in payload or "confidence_threshold" in payload:
                self.config.confidence_threshold = _clamp_float(
                    payload.get("confidenceThreshold", payload.get("confidence_threshold")), 0.58, 0.3, 0.95
                )
            if "captureWidth" in payload or "capture_width" in payload:
                self.config.capture_width = _clamp_int(payload.get("captureWidth", payload.get("capture_width")), 1280, 320, 3840)
            if "captureHeight" in payload or "capture_height" in payload:
                self.config.capture_height = _clamp_int(payload.get("captureHeight", payload.get("capture_height")), 720, 240, 2160)
            if "targetFps" in payload or "target_fps" in payload:
                self.config.target_fps = _clamp_int(payload.get("targetFps", payload.get("target_fps")), 90, 15, 120)
            if "processWidth" in payload or "process_width" in payload:
                self.config.process_width = _clamp_int(payload.get("processWidth", payload.get("process_width")), 480, 320, 1280)
            if "dragSensitivity" in payload or "drag_sensitivity" in payload:
                self.config.drag_sensitivity = _clamp_float(
                    payload.get("dragSensitivity", payload.get("drag_sensitivity")), 2.6, 0.2, 6.0
                )
            if "protectSelfWindow" in payload or "protect_self_window" in payload:
                self.config.protect_self_window = bool(payload.get("protectSelfWindow", payload.get("protect_self_window")))
            if "twoFingerHoldMs" in payload or "two_finger_hold_ms" in payload:
                self.config.two_finger_hold_ms = _clamp_int(
                    payload.get("twoFingerHoldMs", payload.get("two_finger_hold_ms")), 500, 300, 1500
                )
            if "dragTimeoutMs" in payload or "drag_timeout_ms" in payload:
                self.config.drag_timeout_ms = _clamp_int(payload.get("dragTimeoutMs", payload.get("drag_timeout_ms")), 1000, 500, 3000)
            if "faceTrackingEnabled" in payload or "face_tracking_enabled" in payload:
                self.config.face_tracking_enabled = bool(payload.get("faceTrackingEnabled", payload.get("face_tracking_enabled")))
            if "gazeSensitivity" in payload or "gaze_sensitivity" in payload:
                self.config.gaze_sensitivity = _clamp_float(
                    payload.get("gazeSensitivity", payload.get("gaze_sensitivity")), 1.15, 0.4, 2.5
                )
            if "faceFocusEnabled" in payload or "face_focus_enabled" in payload:
                self.config.face_focus_enabled = bool(payload.get("faceFocusEnabled", payload.get("face_focus_enabled")))
            if "faceFocusHoldMs" in payload or "face_focus_hold_ms" in payload:
                self.config.face_focus_hold_ms = _clamp_int(
                    payload.get("faceFocusHoldMs", payload.get("face_focus_hold_ms")), 450, 250, 2000
                )
            if "faceFocusCooldownMs" in payload or "face_focus_cooldown_ms" in payload:
                self.config.face_focus_cooldown_ms = _clamp_int(
                    payload.get("faceFocusCooldownMs", payload.get("face_focus_cooldown_ms")), 1600, 500, 5000
                )
            if "volumeGestureEnabled" in payload or "volume_gesture_enabled" in payload:
                self.config.volume_gesture_enabled = bool(payload.get("volumeGestureEnabled", payload.get("volume_gesture_enabled")))
            if "volumeGestureCooldownMs" in payload or "volume_gesture_cooldown_ms" in payload:
                self.config.volume_gesture_cooldown_ms = _clamp_int(
                    payload.get("volumeGestureCooldownMs", payload.get("volume_gesture_cooldown_ms")), 800, 300, 3000
                )
            if "volumeGestureSteps" in payload or "volume_gesture_steps" in payload:
                self.config.volume_gesture_steps = _clamp_int(payload.get("volumeGestureSteps", payload.get("volume_gesture_steps")), 3, 1, 10)
            if "monitorPowerEnabled" in payload or "monitor_power_enabled" in payload:
                self.config.monitor_power_enabled = bool(payload.get("monitorPowerEnabled", payload.get("monitor_power_enabled")))
            if "faceAbsenceTimeoutMs" in payload or "face_absence_timeout_ms" in payload:
                self.config.face_absence_timeout_ms = _clamp_int(
                    payload.get("faceAbsenceTimeoutMs", payload.get("face_absence_timeout_ms")), 10000, 3000, 60000
                )
            self.router.set_enabled(self.config.enabled_actions)
            self._status["enabled"] = self.config.enabled_actions
            self._status["config"] = asdict(self.config)
        return self.get_status()

    def stop_drag_mode(self) -> dict[str, Any]:
        with self._lock:
            self._finish_window_drag("stopped_by_user")
            self._status["mode"] = self._drag_mode
            self._status["windowDrag"] = self._window_drag_status()
        return self.get_status()

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            status = dict(self._status)
            status["running"] = self.is_running() and self._status.get("cameraStatus") not in {"disabled", "error", "no_camera"}
            status["enabled"] = self.config.enabled_actions
            status["config"] = asdict(self.config)
            status["cooldownRemainingMs"] = self._cooldown_remaining_ms()
            if self.router.last_action:
                status["lastAction"] = asdict(self.router.last_action)
            return status

    def _run(self) -> None:
        try:
            import cv2  # type: ignore[import-not-found]
            import mediapipe as mp  # type: ignore[import-not-found]
        except Exception as exc:  # noqa: BLE001
            self._set_error(f"Camera dependencies are unavailable: {exc}")
            return

        try:
            capture = self._open_capture(cv2)
            if capture is None:
                return
            bad_frame_count = 0

            hands = mp.solutions.hands.Hands(
                static_image_mode=False,
                max_num_hands=1,
                model_complexity=0,
                min_detection_confidence=self.config.confidence_threshold,
                min_tracking_confidence=0.45,
            )
            face_mesh = mp.solutions.face_mesh.FaceMesh(
                static_image_mode=False,
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.45,
                min_tracking_confidence=0.45,
            )

            with self._lock:
                self._status.update({"running": True, "cameraStatus": "running", "error": ""})

            while not self._stop_event.is_set():
                frame_started_at = time.perf_counter()
                if capture is None:
                    capture = self._open_capture(cv2, quiet=True)
                    time.sleep(0.05)
                    continue
                ok, frame = capture.read()
                if not ok or frame is None:
                    bad_frame_count += 1
                    if bad_frame_count >= 12:
                        self._release_capture()
                        time.sleep(0.12)
                        capture = self._open_capture(cv2, quiet=True)
                        bad_frame_count = 0
                        if capture is None:
                            time.sleep(0.25)
                    else:
                        with self._lock:
                            self._status.update(
                                {
                                    "running": True,
                                    "cameraStatus": "no_frame",
                                    "error": "",
                                    "hands": [],
                                    "lastGesture": "no_hand",
                                    "mode": self._drag_mode,
                                    "windowDrag": self._window_drag_status(),
                                    "faceTracking": self._empty_face_tracking("no_frame"),
                                    "gestureControl": self._gesture_control_status(),
                                }
                            )
                        time.sleep(0.015)
                    continue
                bad_frame_count = 0

                height, width = frame.shape[:2]
                rgb = cv2.cvtColor(self._processing_frame(cv2, frame), cv2.COLOR_BGR2RGB)
                hands_result = hands.process(rgb)
                face_result = face_mesh.process(rgb) if self.config.face_tracking_enabled else None
                hands_payload = self._extract_hands(hands_result)
                face_tracking = self._extract_face_tracking(face_result)
                self._maybe_update_monitor_power(face_tracking)
                self._maybe_focus_from_face(face_tracking)
                gesture, confidence = self._classify(hands_payload, width, height)
                action_result = None

                if gesture in {"swipe_left", "swipe_right"} and self._cooldown_remaining_ms() <= 0:
                    self._last_gesture_at = time.monotonic()
                    action_result = self.router.route(gesture)

                preview = self._preview_for_status(cv2, frame)
                camera_status = self._camera_status(hands_payload, gesture, action_result)
                with self._lock:
                    self._status.update(
                        {
                            "running": True,
                            "cameraStatus": camera_status,
                            "frameWidth": width,
                            "frameHeight": height,
                            "captureFps": self._capture_fps(capture),
                            "processingFps": round(1.0 / max(0.001, time.perf_counter() - frame_started_at), 1),
                            "hands": hands_payload,
                            "lastGesture": gesture,
                            "lastAction": asdict(action_result) if action_result else self._status.get("lastAction"),
                            "confidence": confidence,
                            "error": "",
                            "previewJpeg": preview,
                            "mode": self._drag_mode,
                            "windowDrag": self._window_drag_status(),
                            "faceTracking": face_tracking,
                            "gestureControl": self._gesture_control_status(),
                        }
                    )
                time.sleep(0.001)
        except Exception as exc:  # noqa: BLE001
            self._set_error(f"{exc}\n{traceback.format_exc(limit=4)}")
        finally:
            self._release_capture()
            with self._lock:
                if self._status.get("cameraStatus") not in {"error", "no_camera"}:
                    self._status["running"] = False
                    self._status["cameraStatus"] = "disabled"

    def _extract_hands(self, result: Any) -> list[dict[str, Any]]:
        if not result.multi_hand_landmarks:
            return []
        hands_payload = []
        handedness_values = result.multi_handedness or []
        for hand_index, hand_landmarks in enumerate(result.multi_hand_landmarks):
            category = handedness_values[hand_index].classification[0] if hand_index < len(handedness_values) else None
            hands_payload.append(
                {
                    "handedness": str(category.label if category else "Unknown"),
                    "score": float(category.score if category else 0.0),
                    "landmarks": [
                        {"index": index, "x": float(point.x), "y": float(point.y), "z": float(point.z)}
                        for index, point in enumerate(hand_landmarks.landmark)
                    ],
                }
            )
        return hands_payload

    def _empty_face_tracking(self, reason: str = "no_face") -> dict[str, Any]:
        return {
            "enabled": self.config.face_tracking_enabled,
            "detected": False,
            "faceCenterX": 0.0,
            "faceCenterY": 0.0,
            "yawScore": 0.0,
            "screenX": 0.5,
            "direction": "unknown",
            "lookedMonitor": None,
            "monitors": self._monitors_snapshot(),
            "reason": reason,
            "focusEnabled": self.config.face_focus_enabled and self.config.enabled_actions,
            "focusStableMs": self._face_focus_stable_ms,
            "focusCooldownRemainingMs": self._face_focus_cooldown_remaining_ms(),
            "lastFocusAction": self._face_focus_last_action,
            "faceMissingMs": self._face_missing_ms(),
            "monitorPowerEnabled": self.config.monitor_power_enabled and self.config.enabled_actions,
            "monitorsOff": self._monitors_off,
            "lastMonitorPowerAction": self._last_monitor_power_action,
        }

    def _extract_face_tracking(self, result: Any) -> dict[str, Any]:
        if not self.config.face_tracking_enabled:
            return self._empty_face_tracking("disabled")
        if result is None or not getattr(result, "multi_face_landmarks", None):
            return self._empty_face_tracking("no_face")

        landmarks = result.multi_face_landmarks[0].landmark
        if len(landmarks) < 264:
            return self._empty_face_tracking("insufficient_landmarks")

        left_eye = landmarks[33]
        right_eye = landmarks[263]
        nose_tip = landmarks[1]
        chin = landmarks[152] if len(landmarks) > 152 else nose_tip
        forehead = landmarks[10] if len(landmarks) > 10 else nose_tip

        eye_mid_x = (float(left_eye.x) + float(right_eye.x)) / 2
        eye_span = max(0.05, abs(float(right_eye.x) - float(left_eye.x)))
        raw_yaw = (float(nose_tip.x) - eye_mid_x) / eye_span
        yaw_score = max(-1.0, min(1.0, raw_yaw * self.config.gaze_sensitivity))

        # Preview is mirrored for the user, so invert the camera-space yaw to
        # map "my left/right" to monitor left/right.
        screen_x = max(0.0, min(1.0, 0.5 - yaw_score * 0.5))
        direction = "center"
        if screen_x < 0.36:
            direction = "left"
        elif screen_x > 0.64:
            direction = "right"

        monitors = self._monitors_snapshot()
        looked_monitor = self._monitor_for_screen_x(monitors, screen_x)
        return {
            "enabled": True,
            "detected": True,
            "faceCenterX": round((float(left_eye.x) + float(right_eye.x) + float(nose_tip.x)) / 3, 4),
            "faceCenterY": round((float(forehead.y) + float(chin.y)) / 2, 4),
            "yawScore": round(yaw_score, 4),
            "screenX": round(screen_x, 4),
            "direction": direction,
            "lookedMonitor": looked_monitor,
            "monitors": monitors,
            "reason": "estimated_from_face_mesh",
            "focusEnabled": self.config.face_focus_enabled and self.config.enabled_actions,
            "focusStableMs": self._face_focus_stable_ms,
            "focusCooldownRemainingMs": self._face_focus_cooldown_remaining_ms(),
            "lastFocusAction": self._face_focus_last_action,
            "faceMissingMs": self._face_missing_ms(),
            "monitorPowerEnabled": self.config.monitor_power_enabled and self.config.enabled_actions,
            "monitorsOff": self._monitors_off,
            "lastMonitorPowerAction": self._last_monitor_power_action,
        }

    def _maybe_update_monitor_power(self, face_tracking: dict[str, Any]) -> None:
        now = time.monotonic()
        if not self.config.monitor_power_enabled or not self.config.enabled_actions:
            self._face_missing_since = None
            return

        if face_tracking.get("detected"):
            self._face_missing_since = None
            if self._monitors_off:
                try:
                    import window_manager

                    result = window_manager.set_monitors_power(True)
                    self._last_monitor_power_action = {"ok": True, "message": "Monitors woke because face returned.", "at": time.time(), "data": result}
                except Exception as exc:  # noqa: BLE001
                    self._last_monitor_power_action = {"ok": False, "message": str(exc), "at": time.time(), "data": None}
                self._monitors_off = False
            return

        if self._face_missing_since is None:
            self._face_missing_since = now
            return
        if self._monitors_off:
            return
        if int((now - self._face_missing_since) * 1000) < self.config.face_absence_timeout_ms:
            return

        try:
            import window_manager

            result = window_manager.set_monitors_power(False)
            self._last_monitor_power_action = {"ok": True, "message": "Monitors turned off because face was missing.", "at": time.time(), "data": result}
            self._monitors_off = True
        except Exception as exc:  # noqa: BLE001
            self._last_monitor_power_action = {"ok": False, "message": str(exc), "at": time.time(), "data": None}

    def _face_missing_ms(self) -> int:
        if self._face_missing_since is None:
            return 0
        return max(0, int((time.monotonic() - self._face_missing_since) * 1000))

    def _maybe_focus_from_face(self, face_tracking: dict[str, Any]) -> None:
        now = time.monotonic()
        if self._drag_mode != "gesture":
            self._face_focus_direction_since = None
            self._face_focus_last_direction = ""
            self._face_focus_stable_ms = 0
            return
        if not self.config.face_focus_enabled or not self.config.enabled_actions:
            self._face_focus_direction_since = None
            self._face_focus_last_direction = ""
            self._face_focus_stable_ms = 0
            return
        if now < self._face_focus_block_until:
            return
        if not face_tracking.get("detected"):
            self._face_focus_direction_since = None
            self._face_focus_last_direction = ""
            self._face_focus_stable_ms = 0
            return

        direction = str(face_tracking.get("direction") or "")
        if direction not in {"center", "right"}:
            self._face_focus_direction_since = None
            self._face_focus_last_direction = direction
            self._face_focus_stable_ms = 0
            return

        if self._face_focus_last_direction != direction or self._face_focus_direction_since is None:
            self._face_focus_last_direction = direction
            self._face_focus_direction_since = now
            self._face_focus_stable_ms = 0
            return

        self._face_focus_stable_ms = int((now - self._face_focus_direction_since) * 1000)
        if self._face_focus_stable_ms < self.config.face_focus_hold_ms:
            return

        try:
            import window_manager

            if direction == "center":
                result = window_manager.focus_top_window_on_first_monitor()
                message = "Focused first monitor window."
            else:
                result = window_manager.focus_top_window_on_second_monitor()
                message = "Focused second monitor window."
            self._face_focus_last_action = {
                "ok": True,
                "message": message,
                "at": time.time(),
                "data": result,
            }
        except Exception as exc:  # noqa: BLE001
            self._face_focus_last_action = {"ok": False, "message": str(exc), "at": time.time(), "data": None}
        self._face_focus_block_until = now + self.config.face_focus_cooldown_ms / 1000
        self._face_focus_direction_since = None
        self._face_focus_stable_ms = 0

    def _face_focus_cooldown_remaining_ms(self) -> int:
        return max(0, int((self._face_focus_block_until - time.monotonic()) * 1000))

    @staticmethod
    def _monitor_for_screen_x(monitors: list[dict[str, Any]], screen_x: float) -> dict[str, Any] | None:
        if not monitors:
            return None
        ordered = sorted(monitors, key=lambda monitor: (int(monitor.get("x", 0)), int(monitor.get("y", 0))))
        index = min(len(ordered) - 1, max(0, int(screen_x * len(ordered))))
        return ordered[index]

    @staticmethod
    def _monitors_snapshot() -> list[dict[str, Any]]:
        try:
            import window_manager

            return window_manager.get_monitors()
        except Exception:
            return []

    def _classify(self, hands_payload: list[dict[str, Any]], frame_width: int, frame_height: int) -> tuple[str, float]:
        if not hands_payload:
            self._samples = []
            if self._drag_mode != "gesture" and not self._drag_timed_out():
                return self._drag_mode, 0.0
            self._finish_window_drag("no_hand" if self._drag_mode == "gesture" else "timeout")
            return "no_hand", 0.0

        hand = hands_payload[0]
        landmarks = hand.get("landmarks", [])
        if len(landmarks) < 21:
            if self._drag_mode != "gesture" and not self._drag_timed_out():
                return self._drag_mode, 0.0
            self._finish_window_drag("invalid_landmarks" if self._drag_mode == "gesture" else "timeout")
            return "no_hand", 0.0

        extended = self._extended_finger_count(landmarks)
        score = float(hand.get("score") or 0.0)
        two_finger = self._is_two_finger_pose(landmarks) and score >= self.config.confidence_threshold
        open_palm = extended >= 3 and score >= self.config.confidence_threshold

        if two_finger:
            self._circle_samples = []
            self._samples = []
            return self._handle_two_finger_drag(self._hand_anchor(landmarks), frame_width, frame_height), score

        if open_palm:
            self._circle_samples = []
            if self._drag_mode != "gesture":
                self._finish_window_drag("gesture_changed")
            center_x = sum(float(landmarks[index]["x"]) for index in (0, 5, 9, 13, 17)) / 5
            center_y = sum(float(landmarks[index]["y"]) for index in (0, 5, 9, 13, 17)) / 5
            now = time.monotonic()
            self._samples = [sample for sample in self._samples if now - sample.at <= 0.7]
            self._samples.append(GestureSample(center_x, center_y, now))

            swipe = self._detect_swipe()
            if swipe:
                self._samples = []
                return swipe, 0.9
            return "open_palm", score

        self._samples = []
        circle = self._handle_volume_circle(landmarks, score)
        if circle:
            return circle, score
        if extended <= 1 and score >= self.config.confidence_threshold:
            self._circle_samples = []
            if self._drag_mode != "gesture":
                self._finish_window_drag("gesture_changed")
            return "fist", score
        if self._drag_mode != "gesture":
            if self._drag_timed_out():
                self._finish_window_drag("timeout")
                return "hand_detected", score
            return self._drag_mode, score
        self._circle_samples = []
        return "hand_detected", score

    def _handle_volume_circle(self, landmarks: list[dict[str, Any]], score: float) -> str:
        if not self.config.volume_gesture_enabled or not self.config.enabled_actions:
            self._circle_samples = []
            self._circle_progress = 0
            return ""
        if score < self.config.confidence_threshold:
            self._circle_samples = []
            self._circle_progress = 0
            return ""
        if not self._is_index_only_pose(landmarks):
            self._circle_samples = []
            self._circle_progress = 0
            return ""

        now = time.monotonic()
        self._circle_samples = [sample for sample in self._circle_samples if now - sample.at <= 1.8]
        self._circle_samples.append(GestureSample(float(landmarks[8]["x"]), float(landmarks[8]["y"]), now))
        direction = self._detect_circle_direction()
        if not direction:
            return "one_finger"
        if self._volume_cooldown_remaining_ms() > 0:
            return "volume_circle_wait"

        self._last_volume_at = now
        self._circle_samples = []
        self._circle_progress = 0
        self._send_volume_action(direction)
        return "volume_up" if direction == "up" else "volume_down"

    def _detect_circle_direction(self) -> str:
        samples = self._circle_samples
        if len(samples) < 10:
            self._circle_progress = 0
            return ""
        elapsed = samples[-1].at - samples[0].at
        if elapsed < 0.45 or elapsed > 1.8:
            return ""
        center_x = sum(sample.x for sample in samples) / len(samples)
        center_y = sum(sample.y for sample in samples) / len(samples)
        radii = [((sample.x - center_x) ** 2 + (sample.y - center_y) ** 2) ** 0.5 for sample in samples]
        if sum(radii) / len(radii) < 0.035:
            self._circle_progress = 0
            return ""

        import math

        angles = [math.atan2(sample.y - center_y, sample.x - center_x) for sample in samples]
        total = 0.0
        previous = angles[0]
        for angle in angles[1:]:
            delta = angle - previous
            while delta > math.pi:
                delta -= math.tau
            while delta < -math.pi:
                delta += math.tau
            total += delta
            previous = angle
        self._circle_progress = int(min(100, abs(total) / (math.tau * 0.82) * 100))
        if abs(total) < math.tau * 0.82:
            return ""
        return "up" if total > 0 else "down"

    def _send_volume_action(self, direction: str) -> None:
        try:
            import window_manager

            result = window_manager.adjust_system_volume(direction, self.config.volume_gesture_steps)
            self._last_volume_gesture = "clockwise" if direction == "up" else "counter_clockwise"
            self._last_volume_action = {"ok": True, "message": f"Volume {direction}.", "at": time.time(), "data": result}
        except Exception as exc:  # noqa: BLE001
            self._last_volume_action = {"ok": False, "message": str(exc), "at": time.time(), "data": None}

    def _volume_cooldown_remaining_ms(self) -> int:
        return max(0, self.config.volume_gesture_cooldown_ms - int((time.monotonic() - self._last_volume_at) * 1000))

    def _gesture_control_status(self) -> dict[str, Any]:
        return {
            "volumeGestureEnabled": self.config.volume_gesture_enabled and self.config.enabled_actions,
            "lastVolumeGesture": self._last_volume_gesture,
            "lastVolumeAction": self._last_volume_action,
            "volumeCooldownRemainingMs": self._volume_cooldown_remaining_ms(),
            "circleProgress": self._circle_progress,
        }

    def _handle_two_finger_drag(self, anchor: tuple[float, float], frame_width: int, frame_height: int) -> str:
        now = time.monotonic()
        self._drag_last_seen_at = now

        if now < self._drag_block_until:
            self._drag_hold_ms = 0
            self._drag_reason = "maximize_cooldown"
            return "window_drag_cooldown"

        if not self.config.enabled_actions:
            self._drag_reason = "actions_disabled"
            self._drag_hold_ms = 0
            self._finish_window_drag("actions_disabled")
            return "two_finger_hold"

        if self._two_finger_since is None:
            self._two_finger_since = now
            self._two_finger_anchor = anchor
            self._drag_mode = "gesture"
            self._drag_reason = "holding_two_fingers"
            self._drag_hold_ms = 0
            return "two_finger_hold"

        held_ms = int((now - self._two_finger_since) * 1000)
        self._drag_hold_ms = held_ms
        if held_ms < self.config.two_finger_hold_ms:
            self._drag_mode = "gesture"
            self._drag_reason = "holding_two_fingers"
            return "two_finger_hold"

        if self._drag_mode == "gesture":
            self._drag_mode = "window_drag_armed"
            self._drag_reason = "armed"

        if self._drag_mode == "window_drag_armed":
            self._start_window_drag(anchor)

        if self._drag_mode == "window_drag_active":
            self._update_window_drag(anchor, frame_width, frame_height)
            return "window_drag_active"

        return self._drag_mode

    def _start_window_drag(self, anchor: tuple[float, float]) -> None:
        try:
            import window_manager

            active = window_manager.get_active_movable_window(protect_self_window=self.config.protect_self_window)
            rect = active.get("rect") or {}
            hwnd = int(active.get("hwnd") or 0)
            if not hwnd:
                raise RuntimeError("Active window handle is invalid.")
            if active.get("maximized"):
                window_manager.restore_window(hwnd)
                time.sleep(0.05)
                rect = window_manager.get_window_rect(hwnd)
            left = int(rect.get("left", 0))
            top = int(rect.get("top", 0))
            right = int(rect.get("right", left + int(rect.get("width", 0))))
            bottom = int(rect.get("bottom", top + int(rect.get("height", 0))))
            self._drag_hwnd = hwnd
            self._drag_window_title = str(active.get("title") or "")
            self._drag_initial_rect = {
                "left": left,
                "top": top,
                "width": max(1, right - left),
                "height": max(1, bottom - top),
            }
            self._drag_anchor = anchor
            self._drag_dx = 0
            self._drag_dy = 0
            self._drag_error = ""
            self._drag_reason = "active"
            self._drag_mode = "window_drag_active"
        except Exception as exc:  # noqa: BLE001
            self._drag_error = str(exc)
            self._drag_reason = f"start_failed: {exc}"
            self._drag_mode = "gesture"
            self._two_finger_since = None
            self._two_finger_anchor = None

    def _update_window_drag(self, anchor: tuple[float, float], frame_width: int, frame_height: int) -> None:
        now = time.monotonic()
        if self._drag_timed_out():
            self._finish_window_drag("timeout")
            return
        move_fps = min(90, max(60, self.config.target_fps))
        if now - self._drag_last_move_at < 1 / move_fps:
            return
        if not self._drag_hwnd or not self._drag_initial_rect or not self._drag_anchor:
            self._finish_window_drag("missing_drag_context")
            return

        self._drag_last_move_at = now
        self._drag_dx = int((self._drag_anchor[0] - anchor[0]) * frame_width * self.config.drag_sensitivity)
        self._drag_dy = int((anchor[1] - self._drag_anchor[1]) * frame_height * self.config.drag_sensitivity)
        left = int(self._drag_initial_rect["left"] + self._drag_dx)
        top = int(self._drag_initial_rect["top"] + self._drag_dy)
        try:
            import window_manager

            width = int(self._drag_initial_rect["width"])
            height = int(self._drag_initial_rect["height"])
            monitor = window_manager.monitor_for_rect(left, top, width, height)
            monitor_top = int(monitor.get("y", 0))
            # Windows often reports invisible window borders a few pixels
            # outside the monitor. Treat maximize as intentional only after
            # a clear upward drag beyond that normal frame padding.
            if self._drag_dy < -24 and top < monitor_top - 24:
                window_manager.maximize_window(self._drag_hwnd)
                self._drag_block_until = time.monotonic() + self.config.maximize_cooldown_ms / 1000
                self._finish_window_drag("maximized_at_top_edge")
                return
            window_manager.move_window(
                self._drag_hwnd,
                left,
                top,
                width,
                height,
            )
        except Exception as exc:  # noqa: BLE001
            self._drag_error = str(exc)
            self._finish_window_drag(str(exc))

    def _drag_timed_out(self) -> bool:
        if not self._drag_last_seen_at:
            return False
        return time.monotonic() - self._drag_last_seen_at > self.config.drag_timeout_ms / 1000

    def _finish_window_drag(self, reason: str = "") -> None:
        self._drag_mode = "gesture"
        self._two_finger_since = None
        self._two_finger_anchor = None
        self._drag_hwnd = None
        self._drag_window_title = ""
        self._drag_initial_rect = None
        self._drag_anchor = None
        self._drag_last_move_at = 0.0
        self._drag_dx = 0
        self._drag_dy = 0
        self._drag_hold_ms = 0
        if reason in {"no_hand", "gesture_changed", "actions_disabled", "invalid_landmarks", "stopped_by_user", "maximized_at_top_edge"}:
            self._drag_error = ""
            self._drag_reason = reason
        elif reason:
            self._drag_error = reason
            self._drag_reason = reason

    def _window_drag_status(self) -> dict[str, Any]:
        return {
            "activeWindowTitle": self._drag_window_title,
            "activeWindowHwnd": self._drag_hwnd,
            "dx": self._drag_dx,
            "dy": self._drag_dy,
            "sensitivity": self.config.drag_sensitivity,
            "error": self._drag_error,
            "protectSelfWindow": self.config.protect_self_window,
            "actionsEnabled": self.config.enabled_actions,
            "holdMs": self._drag_hold_ms,
            "neededHoldMs": self.config.two_finger_hold_ms,
            "reason": self._drag_reason,
            "startError": self._drag_error,
            "dragCooldownRemainingMs": max(0, int((self._drag_block_until - time.monotonic()) * 1000)),
        }

    def _detect_swipe(self) -> str:
        if len(self._samples) < 3:
            return ""
        first = self._samples[0]
        last = self._samples[-1]
        elapsed = last.at - first.at
        if elapsed < 0.12 or elapsed > 0.62:
            return ""
        dx = last.x - first.x
        dy = last.y - first.y
        threshold = self.config.sensitivity
        vertical_threshold = threshold * 0.95
        if abs(dx) > threshold and abs(dy) < vertical_threshold:
            return "swipe_right" if dx > 0 else "swipe_left"
        return ""

    def _configure_capture(self, cv2: Any, capture: Any) -> None:
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, float(self.config.capture_width))
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, float(self.config.capture_height))
        capture.set(cv2.CAP_PROP_FPS, float(self.config.target_fps))
        capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        try:
            capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        except Exception:
            pass

    def _open_capture(self, cv2: Any, quiet: bool = False) -> Any | None:
        capture = cv2.VideoCapture(self.config.camera_index, cv2.CAP_DSHOW)
        self._configure_capture(cv2, capture)
        if not capture.isOpened():
            try:
                capture.release()
            except Exception:
                pass
            if quiet:
                with self._lock:
                    self._status.update({"running": True, "cameraStatus": "reconnecting", "error": ""})
            else:
                self._set_error(f"Camera index {self.config.camera_index} is unavailable.", status="no_camera")
            return None
        self._capture = capture
        with self._lock:
            self._status.update({"running": True, "cameraStatus": "running", "error": ""})
        return capture

    def _processing_frame(self, cv2: Any, frame: Any) -> Any:
        height, width = frame.shape[:2]
        target_width = min(max(320, self.config.process_width), width)
        if target_width >= width:
            return frame
        ratio = target_width / max(1, width)
        return cv2.resize(frame, (target_width, max(1, int(height * ratio))))

    @staticmethod
    def _capture_fps(capture: Any) -> float:
        try:
            value = float(capture.get(5))
        except Exception:
            return 0.0
        return round(value, 1) if value > 0 else 0.0

    @staticmethod
    def _extended_finger_count(landmarks: list[dict[str, Any]]) -> int:
        extended = 0
        for tip, pip in zip(FINGER_TIPS, FINGER_PIPS, strict=False):
            if float(landmarks[tip]["y"]) < float(landmarks[pip]["y"]):
                extended += 1
        return extended

    @staticmethod
    def _finger_is_up(landmarks: list[dict[str, Any]], tip: int, pip: int, margin: float = 0.015) -> bool:
        return float(landmarks[tip]["y"]) < float(landmarks[pip]["y"]) - margin

    def _is_two_finger_pose(self, landmarks: list[dict[str, Any]]) -> bool:
        index_up = self._finger_is_up(landmarks, 8, 6, 0.012)
        middle_up = self._finger_is_up(landmarks, 12, 10, 0.012)
        ring_up = self._finger_is_up(landmarks, 16, 14, 0.004)
        pinky_up = self._finger_is_up(landmarks, 20, 18, 0.004)
        thumb_up = abs(float(landmarks[4]["x"]) - float(landmarks[3]["x"])) > 0.055 and float(landmarks[4]["y"]) < float(landmarks[3]["y"])
        return index_up and middle_up and not ring_up and not pinky_up and not thumb_up

    def _is_index_only_pose(self, landmarks: list[dict[str, Any]]) -> bool:
        index_up = self._finger_is_up(landmarks, 8, 6, 0.012)
        middle_up = self._finger_is_up(landmarks, 12, 10, 0.004)
        ring_up = self._finger_is_up(landmarks, 16, 14, 0.004)
        pinky_up = self._finger_is_up(landmarks, 20, 18, 0.004)
        return index_up and not middle_up and not ring_up and not pinky_up

    @staticmethod
    def _hand_anchor(landmarks: list[dict[str, Any]]) -> tuple[float, float]:
        return (
            (float(landmarks[8]["x"]) + float(landmarks[12]["x"])) / 2,
            (float(landmarks[8]["y"]) + float(landmarks[12]["y"])) / 2,
        )

    def _preview_for_status(self, cv2: Any, frame: Any) -> str:
        now = time.perf_counter()
        if self._last_preview_jpeg and now - self._last_preview_at < 1 / 20:
            return self._last_preview_jpeg
        self._last_preview_jpeg = self._encode_preview(cv2, frame)
        self._last_preview_at = now
        return self._last_preview_jpeg

    def _encode_preview(self, cv2: Any, frame: Any) -> str:
        height, width = frame.shape[:2]
        target_width = max(320, min(self.config.preview_width, width))
        ratio = target_width / max(1, width)
        resized = cv2.resize(frame, (target_width, max(1, int(height * ratio))))
        ok, buffer = cv2.imencode(".jpg", resized, [int(cv2.IMWRITE_JPEG_QUALITY), 68])
        if not ok:
            return ""
        return "data:image/jpeg;base64," + base64.b64encode(buffer).decode("ascii")

    def _camera_status(self, hands_payload: list[dict[str, Any]], gesture: str, action_result: Any) -> str:
        if action_result and getattr(action_result, "executed", False):
            return "action_executed"
        if gesture in {
            "swipe_left",
            "swipe_right",
            "open_palm",
            "fist",
            "two_finger_hold",
            "window_drag_armed",
            "window_drag_active",
            "window_drag_cooldown",
            "one_finger",
            "volume_circle_wait",
            "volume_up",
            "volume_down",
        }:
            return "gesture_detected"
        if hands_payload:
            return "hand_detected"
        return "no_hand"

    def _cooldown_remaining_ms(self) -> int:
        elapsed_ms = int((time.monotonic() - self._last_gesture_at) * 1000)
        return max(0, self.config.cooldown_ms - elapsed_ms)

    def _set_error(self, message: str, status: str = "error") -> None:
        with self._lock:
            self._status.update({"running": False, "cameraStatus": status, "error": message, "previewJpeg": ""})

    def _release_capture(self) -> None:
        capture = self._capture
        self._capture = None
        if capture is not None:
            try:
                capture.release()
            except Exception:
                pass


def _clamp_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        number = default
    return max(minimum, min(maximum, number))


def _clamp_float(value: Any, default: float, minimum: float, maximum: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    return max(minimum, min(maximum, number))
