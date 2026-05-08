from __future__ import annotations

import colorsys
import hashlib
import hmac
import json
import time
import uuid
from dataclasses import dataclass
from typing import Any
from urllib import error, parse, request


DEFAULT_ENDPOINT = "https://openapi.tuyaeu.com"
ENDPOINTS = {
    "cn": "https://openapi.tuyacn.com",
    "us": "https://openapi.tuyaus.com",
    "us-e": "https://openapi-ueaz.tuyaus.com",
    "eu": "https://openapi.tuyaeu.com",
    "eu-w": "https://openapi-weaz.tuyaeu.com",
    "in": "https://openapi.tuyain.com",
    "sg": "https://openapi-sg.iotbing.com",
}


@dataclass(frozen=True)
class SmartLightDevice:
    id: str
    name: str
    power_code: str = "switch_led"
    brightness_code: str = "bright_value_v2"
    temperature_code: str = "temp_value_v2"
    mode_code: str = "work_mode"
    color_code: str = "colour_data_v2"
    scene_code: str = "scene_data_v2"


class TuyaCloudClient:
    def __init__(self, access_id: str, access_secret: str, endpoint: str = DEFAULT_ENDPOINT) -> None:
        self.access_id = access_id.strip()
        self.access_secret = access_secret.strip()
        self.endpoint = normalize_endpoint(endpoint)
        self._token = ""
        self._token_expires_at = 0.0

    def configured(self) -> bool:
        return bool(self.access_id and self.access_secret and self.endpoint)

    def request(self, method: str, path: str, body: dict[str, Any] | None = None, token_required: bool = True) -> dict[str, Any]:
        if not self.configured():
            raise ValueError("SmartLife/Tuya credentials are not configured.")
        method = method.upper()
        body_bytes = b"" if body is None else json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        token = self.token() if token_required else ""
        timestamp = str(int(time.time() * 1000))
        nonce = uuid.uuid4().hex
        sign = self._sign(method, path, body_bytes, timestamp, nonce, token)
        headers = {
            "client_id": self.access_id,
            "sign": sign,
            "sign_method": "HMAC-SHA256",
            "t": timestamp,
            "nonce": nonce,
            "Content-Type": "application/json",
            "lang": "en",
        }
        if token:
            headers["access_token"] = token

        req = request.Request(
            f"{self.endpoint}{path}",
            data=body_bytes if method in {"POST", "PUT"} else None,
            headers=headers,
            method=method,
        )
        try:
            with request.urlopen(req, timeout=12) as response:
                raw = response.read().decode("utf-8", errors="replace")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Tuya API HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"Tuya API connection failed: {exc.reason}") from exc

        payload = json.loads(raw) if raw else {}
        if not payload.get("success", False):
            code = payload.get("code", "TUYA_ERROR")
            message = payload.get("msg") or payload.get("message") or "Tuya API request failed."
            raise RuntimeError(f"{code}: {message}")
        return payload

    def token(self) -> str:
        if self._token and time.time() < self._token_expires_at:
            return self._token
        payload = self.request("GET", "/v1.0/token?grant_type=1", token_required=False)
        result = payload.get("result") if isinstance(payload, dict) else None
        if not isinstance(result, dict) or not result.get("access_token"):
            raise RuntimeError("Tuya token response did not include access_token.")
        self._token = str(result["access_token"])
        expire_time = int(result.get("expire_time") or 7200)
        self._token_expires_at = time.time() + max(60, expire_time - 60)
        return self._token

    def _sign(self, method: str, path: str, body: bytes, timestamp: str, nonce: str, token: str = "") -> str:
        content_hash = hashlib.sha256(body).hexdigest()
        string_to_sign = f"{method}\n{content_hash}\n\n{path}"
        sign_base = f"{self.access_id}{token}{timestamp}{nonce}{string_to_sign}"
        return hmac.new(self.access_secret.encode("utf-8"), sign_base.encode("utf-8"), hashlib.sha256).hexdigest().upper()


def normalize_endpoint(value: str) -> str:
    endpoint = (value or DEFAULT_ENDPOINT).strip()
    endpoint = ENDPOINTS.get(endpoint.lower(), endpoint)
    if not endpoint.startswith("https://"):
        raise ValueError("Tuya endpoint must be an https:// URL or a known region key.")
    return endpoint.rstrip("/")


