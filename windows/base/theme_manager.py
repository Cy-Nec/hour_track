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
from services.resource_path import resource_path, data_path



# === ThemeManager ===
class ThemeManager(QObject):
    theme_changed = pyqtSignal(str)  # theme switch signal

    def __init__(self):
        super().__init__()

        self.custom_font_path = resource_path(r"resources\fonts\CascadiaCode\CascadiaCode-VariableFont_wght.ttf")
        self.font_family = None

        # Загрузка шрифта
        if self.custom_font_path and os.path.exists(self.custom_font_path):
            font_id = QFontDatabase.addApplicationFont(self.custom_font_path)
            if font_id == -1:
                print("Не удалось загрузить шрифт через QFontDatabase")
            else:
                font_families = QFontDatabase.applicationFontFamilies(font_id)
                if font_families:
                    self.font_family = font_families[0]
                    print(f"Шрифт успешно загружен: {self.font_family}")
                else:
                    print("Не удалось получить имя шрифта из загруженного файла.")
        else:
            print("Путь к шрифту некорректен или файл не существует")

        config_path = data_path('settings/config.ini')
        
        # Создание объекта чтения конфига
        config = configparser.ConfigParser()
        read_config = config.read(config_path)

        if not read_config:
            self.create_config()

        # get and set start theme
        self.current_theme = config['theme']['current_theme']

    def set_theme(self, theme: str):
        if theme not in ("light", "dark", "blue", "night", "campus"):
            return
        self.current_theme = theme
        self.theme_changed.emit(theme)
        config = configparser.ConfigParser()
        config_path = data_path('settings/config.ini')
        config.read(config_path)
        config['theme']['current_theme'] = theme
        with open(config_path, 'w', encoding='utf-8') as configfile:
            config.write(configfile)

    def get_theme(self) -> str:
        return self.current_theme

    def get_icon_path(self, name: str) -> str:
        """Return path to icon"""
        return resource_path(os.path.join("resources", "icons", self.current_theme, f"{name}.svg"))

    def get_stylesheet(self) -> str:
        """Load QSS theme file"""
        path = resource_path(os.path.join("themes", f"{self.current_theme}.qss"))
        try:
            with open(resource_path(path), "r", encoding="utf-8") as f:
                stylesheet = f.read()

            # Добавляем шрифт в начало, если он загружен
            if self.font_family:
                font_style = f"* {{ font-family: \"{self.font_family}\"; }}\n\n"
                stylesheet = font_style + stylesheet

            return stylesheet
        except FileNotFoundError:
            print(f"Theme file not found: {path}")
            return ""

    def create_config(self):
        """Create config file"""
        config = configparser.ConfigParser()

        # Определение структуры конфига
        config['theme'] = {
            'current_theme': 'blue'
        }

        config_path = data_path('settings/config.ini')
        # Создание конфига
        with open(config_path, 'w', encoding='utf-8') as configfile:
            config.write(configfile)


