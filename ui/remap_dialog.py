import ctypes
import threading

import keyboard
import mouse

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit,
    QDialogButtonBox, QLabel, QComboBox,
    QGridLayout, QGroupBox, QPushButton,
    QMessageBox, QHBoxLayout, QApplication
)


MOUSE_BUTTONS = ["left", "right", "middle", "x", "x2"]

MODIFIERS = {
    "ctrl": "ctrl",
    "left ctrl": "ctrl",
    "right ctrl": "ctrl",
    "shift": "shift",
    "left shift": "shift",
    "right shift": "shift",
    "alt": "alt",
    "left alt": "alt",
    "right alt": "alt",
    "alt gr": "alt gr",
    "left windows": "windows",
    "right windows": "windows",
    "windows": "windows",
}

MODIFIER_ORDER = ["ctrl", "shift", "alt", "alt gr", "windows"]


def installed_layouts():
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

            if kernel32.GetLocaleInfoW(
                lang_id, 0x1001, buffer, len(buffer)
            ):
                name = buffer.value
            else:
                name = f"Language {lang_id:04X}"

            result.append((
                f"{name} ({lang_id:04X})",
                f"lang:{lang_id:04X}"
            ))

    except Exception:
        pass

    if not result:
        result = [
            ("English", "lang:0409"),
            ("Russian", "lang:0419"),
            ("Ukrainian", "lang:0422")
        ]

    return result


class RecorderSignals(QObject):
    captured = Signal(str)
    cancelled = Signal()


class KeyRecorder:
    def __init__(self, callback):
        self.callback = callback

        self.handle = None
        self.modifiers = set()
        self.lock = threading.Lock()
        self.finished = False

    def start(self):
        self.modifiers.clear()
        self.finished = False

        self.handle = keyboard.hook(
            self.on_key,
            suppress=False
        )

    def stop(self):
        with self.lock:
            self.finished = True

        if self.handle is not None:
            try:
                keyboard.unhook(self.handle)
            except Exception:
                pass

            self.handle = None

    def on_key(self, event):
        with self.lock:
            if self.finished:
                return

            name = event.name.lower()

            if event.event_type == "up":
                modifier = MODIFIERS.get(name)

                if modifier:
                    self.modifiers.discard(modifier)

                return

            if event.event_type != "down":
                return

            if name == "esc":
                self.finished = True
                self.callback(None)
                return

            if name == "backspace":
                self.finished = True
                self.callback("")
                return

            modifier = MODIFIERS.get(name)

            if modifier:
                self.modifiers.add(modifier)
                return

            combo = [
                m for m in MODIFIER_ORDER
                if m in self.modifiers
            ]

            combo.append(name)

            self.finished = True

            self.callback("+".join(combo))


class MouseRecorder:
    def __init__(self, callback):
        self.callback = callback
        self.handle = None
        self.lock = threading.Lock()
        self.finished = False

    def start(self):
        self.finished = False
        self.handle = mouse.hook(self.on_mouse)

    def stop(self):
        with self.lock:
            self.finished = True

        if self.handle is not None:
            try:
                mouse.unhook(self.handle)
            except Exception:
                pass

            self.handle = None

    def on_mouse(self, event):
        with self.lock:
            if self.finished:
                return

            if not isinstance(event, mouse.ButtonEvent):
                return

            if event.event_type != "down":
                return

            self.finished = True
            self.callback(event.button.lower())


