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

class SubjectDialog(ThemedDialog):
    def __init__(self, theme_manager, subject_dao):
        super().__init__(theme_manager)
        self.ui = Ui_Dialog_Subject()
        self.ui.setupUi(self)

        self.subject_service = subject_dao

        self.on_theme_changed(self.theme_manager.get_theme())
        self.update_icons()

        self.load_subjects()

        # Подключение сигналов
        self.ui.listWidget_Subjects.itemSelectionChanged.connect(self.on_subject_selected)
        self.ui.comboBox_Subjects.currentTextChanged.connect(self.on_combo_text_changed)

        self.ui.btn_AddLine.clicked.connect(self.add_empty_row)
        self.ui.btn_RemoveLine.clicked.connect(self.remove_empty_row)

        self.ui.listWidget_Subjects.itemChanged.connect(self.on_list_item_changed)

        self.ui.btn_Update.clicked.connect(self.update_subject)
        self.ui.btn_Delete.clicked.connect(self.delete_subject)
        self.ui.btn_Accept.clicked.connect(self.accept_and_sync)
        self.ui.btn_Cancel.clicked.connect(self.close)
    
    def update_icons(self):
        """Update icons when theme switched"""
        if hasattr(self.ui, 'btn_RemoveLine'):
            self.ui.btn_RemoveLine.setIcon(QIcon(self.theme_manager.get_icon_path("remove")))
        if hasattr(self.ui, 'btn_AddLine'):
            self.ui.btn_AddLine.setIcon(QIcon(self.theme_manager.get_icon_path("add")))
        if hasattr(self.ui, 'btn_Delete'):
            self.ui.btn_Delete.setIcon(QIcon(self.theme_manager.get_icon_path('delete')))
        if hasattr(self.ui, 'btn_Update'):
            self.ui.btn_Update.setIcon(QIcon(self.theme_manager.get_icon_path('refresh')))
    
    def accept_and_sync(self):
        """
        Синхронизирует список групп в QListWidget с базой данных
        Удаляет из БД группы, отсутствующие в списке, и добавляет в БД группы, отсутствующие в БД
        """
        errors_occurred = False
        error_messages = []
        
        list_widget_names = set()
        for i in range(self.ui.listWidget_Subjects.count()):
            item = self.ui.listWidget_Subjects.item(i)
            name = item.text().strip()
            if name: 
                list_widget_names.add(name.lower()) 

        try:
            db_subjects_raw = self.subject_service.get_all_subjects()
            db_names = set()
            for subject_tuple in db_subjects_raw:
                db_name = subject_tuple[0]
                db_names.add(db_name.lower()) 
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось получить список дисциплин из базы данных: {e}")
            return

        print(f"[DEBUG] Список из UI (lower): {list_widget_names}")
        print(f"[DEBUG] Список из БД (lower): {db_names}")

        names_to_delete = db_names - list_widget_names
        names_to_add = list_widget_names - db_names

        for name_lower in names_to_delete:
            original_name_for_deletion = None
            for subject_tuple in db_subjects_raw:
                if subject_tuple[0].lower() == name_lower: 
                    original_name_for_deletion = subject_tuple[0] 
                    break

            if original_name_for_deletion:
                result = self.subject_service.delete_subject(original_name_for_deletion)
                if result is None:
                    error_msg = f"Не удалось удалить дисциплину '{original_name_for_deletion}' из базы данных."
                    print(f"Ошибка: {error_msg}")
                    error_messages.append(error_msg)
                    errors_occurred = True
                else:
                    print(f"Дисциплина '{original_name_for_deletion}' успешно удалена из БД.")

        for name_lower in names_to_add:
            original_name_for_addition = None
            for i in range(self.ui.listWidget_Subjects.count()):
                item = self.ui.listWidget_Subjects.item(i)
                if item.text().strip().lower() == name_lower:
                    original_name_for_addition = item.text().strip()
                    break

            if original_name_for_addition:
                result = self.subject_service.create_subject(original_name_for_addition)
                if result is None:
                    error_msg = f"Не удалось создать дисциплину '{original_name_for_addition}' в базе данных."
                    print(f"Ошибка: {error_msg}")
                    error_messages.append(error_msg)
                    errors_occurred = True
                else:
                    print(f"Дисциплина '{original_name_for_addition}' успешно добавлена в БД.")

        if errors_occurred:
            error_details = "\n".join(error_messages)
            QMessageBox.warning(self, "Часть данных не синхронизирована", f"Произошли ошибки при синхронизации:\n{error_details}\n\n.")
        else:
            QMessageBox.information(self, "Успешно", f"Список дисциплин синхронизирован с базой данных.\nУдалено: {len(names_to_delete)}, добавлено: {len(names_to_add)}.")
            self.accept()

    def count_empty_items(self):
        """
        Вспомогательный метод для подсчёта пустых элементов в QListWidget
        """
        count = 0
        for i in range(self.ui.listWidget_Subjects.count()):
            if not self.ui.listWidget_Subjects.item(i).text().strip():
                count += 1
        return count

    def delete_subject(self):
        """
        Удаляет выбранную дисциплину из QListWidget и QComboBox
        Использует текущий текст QComboBox как имя удаляемой группы
        """
        name_to_delete = self.ui.comboBox_Subjects.currentText().strip()

        if not name_to_delete:
            QMessageBox.warning(self, "Ошибка", "Не выбрана дисциплина для удаления.")
            return

        list_count = self.ui.listWidget_Subjects.count()
        item_found_in_list = False
        for i in range(list_count - 1, -1, -1): 
            list_item = self.ui.listWidget_Subjects.item(i)
            if list_item.text().strip().lower() == name_to_delete.lower():
                self.ui.listWidget_Subjects.takeItem(i) 
                item_found_in_list = True
                break 

        combo_index_to_delete = self.ui.comboBox_Subjects.findText(name_to_delete, Qt.MatchFlag.MatchExactly)
        if combo_index_to_delete >= 0:
            self.ui.comboBox_Subjects.removeItem(combo_index_to_delete)

        self.update_completer()

    def update_subject(self):
        """
        Обновляет имя дисциплины в QListWidget и QComboBox.
        Использует текущий текст QComboBox как старое имя и текст QLineEdit как новое имя.
        """
        old_name = self.ui.comboBox_Subjects.currentText().strip()

        if not old_name:
            QMessageBox.warning(self, "Ошибка", "Не выбрана дисциплина для обновления.")
            return

        new_name = self.ui.lineEdit_Subjects.text().strip()

        if not new_name:
            QMessageBox.warning(self, "Ошибка", "Новое имя дисциплины не может быть пустым.")
            return

        if new_name.lower() == old_name.lower():
            QMessageBox.information(self, "Информация", "Новое имя совпадает со старым.")
            return

        list_count = self.ui.listWidget_Subjects.count()
        for i in range(list_count):
            list_item = self.ui.listWidget_Subjects.item(i)
            list_text = list_item.text().strip()
            if list_text.lower() == new_name.lower() and list_text.lower() != old_name.lower():
                QMessageBox.warning(self, "Ошибка", f"Дисциплина '{new_name}' уже существует в списке (регистр не учитывается).")
                return

        combo_count = self.ui.comboBox_Subjects.count()
        for i in range(combo_count):
            combo_text = self.ui.comboBox_Subjects.itemText(i).strip()
            if combo_text.lower() == new_name.lower() and combo_text.lower() != old_name.lower():
                QMessageBox.warning(self, "Ошибка", f"Дисциплина '{new_name}' уже существует в списке выбора (регистр не учитывается).")
                return

        for i in range(list_count):
            list_item = self.ui.listWidget_Subjects.item(i)
            if list_item.text().strip().lower() == old_name.lower():
                list_item.setText(new_name)
                break 

        combo_index_to_update = self.ui.comboBox_Subjects.findText(old_name, Qt.MatchFlag.MatchExactly)
        if combo_index_to_update >= 0:
            self.ui.comboBox_Subjects.removeItem(combo_index_to_update)
            self.ui.comboBox_Subjects.insertItem(combo_index_to_update, new_name)
            
            self.ui.comboBox_Subjects.setCurrentIndex(combo_index_to_update)

        self.update_completer()
    
    def on_combo_text_changed(self, current_text):
        index_in_combo = self.ui.comboBox_Subjects.findText(current_text, Qt.MatchFlag.MatchExactly)

        if index_in_combo >= 0: 
            self.ui.lineEdit_Subjects.setText(current_text)
        else:
            self.ui.lineEdit_Subjects.clear()

    def on_list_item_changed(self, item):
        """
        Обработчик сигнала itemChanged, срабатывающего при изменении текста элемента списка.
        Проверяет уникальность текста (без учёта регистра) и добавляет в QComboBox при успехе.
        """
        if not (item.flags() & Qt.ItemFlag.ItemIsEditable):
            return

        original_text = item.text()
        new_text = original_text.strip()
        if not new_text:  
            count = self.ui.listWidget_Subjects.count()
            index = self.ui.listWidget_Subjects.indexFromItem(item).row()
            if index == count - 1:
                self.ui.listWidget_Subjects.takeItem(index)
            return

        new_text_lower = new_text.lower()

        list_widget_items_lower = []
        for i in range(self.ui.listWidget_Subjects.count()):
            list_item = self.ui.listWidget_Subjects.item(i)
            if list_item != item:  
                list_text = list_item.text().strip().lower()  
                list_widget_items_lower.append(list_text)

        if new_text_lower in list_widget_items_lower:
            QMessageBox.warning(self, "Ошибка", f"Дисциплина '{new_text}' уже существует в списке (регистр не учитывается).")
            item.setText("")  
            return

        # --- Проверка в QComboBox ---
        combo_count = self.ui.comboBox_Subjects.count()
        for i in range(combo_count):
            combo_text = self.ui.comboBox_Subjects.itemText(i).strip().lower()
            if combo_text == new_text_lower:
                QMessageBox.warning(self, "Ошибка", f"Дисциплина '{new_text}' уже существует в списке выбора (регистр не учитывается).")
                item.setText("") 
                return

        # --- Успешное добавление ---
        self.ui.comboBox_Subjects.addItem(new_text)
        self.update_completer()
        
        current_flags = item.flags()
        item.setFlags(current_flags & ~Qt.ItemFlag.ItemIsEditable)

    def update_completer(self):
        """
        Обновляет QCompleter QComboBox, чтобы он знал о текущем списке элементов.
        """
        combo_items = [self.ui.comboBox_Subjects.itemText(i) for i in range(self.ui.comboBox_Subjects.count())]

        completer = QCompleter(combo_items, self.ui.comboBox_Subjects)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)

        self.ui.comboBox_Subjects.setCompleter(completer)

    def add_empty_row(self):        
        new_item = QListWidgetItem("") 
        new_item.setFlags(new_item.flags() | Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsEnabled)
        new_item.setData(Qt.ItemDataRole.BackgroundRole, QPalette.ColorRole.AlternateBase)
        self.ui.listWidget_Subjects.addItem(new_item)
        
        self.ui.listWidget_Subjects.clearSelection()
        # Устанавливаем фокус на виджет списка, чтобы выбор был виден
        self.ui.listWidget_Subjects.setFocus()
        # Выбираем новый элемент
        new_item.setSelected(True)
        self.ui.listWidget_Subjects.setCurrentItem(new_item)
        self.ui.listWidget_Subjects.editItem(new_item)

    def remove_empty_row(self):
        count = self.ui.listWidget_Subjects.count()
        if count == 0:
            return

        last_item = self.ui.listWidget_Subjects.item(count - 1)
        if last_item.text().strip() == "":
            self.ui.listWidget_Subjects.takeItem(count - 1)

    def load_subjects(self):
        try:
            self.ui.listWidget_Subjects.clear()

            subjects = self.subject_service.get_all_subjects()
            for subject in subjects:
                # Добавление элемента в QListWidget
                self.ui.listWidget_Subjects.addItem(subject[0])
                # Добавление элемента в QComboBox
                self.ui.comboBox_Subjects.addItem(subject[0])

            self.ui.comboBox_Subjects.setCurrentIndex(-1)
        except Exception as e:
            print(f"Произошла ошибка при загрузке дисциплин: {e}")  

    
    def on_subject_selected(self):
        selected_subjects = self.ui.listWidget_Subjects.selectedItems()
        if selected_subjects:
            selected_subject_name = selected_subjects[0].text()

            index_in_combo = self.ui.comboBox_Subjects.findText(selected_subject_name)
            if index_in_combo >= 0:
                self.ui.comboBox_Subjects.setCurrentIndex(index_in_combo)

            self.ui.lineEdit_Subjects.setText(selected_subject_name)
        else:
            self.ui.lineEdit_Subjects.clear()
        
        
