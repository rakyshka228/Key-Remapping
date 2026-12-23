import ctypes
from pathlib import Path
from PySide6.QtCore import Qt, QSettings
from PySide6.QtGui import QAction, QIcon, QColor
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QComboBox, QSystemTrayIcon, QMenu,
    QMessageBox, QInputDialog, QHeaderView, QColorDialog, QApplication, QStyle,
    QDialog, QFormLayout, QDialogButtonBox
)
from keyboard_manager import KeyboardManager
from profile_manager import ProfileManager
from ui.remap_dialog import RemapDialog

THEMES = {
    "Dark": {"bg": "#202020", "panel": "#292929", "control": "#333333", "text": "#f3f3f3", "muted": "#aaaaaa", "accent": "#1769c2", "border": "#484848"},
    "Light": {"bg": "#f3f3f3", "panel": "#ffffff", "control": "#e7e7e7", "text": "#202020", "muted": "#666666", "accent": "#1769c2", "border": "#c9c9c9"},
    "Midnight Purple": {"bg": "#171923", "panel": "#222638", "control": "#30364d", "text": "#f2f1ff", "muted": "#aaa9c2", "accent": "#8b7cff", "border": "#414763"},
    "Forest": {"bg": "#10251d", "panel": "#193528", "control": "#244635", "text": "#effaf2", "muted": "#a9c5b2", "accent": "#42b883", "border": "#365b47"},
}

STYLE = """
QMainWindow, QWidget { background: #202020; color: #f3f3f3; font-family: Segoe UI; font-size: 10pt; }
QLabel#title { font-size: 23pt; font-weight: 600; }
QLabel#muted { color: #aaaaaa; }
QPushButton, QComboBox {
    background: #333333; border: 1px solid #484848; border-radius: 7px;
    padding: 8px 13px; color: #f5f5f5;
}
QPushButton:hover { background: #414141; }
QPushButton#primary { background: #1769c2; border-color: #1769c2; }
QPushButton#primary:hover { background: #267bd5; }
QTableWidget { background: #292929; alternate-background-color: #303030;
    border: 1px solid #414141; border-radius: 8px; gridline-color: #414141; }
QHeaderView::section { background: #333333; color: #dddddd; padding: 8px; border: none; }
QTableWidget::item { padding: 7px; }
"""

