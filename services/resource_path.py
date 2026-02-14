import sys
from pathlib import Path

def resource_path(relative_path):
    """Возвращает Path к ресурсу (работает в dev и в EXE)."""
    try:
        # PyInstaller: временная папка
        base_path = Path(sys._MEIPASS)
    except Exception:
        # Разработка: корень проекта
        base_path = Path(__file__).resolve().parent.parent
    return base_path / relative_path