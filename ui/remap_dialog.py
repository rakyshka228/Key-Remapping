from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QDialogButtonBox, QLabel
)

class RemapDialog(QDialog):
    def __init__(self, parent=None, source="", target=""):
        super().__init__(parent)
        self.setWindowTitle("Новое переназначение")
        self.setMinimumWidth(360)

        layout = QVBoxLayout(self)
        hint = QLabel(
            "Введите названия клавиш, например: caps lock, esc, a, f5, space.\n"
            "В этой версии поддерживаются отдельные клавиши, не комбинации."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        form = QFormLayout()
        self.source_edit = QLineEdit(source)
        self.target_edit = QLineEdit(target)
        self.source_edit.setPlaceholderText("Например: caps lock")
        self.target_edit.setPlaceholderText("Например: esc")
        form.addRow("Исходная клавиша:", self.source_edit)
        form.addRow("Новая клавиша:", self.target_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        return self.source_edit.text().strip(), self.target_edit.text().strip()
