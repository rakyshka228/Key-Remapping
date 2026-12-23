import threading
import keyboard
import mouse


class KeyboardManager:
    """Global keyboard/mouse remapping while KeyRemapping is running."""

    def __init__(self):
        self._handles = []
        self._lock = threading.RLock()
        self._busy = False
        self._enabled = False

    def _send(self, target_type, target):
        with self._lock:
            if self._busy:
                return
            self._busy = True
        try:
            if target_type == "keyboard":
                keyboard.send(target)
            elif target_type == "mouse":
                button, event_type = self._parse_mouse_action(target)
                if event_type == "down":
                    mouse.press(button)
                elif event_type == "up":
                    mouse.release(button)
                else:
                    mouse.click(button)
        finally:
            with self._lock:
                self._busy = False

    @staticmethod
    def _parse_mouse_action(target):
        parts = target.lower().split(":", 1)
        button = parts[0].strip()
        event_type = parts[1].strip() if len(parts) > 1 else "click"
        if button not in {"left", "right", "middle", "x", "x2"}:
            raise ValueError(f"Неизвестная кнопка мыши: {button}")
        if event_type not in {"click", "down", "up"}:
            raise ValueError(f"Неизвестное действие мыши: {event_type}")
        return button, event_type

    def _layout_matches(self, expected):
        if not expected or expected == "any":
            return True
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            pid = ctypes.c_ulong()
            tid = user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            hkl = user32.GetKeyboardLayout(tid)
            lang_id = hkl & 0xFFFF
            if expected.startswith("lang:"):
                return lang_id == int(expected.split(":", 1)[1], 16)
            language = {
                "en": {0x0409, 0x0809, 0x0C09, 0x1009, 0x1409},
                "ru": {0x0419},
                "uk": {0x0422},
            }
            return lang_id in language.get(expected, set())
        except Exception:
            return False

    def apply(self, rules):
        self.clear()
        for rule in rules:
            source_type = rule.get("source_type", "keyboard")
            source = rule.get("source", "").strip().lower()
            target_type = rule.get("target_type", "keyboard")
            target = rule.get("target", "").strip().lower()
            layout = rule.get("layout", "any")

            if not source or not target:
                continue

            def callback(*_args, st=target_type, dst=target, lay=layout):
                if self._layout_matches(lay):
                    self._send(st, dst)

            try:
                if source_type == "keyboard":
                    handle = keyboard.add_hotkey(
                        source, callback, suppress=True, trigger_on_release=False
                    )
                    self._handles.append(("keyboard", handle))
                elif source_type == "mouse":
                    parts = source.split(":", 1)
                    button = parts[0].strip()
                    event_type = parts[1].strip() if len(parts) > 1 else "down"
                    if button not in {"left", "right", "middle", "x", "x2"}:
                        raise ValueError(f"Неизвестная кнопка мыши: {button}")
                    if event_type not in {"down", "up"}:
                        raise ValueError("Событие кнопки мыши должно быть down или up.")
                    handle = mouse.on_button(
                        callback, buttons=(button,), types=(event_type,), suppress=True
                    )
                    self._handles.append(("mouse", handle))
            except Exception as exc:
                self.clear()
                raise RuntimeError(
                    f"Не удалось применить правило «{source} → {target}»: {exc}"
                ) from exc
        self._enabled = True

    def clear(self):
        for kind, handle in self._handles:
            try:
                if kind == "keyboard":
                    keyboard.remove_hotkey(handle)
                else:
                    mouse.unhook(handle)
            except Exception:
                pass
        self._handles.clear()
        self._enabled = False

    def set_enabled(self, enabled, rules):
        if enabled:
            self.apply(rules)
        else:
            self.clear()

    def close(self):
        self.clear()