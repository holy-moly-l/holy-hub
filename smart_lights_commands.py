from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from smart_lights_manager import (
    TuyaCloudClient,
    color_payload,
    normalize_mode,
    parse_devices,
    percent_to_tuya,
    scene_payload,
    send_commands_with_retry,
)


PROJECT_ROOT = Path(__file__).resolve().parent
SETTINGS_PATH = PROJECT_ROOT / "assistant_settings.json"

LIGHT_KEYWORDS = ("свет", "ламп", "лампоч", "подсвет", "smartlife", "туя", "tuya")

COLOR_ALIASES: dict[str, tuple[str, str]] = {
    "красный": ("красным", "#ff4b45"),
    "красным": ("красным", "#ff4b45"),
    "коралловый": ("коралловым", "#ff6b5f"),
    "коралловым": ("коралловым", "#ff6b5f"),
    "синий": ("синим", "#377dff"),
    "синим": ("синим", "#377dff"),
    "голубой": ("голубым", "#78d6ff"),
    "голубым": ("голубым", "#78d6ff"),
    "зеленый": ("зеленым", "#33d17a"),
    "зеленым": ("зеленым", "#33d17a"),
    "зелёный": ("зеленым", "#33d17a"),
    "зелёным": ("зеленым", "#33d17a"),
    "желтый": ("желтым", "#ffd166"),
    "желтым": ("желтым", "#ffd166"),
    "жёлтый": ("желтым", "#ffd166"),
    "жёлтым": ("желтым", "#ffd166"),
    "оранжевый": ("оранжевым", "#ff9f1c"),
    "оранжевым": ("оранжевым", "#ff9f1c"),
    "розовый": ("розовым", "#ff7ac8"),
    "розовым": ("розовым", "#ff7ac8"),
    "фиолетовый": ("фиолетовым", "#8f7aff"),
    "фиолетовым": ("фиолетовым", "#8f7aff"),
    "белый": ("белым", "#ffffff"),
    "белым": ("белым", "#ffffff"),
}

SCENE_ALIASES = {
    "ночь": "night",
    "ночной": "night",
    "ночную": "night",
    "чтение": "reading",
    "читать": "reading",
    "кино": "cinema",
    "фильм": "cinema",
    "вечеринка": "party",
    "вечер": "party",
}


def handle_smart_light_command(text: str) -> str | None:
    normalized = normalize_text(text)
    if not normalized or not any(keyword in normalized for keyword in LIGHT_KEYWORDS):
        return None

    try:
        client, devices = smart_lights_client_and_devices()
        if not client.configured() or not devices:
            return "SmartLife не настроен. Добавь Access ID, Access Secret и device IDs лампочек в настройках."

        brightness = extract_percent(normalized, ("яркость", "ярче", "светимость"))
        if brightness is not None:
            apply_to_all(client, devices, lambda device: [{"code": device.brightness_code, "value": percent_to_tuya(brightness)}])
            return f"Поставила яркость всех ламп на {brightness}%."

        temperature = extract_temperature(normalized)
        if temperature is not None:
            apply_to_all(client, devices, lambda device: [{"code": device.temperature_code, "value": percent_to_tuya(temperature)}])
            return f"Поставила температуру света на {temperature}%."

        for alias, scene in SCENE_ALIASES.items():
            if alias in normalized and ("сцен" in normalized or "режим" in normalized or alias in {"кино", "ночь", "вечеринка"}):
                scene_value = scene_payload(scene)
                apply_to_all(
                    client,
                    devices,
                    lambda device: [
                        [{"code": device.power_code, "value": True}],
                        [{"code": device.mode_code, "value": "scene"}],
                        [{"code": device.scene_code, "value": scene_value}],
                    ],
                )
                return f"Включила сцену света: {alias}."

        if "музык" in normalized and ("режим" in normalized or "свет" in normalized or "ламп" in normalized):
            apply_mode(client, devices, "music")
            return "Включила музыкальный режим ламп."

        for alias, (display, color) in COLOR_ALIASES.items():
            if alias in normalized:
                if alias.startswith("бел"):
                    apply_mode(client, devices, "white")
                    return "Переключила все лампы в белый режим."
                apply_to_all(
                    client,
                    devices,
                    lambda device: [
                        [{"code": device.power_code, "value": True}],
                        [{"code": device.mode_code, "value": "colour"}],
                        [{"code": device.color_code, "value": color_payload(color)}],
                    ],
                )
                return f"Сделала все лампы {display}."

        if any(word in normalized for word in ("выключи", "выключить", "погаси", "отключи")):
            apply_to_all(client, devices, lambda device: [{"code": device.power_code, "value": False}])
            return "Выключила все лампы."

        if any(word in normalized for word in ("включи", "включить", "зажги", "вруби")):
            apply_to_all(client, devices, lambda device: [{"code": device.power_code, "value": True}])
            return "Включила все лампы."

        if "цвет" in normalized or "цветной" in normalized:
            apply_mode(client, devices, "colour")
            return "Переключила все лампы в цветной режим."

        if "бел" in normalized:
            apply_mode(client, devices, "white")
            return "Переключила все лампы в белый режим."

        return (
            "Я поняла, что команда про свет, но не поняла действие. "
            "Можно сказать: включи свет, выключи лампы, сделай свет красным, яркость света 60, режим кино."
        )
    except Exception as exc:  # noqa: BLE001 - assistant should explain adapter errors to the user.
        return f"Не удалось выполнить команду света: {exc}"


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().replace("ё", "е")).strip()


