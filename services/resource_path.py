import sys
from pathlib import Path

def resource_path(relative_path):
    """Возвращает Path к ресурсу (работает в dev и в EXE)."""
    try:
        # PyInstaller: временная папка
        base_path = Path(sys._MEIPASS)
    except Exception:
<<<<<<< HEAD
        # Разработка: корень проекта
        base_path = Path(__file__).resolve().parent.parent
    return base_path / relative_path
=======
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


def data_path(relative_path):
    """ Путь к пользовательским данным (настройки, БД).

    В обычной разработке — корень проекта; в собранном exe — папка,
    где лежит файл .exe, чтобы данные сохранялись между запусками
    и не стирались при обновлении программы.
    """
    if getattr(sys, "frozen", False):
        # Exe-сборка: данные живут рядом с .exe
        base_path = os.path.dirname(sys.executable)
    else:
        # Разработка: корень проекта (на два уровня выше services/)
        base_path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    return os.path.join(base_path, relative_path)
>>>>>>> 6710422 (feat: разнести окна по модулям, выбор БД — в config.ini)
