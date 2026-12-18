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

class ReportDialog(ThemedDialog):
    def __init__(self, theme_manager: ThemeManager, report_data: list):
        super().__init__(theme_manager)
        self.ui = Ui_Dialog_Report()
        self.ui.setupUi(self)

        # Apply start theme
        self.on_theme_changed(self.theme_manager.get_theme())

        # Подключаем кнопку закрытия
        self.ui.btn_close.clicked.connect(self.close)

        # Заполняем таблицу данными
        self.populate_report_table(report_data)

    def populate_report_table(self, report_data):
        """Заполняет таблицу отчёта данными."""
        self.ui.treeW_report.setRowCount(len(report_data))
        self.ui.treeW_report.setColumnCount(4)

        for row_index, (group_name, subject_name, total_hour, sum_of_hours) in enumerate(report_data):
            # Группа
            item_group = QTableWidgetItem(group_name)
            item_group.setFlags(item_group.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
            self.ui.treeW_report.setItem(row_index, 0, item_group)

            # Дисциплина
            item_subject = QTableWidgetItem(subject_name)
            item_subject.setFlags(item_subject.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
            self.ui.treeW_report.setItem(row_index, 1, item_subject)

            # Проведено ч. (сумма)
            item_hours_done = QTableWidgetItem(str(sum_of_hours))
            item_hours_done.setFlags(item_hours_done.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
            self.ui.treeW_report.setItem(row_index, 2, item_hours_done)

            # Остаток ч. (план - проведено)
            remaining_hours = total_hour - sum_of_hours
            item_hours_remaining = QTableWidgetItem(str(remaining_hours))
            item_hours_remaining.setFlags(item_hours_remaining.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
            self.ui.treeW_report.setItem(row_index, 3, item_hours_remaining)

        table_widget = self.ui.treeW_report
        header = table_widget.horizontalHeader()

        # Устанавливаем стратегию изменения размера для каждого столбца
        for i in range(4):
            header.setSectionResizeMode(i, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)

        table_widget.updateGeometry()

        fm = header.fontMetrics() # Используем fontMetrics заголовка

        for i in range(4):
            header_item = table_widget.horizontalHeaderItem(i)
            if header_item:
                # Текст заголовка
                header_text = header_item.text()
                # Измеряем ширину текста заголовка
                header_text_width = fm.horizontalAdvance(header_text)

                min_width = header_text_width + 10 # Добавляем небольшой отступ

                header.setMinimumSectionSize(min_width)
                current_size = header.sectionSize(i)
                if current_size < min_width:
                    header.resizeSection(i, min_width) # Устанавливаем размер, если он меньше минимума

        # Обновляем геометрию ещё раз после установки минимальных размеров
        table_widget.updateGeometry()