def parse_devices(value: Any) -> list[SmartLightDevice]:
    if not value:
        return []
    raw_devices = value
    if isinstance(value, str):
        raw_devices = [{"id": item.strip(), "name": f"Лампа {index + 1}"} for index, item in enumerate(value.split(",")) if item.strip()]
    devices: list[SmartLightDevice] = []
    if not isinstance(raw_devices, list):
        return devices
    for index, item in enumerate(raw_devices[:24]):
        if isinstance(item, str):
            device_id = item.strip()
            name = f"Лампа {index + 1}"
            power_code = "switch_led"
            brightness_code = "bright_value_v2"
            temperature_code = "temp_value_v2"
            mode_code = "work_mode"
            color_code = "colour_data_v2"
            scene_code = "scene_data_v2"
        elif isinstance(item, dict):
            device_id = str(item.get("id") or item.get("device_id") or "").strip()
            name = str(item.get("name") or f"Лампа {index + 1}").strip()
            power_code = str(item.get("powerCode") or item.get("power_code") or "switch_led").strip()
            brightness_code = str(item.get("brightnessCode") or item.get("brightness_code") or "bright_value_v2").strip()
            temperature_code = str(item.get("temperatureCode") or item.get("temperature_code") or "temp_value_v2").strip()
            mode_code = str(item.get("modeCode") or item.get("mode_code") or "work_mode").strip()
            color_code = str(item.get("colorCode") or item.get("color_code") or "colour_data_v2").strip()
            scene_code = str(item.get("sceneCode") or item.get("scene_code") or "scene_data_v2").strip()
        else:
            continue
        if device_id:
            devices.append(
                SmartLightDevice(
                    device_id,
                    name,
                    power_code,
                    brightness_code,
                    temperature_code,
                    mode_code,
                    color_code,
                    scene_code,
                )
            )
    return devices


def device_status(client: TuyaCloudClient, device: SmartLightDevice) -> dict[str, Any]:
    info = device_info(client, device)
    result = client.request("GET", f"/v1.0/iot-03/devices/{parse.quote(device.id, safe='')}/status").get("result", [])
    status_map = {str(item.get("code")): item.get("value") for item in result if isinstance(item, dict)}
    return {
        "id": device.id,
        "name": device.name,
        "online": bool(info.get("online")),
        "power": bool(status_map.get(device.power_code)),
        "brightness": normalize_percent(status_map.get(device.brightness_code), 1000),
        "temperature": normalize_percent(status_map.get(device.temperature_code), 1000),
        "mode": status_map.get(device.mode_code),
        "color": parse_color_value(status_map.get(device.color_code)),
        "codes": {
            "power": device.power_code,
            "brightness": device.brightness_code,
            "temperature": device.temperature_code,
            "mode": device.mode_code,
            "color": device.color_code,
            "scene": device.scene_code,
        },
        "raw": status_map,
    }


def device_info(client: TuyaCloudClient, device: SmartLightDevice) -> dict[str, Any]:
    result = client.request("GET", f"/v1.0/iot-03/devices/{parse.quote(device.id, safe='')}").get("result", {})
    return result if isinstance(result, dict) else {}


def parse_sensor_numeric(value: Any, scale: int = 0) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if scale > 0:
        return number / (10**scale)
    return number


def smart_sensor_status(client: TuyaCloudClient, device: SmartLightDevice) -> dict[str, Any]:
    info = device_info(client, device)
    result = client.request("GET", f"/v1.0/iot-03/devices/{parse.quote(device.id, safe='')}/status").get("result", [])
    status_map = {str(item.get("code")): item.get("value") for item in result if isinstance(item, dict)}
    unit = str(status_map.get("temp_unit_convert") or "c").lower()
    temperature = parse_sensor_numeric(status_map.get("va_temperature"), 1)
    humidity = parse_sensor_numeric(status_map.get("va_humidity"), 0)
    battery = parse_sensor_numeric(status_map.get("battery_percentage"), 0)
    return {
        "id": device.id,
        "name": device.name,
        "online": bool(info.get("online")),
        "category": info.get("category"),
        "temperature": temperature,
        "humidity": humidity,
        "battery": battery,
        "unit": "°F" if unit == "f" else "°C",
        "raw": status_map,
    }


def normalize_percent(value: Any, scale: int) -> int | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number <= 100:
        return max(0, min(100, int(round(number))))
    return max(0, min(100, int(round(number / max(1, scale) * 100))))


def percent_to_tuya(value: Any, scale: int = 1000) -> int:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = 0
    percent = max(0, min(100, number))
    return int(round(percent / 100 * scale))


def normalize_mode(value: Any) -> str:
    mode = str(value or "").strip().lower()
    if mode not in {"white", "colour", "color", "scene", "music"}:
        raise ValueError("Smart light mode must be one of: white, colour, scene, music.")
    return "colour" if mode == "color" else mode


def normalize_number(value: Any, minimum: int, maximum: int) -> int:
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        number = minimum
    return max(minimum, min(maximum, number))