def extract_percent(text: str, keywords: tuple[str, ...]) -> int | None:
    if not any(keyword in text for keyword in keywords):
        return None
    match = re.search(r"(\d{1,3})\s*%?", text)
    if not match:
        return None
    return max(0, min(100, int(match.group(1))))


def extract_temperature(text: str) -> int | None:
    if "холод" in text:
        return extract_percent(text, ("холод",)) or 85
    if "тепл" in text:
        return extract_percent(text, ("тепл",)) or 25
    if "нейтрал" in text:
        return extract_percent(text, ("нейтрал",)) or 50
    if "температур" in text:
        return extract_percent(text, ("температур",))
    return None


def read_settings() -> dict[str, Any]:
    if not SETTINGS_PATH.is_file():
        return {}
    try:
        with SETTINGS_PATH.open("r", encoding="utf-8") as settings_file:
            payload = json.load(settings_file)
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def smart_lights_client_and_devices() -> tuple[TuyaCloudClient, list[Any]]:
    settings = read_settings()
    client = TuyaCloudClient(
        access_id=str(settings.get("smartlife_access_id") or settings.get("tuya_access_id") or ""),
        access_secret=str(settings.get("smartlife_access_secret") or settings.get("tuya_access_secret") or ""),
        endpoint=str(settings.get("smartlife_endpoint") or settings.get("tuya_endpoint") or "https://openapi.tuyaeu.com"),
    )
    devices = parse_devices(settings.get("smartlife_devices") or settings.get("tuya_devices") or [])
    return client, devices


def apply_mode(client: TuyaCloudClient, devices: list[Any], mode: str) -> None:
    safe_mode = normalize_mode(mode)
    apply_to_all(
        client,
        devices,
        lambda device: [
            [{"code": device.power_code, "value": True}],
            [{"code": device.mode_code, "value": safe_mode}],
        ],
    )


def apply_to_all(client: TuyaCloudClient, devices: list[Any], command_factory: Any) -> None:
    errors: list[str] = []
    for device in devices:
        try:
            command_batches = command_factory(device)
            if command_batches and isinstance(command_batches[0], dict):
                command_batches = [command_batches]
            for commands in command_batches:
                send_commands_with_retry(client, device, commands)
        except Exception as exc:  # noqa: BLE001 - collect per-device failures for a readable assistant reply.
            errors.append(f"{device.name}: {exc}")
    if errors:
        raise RuntimeError("; ".join(errors))
