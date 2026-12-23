import sys
import ctypes
from PySide6.QtWidgets import QApplication, QMessageBox
from ui.main_window import MainWindow

def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("ManageKey")
    app.setOrganizationName("ManageKey")
    app.setQuitOnLastWindowClosed(False)

    if sys.platform != "win32":
        QMessageBox.critical(None, "ManageKey", "ManageKey сейчас поддерживает только Windows.")
        sys.exit(1)

    if not is_admin():
        QMessageBox.warning(
            None,
            "Права администратора",
            "Для глобального перехвата клавиатуры рекомендуется запускать ManageKey от имени администратора.\n\n"
            "Некоторые приложения и защищённые окна могут не принимать переназначения без повышенных прав."
        )

    window = MainWindow()
    window.show()
    sys.exit(app.exec())
