"""
Окно «Начало работы» (FirstStepsDialog).

Показывает пользователю первые шаги после установки программы:
создание базы данных, добавление групп и дисциплин, заполнение
учебного плана и построение отчёта.
"""

from PyQt6.QtWidgets import QVBoxLayout, QLabel, QPushButton, QMessageBox
from PyQt6.QtCore import Qt

from settings.settings import get_base_root_path

from windows.base.themed_dialog import ThemedDialog
from windows.base.theme_manager import ThemeManager


# === FirstStepsDialog (окно «Начало работы») ===
class FirstStepsDialog(ThemedDialog):
    def __init__(self, theme_manager: ThemeManager, main_window=None):
        super().__init__(theme_manager)
        # Главное окно нужно, чтобы кнопка «Создать базу данных»
        # могла позвать его метод create_new_database()
        self.main_window = main_window

        self.setWindowTitle("Начало работы")
        self.setMinimumWidth(540)

        self._build_ui()

        # Apply start theme
        self.on_theme_changed(self.theme_manager.get_theme())

    def _bold_font(self, label: QLabel):
        """Делаем ширину заголовка крупнее и жирнее (не ломая тему)."""
        font = label.font()
        font.setPointSize(font.pointSize() + 2)
        font.setBold(True)
        label.setFont(font)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        # --- Заголовок и вступление ---
        title = QLabel("Начало работы")
        self._bold_font(title)
        layout.addWidget(title)

        intro = QLabel(
            "Добро пожаловать в Hour Track!\n"
            "Эта программа помогает учитывать рабочие дни и часы.\n"
            "Выполните шаги по порядку — это займёт несколько минут."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        # --- Шаг 1. Создание базы данных ---
        step1_title = QLabel("Шаг 1. Создание базы данных")
        self._bold_font(step1_title)
        layout.addWidget(step1_title)

        step1_text = QLabel(
            "Все данные программы хранятся в базе данных — файле в папке «db».\n"
            "При первом запуске её нужно создать: нажмите кнопку ниже.\n"
            "Также базу можно создать позже через пункт меню «Создать»."
        )
        step1_text.setWordWrap(True)
        layout.addWidget(step1_text)

        # Статус шага (появляется после успешного создания)
        self.step1_status = QLabel("")
        layout.addWidget(self.step1_status)

        # Кнопка создания базы данных (работает через главное окно)
        self.btn_create_db = QPushButton("Создать базу данных")
        self.btn_create_db.clicked.connect(self.on_create_db_clicked)
        if self.main_window is None:
            # Если окно открыто без главного окна — кнопка неактивна
            self.btn_create_db.setEnabled(False)
        layout.addWidget(self.btn_create_db)

        # --- Шаг 2. Группы ---
        step2_title = QLabel("Шаг 2. Добавьте группы")
        self._bold_font(step2_title)
        layout.addWidget(step2_title)

        step2_text = QLabel(
            "На главной панели нажмите кнопку «Группы» и добавьте группы, с которыми вы работаете."
        )
        step2_text.setWordWrap(True)
        layout.addWidget(step2_text)

        # --- Шаг 3. Дисциплины ---
        step3_title = QLabel("Шаг 3. Добавьте дисциплины")
        self._bold_font(step3_title)
        layout.addWidget(step3_title)

        step3_text = QLabel(
            "Нажмите кнопку «Дисциплины» и добавьте предметы,\n"
            "которые вы преподаёте. Добавляйте отдельные записи для \n"
            "каждого типа пар (лабораторные, лекции и т.д.)"
        )
        step3_text.setWordWrap(True)
        layout.addWidget(step3_text)

        # --- Шаг 4. Учебный план ---
        step4_title = QLabel("Шаг 4. Заполните учебный план")
        self._bold_font(step4_title)
        layout.addWidget(step4_title)

        step4_text = QLabel(
            "Кнопка «Редактировать учебный план» открывает окно, где можно\n"
            "указать, каким предметам и группам сколько часов отведено."
        )
        step4_text.setWordWrap(True)
        layout.addWidget(step4_text)

        # --- Шаг 5. Отчёт ---
        step5_title = QLabel("Шаг 5. Отчёт")
        self._bold_font(step5_title)
        layout.addWidget(step5_title)

        step5_text = QLabel(
            "Кнопка «Отчёт» покажет сводку часов по предметам и группам,\n"
            "а пункт меню «Печать» позволяет сохранить отчёт в файл."
        )
        step5_text.setWordWrap(True)
        layout.addWidget(step5_text)

        # --- Закрытие окна ---
        btn_close = QPushButton("Закрыть")
        btn_close.clicked.connect(self.close)
        layout.addWidget(btn_close, alignment=Qt.AlignmentFlag.AlignRight)

    def on_create_db_clicked(self):
        """Создаёт базу данных через главное окно и отмечает шаг выполненным."""
        if self.main_window is None:
            return

        db_dir = get_base_root_path() / "db"
        # Запоминаем список баз ДО создания — так проверим результат
        before = {p.name for p in db_dir.glob("*.db")}

        # Само создание выполняет главное окно (оно покажет результат
        # и пересоздаст соединения с базой данных)
        self.main_window.create_new_database()

        after = {p.name for p in db_dir.glob("*.db")}
        if after - before:
            # Новая база появилась — шаг выполнен
            self.step1_status.setText("Готово — база данных создана.")
            self.btn_create_db.setEnabled(False)
        else:
            # Что-то пошло не так (оно уже показано окном главного окна)
            self.step1_status.setText("")