# ManageKey v0.2

## Установка
```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Запуск
```powershell
python main.py
```
Для глобальных хуков Windows может потребоваться запуск от имени администратора.

## Сборка EXE (Windows)
Запустите `build_exe.bat`. PyInstaller создаст `dist\KeyRemapping.exe`.
Сборку лучше выполнять на Windows, где приложение и системные хуки будут использоваться.
