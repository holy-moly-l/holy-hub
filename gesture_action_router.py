from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from window_manager import move_active_window_to_next_monitor, move_active_window_to_previous_monitor


@dataclass
class GestureActionResult:
    executed: bool
    gesture: str
    action: str
    message: str
    data: dict[str, Any] | None = None
    at: float = 0.0


class GestureActionRouter:
    def __init__(self) -> None:
        self.enabled = False
        self.allowlist = {
            "swipe_right": self._move_next,
            "swipe_left": self._move_previous,
        }
        self.last_action: GestureActionResult | None = None

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = bool(enabled)

    def route(self, gesture: str) -> GestureActionResult:
        if not gesture or gesture in {"no_hand", "open_palm", "fist"}:
            return self._remember(False, gesture, "none", "Gesture has no action in MVP 1.")
        if not self.enabled:
            return self._remember(False, gesture, "disabled", "Window actions are disabled.")
        handler = self.allowlist.get(gesture)
        if handler is None:
            return self._remember(False, gesture, "blocked", "Gesture is not allowlisted.")
        try:
            data = handler()
        except Exception as exc:  # noqa: BLE001 - router is a safety boundary.
            return self._remember(False, gesture, "error", str(exc))
        return self._remember(True, gesture, data.get("action", "window_action"), "Action executed.", data)

    def _remember(
        self,
        executed: bool,
        gesture: str,
        action: str,
        message: str,
        data: dict[str, Any] | None = None,
    ) -> GestureActionResult:
        result = GestureActionResult(executed, gesture, action, message, data, time.time())
        self.last_action = result
        return result

    @staticmethod
    def _move_next() -> dict[str, Any]:
        return move_active_window_to_next_monitor()

    @staticmethod
    def _move_previous() -> dict[str, Any]:
        return move_active_window_to_previous_monitor()