def parse_color_value(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    raw = value
    if isinstance(value, str):
        try:
            raw = json.loads(value)
        except json.JSONDecodeError:
            return {"raw": value}
    if not isinstance(raw, dict):
        return {"raw": raw}
    hue = normalize_number(raw.get("h"), 0, 360)
    saturation = normalize_number(raw.get("s"), 0, 1000)
    brightness = normalize_number(raw.get("v"), 0, 1000)
    return {
        "h": hue,
        "s": saturation,
        "v": brightness,
        "hex": hsv_to_hex(hue, saturation, brightness),
    }


def color_payload(value: Any, brightness: Any = None) -> dict[str, int]:
    if isinstance(value, dict):
        hue = normalize_number(value.get("h"), 0, 360)
        saturation = normalize_number(value.get("s"), 0, 1000)
        color_brightness = normalize_number(value.get("v"), 0, 1000)
        if brightness is not None:
            color_brightness = percent_to_tuya(brightness)
        return {"h": hue, "s": saturation, "v": color_brightness}

    color = str(value or "").strip().lstrip("#")
    if len(color) == 3:
        color = "".join(character * 2 for character in color)
    if len(color) != 6:
        raise ValueError("Smart light color must be a #RRGGBB value or HSV object.")
    red = int(color[0:2], 16) / 255
    green = int(color[2:4], 16) / 255
    blue = int(color[4:6], 16) / 255
    hue, saturation, value_channel = colorsys.rgb_to_hsv(red, green, blue)
    color_brightness = percent_to_tuya(brightness if brightness is not None else max(value_channel * 100, 1))
    return {
        "h": int(round(hue * 360)),
        "s": int(round(saturation * 1000)),
        "v": color_brightness,
    }


def hsv_to_hex(hue: int, saturation: int, brightness: int) -> str:
    red, green, blue = colorsys.hsv_to_rgb(hue / 360, saturation / 1000, brightness / 1000)
    return f"#{int(red * 255):02x}{int(green * 255):02x}{int(blue * 255):02x}"


SCENE_PRESETS: dict[str, dict[str, Any]] = {
    "night": {
        "scene_num": 1,
        "scene_units": [{"unit_change_mode": "static", "unit_switch_duration": 0, "bright": 120, "temperature": 0}],
    },
    "reading": {
        "scene_num": 2,
        "scene_units": [{"unit_change_mode": "static", "unit_switch_duration": 0, "bright": 850, "temperature": 650}],
    },
    "cinema": {
        "scene_num": 3,
        "scene_units": [{"unit_change_mode": "static", "unit_switch_duration": 0, "h": 265, "s": 760, "v": 360}],
    },
    "party": {
        "scene_num": 4,
        "scene_units": [
            {"unit_change_mode": "gradient", "unit_switch_duration": 80, "h": 0, "s": 850, "v": 900},
            {"unit_change_mode": "gradient", "unit_switch_duration": 80, "h": 285, "s": 850, "v": 900},
        ],
    },
}


def scene_payload(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    preset = str(value or "").strip().lower()
    if preset in SCENE_PRESETS:
        return SCENE_PRESETS[preset]
    if preset.startswith("{"):
        try:
            parsed = json.loads(preset)
        except json.JSONDecodeError as exc:
            raise ValueError("Smart light scene JSON is invalid.") from exc
        if not isinstance(parsed, dict):
            raise ValueError("Smart light scene JSON must be an object.")
        return parsed
    raise ValueError("Smart light scene must be one of: night, reading, cinema, party.")


def send_commands(client: TuyaCloudClient, device: SmartLightDevice, commands: list[dict[str, Any]]) -> dict[str, Any]:
    payload = {"commands": commands}
    response = client.request("POST", f"/v1.0/iot-03/devices/{parse.quote(device.id, safe='')}/commands", payload)
    if response.get("result") is False:
        raise RuntimeError("Tuya accepted the request but did not execute it. The device is probably offline in Tuya Cloud.")
    return response


def send_commands_with_retry(
    client: TuyaCloudClient,
    device: SmartLightDevice,
    commands: list[dict[str, Any]],
    attempts: int = 3,
    delay_seconds: float = 0.25,
) -> dict[str, Any]:
    last_error: Exception | None = None
    for attempt in range(max(1, attempts)):
        try:
            return send_commands(client, device, commands)
        except Exception as exc:  # noqa: BLE001 - transient cloud/API errors are common with Tuya devices.
            last_error = exc
            if attempt < attempts - 1:
                time.sleep(delay_seconds * (attempt + 1))
    if last_error:
        raise last_error
    raise RuntimeError("Smart light command failed without a detailed error.")
