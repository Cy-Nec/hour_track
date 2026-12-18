import calendar
from collections import defaultdict
import shutil
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import sys
import os
import configparser
from datetime import date, datetime, timedelta

from settings.settings import update_root_path_with_db_file, get_current_db_filename, get_base_root_path

from PyQt6.QtWidgets import QApplication, QMainWindow, QDialog, QTreeWidgetItem, QMenu, QMessageBox, QListWidgetItem, QCompleter, QHeaderView, QTableWidget, QTableWidgetItem, QGroupBox, QFileDialog
from PyQt6.QtGui import QIcon, QPalette, QFontDatabase
from PyQt6 import QtWidgets, QtCore
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot, Qt, QTimer

from services.work_day_services import WorkDayDAO
from ui.mainWindow import Ui_MainWindow
from ui.newYearDialog import Ui_Dialog_NewYear
from ui.filterDialog import Ui_Dialog_Filter
from ui.printReportDialog import Ui_PrintReportDialog
from ui.about import Ui_about
from ui.reportDialog import Ui_Dialog_Report
from ui.groupDialog import Ui_Dialog_Group
from ui.YearEditDialog import Ui_Dialog_YearEdit
from ui.subjectDialog import Ui_Dialog_Subject
from calendar_helper import CalendarTableData, setup_calendar_tables_for_half

from services.group_services import GroupDAO
from services.curriculum_services import CurriculumDAO
from services.subject_services import SubjectDAO
from services.resource_path import resource_path


from windows.base.themed_window import ThemedWindow
from windows.base.theme_manager import ThemeManager
from windows.dialogs.filter import FilterDialog
from windows.dialogs.about import AboutWindow
from windows.dialogs.group import GroupDialog
from windows.dialogs.subject import SubjectDialog
from windows.dialogs.report import ReportDialog
from windows.dialogs.print_report import PrintReportDialog
from windows.dialogs.year_edit import YearEditDialog
from windows.dialogs.first_steps import FirstStepsDialog
from windows.dialogs.open_db import OpenDbDialog

