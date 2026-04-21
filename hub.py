from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HubApp:
    app_id: str
    title: str
    subtitle: str
    description: str
    category: str
    status: str = "planned"
    action_label: str = "Открыть"


class HubRegistry:
    def __init__(self) -> None:
        self._apps: dict[str, HubApp] = {}

    def register(self, app: HubApp) -> None:
        if not app.app_id:
            raise ValueError("App id must not be empty.")
        if app.app_id in self._apps:
            raise ValueError(f"App '{app.app_id}' is already registered.")
        self._apps[app.app_id] = app

    def get(self, app_id: str) -> HubApp | None:
        return self._apps.get(app_id)

    def all(self) -> list[HubApp]:
        return list(self._apps.values())

    def ready(self) -> list[HubApp]:
        return [app for app in self._apps.values() if app.status == "ready"]


def create_default_registry() -> HubRegistry:
    registry = HubRegistry()
    registry.register(
        HubApp(
            app_id="assistant",
            title="Пятница",
            subtitle="Голосовой ассистент",
            description="Команды голосом и текстом, запуск программ, поиск файлов и ответы через выбранный ИИ.",
            category="core",
            status="ready",
            action_label="Открыть ассистента",
        )
    )
    registry.register(
        HubApp(
            app_id="music",
            title="Музыка",
            subtitle="Локальный проигрыватель",
            description="Проигрывание музыки из папок Music, Downloads и Desktop с плейлистом, паузой, громкостью и выбором папки.",
            category="media",
            status="ready",
            action_label="Открыть музыку",
        )
    )
    return registry