class RemapDialog(QDialog):

    def __init__(self, parent=None, rule=None):
        super().__init__(parent)

        self.setWindowTitle("Настройка переназначения")
        self.setMinimumWidth(650)

        rule = rule or {}

        self.signals = RecorderSignals()
        self.signals.captured.connect(self.on_captured)
        self.signals.cancelled.connect(self.on_cancelled)

        self.recording_field = None
        self.recorder = None
        # Наборы выбранных виртуальных клавиш для исходной комбинации и замены
        self.virtual_selected = {"source": [], "target": []}
        self.virtual_buttons = {}

        layout = QVBoxLayout(self)

        intro = QLabel(
            "Настройка переназначения клавиш и кнопок мыши.\n"
            "Нажмите «Записать», затем нажмите нужную клавишу "
            "или сочетание."
        )

        intro.setWordWrap(True)
        layout.addWidget(intro)

        form = QFormLayout()

        self.source_type = QComboBox()
        self.source_type.addItem("Клавиатура", "keyboard")
        self.source_type.addItem("Мышь", "mouse")

        self.source_type.setCurrentIndex(
            0 if rule.get("source_type", "keyboard") == "keyboard" else 1
        )

        self.source = QLineEdit(rule.get("source", ""))
        self.virtual_selected["source"] = [k.strip() for k in self.source.text().split("+") if k.strip()]
        self.source.setReadOnly(True)

        self.source_record = QPushButton("● Записать")

        source_row = QHBoxLayout()
        source_row.addWidget(self.source)
        source_row.addWidget(self.source_record)

        source_widget = QGroupBox()
        source_widget.setLayout(source_row)

        self.target_type = QComboBox()
        self.target_type.addItem("Клавиатура", "keyboard")
        self.target_type.addItem("Мышь", "mouse")

        self.target_type.setCurrentIndex(
            0 if rule.get("target_type", "keyboard") == "keyboard" else 1
        )

        self.target = QLineEdit(rule.get("target", ""))
        self.virtual_selected["target"] = [k.strip() for k in self.target.text().split("+") if k.strip()]
        self.target.setReadOnly(True)

        self.target_record = QPushButton("● Записать")

        target_row = QHBoxLayout()
        target_row.addWidget(self.target)
        target_row.addWidget(self.target_record)

        target_widget = QGroupBox()
        target_widget.setLayout(target_row)

        self.layout_combo = QComboBox()
        self.layout_combo.addItem("Любая раскладка", "any")

        for label, layout_id in installed_layouts():
            self.layout_combo.addItem(label, layout_id)

        current_layout = rule.get("layout", "any")
        index = self.layout_combo.findData(current_layout)

        if index >= 0:
            self.layout_combo.setCurrentIndex(index)

        form.addRow("Источник:", self.source_type)
        form.addRow("Исходная клавиша:", source_widget)
        form.addRow("Действие:", self.target_type)
        form.addRow("Заменить на:", target_widget)
        form.addRow("Раскладка:", self.layout_combo)

        layout.addLayout(form)

        self.record_status = QLabel("")
        self.record_status.setStyleSheet(
            "color: #60b8ff; font-weight: 600;"
        )

        layout.addWidget(self.record_status)
        self.apply_theme_to_dialog()

        keyboard_group = QGroupBox("Виртуальная клавиатура ANSI TKL — нажмите клавишу, чтобы вставить её в поле")
        keyboard_root = QVBoxLayout(keyboard_group)
        keyboard_root.setSpacing(8)

        virtual_row = QHBoxLayout()
        virtual_row.addWidget(QLabel("Куда вставлять выбранную клавишу:"))
        self.virtual_field = QComboBox()
        self.virtual_field.addItem("Источник", "source")
        self.virtual_field.addItem("Замена", "target")
        virtual_row.addWidget(self.virtual_field)
        self.virtual_field.currentIndexChanged.connect(self.refresh_virtual_keyboard)
        virtual_row.addWidget(QLabel("Синие — Ввод, зелёные — Вывод"))
        virtual_row.addStretch()
        keyboard_root.addLayout(virtual_row)

        keyboard_area = QHBoxLayout()
        keyboard_area.setSpacing(12)
        main_keys = QGridLayout()
        main_keys.setSpacing(4)
        main_keys.setContentsMargins(0, 0, 0, 0)

        # ANSI TKL: клавиши задаются в условных единицах ширины, чтобы
        # длинные подписи и широкие клавиши не обрезались.
        key_rows = [
            [("Esc", "esc", 1), ("F1", "f1", 1), ("F2", "f2", 1), ("F3", "f3", 1), ("F4", "f4", 1),
             ("F5", "f5", 1), ("F6", "f6", 1), ("F7", "f7", 1), ("F8", "f8", 1),
             ("F9", "f9", 1), ("F10", "f10", 1), ("F11", "f11", 1), ("F12", "f12", 1)],
            [("` ~", "`", 1), ("1 !", "1", 1), ("2 @", "2", 1), ("3 #", "3", 1), ("4 $", "4", 1),
             ("5 %", "5", 1), ("6 ^", "6", 1), ("7 &", "7", 1), ("8 *", "8", 1), ("9 (", "9", 1),
             ("0 )", "0", 1), ("- _", "-", 1), ("= +", "=", 1), ("Backspace", "backspace", 2)],
            [("Tab", "tab", 1.5), ("Q", "q", 1), ("W", "w", 1), ("E", "e", 1), ("R", "r", 1),
             ("T", "t", 1), ("Y", "y", 1), ("U", "u", 1), ("I", "i", 1), ("O", "o", 1),
             ("P", "p", 1), ("[ {", "[", 1), ("] }", "]", 1), ("\\ |", "\\", 1.5)],
            [("Caps Lock", "caps lock", 1.8), ("A", "a", 1), ("S", "s", 1), ("D", "d", 1), ("F", "f", 1),
             ("G", "g", 1), ("H", "h", 1), ("J", "j", 1), ("K", "k", 1), ("L", "l", 1),
             ("; :", ";", 1), ("' \"", "'", 1), ("Enter", "enter", 2.2)],
            [("L Shift", "shift", 2.3), ("Z", "z", 1), ("X", "x", 1), ("C", "c", 1), ("V", "v", 1),
             ("B", "b", 1), ("N", "n", 1), ("M", "m", 1), (", <", ",", 1), (". >", ".", 1),
             ("/ ?", "/", 1), ("R Shift", "right shift", 2.7)],
            [("Ctrl", "ctrl", 1.4), ("Win", "windows", 1.3), ("Alt", "alt", 1.3),
             ("Space", "space", 6.2), ("Alt Gr", "alt gr", 1.4), ("Menu", "menu", 1.3), ("Ctrl", "right ctrl", 1.4)],
        ]

        for row_index, row_keys in enumerate(key_rows):
            col = 0
            for label, value, width in row_keys:
                button = QPushButton(label)
                button.setMinimumHeight(38)
                button.setMinimumWidth(int(40 * width))
                button.setToolTip(value)
                button.setSizePolicy(button.sizePolicy().horizontalPolicy(), button.sizePolicy().verticalPolicy())
                button.clicked.connect(lambda checked=False, k=value: self.insert_key(k))
                self.virtual_buttons.setdefault(value, []).append(button)
                main_keys.addWidget(button, row_index, col, 1, int(round(width * 2)))
                col += int(round(width * 2))
        keyboard_area.addLayout(main_keys, 1)

        nav_group = QGroupBox("Навигация")
        nav_grid = QGridLayout(nav_group)
        nav_grid.setSpacing(4)
        nav_keys = [
            ("Insert", "insert", 0, 0), ("Home", "home", 0, 1), ("Page Up", "page up", 0, 2),
            ("Delete", "delete", 1, 0), ("End", "end", 1, 1), ("Page Down", "page down", 1, 2),
            ("↑", "up", 2, 1), ("←", "left", 3, 0), ("↓", "down", 3, 1), ("→", "right", 3, 2),
        ]
        for label, value, row, col in nav_keys:
            button = QPushButton(label)
            button.setMinimumSize(66, 38)
            button.setToolTip(value)
            button.clicked.connect(lambda checked=False, k=value: self.insert_key(k))
            self.virtual_buttons.setdefault(value, []).append(button)
            nav_grid.addWidget(button, row, col)
        keyboard_area.addWidget(nav_group)
        keyboard_root.addLayout(keyboard_area)
        layout.addWidget(keyboard_group)
        self.refresh_virtual_keyboard()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )

        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)

        layout.addWidget(buttons)

        self.source_record.clicked.connect(
            lambda: self.start_recording("source")
        )

        self.target_record.clicked.connect(
            lambda: self.start_recording("target")
        )

        self.update_source_hint()
        self.update_target_hint()

        self.source_type.currentIndexChanged.connect(
            self.update_source_hint
        )

        self.target_type.currentIndexChanged.connect(
            self.update_target_hint
        )

    def apply_theme_to_dialog(self):
        """Использует палитру главного окна и окрашивает заголовок диалога в Windows."""
        app = QApplication.instance()
        colors = app.property("KeyRemapping_theme_colors") if app is not None else None
        if not isinstance(colors, dict):
            colors = {
                "bg": "#202020", "panel": "#292929", "control": "#333333",
                "text": "#f3f3f3", "muted": "#aaaaaa", "accent": "#1769c2", "border": "#484848"
            }
        self.record_status.setStyleSheet(f"color: {colors['accent']}; font-weight: 600;") if hasattr(self, "record_status") else None
        try:
            hwnd = int(self.winId())
            bg = QColor(colors.get("panel", colors.get("bg", "#202020")))
            fg = QColor(colors.get("text", "#ffffff"))
            def colorref(color):
                return color.red() | (color.green() << 8) | (color.blue() << 16)
            dark = ctypes.c_int(1 if bg.lightness() < 128 else 0)
            for attribute in (20, 19):
                try:
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(dark), ctypes.sizeof(dark))
                except Exception:
                    pass
            caption = ctypes.c_uint(colorref(bg))
            title_text = ctypes.c_uint(colorref(fg))
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(title_text), ctypes.sizeof(title_text))
        except Exception:
            pass

    def start_recording(self, field):
        self.stop_recording()

        self.recording_field = field

        self.record_status.setText(
            "● ОЖИДАНИЕ НАЖАТИЯ... Нажмите клавишу или сочетание. Esc — отмена."
        )

        self.source_record.setEnabled(False)
        self.target_record.setEnabled(False)

        def callback(value):
            if value is None:
                self.signals.cancelled.emit()
            else:
                self.signals.captured.emit(value)

        source_type = (
            self.source_type.currentData()
            if field == "source"
            else self.target_type.currentData()
        )

        if source_type == "keyboard":
            self.recorder = KeyRecorder(callback)
        else:
            self.recorder = MouseRecorder(callback)

        try:
            self.recorder.start()
        except Exception as exc:
            self.stop_recording()

            QMessageBox.warning(
                self,
                "Ошибка записи",
                str(exc)
            )

    def on_captured(self, value):
        field = self.recording_field

        self.stop_recording()

        if field == "source":
            self.source.setText(value)
        elif field == "target":
            self.target.setText(value)

    def on_cancelled(self):
        self.stop_recording()

        self.record_status.setText(
            "Запись отменена."
        )

    def stop_recording(self):
        if self.recorder is not None:
            self.recorder.stop()
            self.recorder = None

        self.recording_field = None

        self.source_record.setEnabled(True)
        self.target_record.setEnabled(True)

        if self.record_status.text().startswith("●"):
            self.record_status.setText("")

    def insert_key(self, key):
        # Клик по виртуальной клавише переключает её в мультивыборе.
        # Можно собрать Ctrl+Shift+A, затем отдельно выбрать выходную комбинацию.
        field = self.virtual_field.currentData()
        selected = self.virtual_selected[field]

        if key in selected:
            selected.remove(key)
        else:
            selected.append(key)

        value = "+".join(selected)
        if field == "source":
            self.source.setText(value)
        else:
            self.target.setText(value)

        self.record_status.setText(
            f"Ввод: {'+'.join(self.virtual_selected['source']) or '—'}   |   "
            f"Вывод: {'+'.join(self.virtual_selected['target']) or '—'}"
        )
        self.refresh_virtual_keyboard()

    def refresh_virtual_keyboard(self):
        active_field = self.virtual_field.currentData()
        for key, buttons in self.virtual_buttons.items():
            source_selected = key in self.virtual_selected["source"]
            target_selected = key in self.virtual_selected["target"]
            for button in buttons:
                if source_selected and target_selected:
                    color = "#8b63b8"
                elif source_selected:
                    color = "#2878d0"
                elif target_selected:
                    color = "#269b62"
                else:
                    color = "#30343b"
                border = "#e4c45a" if key in self.virtual_selected[active_field] else "#555b65"
                button.setStyleSheet(
                    f"QPushButton {{ background-color: {color}; color: white; "
                    f"border: 2px solid {border}; border-radius: 5px; padding: 3px; }}"
                    "QPushButton:hover { background-color: #454b55; }"
                )

    def update_source_hint(self):
        self.source.setPlaceholderText(
            "Нажмите «Записать»"
        )

    def update_target_hint(self):
        self.target.setPlaceholderText(
            "Нажмите «Записать»"
        )

    def validate_and_accept(self):
        self.stop_recording()

        source = self.source.text().strip()
        target = self.target.text().strip()

        if not source or not target:
            QMessageBox.warning(
                self,
                "Не заполнено",
                "Запишите исходную клавишу и действие."
            )
            return

        if (
            self.source_type.currentData() == "mouse"
            and source.lower() not in MOUSE_BUTTONS
        ):
            QMessageBox.warning(
                self,
                "Неизвестная кнопка",
                "Неизвестная кнопка мыши."
            )
            return

        if (
            self.target_type.currentData() == "mouse"
            and target.lower() not in MOUSE_BUTTONS
        ):
            QMessageBox.warning(
                self,
                "Неизвестная кнопка",
                "Неизвестная кнопка мыши."
            )
            return

        self.accept()

    def values(self):
        return {
            "source_type": self.source_type.currentData(),
            "source": self.source.text().strip(),
            "target_type": self.target_type.currentData(),
            "target": self.target.text().strip(),
            "layout": self.layout_combo.currentData()
        }

    def reject(self):
        self.stop_recording()
        super().reject()

    def closeEvent(self, event):
        self.stop_recording()
        super().closeEvent(event)