# === MainWindow ===
class MainWindow(ThemedWindow):
    def __init__(self, theme_manager: ThemeManager):
        super().__init__(theme_manager)
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        
        current_db_filename = get_current_db_filename()
        print(f"MainWindow: Используется база данных: {current_db_filename}")
        
        self.work_day_dao = WorkDayDAO(db_filename=current_db_filename)
        self.curriculum_dao = CurriculumDAO(db_filename=current_db_filename)
        self.group_dao = GroupDAO(db_filename=current_db_filename)
        self.subject_dao = SubjectDAO(db_filename=current_db_filename)
        
        self.current_group_filter = set() 
        self.current_subject_filter = set() 
        
        self.table_date_mapping = {} 

        # Первое полугодие = Сент–Дек (4 месяца)
        self.first_half = [
            (9, "Сент"),
            (10, "Окт"),
            (11, "Нояб"),
            (12, "Декаб")
        ]
        # Второе полугодие = Янв–Июнь (6 месяцев)
        self.second_half = [
            (1, "Янв"),
            (2, "Фев"),
            (3, "Март"),
            (4, "Апр"),
            (5, "Май"),
            (6, "Июнь")
        ]
        
        self.first_half_year = date.today().year

        # Подключаем радиокнопки
        self.ui.rBtn_First.toggled.connect(self.on_half_changed)
        self.ui.rBtn_Second.toggled.connect(self.on_half_changed)

        # Инициализируем начальное состояние — "Первое" полугодие активно
        self.on_half_changed()
        QTimer.singleShot(0, self.update_table_sizes)

        self.ui.tabW_SlidesFirstHalf.currentChanged.connect(self.on_tab_changed)

        # Connection menu
        self.ui.night.triggered.connect(lambda: self.theme_manager.set_theme("night"))
        self.ui.campus.triggered.connect(lambda: self.theme_manager.set_theme("campus"))
        self.ui.light.triggered.connect(lambda: self.theme_manager.set_theme("light"))
        self.ui.dark.triggered.connect(lambda: self.theme_manager.set_theme("dark"))
        self.ui.blue.triggered.connect(lambda: self.theme_manager.set_theme("blue"))
        self.ui.about.triggered.connect(lambda: self.open_aboutWindow())
        self.ui.about_start.triggered.connect(lambda: self.open_about_start())
        self.ui.report.triggered.connect(lambda: self.open_print_report())
        self.ui.create_file.triggered.connect(lambda: self.open_create_file_dialog())
        self.ui.open_file.triggered.connect(lambda: self.open_file_menu())

        # Apply start theme
        self.on_theme_changed(self.theme_manager.get_theme())

        # Connect buttons
        if hasattr(self.ui, 'btn_NewYear'):
            self.ui.btn_NewYear.clicked.connect(self.open_new_year_dialog)
        if hasattr(self.ui, 'btn_Filt'):
            self.ui.btn_Filt.clicked.connect(self.open_filter_dialog)
        if hasattr(self.ui, 'btn_Report'):
            self.ui.btn_Report.clicked.connect(self.open_report_dialog)
        if hasattr(self.ui, 'btn_Group'):
            self.ui.btn_Group.clicked.connect(self.open_group_dialog)
        if hasattr(self.ui, 'btn_Subject'):
            self.ui.btn_Subject.clicked.connect(self.open_subject_dialog)
        if hasattr(self.ui, 'btn_Default'):
            self.ui.btn_Default.clicked.connect(self.on_reset_clicked)
        if hasattr(self.ui, 'btn_Search'):
            self.ui.btn_Search.clicked.connect(self.on_search_clicked)

        # Initialize table widgets - hide headers if needed
        self.initialize_table_widgets()
        
        # Подключаем обработчики сигналов для таблиц
        self.setup_table_connections()
        
        QTimer.singleShot(0, self.load_and_display_work_days)

    def initialize_table_widgets(self):
        """Initialize properties for all QTableWidget instances."""
        # Список всех виджетов вкладок и соответствующих table widgets
        tables_data = [
            (self.ui.tab_September, self.ui.tableV_hours_1),
            (self.ui.tab_October, self.ui.tableV_hours_4),
            (self.ui.tab_November, self.ui.tableV_hours_2),
            (self.ui.tab_December, self.ui.tableV_hours_3),
            (self.ui.tab_5, self.ui.tableV_hours_5),
            (self.ui.tab_6, self.ui.tableV_hours_6),
        ]

        for tab_widget, table_widget in tables_data:
            # Example: Hide headers if needed
            table_widget.verticalHeader().setVisible(False)
            # table_widget.horizontalHeader().setVisible(False) # Uncomment if you want to hide horizontal headers too

    @pyqtSlot(str)
    def on_theme_changed(self, theme: str):
        """Call when theme switched"""
        self.setStyleSheet(self.theme_manager.get_stylesheet())
        self.update_icons()

        QTimer.singleShot(0, self.update_table_sizes)
    
    def get_current_academic_year(self):
        """
        Определяет текущий учебный год.
        Учебный год начинается 1 сентября.
        Возвращает кортеж (год_начала, год_конца).
        """
        current_date = datetime.now().date()
        current_month = current_date.month
        current_year = current_date.year

        if current_month >= 9: # Сентябрь или позже -> начало нового учебного года
            start_year = current_year
            end_year = current_year + 1
        else: # До сентября -> всё ещё предыдущий учебный год
            start_year = current_year - 1
            end_year = current_year

        return start_year, end_year
    
    def close_all_connections(self):
        """
        Закрывает все соединения с базой данных.
        """
        # Закрываем соединения DAO
        if hasattr(self, 'work_day_dao') and self.work_day_dao is not None:
            try:
                self.work_day_dao._connection.close()
                print("Соединение WorkDayDAO закрыто.")
            except Exception as e:
                print(f"Ошибка при закрытии соединения WorkDayDAO: {e}")

        if hasattr(self, 'curriculum_dao') and self.curriculum_dao is not None:
            try:
                self.curriculum_dao._connection.close()
                print("Соединение CurriculumDAO закрыто.")
            except Exception as e:
                print(f"Ошибка при закрытии соединения CurriculumDAO: {e}")

        if hasattr(self, 'group_dao') and self.group_dao is not None:
            try:
                self.group_dao._connection.close()
                print("Соединение GroupDAO закрыто.")
            except Exception as e:
                print(f"Ошибка при закрытии соединения GroupDAO: {e}")
        
        if hasattr(self, 'subject_dao') and self.subject_dao is not None:
            try:
                self.subject_dao._connection.close()
                print("Соединение SubjectDAO закрыто.")
            except Exception as e:
                print(f"Ошибка при закрытии соединения SubjectDAO: {e}")


    def create_new_database(self):
        """
        Создаёт новую базу данных с уникальным именем и инициализирует её.
        Архивирует старую базу данных, если она существует.
        """
        print("Создание новой базы данных...")

        # 1. Определить текущий учебный год
        start_year, end_year = self.get_current_academic_year()
        academic_year_str = f"{start_year}-{end_year}"
        print(f"Определён учебный год: {academic_year_str}")

        # 2. Сформировать имя новой базы данных
        now = datetime.now()
        new_db_filename = now.strftime("%y-%m-%d_%H-%M") + f"_{academic_year_str}.db"
        print(f"Имя новой базы данных: {new_db_filename}")

        # 3. Определить пути
        # Используем get_base_root_path как базовую директорию проекта
        from settings.settings import get_base_root_path
        base_path = get_base_root_path() # Это Path объект
        db_dir = base_path / "db" 
        archive_dir = base_path / "archive" 
        base_script_path = db_dir / "base_script.sql"

        db_dir.mkdir(exist_ok=True)
        archive_dir.mkdir(exist_ok=True)

        # В собранном exe скрипт инициализации хранится внутри сборки
        # (_internal/db). Если его нет в папке db рядом с .exe — копируем туда.
        if not base_script_path.exists():
            bundled_script = resource_path(os.path.join('db', 'base_script.sql'))
            if os.path.exists(bundled_script):
                shutil.copy2(bundled_script, base_script_path)
                print(f"base_script.sql скопирован из сборки в: {base_script_path}")

        new_db_path = db_dir / new_db_filename 
        new_full_db_path_str = str(new_db_path) # Полный путь как строка

        # 4. Проверить существующую базу данных в папке db
        existing_db_path = None
        for p in db_dir.glob("*.db"):
            # Исключаем файл с именем, которое мы только что сгенерировали
            if p.name != new_db_filename:
                # Дополнительно можно проверить, является ли он текущим, используя get_current_db_filename
                # Это более надёжно, если вдруг в папке db лежат старые архивы
                if p.name == get_current_db_filename():
                     existing_db_path = p
                     break # Нашли текущий файл БД

        # 5. Архивировать существующую базу данных
        if existing_db_path:
            print(f"Найдена существующая база данных (текущая): {existing_db_path}")

            # Закрываем все соединения перед архивацией
            self.close_all_connections()

            # Сформировать имя для архива
            timestamp_for_archive = now.strftime("%Y%m%d_%H%M%S")
            archive_filename = f"archived_{existing_db_path.name}_{timestamp_for_archive}.db"
            archive_path = archive_dir / archive_filename

            try:
                shutil.move(str(existing_db_path), str(archive_path))
                print(f"Существующая база данных архивирована в: {archive_path}")
            except Exception as e:
                print(f"Ошибка при архивации базы данных: {e}")
                QMessageBox.critical(self, "Ошибка", f"Не удалось архивировать существующую базу данных: {e}")
                return
        else:
            print("Текущая база данных для архивации не найдена в папке 'db' или это default.db.")

        # 6. Создать новую базу данных и инициализировать её
        try:
            import sqlite3
            conn = sqlite3.connect(new_full_db_path_str)
            cursor = conn.cursor()

            with open(str(base_script_path), 'r', encoding='utf-8') as script_file:
                init_script = script_file.read()

            cursor.executescript(init_script)
            conn.commit()
            conn.close()

            print(f"Новая база данных создана и инициализирована: {new_full_db_path_str}")

            update_root_path_with_db_file(new_full_db_path_str)
            print(f"ROOT_PATH и имя БД обновлены через settings.")

            self.work_day_dao = WorkDayDAO(db_filename=new_db_filename)
            self.curriculum_dao = CurriculumDAO(db_filename=new_db_filename)
            self.group_dao = GroupDAO(db_filename=new_db_filename)
            self.subject_dao = SubjectDAO(db_filename=new_db_filename)

            print("DAO пересозданы с новой базой данных.")

            QMessageBox.information(self, "Успешно", f"Новая база данных для учебного года {academic_year_str} создана:\n{new_db_filename}\n\nСтарая база данных (если была) перемещена в папку 'archive'.")

            # Перезагружаем данные в интерфейсе, чтобы они отображались из новой БД
            QTimer.singleShot(0, self.load_and_display_work_days)

        except FileNotFoundError:
            print(f"Файл скрипта инициализации не найден: {base_script_path}")
            QMessageBox.critical(self, "Ошибка", f"Файл скрипта инициализации не найден: {base_script_path}")
        except sqlite3.Error as e:
            print(f"Ошибка SQLite при создании/инициализации базы данных: {e}")
            QMessageBox.critical(self, "Ошибка", f"Ошибка SQLite при создании базы данных: {e}")
        except Exception as e:
            print(f"Неизвестная ошибка при создании базы данных: {e}")
            QMessageBox.critical(self, "Ошибка", f"Неизвестная ошибка при создании базы данных: {e}")

    def open_create_file_dialog(self): # Обновляем метод, который подключен к btn_NewYear
        # Вызываем создание новой базы данных
        reply = QMessageBox.question(self, 'Подтверждение', 'Вы уверены, что хотите начать новый учебный год? Это приведёт к созданию новой базы данных и архивации старой (если она существует).',
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)

        if reply == QMessageBox.StandardButton.Yes:
            self.create_new_database()
    
    def load_and_display_work_days(self):
        """Загружает данные из БД и строит таблицы для текущего полугодия/семестра."""
        # print("Загрузка данных рабочих дней и учебных планов...")
        try:
            # Получить все записи из БД (для работы с ними)
            all_work_days = self.work_day_dao.get_all_work_days()

            # Определить текущий семестр на основе выбранного полугодия
            current_semester = 1 if self.ui.rBtn_First.isChecked() else 2

            # Получить все учебные планы для текущего семестра
            curriculums_for_semester = self.curriculum_dao.get_curriculums_by_semester(current_semester)
            
            if self.current_group_filter or self.current_subject_filter:
                filtered_curriculums = []
                for curriculum in curriculums_for_semester:
                    group_name = curriculum[3]
                    subject_name = curriculum[4]
                    # Проверяем, проходит ли запись фильтр
                    group_ok = not self.current_group_filter or group_name in self.current_group_filter
                    subject_ok = not self.current_subject_filter or subject_name in self.current_subject_filter
                    if group_ok and subject_ok:
                        filtered_curriculums.append(curriculum)
                curriculums_for_semester = filtered_curriculums
                print(f"После фильтрации осталось {len(curriculums_for_semester)} учебных планов.")

            # Создать маппинг между метками месяцев и виджетами таблиц
            is_first_half = self.ui.rBtn_First.isChecked()
            current_months_data = self.first_half if is_first_half else self.second_half
            current_year = self.first_half_year if is_first_half else self.first_half_year + 1

            month_label_to_table = self.get_month_label_to_table_map() # Используем метод, определенный ниже
            
            table_widgets_to_load = []
            for month_label in [label for num, label in current_months_data]:
                table_widget = month_label_to_table.get(month_label)
                if table_widget:
                    table_widget.blockSignals(True) # Блокируем сигналы
                    table_widgets_to_load.append(table_widget)

            # Для каждого месяца в текущем полугодии
            for month_num, month_label in current_months_data:
                table_widget = month_label_to_table.get(month_label)
                if not table_widget:
                    continue # Пропускаем, если таблица не найдена

                # Очистить таблицу перед заполнением
                table_widget.setRowCount(0)
                table_widget.setColumnCount(0)

                # Создаем объект данных для календаря
                calendar_data = CalendarTableData(current_year, month_num)
                # Сохраняем mapping дат для этой таблицы
                self.table_date_mapping[table_widget] = calendar_data.dates

                # Создать список дней месяца (для шапки) - только не-воскресенья
                day_list = [dt.strftime("%d") for dt in calendar_data.dates] # Берем из отфильтрованного списка

                # Установить заголовки столбцов: Группа, Предмет, Дни месяца (без воскресений)
                headers = ["Группа", "Предмет"] + day_list
                table_widget.setColumnCount(len(headers))
                table_widget.setHorizontalHeaderLabels(headers)

                # Заполнить строки данными из учебных планов
                for curriculum in curriculums_for_semester:
                    group_name = curriculum[3]  # group_name
                    subject_name = curriculum[4] # subject_name

                    # Добавить новую строку
                    row_position = table_widget.rowCount()
                    table_widget.insertRow(row_position)

                    item_group = QTableWidgetItem(group_name)
                    table_widget.setItem(row_position, 0, item_group)

                    item_subject = QTableWidgetItem(subject_name)
                    table_widget.setItem(row_position, 1, item_subject)
                    # print(f"  Добавляем строку для Группа='{group_name}', Предмет='{subject_name}' на позицию {row_position}")

                    for col_index, target_date in enumerate(calendar_data.dates, start=2): # Перебираем даты, а не строки
                        # Найти запись workDay для этой группы, предмета и даты
                        found_hours = None
                        for wd in all_work_days:
                            wd_date = datetime.strptime(wd[1], "%Y-%m-%d").date()
                            wd_subject = wd[2]
                            wd_group = wd[3]
                            wd_semester = wd[4]

                            if (wd_group == group_name and
                                wd_subject == subject_name and
                                wd_date == target_date and # Сравниваем с target_date из calendar_data.dates
                                wd_semester == current_semester):
                                found_hours = wd[5]
                                break

                        item_hours = QTableWidgetItem(str(found_hours) if found_hours is not None else "")
                        table_widget.setItem(row_position, col_index, item_hours)

                # После заполнения всех строк обновить размеры
                table_widget.resizeColumnsToContents()
                table_widget.resizeRowsToContents()
            
            for table_widget in table_widgets_to_load:
                table_widget.blockSignals(False) # Разблокируем сигналы

        except Exception as e:
            print(f"Ошибка при загрузке данных: {e}")
            return

        # После загрузки всех данных обновите размеры таблиц
        self.update_table_sizes()
        # print("Данные успешно загружены и отображены.")
        
    def add_record_to_table(self, table_widget, record):
        """Добавляет одну запись в указанную таблицу."""
        # record - это кортеж (id, date, subject_name, group_name, semester, hours)
        row_position = table_widget.rowCount()
        table_widget.insertRow(row_position)
        
        # Заполняем ячейки данными из кортежа
        for col_index, data in enumerate(record):
            item = QTableWidgetItem(str(data)) # Преобразуем всё к строке для простоты
            table_widget.setItem(row_position, col_index, item)

    def clear_all_tables(self):
        """Очищает все таблицы."""
        table_widgets = [
            self.ui.tableV_hours_1,
            self.ui.tableV_hours_4,
            self.ui.tableV_hours_2,
            self.ui.tableV_hours_3,
            self.ui.tableV_hours_5,
            self.ui.tableV_hours_6,
        ]
        for table_widget in table_widgets:
            table_widget.setRowCount(0)
        # print("Все таблицы очищены.")
        
    def get_half_year_date_range(self, is_first_half: bool = True):
        """
        Определяет диапазон дат для первого или второго полугодия текущего учебного года.
        
        Args:
            is_first_half: Если True, возвращает диапазон для первого полугодия (Сент-Дек),
                          иначе для второго полугодия (Янв-Июнь)
        
        Returns:
            tuple: (start_date, end_date) - кортеж с начальной и конечной датами полугодия
        """
        current_year = self.first_half_year
        
        if is_first_half:
            # Первое полугодие: сентябрь-декабрь текущего года
            start_month, start_label = self.first_half[0]
            end_month, end_label = self.first_half[-1]
            
            start_date = date(current_year, start_month, 1)
            # Последний день месяца
            _, last_day = calendar.monthrange(current_year, end_month)
            end_date = date(current_year, end_month, last_day)
        else:
            next_year = current_year + 1
            start_month, start_label = self.second_half[0]
            end_month, end_label = self.second_half[-1]
            
            start_date = date(next_year, start_month, 1)
            # Последний день месяца
            _, last_day = calendar.monthrange(next_year, end_month)
            end_date = date(next_year, end_month, last_day)
        
        return start_date, end_date

    def count_weekends_in_half_year(self, is_first_half: bool = True):
        """
        Подсчитывает количество выходных дней (воскресений) в указанном полугодии.
        
        Args:
            is_first_half: Если True, подсчитывает для первого полугодия,
                          иначе для второго полугодия
        
        Returns:
            int: Количество воскресений в указанном полугодии
        """
        start_date, end_date = self.get_half_year_date_range(is_first_half)
        
        weekend_count = 0
        current_date = start_date
        
        while current_date <= end_date:
            # weekday() возвращает 6 для воскресенья
            if current_date.weekday() == 6:
                weekend_count += 1
            current_date += timedelta(days=1)
        
        return weekend_count

    @pyqtSlot()
    def on_half_changed(self):
        """Общий обработчик изменения полугодия"""
        if self.ui.rBtn_First.isChecked():
            setup_calendar_tables_for_half(self.ui, year=self.first_half_year, months_data=self.first_half)
        elif self.ui.rBtn_Second.isChecked():
            # Для второго полугодия используем следующий год
            next_year = self.first_half_year + 1
            setup_calendar_tables_for_half(self.ui, year=next_year, months_data=self.second_half)

        self.update_table_sizes()
        self.ui.line_Search.clear()
        
        QTimer.singleShot(0, self.load_and_display_work_days)

    def on_tab_changed(self, index):
        """Вызывается при переключении вкладки"""
        # Обновляем размеры только для текущей вкладки
        current_tab = self.ui.tabW_SlidesFirstHalf.currentWidget()
        # Find the specific table widget for the current tab
        table_widget = self.get_table_widget_for_tab(current_tab)
        if table_widget:
            table_widget.resizeColumnsToContents()
            table_widget.resizeRowsToContents()
            table_widget.updateGeometry()
        
        QTimer.singleShot(0, self.load_and_display_work_days)

    def get_table_widget_for_tab(self, tab):
        """Helper function to get the table widget for a given tab."""
        # Map tabs to their corresponding table widgets based on the UI setup
        tab_to_table = {
            self.ui.tab_September: self.ui.tableV_hours_1,
            self.ui.tab_October: self.ui.tableV_hours_4,
            self.ui.tab_November: self.ui.tableV_hours_2,
            self.ui.tab_December: self.ui.tableV_hours_3,
            self.ui.tab_5: self.ui.tableV_hours_5,
            self.ui.tab_6: self.ui.tableV_hours_6,
        }
        return tab_to_table.get(tab)
    
    def on_search_clicked(self):
        """Обработчик нажатия кнопки поиска."""
        search_text = self.ui.line_Search.text().strip().lower() 
        print(f"Поиск по запросу: '{search_text}'")
        self.apply_search_filter(search_text)
    
    def get_month_label_to_table_map(self):
        """Возвращает словарь соответствия меток месяцев виджетам таблиц."""
        is_first_half = self.ui.rBtn_First.isChecked()
        if is_first_half:
            return {
                "Сент": self.ui.tableV_hours_1,
                "Окт": self.ui.tableV_hours_4,
                "Нояб": self.ui.tableV_hours_2,
                "Декаб": self.ui.tableV_hours_3,
            }
        else: # Второе полугодие
            return {
                "Янв": self.ui.tableV_hours_1,
                "Фев": self.ui.tableV_hours_4,
                "Март": self.ui.tableV_hours_2,
                "Апр": self.ui.tableV_hours_3,
                "Май": self.ui.tableV_hours_5,
                "Июнь": self.ui.tableV_hours_6,
            }

    def update_table_sizes(self):
        """Обновляет размеры всех QTableWidget в виджетах вкладок"""
        # Список всех table widgets
        table_widgets = [
            self.ui.tableV_hours_1,
            self.ui.tableV_hours_4,
            self.ui.tableV_hours_2,
            self.ui.tableV_hours_3,
            self.ui.tableV_hours_5,
            self.ui.tableV_hours_6,
        ]

        for table_widget in table_widgets:
            table_widget.resizeColumnsToContents()
            table_widget.resizeRowsToContents()
            table_widget.updateGeometry()
            
    def apply_search_filter(self, search_text: str):
        """
        Применяет фильтр поиска к строкам таблиц.
        Скрывает строки, не содержащие search_text.
        """
        # Получаем список таблиц для текущего полугодия (аналогично load_and_display_work_days)
        is_first_half = self.ui.rBtn_First.isChecked()
        current_months_data = self.first_half if is_first_half else self.second_half
        # current_year = self.first_half_year if is_first_half else self.first_half_year + 1 # Не нужен тут

        month_label_to_table = self.get_month_label_to_table_map()

        # Проходим по всем таблицам, соответствующим текущему полугодию
        for month_label in [label for num, label in current_months_data]:
            table_widget = month_label_to_table.get(month_label)
            if not table_widget:
                continue

            # Проходим по всем строкам в таблице
            for row in range(table_widget.rowCount()):
                # Получаем данные из первых двух столбцов (Группа, Предмет)
                item_group = table_widget.item(row, 0)
                item_subject = table_widget.item(row, 1)

                group_text = item_group.text().lower() if item_group else ""
                subject_text = item_subject.text().lower() if item_subject else ""

                # Поиск по группе или предмету
                if search_text in group_text or search_text in subject_text:
                    table_widget.showRow(row) # Показываем строку, если совпадение найдено
                    continue # Переходим к следующей строке

                # Поиск по часам (данные в столбцах с 2 и далее)
                found_in_hours = False
                for col in range(2, table_widget.columnCount()):
                    item_hours = table_widget.item(row, col)
                    if item_hours:
                        hours_text = item_hours.text().lower()
                        if search_text in hours_text:
                             found_in_hours = True
                             break # Нашли совпадение в одном из столбцов часов, выходим из цикла по столбцам

                if found_in_hours:
                    table_widget.showRow(row) # Показываем строку, если совпадение найдено в часах
                else:
                    table_widget.hideRow(row) # Скрываем строку, если совпадений не найдено

        self.update_table_sizes()
            
    def setup_table_connections(self):
        """Подключает сигнал cellChanged ко всем таблицам."""
        table_widgets = [
            self.ui.tableV_hours_1,
            self.ui.tableV_hours_4,
            self.ui.tableV_hours_2,
            self.ui.tableV_hours_3,
            self.ui.tableV_hours_5,
            self.ui.tableV_hours_6,
        ]

        for table_widget in table_widgets:
            # Подключаем сигнал к общему обработчику
            table_widget.cellChanged.connect(self.on_cell_changed)
    
    def on_cell_changed(self, row, col):
        """Обработчик изменения ячейки в любой таблице."""
        sender = self.sender() # Получаем QTableWidget, который вызвал сигнал

        if not isinstance(sender, QTableWidget):
            # print(f"on_cell_changed вызван не для QTableWidget, а для {type(sender)}. Игнорируем.")
            return

        if col < 2:
            return

        # Получаем текст из ячейки
        item = sender.item(row, col)
        if item is None:
            new_text = ""
        else:
            new_text = item.text().strip()

        # Получаем список дат для текущей таблицы
        if sender not in self.table_date_mapping:
            # print("Ошибка: Не найдены даты для таблицы.")
            self.show_error_message("Произошла ошибка при обработке данных.")
            return

        filtered_dates = self.table_date_mapping[sender]
        date_index = col - 2
        if date_index < 0 or date_index >= len(filtered_dates):
            #  print(f"Ошибка: Индекс столбца {col} вне диапазона отфильтрованных дат.")
             self.show_error_message("Произошла ошибка при обработке данных.")
             return

        target_date = filtered_dates[date_index]

        # Определяем семестр
        is_first_half = self.ui.rBtn_First.isChecked()
        current_semester = 1 if is_first_half else 2

        # Получаем группу и предмет из строки
        item_group = sender.item(row, 0)
        item_subject = sender.item(row, 1)

        # Проверяем, существуют ли ячейки и содержат ли они непустой текст
        if item_group is None or item_subject is None:
            return

        group_name = item_group.text().strip()
        subject_name = item_subject.text().strip()

        if not group_name or not subject_name:
            return

        # Валидация числового значения
        if new_text == "":
            try:
                existing_records = self.work_day_dao.get_work_days_by_date(target_date)
                for record in existing_records:
                    if record[3] == group_name and record[2] == subject_name and record[4] == current_semester:
                        self.work_day_dao.delete_work_day(record[0])
                        break
            except Exception as e:
                self.show_error_message(f"Ошибка при удалении данных: {e}")
            return # Завершаем обработку, если значение пустое

        try:
            hours_float = float(new_text) # Позволим вводить дробные числа
            if hours_float < 0:
                raise ValueError("Часы не могут быть отрицательными.")
        except ValueError:
            # Значение не является числом или отрицательное
            item.setText("") 
            self.show_error_message("Значение должно быть числом (часы).")
            return
        
        try:
            # Проверим, существует ли уже запись для этой даты, группы, предмета и семестра
            existing_records = self.work_day_dao.get_work_days_by_date(target_date)
            found_existing = False
            for record in existing_records:
                if record[3] == group_name and record[2] == subject_name and record[4] == current_semester:
                    # Обновляем существующую запись
                    updated_record = self.work_day_dao.update_work_day(
                        record[0], # id
                        date=target_date.isoformat(),
                        subject_name=subject_name,
                        group_name=group_name,
                        semester=current_semester,
                        hours=hours_float
                    )
                    if updated_record:
                        print(f"Обновлена запись: {updated_record}")
                    else:
                        print(f"Не удалось обновить запись с id {record[0]}")
                    found_existing = True
                    break

            if not found_existing:
                # Вставляем новую запись
                new_record = self.work_day_dao.create_work_day(
                    date=target_date.isoformat(),
                    subject_name=subject_name,
                    group_name=group_name,
                    semester=current_semester,
                    hours=hours_float
                )
                if new_record:
                    print(f"Создана новая запись: {new_record}")
                else:
                    print("Не удалось создать новую запись.")
        except Exception as e:
            print(f"Ошибка при обновлении/вставке записи в БД: {e}")
            self.show_error_message(f"Ошибка при сохранении данных: {e}")

    def show_error_message(self, message):
        """Показывает окно с сообщением об ошибке."""
        msg_box = QMessageBox()
        msg_box.setIcon(QMessageBox.Icon.Critical) # Иконка ошибки
        msg_box.setWindowTitle("Ошибка")
        msg_box.setText(message)
        msg_box.exec() # Показать модально

    def on_reset_clicked(self):
        """Handler for the 'Сброс' button."""
        # Сброс фильтров по группам и предметам
        self.current_group_filter = set()
        self.current_subject_filter = set()

        # Сброс строки поиска
        self.ui.line_Search.clear()

        # Сброс фильтра поиска (скрытые строки)
        self.ui.line_Search.clear()

        self.on_half_changed()

    def update_icons(self):
        """Update icons when theme switched"""
        if hasattr(self.ui, 'btn_Search'):
            self.ui.btn_Search.setIcon(QIcon(self.theme_manager.get_icon_path("search")))
        if hasattr(self.ui, 'btn_Filt'):
            self.ui.btn_Filt.setIcon(QIcon(self.theme_manager.get_icon_path("filter")))
        if hasattr(self.ui, 'btn_Report'):
            self.ui.btn_Report.setIcon(QIcon(self.theme_manager.get_icon_path("report")))
        if hasattr(self.ui, 'btn_NewYear'):
            self.ui.btn_NewYear.setIcon(QIcon(self.theme_manager.get_icon_path("new_year")))
        if hasattr(self.ui, 'btn_Default'):
            self.ui.btn_Default.setIcon(QIcon(self.theme_manager.get_icon_path("refresh")))
        if hasattr(self.ui, 'btn_Group'):
            self.ui.btn_Group.setIcon(QIcon(self.theme_manager.get_icon_path("group")))
        if hasattr(self.ui, 'btn_Subject'):
            self.ui.btn_Subject.setIcon(QIcon(self.theme_manager.get_icon_path("subject")))

    def open_filter_dialog(self):
        dialog = FilterDialog(
            self.theme_manager,
            self.curriculum_dao,
            initial_selected_groups=self.current_group_filter, # Передаем текущие фильтры
            initial_selected_subjects=self.current_subject_filter
        )
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            # Сохраняем новые фильтры
            self.current_group_filter = dialog.selected_groups.copy()
            self.current_subject_filter = dialog.selected_subjects.copy()
            print(f"Фильтры обновлены в MainWindow: Группы={self.current_group_filter}, Предметы={self.current_subject_filter}")
            # Перезагружаем данные с учетом фильтров
            QTimer.singleShot(0, self.load_and_display_work_days)
        # Если пользователь нажал "Отменить", фильтры остаются неизменными
        
    def get_report_data(self):
        """
        Подготавливает данные для отчёта: (group_name, subject_name, total_hour_plan, sum_of_hours_done).
        Учитывает текущие фильтры по группам и предметам.
        """
        # Определить текущий семестр
        current_semester = 1 if self.ui.rBtn_First.isChecked() else 2

        # Получить все учебные планы для текущего семестра
        curriculums_for_semester = self.curriculum_dao.get_curriculums_by_semester(current_semester)

        # Фильтруем учебные планы по текущим фильтрам
        if self.current_group_filter or self.current_subject_filter:
            filtered_curriculums = []
            for curriculum in curriculums_for_semester:
                group_name = curriculum[3]
                subject_name = curriculum[4]
                group_ok = not self.current_group_filter or group_name in self.current_group_filter
                subject_ok = not self.current_subject_filter or subject_name in self.current_subject_filter
                if group_ok and subject_ok:
                    filtered_curriculums.append(curriculum)
            curriculums_for_semester = filtered_curriculums

        all_work_days = self.work_day_dao.get_all_work_days()

        # Подготовить итоговый список
        report_data = []

        for curriculum in curriculums_for_semester:
            # curriculum - это (id, semester, total_hour, group_name, subject_name)
            curriculum_id = curriculum[0]
            semester = curriculum[1]
            total_hour = curriculum[2]
            group_name = curriculum[3]
            subject_name = curriculum[4]

            # Суммируем часы для этой группы и предмета в этом семестре
            sum_of_hours = 0
            for work_day in all_work_days:
                # work_day - это (id, date_str, subject_name, group_name, semester, hours)
                wd_subject = work_day[2]
                wd_group = work_day[3]
                wd_semester = work_day[4]
                wd_hours = work_day[5]

                if (wd_group == group_name and wd_subject == subject_name and
                    wd_semester == current_semester):
                    sum_of_hours += wd_hours

            report_data.append((group_name, subject_name, total_hour, sum_of_hours))

        return report_data

    def open_report_dialog(self):
        report_data = self.get_report_data()

        dialog = ReportDialog(self.theme_manager, report_data)
        dialog.exec()

    def open_aboutWindow(self):
        dialog = AboutWindow(self.theme_manager)
        dialog.exec()

    def open_about_start(self):
        # Окно «Начало работы» — первые шаги для нового пользователя.
        # Передаём self, чтобы кнопка «Создать базу данных» могла
        # вызвать метод create_new_database() этого окна.
        dialog = FirstStepsDialog(self.theme_manager, self)
        dialog.exec()

    def open_file_menu(self):
        # Меню «Открыть» — открывает старую версию базы данных.
        dialog = OpenDbDialog(self.theme_manager)
        dialog.exec()
        selected_path = dialog.get_selected_db_path()
        if selected_path is None:
            return
        # Пользователь выбрал, запоминать ли выбор базы между сессиями
        keep = dialog.get_keep_between_sessions()
        self.open_database(selected_path, keep_between_sessions=keep)

    def open_database(self, db_path, keep_between_sessions=True):
        """Переключает программу на выбранную базу данных.

        Если база лежит вне папки 'db' (например, в 'archive'),
        сначала копируем её в 'db', чтобы остальная программа
        продолжала работать с папкой 'db'.

        keep_between_sessions=False — выбор действует только до перезапуска:
        при следующем запуске программа выберет базу сама (самую свежую).
        """
        from pathlib import Path

        db_path = Path(db_path)
        db_dir = get_base_root_path() / "db"
        db_dir.mkdir(exist_ok=True)

        # База вне папки 'db' — копируем её туда
        target_path = db_path
        if db_path.parent.name != "db":
            target_path = db_dir / db_path.name
            if target_path.exists():
                # Если файл с таким именем уже есть — добавляем дату к копии
                stamp = datetime.now().strftime("%y%m%d_%H%M%S")
                target_path = db_dir / f"{db_path.stem}_{stamp}{db_path.suffix}"
            try:
                shutil.copy2(str(db_path), str(target_path))
            except Exception as e:
                print(f"Ошибка при копировании базы данных: {e}")
                QMessageBox.critical(self, "Ошибка", f"Не удалось скопировать базу данных:\n{e}")
                return

        # Закрываем соединение с текущей базой данных
        self.close_all_connections()

        # Указываем программе на новую базу данных (с учётом режима сохранения выбора)
        update_root_path_with_db_file(str(target_path), keep_between_sessions=keep_between_sessions)
        new_db_filename = target_path.name

        # Пересоздаём DAO уже для новой базы данных
        self.work_day_dao = WorkDayDAO(db_filename=new_db_filename)
        self.curriculum_dao = CurriculumDAO(db_filename=new_db_filename)
        self.group_dao = GroupDAO(db_filename=new_db_filename)
        self.subject_dao = SubjectDAO(db_filename=new_db_filename)

        QMessageBox.information(self, "Успешно", f"База данных открыта:\n{new_db_filename}")
        # Перезагружаем таблицу из новой базы данных
        QTimer.singleShot(0, self.load_and_display_work_days)

    def open_group_dialog(self):
        dialog = GroupDialog(self.theme_manager, self.group_dao)
        dialog.exec()
        # Обновляем главное окно после закрытия диалога (группы могли измениться)
        QTimer.singleShot(0, self.load_and_display_work_days)

    def open_subject_dialog(self):
        dialog = SubjectDialog(self.theme_manager, self.subject_dao) 
        dialog.exec()
        # Обновляем главное окно после закрытия диалога (предметы могли измениться)
        QTimer.singleShot(0, self.load_and_display_work_days)
        
    def open_print_report(self):
        dialog = PrintReportDialog(self.theme_manager)
        dialog.exec()
        
    def open_new_year_dialog(self):
        dialog = YearEditDialog(self.theme_manager, self.group_dao, self.subject_dao, self.curriculum_dao) 
        dialog.exec()
        # Обновляем главное окно после закрытия диалога (учебный год и планы могли измениться)
        QTimer.singleShot(0, self.load_and_display_work_days)
        

