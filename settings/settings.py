import os
import sys
import configparser
from pathlib import Path
import sys

if getattr(sys, "frozen", False):
    # Exe-сборка: данные (db, archive, config.ini) хранятся
    # рядом с .exe, а не внутри папки сборки
    _BASE_ROOT_PATH = Path(sys.executable).resolve().parent
else:
    _BASE_ROOT_PATH = Path(__file__).resolve().parent.parent
# ROOT_PATH теперь изначально указывает на папку db
ROOT_PATH = str(_BASE_ROOT_PATH / "db")

<<<<<<< HEAD
# Путь до sql-скрипта таблиц бд
SQL_SCRIPT_PATH = _BASE_ROOT_PATH / "db" / "base_script.sql"
=======
# Единый файл настроек (тема, выбранная БД) — хранится вне сборки,
# рядом с .exe (или в корне проекта при разработке).
_CONFIG_FILE = _BASE_ROOT_PATH / "settings" / "config.ini"
# Старый отдельный файл с выбранной БД — читается один раз для миграции.
_LEGACY_DB_SETTINGS_FILE = _BASE_ROOT_PATH / "settings_current_db.txt"
>>>>>>> 6710422 (feat: разнести окна по модулям, выбор БД — в config.ini)

db_dir_path = _BASE_ROOT_PATH / "db"
db_files = list(db_dir_path.glob("*.db"))


def _write_config(config):
    """Записывает config.ini на диск (создаёт папку settings при необходимости)."""
    try:
        _CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_CONFIG_FILE, "w", encoding="utf-8") as configfile:
            config.write(configfile)
    except OSError as e:
        print(f"[DEBUG Settings] Не удалось записать config.ini: {e}")


def _ensure_config():
    """Читает config.ini и гарантирует наличие секций [theme] и [db].

    Секция [theme] нужна ThemeManager (он читает current_theme из этого же файла).
    """
    config = configparser.ConfigParser()
    if _CONFIG_FILE.exists():
        config.read(_CONFIG_FILE, encoding="utf-8")
    changed = False
    if not config.has_section("theme"):
        config["theme"] = {"current_theme": "blue"}
        changed = True
    if not config.has_section("db"):
        config["db"] = {}
        changed = True
    if changed:
        _write_config(config)
    return config


def _read_legacy_db_settings():
    """Читает старый файл settings_current_db.txt (для миграции в config.ini).

    Возвращает (mode, name) или None, если файла нет.
    """
    if not _LEGACY_DB_SETTINGS_FILE.exists():
        return None
    try:
        content = _LEGACY_DB_SETTINGS_FILE.read_text(encoding="utf-8")
        lines = [line.strip() for line in content.splitlines() if line.strip()]
        if not lines:
            return None
        # Новый формат: первая строка — режим (keep/temp), вторая — имя БД
        if lines[0] in ("keep", "temp"):
            mode = lines[0]
            name = lines[1] if len(lines) > 1 else None
        else:
            # Старый формат: просто имя БД
            mode = "keep"
            name = lines[0]
        return mode, name
    except OSError:
        return None


def _read_saved_db_settings():
    """Возвращает (mode, name) из секции [db] config.ini.

    Если в config.ini ещё нет записи о БД, а старый файл существует —
    данные мигрируются в config.ini один раз.
    """
    config = _ensure_config()
    if config.has_option("db", "mode"):
        mode = config.get("db", "mode", fallback="keep")
        name = config.get("db", "filename", fallback="") or None
        return mode, name
    legacy = _read_legacy_db_settings()
    if legacy is not None:
        mode, name = legacy
        config["db"] = {"mode": mode}
        if name:
            config["db"]["filename"] = name
        _write_config(config)
        return mode, name
    return "keep", None


def _read_saved_db_mode():
    """Читает режим сохранения выбора БД: 'keep' (запоминать) или 'temp' (только текущая сессия)."""
    mode, _ = _read_saved_db_settings()
    return mode


def _read_saved_db_name():
    """Читает имя сохранённой (выбранной пользователем) базы данных.

    Если пользователь выбрал «не запоминать» (режим temp) — имя не возвращается,
    и программа при следующем запуске выберет базу сама (самую свежую в папке db).
    """
    _, name = _read_saved_db_settings()
    return name


def _save_db_name(name, keep_between_sessions=True):
    """Сохраняет имя текущей базы данных и режим запоминания выбора в config.ini.

    keep_between_sessions=True — база останется текущей после перезапуска;
    keep_between_sessions=False — выбор действует только до закрытия программы.
    """
    mode = "keep" if keep_between_sessions else "temp"
    config = _ensure_config()
    config["db"] = {"mode": mode}
    if name:
        config["db"]["filename"] = name
    _write_config(config)


