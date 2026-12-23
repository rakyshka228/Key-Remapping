from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QComboBox, QSystemTrayIcon, QMenu,
    QMessageBox, QInputDialog, QHeaderView
)
from PySide6.QtGui import QIcon

from keyboard_manager import KeyboardManager
from profile_manager import ProfileManager
from ui.remap_dialog import RemapDialog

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

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ManageKey")
        self.resize(820, 560)
        self.setMinimumSize(680, 460)
        self.setStyleSheet(STYLE)

        self.profiles = ProfileManager()
        self.manager = KeyboardManager()
        self.current_profile = "default"
        self.mappings = self.profiles.load(self.current_profile)
        self.enabled = False

        self._build_ui()
        self._build_tray()
        self.refresh_table()
        self.apply_mappings()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(28, 24, 28, 22)
        root.setSpacing(16)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("ManageKey")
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
        root.addLayout(profile_row)

        section = QLabel("Переназначения клавиш")
        section.setStyleSheet("font-size: 14pt; font-weight: 600;")
        root.addWidget(section)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Исходная клавиша", "Заменить на"])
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

        footer = QLabel("ManageKey · Переназначения действуют, пока приложение запущено.")
        footer.setObjectName("muted")
        root.addWidget(footer)

    def _build_tray(self):
        self.tray = QSystemTrayIcon(self)
        self.tray.setToolTip("ManageKey")
        menu = QMenu()
        show_action = QAction("Открыть ManageKey", self)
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
        self.tray.show()

    def refresh_table(self):
        self.table.setRowCount(len(self.mappings))
        for row, (source, target) in enumerate(self.mappings.items()):
            self.table.setItem(row, 0, QTableWidgetItem(source))
            self.table.setItem(row, 1, QTableWidgetItem(target))

    def persist_and_apply(self):
        self.profiles.save(self.mappings, self.current_profile)
        if self.enabled:
            try:
                self.manager.apply(self.mappings)
            except Exception as exc:
                self.enabled = False
                self.manager.clear()
                self.update_status()
                QMessageBox.critical(self, "Ошибка переназначения", str(exc))
        self.refresh_table()
        self.update_status()

    def apply_mappings(self):
        # Load saved rules without activating them automatically.
        # The user explicitly enables global remapping with the main button.
        self.enabled = False
        self.manager.clear()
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

    def add_mapping(self):
        dialog = RemapDialog(self)
        if dialog.exec():
            source, target = dialog.values()
            if not source or not target:
                QMessageBox.warning(self, "Пустое значение", "Укажите обе клавиши.")
                return
            if source.lower() in (key.lower() for key in self.mappings):
                QMessageBox.warning(self, "Дубликат", "Эта исходная клавиша уже переназначена.")
                return
            self.mappings[source] = target
            self.persist_and_apply()

    def selected_source(self):
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return item.text() if item else None

    def edit_mapping(self):
        source = self.selected_source()
        if source is None:
            QMessageBox.information(self, "Выбор переназначения", "Сначала выберите строку.")
            return
        dialog = RemapDialog(self, source, self.mappings[source])
        if dialog.exec():
            new_source, new_target = dialog.values()
            if not new_source or not new_target:
                QMessageBox.warning(self, "Пустое значение", "Укажите обе клавиши.")
                return
            updated = {}
            for old, target in self.mappings.items():
                if old == source:
                    updated[new_source] = new_target
                else:
                    updated[old] = target
            self.mappings = updated
            self.persist_and_apply()

    def remove_mapping(self):
        source = self.selected_source()
        if source is None:
            QMessageBox.information(self, "Выбор переназначения", "Сначала выберите строку.")
            return
        del self.mappings[source]
        self.persist_and_apply()

    def toggle_enabled(self):
        try:
            self.enabled = not self.enabled
            self.manager.set_enabled(self.enabled, self.mappings)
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
        self.mappings = self.profiles.load(name)
        self.refresh_table()
        if self.enabled:
            try:
                self.manager.apply(self.mappings)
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
            self.profiles.save({}, name.strip())
            self.current_profile = name.strip()
            self.mappings = {}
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
            "ManageKey",
            "Приложение продолжает работать в системном трее.",
            QSystemTrayIcon.MessageIcon.Information,
            1800
        )

    def quit_app(self):
        self.manager.close()
        self.tray.hide()
        self.closeEvent = lambda event: event.accept()
        self.close()
