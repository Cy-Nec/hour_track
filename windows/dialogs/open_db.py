"""
Окно «Открыть базу данных» (OpenDbDialog).

Показывает список всех баз данных программы:
текущая база лежит в папке «db», старые версии — в папке «archive».
Пользователь выбирает базу и нажимает «Открыть» — главное окно
переключается на неё.
"""

from PyQt6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QMessageBox, QRadioButton,
)
from PyQt6.QtCore import Qt

from settings.settings import get_base_root_path, get_current_db_filename, db_persistence_enabled

from windows.base.themed_dialog import ThemedDialog
from windows.base.theme_manager import ThemeManager


# === OpenDbDialog (окно «Открыть») ===
class OpenDbDialog(ThemedDialog):
    def __init__(self, theme_manager: ThemeManager):
        super().__init__(theme_manager)
        # Путь к выбранной базе данных (строка или None, если не выбрана)
        self.selected_db_path = None
        # Запоминать ли выбор между сессиями (обновляется в on_open_clicked)
        self.keep_between_sessions = True

        self.setWindowTitle("Открыть базу данных")
        self.setMinimumWidth(480)

        self._build_ui()

        # Apply start theme
        self.on_theme_changed(self.theme_manager.get_theme())

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        # Заголовок
        title = QLabel("Открыть базу данных")
        font = title.font()
        font.setPointSize(font.pointSize() + 2)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)

        hint = QLabel(
            "Здесь все базы данных программы.\n"
            "Текущая база хранится в папке «db», старые версии — в папке «archive».\n"
            "Выберите базу из списка и нажмите «Открыть»."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        # Список баз данных
        self.db_list = QListWidget()
        layout.addWidget(self.db_list)

        # Радио-кнопки: запоминать ли выбор базы между сессиями.
        # По умолчанию предвыбираем текущий режим из настроек.
        self.radio_keep = QRadioButton("Запоминать выбор между сессиями")
        self.radio_temp = QRadioButton("Использовать только в текущей сессии")
        radio_layout = QHBoxLayout()
        radio_layout.addWidget(self.radio_keep)
        radio_layout.addWidget(self.radio_temp)
        layout.addLayout(radio_layout)

        keep_label = QLabel(
            "«Запоминать» — выбранная база останется текущей после перезапуска.\n"
            "«Только текущая сессия» — при следующем запуске программа выберет базу сама."
        )
        keep_label.setWordWrap(True)
        layout.addWidget(keep_label)

        if db_persistence_enabled():
            self.radio_keep.setChecked(True)
        else:
            self.radio_temp.setChecked(True)

        current_name = get_current_db_filename()
        base_path = get_base_root_path()

        # Собираем .db файлы из папок db и archive,
        # сначала самые свежие по дате изменения.
        # Если файл с таким именем уже есть в папке db — это рабочая копия
        # архивной базы, поэтому архивную копию в список не дублируем.
        names_in_db = {p.name for p in (base_path / "db").glob("*.db")}
        db_files = []
        for folder in (base_path / "db", base_path / "archive"):
            if folder.exists():
                for db_file in folder.glob("*.db"):
                    if folder.name == "archive" and db_file.name in names_in_db:
                        continue
                    db_files.append(db_file)
        db_files.sort(key=lambda f: f.stat().st_mtime, reverse=True)

        for db_file in db_files:
            item_text = db_file.name
            # Текущую базу помечаем в списке
            if db_file.name == current_name and db_file.parent.name == "db":
                item_text += "  (текущая)"
            elif db_file.parent.name == "archive":
                item_text += "  (архив)"
            item = QListWidgetItem(item_text)
            # Полный путь прячем в данных элемента
            item.setData(Qt.ItemDataRole.UserRole, str(db_file))
            self.db_list.addItem(item)
            # Предвыбираем текущую базу
            if item_text.endswith("(текущая)"):
                self.db_list.setCurrentItem(item)

        # Если баз нет вовсе — предупредим и выключим кнопку
        if self.db_list.count() == 0:
            empty_label = QLabel("Базы данных не найдены.\nСоздайте новую через меню «Создать» или кнопку на главной панели.")
            empty_label.setWordWrap(True)
            layout.addWidget(empty_label)

        # Кнопки отмены и открытия
        buttons_layout = QHBoxLayout()
        btn_cancel = QPushButton("Отмена")
        btn_cancel.clicked.connect(self.reject)
        btn_open = QPushButton("Открыть")
        btn_open.clicked.connect(self.on_open_clicked)
        buttons_layout.addWidget(btn_cancel)
        buttons_layout.addWidget(btn_open)
        layout.addLayout(buttons_layout)

        if self.db_list.count() == 0:
            btn_open.setEnabled(False)

    def on_open_clicked(self):
        """Запоминает выбранную базу и закрывает окно."""
        item = self.db_list.currentItem()
        if item is None:
            QMessageBox.information(
                self, "Выбор базы данных",
                "Сначала выберите базу данных из списка."
            )
            return
        self.selected_db_path = item.data(Qt.ItemDataRole.UserRole)
        # Читаем выбор радио-кнопок: запоминать ли базу между сессиями
        self.keep_between_sessions = self.radio_keep.isChecked()
        self.accept()

    def get_selected_db_path(self):
        """Возвращает полный путь к выбранной базе данных (или None)."""
        return self.selected_db_path

    def get_keep_between_sessions(self):
        """Возвращает True, если выбор базы нужно запомнить между сессиями."""
        return self.keep_between_sessions