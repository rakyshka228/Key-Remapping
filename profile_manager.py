import json
from pathlib import Path

PROFILE_DIR = Path(__file__).resolve().parent / "profiles"
DEFAULT_PROFILE = PROFILE_DIR / "default.json"

class ProfileManager:
    def __init__(self):
        PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        if not DEFAULT_PROFILE.exists():
            self.save([], "default")

    def profile_path(self, name: str) -> Path:
        safe = "".join(c for c in name if c.isalnum() or c in ("-", "_", " ")).strip()
        if not safe:
            raise ValueError("Название профиля не может быть пустым.")
        return PROFILE_DIR / f"{safe}.json"

    def list_profiles(self):
        return sorted(p.stem for p in PROFILE_DIR.glob("*.json"))

    def load(self, name="default"):
        path = self.profile_path(name)
        if not path.exists():
            return []
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        # Поддерживаем текущий формат, старый список и legacy-словарь
        # {"Caps Lock": "Esc"}, который конвертируется в MainWindow.
        if isinstance(data, list):
            return data
        if not isinstance(data, dict):
            raise ValueError(f"Профиль «{name}» должен быть JSON-объектом или списком.")

        if "mappings" in data:
            mappings = data.get("mappings", [])
            if not isinstance(mappings, list):
                raise ValueError(f"В профиле «{name}» поле mappings должно быть списком.")
            return [item for item in mappings if isinstance(item, dict)]

        return data

    def save(self, mappings, name="default"):
        path = self.profile_path(name)
        data = {"version": 2, "mappings": mappings}
        with path.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)