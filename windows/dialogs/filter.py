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

from settings.settings import update_root_path_with_db_file, get_current_db_filename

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


from windows.base.themed_dialog import ThemedDialog
from windows.base.theme_manager import ThemeManager

# === FilterDialog ===
class FilterDialog(ThemedDialog):
    def __init__(self, theme_manager: ThemeManager, curriculum_dao, initial_selected_groups=None, initial_selected_subjects=None):
        super().__init__(theme_manager)
        self.ui = Ui_Dialog_Filter()
        self.ui.setupUi(self)

        # Сохраняем DAO для получения данных
        self.curriculum_dao = curriculum_dao

        # Сохраняем изначально выбранные значения для восстановления
        self.initial_selected_groups = initial_selected_groups or set()
        self.initial_selected_subjects = initial_selected_subjects or set()

        # Атрибуты для хранения выбранных значений при закрытии
        self.selected_groups = set()
        self.selected_subjects = set()

        # Подключаем кнопки
        self.ui.btn_Cancel.clicked.connect(self.reject)
        self.ui.btn_Accept.clicked.connect(self.on_accept_clicked)

        # Apply start theme
        self.on_theme_changed(self.theme_manager.get_theme())

        # Загружаем данные и восстанавливаем выбор
        self.load_filter_data()
        self.restore_selection()

    def load_filter_data(self):
        """Загружает все уникальные группы и предметы в списки."""
        try:
            all_curriculums = self.curriculum_dao.get_all_curriculums()

            groups = set()
            subjects = set()
            for curriculum in all_curriculums:
                groups.add(curriculum[3]) # group_name
                subjects.add(curriculum[4]) # subject_name

            sorted_groups = sorted(list(groups))
            sorted_subjects = sorted(list(subjects))

            # Заполняем списки
            self.ui.listW_groups.clear()
            for group_name in sorted_groups:
                item = QListWidgetItem(group_name)
                # item.setCheckState(QtCore.Qt.CheckState.Unchecked) # Больше не нужно
                self.ui.listW_groups.addItem(item)

            self.ui.listW_groups_2.clear()
            for subject_name in sorted_subjects:
                item = QListWidgetItem(subject_name)
                # item.setCheckState(QtCore.Qt.CheckState.Unchecked) # Больше не нужно
                self.ui.listW_groups_2.addItem(item)

        except Exception as e:
            print(f"Ошибка при загрузке данных для фильтра: {e}")

    def restore_selection(self):
        """Восстанавливает выбранные элементы в списках."""
        # Выбираем элементы в списке групп
        for i in range(self.ui.listW_groups.count()):
            item = self.ui.listW_groups.item(i)
            if item.text() in self.initial_selected_groups:
                item.setSelected(True)

        # Выбираем элементы в списке предметов
        for i in range(self.ui.listW_groups_2.count()):
            item = self.ui.listW_groups_2.item(i)
            if item.text() in self.initial_selected_subjects:
                item.setSelected(True)

    def on_accept_clicked(self):
        """Обработчик нажатия кнопки 'Фильтровать'."""
        # Собираем выбранные элементы
        self.selected_groups = {item.text() for item in self.ui.listW_groups.selectedItems()}
        self.selected_subjects = {item.text() for item in self.ui.listW_groups_2.selectedItems()}

        print(f"Выбраны группы: {self.selected_groups}")
        print(f"Выбраны предметы: {self.selected_subjects}")

        self.accept()


