import sys
import ctypes
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtGui import QIcon
from pathlib import Path
from ui.main_window import MainWindow

def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Key-Remapping")
    app.setOrganizationName("KeyRemapping")
    icon_path = Path(__file__).resolve().parent / "icon.ico"
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))
    app.setQuitOnLastWindowClosed(False)

    if sys.platform != "win32":
        QMessageBox.critical(None, "Key-Remapping", "Key-Remapping сейчас поддерживает только Windows.")
        sys.exit(1)

    if not is_admin():
        QMessageBox.warning(
            None,
            "Права администратора",
            "Для глобального перехвата клавиатуры рекомендуется запускать Key-Remapping  от имени администратора.\n\n"
            "Некоторые приложения и защищённые окна могут не принимать переназначения без повышенных прав."
        )

    window = MainWindow()
    window.show()
    sys.exit(app.exec())