import ctypes
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QDialogButtonBox,
    QLabel, QComboBox, QGridLayout, QGroupBox, QPushButton, QMessageBox,
    QHBoxLayout
)


KEY_ROWS = [
    ["esc", "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12"],
    ["`", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=", "backspace"],
    ["tab", "q", "w", "e", "r", "t", "y", "u", "i", "o", "p", "[", "]", "\\"],
    ["caps lock", "a", "s", "d", "f", "g", "h", "j", "k", "l", ";", "'", "enter"],
    ["shift", "z", "x", "c", "v", "b", "n", "m", ",", ".", "/", "right shift"],
    ["ctrl", "win", "alt", "space", "alt gr", "menu", "ctrl"],
]

MOUSE_BUTTONS = ["left", "right", "middle", "x", "x2"]


def installed_layouts():
    """Return loaded Windows input languages as (label, lang:<LANGID>) pairs."""
    result = []
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        count = user32.GetKeyboardLayoutList(0, None)
        handles = (ctypes.c_void_p * max(count, 1))()
        count = user32.GetKeyboardLayoutList(count, handles)
        seen = set()
        for i in range(count):
            lang_id = int(handles[i]) & 0xFFFF
            if lang_id in seen:
                continue
            seen.add(lang_id)
            buffer = ctypes.create_unicode_buffer(128)
            # LOCALE_SENGLANGUAGE
            if kernel32.GetLocaleInfoW(lang_id, 0x1001, buffer, len(buffer)):
                name = buffer.value
            else:
                name = f"Language {lang_id:04X}"
            result.append((f"{name} ({lang_id:04X})", f"lang:{lang_id:04X}"))
    except Exception:
        pass
    if not result:
        result = [
            ("English (0409)", "lang:0409"),
            ("Russian (0419)", "lang:0419"),
            ("Ukrainian (0422)", "lang:0422"),
        ]
    return result


class RemapDialog(QDialog):
    def __init__(self, parent=None, rule=None):
        super().__init__(parent)
        self.setWindowTitle("Настройка переназначения")
        self.setMinimumWidth(610)
        rule = rule or {}

        layout = QVBoxLayout(self)
        intro = QLabel(
            "Выберите источник и действие. Для сочетаний используйте запись вроде "
            "ctrl+c или ctrl+shift+s."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form = QFormLayout()
        self.source_type = QComboBox()
        self.source_type.addItem("Клавиатура", "keyboard")
        self.source_type.addItem("Мышь", "mouse")
        self.source_type.setCurrentIndex(0 if rule.get("source_type", "keyboard") == "keyboard" else 1)

        self.source = QLineEdit(rule.get("source", ""))
        self.source.setPlaceholderText("Например: g или ctrl+shift+g")

        self.target_type = QComboBox()
        self.target_type.addItem("Клавиатура", "keyboard")
        self.target_type.addItem("Мышь", "mouse")
        self.target_type.setCurrentIndex(0 if rule.get("target_type", "keyboard") == "keyboard" else 1)

        self.target = QLineEdit(rule.get("target", ""))
        self.target.setPlaceholderText("Например: p или ctrl+c")

        self.layout_combo = QComboBox()
        self.layout_combo.addItem("Любая раскладка", "any")
        for label, layout_id in installed_layouts():
            self.layout_combo.addItem(label, layout_id)
        current_layout = rule.get("layout", "any")
        idx = self.layout_combo.findData(current_layout)
        if idx >= 0:
            self.layout_combo.setCurrentIndex(idx)

        form.addRow("Источник:", self.source_type)
        form.addRow("Клавиша / сочетание:", self.source)
        form.addRow("Действие:", self.target_type)
        form.addRow("Отправить клавишу / сочетание:", self.target)
        form.addRow("Только при раскладке:", self.layout_combo)
        layout.addLayout(form)

        self.source_type.currentIndexChanged.connect(self.update_source_hint)
        self.target_type.currentIndexChanged.connect(self.update_target_hint)

        keyboard_group = QGroupBox("Визуальная клавиатура — нажмите клавишу, чтобы вставить её")
        grid = QGridLayout(keyboard_group)
        for row, keys in enumerate(KEY_ROWS):
            for col, key in enumerate(keys):
                button = QPushButton(key.upper())
                button.setMinimumHeight(30)
                button.clicked.connect(lambda checked=False, k=key: self.source.setText(k))
                grid.addWidget(button, row, col)
        layout.addWidget(keyboard_group)

        mouse_row = QHBoxLayout()
        mouse_row.addWidget(QLabel("Кнопки мыши:"))
        for button_name in MOUSE_BUTTONS:
            button = QPushButton(button_name)
            button.clicked.connect(lambda checked=False, k=button_name: self.source.setText(k))
            mouse_row.addWidget(button)
        layout.addLayout(mouse_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.update_source_hint()
        self.update_target_hint()

    def update_source_hint(self):
        if self.source_type.currentData() == "mouse":
            self.source.setPlaceholderText("left, right, middle, x, x2")
        else:
            self.source.setPlaceholderText("g или ctrl+shift+g")

    def update_target_hint(self):
        if self.target_type.currentData() == "mouse":
            self.target.setPlaceholderText("left, right, middle, x, x2")
        else:
            self.target.setPlaceholderText("p или ctrl+c")

    def validate_and_accept(self):
        source = self.source.text().strip()
        target = self.target.text().strip()
        if not source or not target:
            QMessageBox.warning(self, "Не заполнено", "Укажите источник и действие.")
            return
        if self.source_type.currentData() == "mouse" and source.lower() not in MOUSE_BUTTONS:
            QMessageBox.warning(self, "Неизвестная кнопка", "Для мыши доступны left, right, middle, x и x2.")
            return
        if self.target_type.currentData() == "mouse" and target.lower() not in MOUSE_BUTTONS:
            QMessageBox.warning(self, "Неизвестная кнопка", "Для мыши доступны left, right, middle, x и x2.")
            return
        self.accept()

    def values(self):
        return {
            "source_type": self.source_type.currentData(),
            "source": self.source.text().strip(),
            "target_type": self.target_type.currentData(),
            "target": self.target.text().strip(),
            "layout": self.layout_combo.currentData(),
        }