saved_name = _read_saved_db_name()
if saved_name and (db_dir_path / saved_name).exists():
    # Пользователь раньше выбрал базу — используем именно её
    _CURRENT_DB_FILENAME = saved_name
    print(f"[DEBUG Settings Module Load] Загружена сохранённая БД: {_CURRENT_DB_FILENAME}")
elif db_files:
    # Если сохранённой записи нет (или файл пропал) — берём самую свежую по времени модификации
    latest_db_file = max(db_files, key=lambda f: f.stat().st_mtime)
    _CURRENT_DB_FILENAME = latest_db_file.name
    print(f"[DEBUG Settings Module Load] Найдена существующая БД: {_CURRENT_DB_FILENAME}")
else:
    # Если .db файлов нет, используем имя по умолчанию
    _CURRENT_DB_FILENAME = "hour_track.db"
    print(f"[DEBUG Settings Module Load] .db файлы не найдены, используется имя по умолчанию: {_CURRENT_DB_FILENAME}")


def get_base_root_path():
    """Возвращает базовую директорию проекта."""
    if getattr(sys, 'frozen', False):
        # Запуск из EXE — используем директорию EXE
        return Path(sys.executable).parent
    else:
        # Запуск из Python — используем директорию файла settings.py
        return Path(__file__).resolve().parent.parent


def db_persistence_enabled():
    """Возвращает True, если выбор базы данных запоминается между сессиями."""
    return _read_saved_db_mode() == "keep"


def update_root_path_with_db_file(full_db_path, keep_between_sessions=True):
    """Обновляет ROOT_PATH на директорию базы данных и сохраняет имя файла.

    keep_between_sessions управляет тем, останется ли выбор текущей базой
    после перезапуска программы (флаг передаётся из окна «Открыть»).
    """
    global ROOT_PATH, _CURRENT_DB_FILENAME
    full_path_obj = Path(full_db_path)
    # Устанавливаем ROOT_PATH на директорию 'db'
    ROOT_PATH = str(full_path_obj.parent)
    # Сохраняем имя файла БД (и в память, и в файл — если выбран режим «запоминать»)
    _CURRENT_DB_FILENAME = full_path_obj.name
<<<<<<< HEAD
    print(
        f"[DEBUG Settings] update_root_path_with_db_file вызван. ROOT_PATH теперь: {ROOT_PATH}, _CURRENT_DB_FILENAME: {_CURRENT_DB_FILENAME}")

=======
    _save_db_name(_CURRENT_DB_FILENAME, keep_between_sessions=keep_between_sessions)
    print(f"[DEBUG Settings] update_root_path_with_db_file вызван. ROOT_PATH теперь: {ROOT_PATH}, _CURRENT_DB_FILENAME: {_CURRENT_DB_FILENAME}")
>>>>>>> 6710422 (feat: разнести окна по модулям, выбор БД — в config.ini)

def get_current_db_filename():
    """Возвращает имя текущего файла базы данных."""
    print(f"[DEBUG Settings] get_current_db_filename возвращает: {_CURRENT_DB_FILENAME}")  # Добавлено для отладки
    return _CURRENT_DB_FILENAME


def get_full_db_path(db_filename=None):
    """Возвращает полный путь к файлу базы данных."""
    filename_to_use = db_filename if db_filename else _CURRENT_DB_FILENAME

    # Используем базовую директорию проекта
    from .settings import get_base_root_path
    base_path = get_base_root_path()
    db_path = base_path / "db" / filename_to_use

    # Убедимся, что папка db существует
    db_path.parent.mkdir(exist_ok=True)

    print(f"[DEBUG Settings] get_full_db_path для '{filename_to_use}' возвращает: {db_path}")  # Для отладки
    return str(db_path)


def reset_to_default_db():
    """Сбрасывает ROOT_PATH и имя БД на значения по умолчанию."""
    global ROOT_PATH, _CURRENT_DB_FILENAME
    _CURRENT_DB_FILENAME = "hour_track.db"
    root_dir = str(_BASE_ROOT_PATH)
    db_dir = os.path.join(root_dir, "db")
    os.makedirs(db_dir, exist_ok=True)
    ROOT_PATH = db_dir
<<<<<<< HEAD
    print(
        f"[DEBUG Settings] reset_to_default_db вызван. ROOT_PATH: {ROOT_PATH}, _CURRENT_DB_FILENAME: {_CURRENT_DB_FILENAME}")
=======
    _save_db_name(_CURRENT_DB_FILENAME)
    print(f"[DEBUG Settings] reset_to_default_db вызван. ROOT_PATH: {ROOT_PATH}, _CURRENT_DB_FILENAME: {_CURRENT_DB_FILENAME}")
>>>>>>> 6710422 (feat: разнести окна по модулям, выбор БД — в config.ini)