class ThemeEditorDialog(QDialog):
    """Редактор всех цветов пользовательской темы."""
    COLOR_LABELS = {
        "bg": "Фон окна",
        "panel": "Фон панелей и таблиц",
        "control": "Поля, кнопки и элементы управления",
        "text": "Основной текст",
        "muted": "Второстепенный текст",
        "accent": "Акцентный цвет",
        "border": "Границы и разделители",
    }

    def __init__(self, colors, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Настройка пользовательской темы")
        self.setMinimumWidth(440)
        self.colors = dict(colors)
        self.color_buttons = {}
        root = QVBoxLayout(self)
        info = QLabel("Настрой цвета интерфейса. Изменения применятся сразу после сохранения.")
        info.setWordWrap(True)
        root.addWidget(info)
        form = QFormLayout()
        for key, label in self.COLOR_LABELS.items():
            button = QPushButton(self.colors.get(key, "#202020"))
            button.setMinimumWidth(120)
            button.clicked.connect(lambda checked=False, k=key: self.choose_color(k))
            self.color_buttons[key] = button
            form.addRow(label + ":", button)
        root.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        self.refresh_buttons()

    def choose_color(self, key):
        color = QColorDialog.getColor(QColor(self.colors[key]), self, self.COLOR_LABELS[key])
        if color.isValid():
            self.colors[key] = color.name()
            self.refresh_buttons()

    def refresh_buttons(self):
        for key, button in self.color_buttons.items():
            color = QColor(self.colors[key])
            text_color = "#ffffff" if color.lightness() < 145 else "#171717"
            button.setText(self.colors[key].upper())
            button.setStyleSheet(
                f"background-color: {self.colors[key]}; color: {text_color}; "
                f"border: 1px solid {self.colors['border']}; border-radius: 6px; padding: 7px;"
            )


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("KeyRemapping")
        self.resize(900, 610)
        self.setMinimumSize(720, 500)
        self.settings = QSettings("RakyshkaTeam", "KeyRemapping")

        self.profiles = ProfileManager()
        self.manager = KeyboardManager()
        self.current_profile = "default"
        raw = self.profiles.load(self.current_profile)
        # Migrate v0.1's simple {"Caps Lock": "Esc"} format.
        if isinstance(raw, dict):
            self.rules = [
                {"source_type": "keyboard", "source": k, "target_type": "keyboard",
                 "target": v, "layout": "any"} for k, v in raw.items()
            ]
        else:
            self.rules = raw if isinstance(raw, list) else []
        self.enabled = False

        self._build_ui()
        self._build_tray()
        self.refresh_table()
        saved_theme = self.settings.value("theme", "Dark")
        self.apply_theme("Custom" if saved_theme == "Custom" else saved_theme)

    def set_titlebar_theme(self, colors):
        """Окрашивает системную верхнюю полосу окна средствами Windows DWM."""
        try:
            hwnd = int(self.winId())
            bg = QColor(colors.get("panel", colors.get("bg", "#202020")))
            fg = QColor(colors.get("text", "#ffffff"))

            def colorref(qcolor):
                return qcolor.red() | (qcolor.green() << 8) | (qcolor.blue() << 16)

            dark = ctypes.c_int(1 if bg.lightness() < 128 else 0)
            # DWMWA_USE_IMMERSIVE_DARK_MODE: 20 (new Windows 10/11), 19 (older builds)
            for attribute in (20, 19):
                try:
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(
                        hwnd, attribute, ctypes.byref(dark), ctypes.sizeof(dark)
                    )
                except Exception:
                    pass

            caption = ctypes.c_uint(colorref(bg))
            text_color = ctypes.c_uint(colorref(fg))
            # DWMWA_CAPTION_COLOR=35, DWMWA_TEXT_COLOR=36
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text_color), ctypes.sizeof(text_color))
        except Exception:
            # On non-Windows platforms or unsupported Windows versions Qt styling still works.
            pass

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(28, 24, 28, 22)
        root.setSpacing(16)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("KeyRemapping")
        title.setObjectName("title")
        subtitle = QLabel("Управление и переназначение клавиш")
        subtitle.setObjectName("muted")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        self.status_label = QLabel("● Выключено")
        self.status_label.setStyleSheet("color: #e5b567; font-weight: 600;")
        header.addWidget(self.status_label)
        root.addLayout(header)

        profile_row = QHBoxLayout()
        profile_row.addWidget(QLabel("Профиль:"))
        self.profile_combo = QComboBox()
        self.profile_combo.addItems(self.profiles.list_profiles())
        self.profile_combo.setCurrentText(self.current_profile)
        self.profile_combo.currentTextChanged.connect(self.change_profile)
        profile_row.addWidget(self.profile_combo, 1)
        new_profile = QPushButton("＋ Новый профиль")
        new_profile.clicked.connect(self.create_profile)
        profile_row.addWidget(new_profile)
        profile_row.addSpacing(12)
        profile_row.addWidget(QLabel("Тема:"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(list(THEMES.keys()) + ["Пользовательская…"])
        profile_row.addWidget(self.theme_combo)
        self.theme_combo.currentTextChanged.connect(self.change_theme)
        root.addLayout(profile_row)

        section = QLabel("Переназначения")
        section.setStyleSheet("font-size: 14pt; font-weight: 600;")
        root.addWidget(section)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Тип", "Источник", "Действие", "Раскладка"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        root.addWidget(self.table, 1)

        buttons = QHBoxLayout()
        add_btn = QPushButton("＋ Добавить")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self.add_mapping)
        edit_btn = QPushButton("Изменить")
        edit_btn.clicked.connect(self.edit_mapping)
        remove_btn = QPushButton("Удалить")
        remove_btn.clicked.connect(self.remove_mapping)
        buttons.addWidget(add_btn)
        buttons.addWidget(edit_btn)
        buttons.addWidget(remove_btn)
        buttons.addStretch()
        self.toggle_btn = QPushButton("Включить переназначения")
        self.toggle_btn.setObjectName("primary")
        self.toggle_btn.clicked.connect(self.toggle_enabled)
        buttons.addWidget(self.toggle_btn)
        root.addLayout(buttons)

        footer = QLabel("Переназначения работают глобально, пока KeyRemapping запущен.")
        footer.setObjectName("muted")
        root.addWidget(footer)

    def theme_stylesheet(self, colors):
        return f"""
            QMainWindow, QDialog, QWidget {{ background: {colors['bg']}; color: {colors['text']}; font-family: Segoe UI; font-size: 10pt; }}
            QLabel#title {{ font-size: 23pt; font-weight: 600; }}
            QLabel#muted {{ color: {colors['muted']}; }}
            QGroupBox {{ background: {colors['panel']}; color: {colors['text']}; border: 1px solid {colors['border']}; border-radius: 8px; margin-top: 9px; padding: 8px; }}
            QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {colors['text']}; }}
            QPushButton, QComboBox, QLineEdit {{ background: {colors['control']}; border: 1px solid {colors['border']}; border-radius: 7px; padding: 8px 13px; color: {colors['text']}; }}
            QPushButton:hover {{ border-color: {colors['accent']}; }}
            QPushButton:pressed {{ background: {colors['accent']}; }}
            QPushButton#primary {{ background: {colors['accent']}; border-color: {colors['accent']}; color: white; }}
            QComboBox QAbstractItemView {{ background: {colors['panel']}; color: {colors['text']}; selection-background-color: {colors['accent']}; }}
            QLineEdit:focus, QComboBox:focus {{ border: 1px solid {colors['accent']}; }}
            QTableWidget {{ background: {colors['panel']}; alternate-background-color: {colors['control']}; color: {colors['text']}; border: 1px solid {colors['border']}; border-radius: 8px; gridline-color: {colors['border']}; }}
            QHeaderView::section {{ background: {colors['control']}; color: {colors['text']}; padding: 8px; border: none; }}
            QMenu {{ background: {colors['panel']}; color: {colors['text']}; border: 1px solid {colors['border']}; }}
            QMenu::item:selected {{ background: {colors['accent']}; }}
            QScrollBar:vertical {{ background: {colors['bg']}; width: 11px; }}
            QScrollBar::handle:vertical {{ background: {colors['border']}; border-radius: 5px; min-height: 24px; }}
            QDialogButtonBox QPushButton {{ min-width: 75px; }}
        """

    @staticmethod
    def normalize_theme_colors(colors):
        """Дополняет пользовательскую палитру и отбрасывает некорректные цвета."""
        normalized = dict(THEMES["Dark"])
        if isinstance(colors, dict):
            for key in normalized:
                value = colors.get(key)
                if isinstance(value, str) and QColor(value).isValid():
                    normalized[key] = QColor(value).name()
        return normalized

    def apply_theme(self, name, custom=None):
        if name == "Пользовательская…":
            saved = self.normalize_theme_colors(
                self.settings.value("custom_theme", dict(THEMES["Dark"]))
            )
            editor = ThemeEditorDialog(saved, self)
            if editor.exec() != QDialog.DialogCode.Accepted:
                self.theme_combo.blockSignals(True)
                self.theme_combo.setCurrentText("Пользовательская…" if self.settings.value("theme", "Dark") == "Custom" else self.settings.value("theme", "Dark"))
                self.theme_combo.blockSignals(False)
                return
            colors = editor.colors
            self.settings.setValue("custom_theme", colors)
            stored_name = "Custom"
        elif name == "Custom":
            saved_colors = custom or self.settings.value(
                "custom_theme", dict(THEMES["Dark"])
            )
            colors = self.normalize_theme_colors(saved_colors)
            stored_name = "Custom"
        else:
            colors = dict(THEMES.get(name, THEMES["Dark"]))
            stored_name = name

        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(self.theme_stylesheet(colors))
            app.setProperty("KeyRemapping_theme_colors", dict(colors))
        self.current_theme_colors = dict(colors)
        self.settings.setValue("theme", stored_name)
        self.set_titlebar_theme(colors)

        if hasattr(self, "theme_combo"):
            wanted = "Пользовательская…" if stored_name == "Custom" else stored_name
            self.theme_combo.blockSignals(True)
            self.theme_combo.setCurrentText(wanted)
            self.theme_combo.blockSignals(False)

    def change_theme(self, name):
        if name:
            self.apply_theme(name)

    def _build_tray(self):
        # Создаём один значок трея и сразу назначаем ему иконку.
        self.tray = QSystemTrayIcon(self)
        self.tray.setToolTip("KeyRemapping")

        # Сначала пробуем иконку приложения, затем icon.ico в корне проекта.
        icon = QApplication.windowIcon()
        if icon.isNull():
            icon_path = Path(__file__).resolve().parent.parent / "icon.ico"
            if icon_path.is_file():
                icon = QIcon(str(icon_path))

        # Если отдельного файла иконки нет, используем стандартную иконку Qt.
        if icon.isNull():
            icon = self.style().standardIcon(
                QStyle.StandardPixmap.SP_ComputerIcon
            )

        self.tray.setIcon(icon)

        menu = QMenu(self)
        show_action = QAction("Открыть KeyRemapping", self)
        show_action.triggered.connect(self.show_from_tray)

        toggle_action = QAction("Включить / выключить", self)
        toggle_action.triggered.connect(self.toggle_enabled)

        quit_action = QAction("Выход", self)
        quit_action.triggered.connect(self.quit_app)

        menu.addAction(show_action)
        menu.addAction(toggle_action)
        menu.addSeparator()
        menu.addAction(quit_action)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.tray_activated)
        self.tray.setVisible(True)

    def refresh_table(self):
        self.table.setRowCount(len(self.rules))
        for row, rule in enumerate(self.rules):
            source_type = "Мышь" if rule.get("source_type") == "mouse" else "Клавиатура"
            target_type = "Мышь" if rule.get("target_type") == "mouse" else "Клавиатура"
            layout_id = rule.get("layout", "any")
            if layout_id == "any":
                layout = "Любая"
            elif layout_id.startswith("lang:"):
                layout = f"Язык {layout_id.split(':', 1)[1]}"
            else:
                layout = layout_id
            self.table.setItem(row, 0, QTableWidgetItem(f"{source_type} → {target_type}"))
            self.table.setItem(row, 1, QTableWidgetItem(rule.get("source", "")))
            self.table.setItem(row, 2, QTableWidgetItem(rule.get("target", "")))
            self.table.setItem(row, 3, QTableWidgetItem(layout))

    def persist_and_apply(self):
        self.profiles.save(self.rules, self.current_profile)
        if self.enabled:
            try:
                self.manager.apply(self.rules)
            except Exception as exc:
                self.enabled = False
                self.manager.clear()
                QMessageBox.critical(self, "Ошибка переназначения", str(exc))
        self.refresh_table()
        self.update_status()

    def update_status(self):
        if self.enabled:
            self.status_label.setText("● Включено")
            self.status_label.setStyleSheet("color: #75d69c; font-weight: 600;")
            self.toggle_btn.setText("Выключить переназначения")
        else:
            self.status_label.setText("● Выключено")
            self.status_label.setStyleSheet("color: #e5b567; font-weight: 600;")
            self.toggle_btn.setText("Включить переназначения")

    def warn_rule(self, rule):
        source = rule["source"].lower()
        target = rule["target"].lower()
        sensitive = {"esc", "escape", "enter", "tab", "backspace", "delete",
                     "win", "left windows", "right windows", "ctrl+alt+delete",
                     "alt+f4", "alt+tab", "ctrl+shift+esc"}
        mouse_rule = rule["source_type"] == "mouse" or rule["target_type"] == "mouse"
        important = source in sensitive or target in sensitive or any(
            token in source or token in target for token in ("ctrl+alt+delete", "alt+f4", "alt+tab")
        )
        if mouse_rule or important:
            details = []
            if mouse_rule:
                details.append("Правило затрагивает кнопки мыши. Можно потерять привычное управление кликами.")
            if important:
                details.append("Правило затрагивает системную или важную клавишу/комбинацию.")
            details.append("Некоторые защищённые сочетания Windows (например Ctrl+Alt+Delete) нельзя переназначить обычным приложением.")
            return QMessageBox.warning(
                self, "Важное предупреждение",
                "\n\n".join(details) + "\n\nДобавить это правило?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            ) == QMessageBox.StandardButton.Yes
        return True

    def add_mapping(self):
        dialog = RemapDialog(self)
        if dialog.exec():
            rule = dialog.values()
            if not self.warn_rule(rule):
                return
            self.rules.append(rule)
            self.persist_and_apply()

    def selected_row(self):
        row = self.table.currentRow()
        return row if row >= 0 else None

    def edit_mapping(self):
        row = self.selected_row()
        if row is None:
            QMessageBox.information(self, "Выбор", "Сначала выберите правило.")
            return
        dialog = RemapDialog(self, self.rules[row])
        if dialog.exec():
            rule = dialog.values()
            if not self.warn_rule(rule):
                return
            self.rules[row] = rule
            self.persist_and_apply()

    def remove_mapping(self):
        row = self.selected_row()
        if row is None:
            QMessageBox.information(self, "Выбор", "Сначала выберите правило.")
            return
        del self.rules[row]
        self.persist_and_apply()

    def toggle_enabled(self):
        try:
            self.enabled = not self.enabled
            self.manager.set_enabled(self.enabled, self.rules)
            self.update_status()
        except Exception as exc:
            self.enabled = False
            self.manager.clear()
            self.update_status()
            QMessageBox.critical(self, "Ошибка", str(exc))

    def change_profile(self, name):
        if not name or name == self.current_profile:
            return
        self.current_profile = name
        raw = self.profiles.load(name)
        self.rules = [
            {"source_type": "keyboard", "source": k, "target_type": "keyboard",
             "target": v, "layout": "any"} for k, v in raw.items()
        ] if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
        self.refresh_table()
        if self.enabled:
            try:
                self.manager.apply(self.rules)
            except Exception as exc:
                self.enabled = False
                self.manager.clear()
                QMessageBox.critical(self, "Ошибка профиля", str(exc))
        self.update_status()

    def create_profile(self):
        name, ok = QInputDialog.getText(self, "Новый профиль", "Название профиля:")
        if not ok or not name.strip():
            return
        try:
            self.profiles.save([], name.strip())
            self.current_profile = name.strip()
            self.rules = []
            self.profile_combo.blockSignals(True)
            self.profile_combo.clear()
            self.profile_combo.addItems(self.profiles.list_profiles())
            self.profile_combo.setCurrentText(self.current_profile)
            self.profile_combo.blockSignals(False)
            self.persist_and_apply()
        except Exception as exc:
            QMessageBox.warning(self, "Ошибка", str(exc))

    def tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show_from_tray()

    def show_from_tray(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        event.ignore()
        self.hide()
        self.tray.showMessage(
            "KeyRemapping",
            "Приложение продолжает работать в системном трее.",
            QSystemTrayIcon.MessageIcon.Information,
            1800
        )

    def quit_app(self):
        self.manager.close()
        self.tray.hide()
        self.closeEvent = lambda event: event.accept()
        self.close()