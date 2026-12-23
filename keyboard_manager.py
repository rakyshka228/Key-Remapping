import keyboard

class KeyboardManager:
    """Applies single-key remaps globally while this process is running."""

    def __init__(self):
        self._handles = {}
        self._enabled = True

    @staticmethod
    def normalize(name: str) -> str:
        return name.strip().lower()

    def apply(self, mappings: dict):
        self.clear()
        if not self._enabled:
            return

        for source, target in mappings.items():
            source = self.normalize(source)
            target = self.normalize(target)
            if not source or not target or source == target:
                continue
            try:
                handle = keyboard.remap_key(source, target)
                self._handles[source] = handle
            except Exception as exc:
                raise RuntimeError(
                    f"Не удалось переназначить «{source}» на «{target}»: {exc}"
                ) from exc

    def clear(self):
        for handle in list(self._handles.values()):
            try:
                keyboard.unhook(handle)
            except Exception:
                pass
        self._handles.clear()

    def set_enabled(self, enabled: bool, mappings: dict):
        self._enabled = enabled
        if enabled:
            self.apply(mappings)
        else:
            self.clear()

    def close(self):
        self.clear()
