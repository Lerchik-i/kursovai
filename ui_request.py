"""Окна «Формирование заявки» (S2) и «Состав заявки» (S4 редактирование / S5 просмотр)."""
from PyQt5.QtCore import QDate, Qt
from PyQt5.QtWidgets import (QComboBox, QDateEdit, QDialog, QFormLayout, QHBoxLayout, QHeaderView,
                             QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

import messages
from widgets import ДелегатКоличества


class ОкноФормированияЗаявки(QDialog):
    def __init__(self, управление, хранилище, id_пекарни=None, parent=None):
        super().__init__(parent)
        self.управление, self.х, self.заявка = управление, хранилище, None
        self.setWindowTitle("Формирование заявки")
        self.setMinimumWidth(520)
        self.пекарня = QComboBox()
        for п in хранилище.пекарни:
            self.пекарня.addItem(п.адрес, п.id_пекарни)
        if id_пекарни is not None:
            self.пекарня.setCurrentIndex(self.пекарня.findData(id_пекарни))
        сегодня = QDate.currentDate()
        self.дата_поставки = QDateEdit(сегодня.addDays(7))
        self.дата_поставки.setDisplayFormat("dd.MM.yyyy")
        self.дата_поставки.setCalendarPopup(True)
        self.дата_поставки.setMinimumDate(сегодня.addDays(1))
        форма = QFormLayout()
        форма.addRow("Пекарня:", self.пекарня)
        форма.addRow("Ожидаемая дата поставки:", self.дата_поставки)
        рассчитать, отмена = QPushButton("Рассчитать"), QPushButton("Отмена")
        рассчитать.setDefault(True)
        рассчитать.clicked.connect(lambda *_: self.рассчитать())
        отмена.clicked.connect(self.reject)                      # T9
        кн = QHBoxLayout()
        кн.addStretch()
        кн.addWidget(рассчитать)
        кн.addWidget(отмена)
        л = QVBoxLayout(self)
        л.addLayout(форма)
        л.addSpacing(20)
        л.addLayout(кн)

    def рассчитать(self):
        try:
            self.заявка = self.управление.создатьЗаявку(
                self.пекарня.currentData(), self.дата_поставки.date().toPyDate())
        except ValueError as exc:
            QMessageBox.warning(self, "Нельзя сформировать заявку", str(exc))
            return
        except Exception as exc:
            # Не закрываем приложение при неожиданной ошибке сохранения.
            QMessageBox.critical(self, "Ошибка формирования заявки",
                                 f"Не удалось сформировать заявку.\n\n{exc}")
            return
        self.accept()                                            # T12 -> S4


class ОкноСоставаЗаявки(QDialog):
    def __init__(self, управление, хранилище, заявка, редактирование, новая=False, parent=None):
        super().__init__(parent)
        self.управление, self.х, self.заявка, self.ред = управление, хранилище, заявка, редактирование
        self.setWindowTitle("Состав заявки")
        self.setMinimumSize(720, 460)
        адрес = хранилище.пекарня(заявка.id_пекарни).адрес
        текст = (f"Заявка №{заявка.id_заявки} для точки {адрес} рассчитана, позиций: {len(заявка.позиции)}"
                 if новая else f"Заявка №{заявка.id_заявки}")
        заг = QLabel(текст)
        заг.setStyleSheet("font-weight:bold; color:#2b5797; font-size:14px;")
        инфо = QHBoxLayout()
        инфо.addWidget(QLabel(f"Пекарня: {адрес}"))
        инфо.addWidget(QLabel(f"Дата формирования: {заявка.дата_формирования:%d.%m.%Y}"))
        if заявка.дата_ожидаемой_поставки:
            инфо.addWidget(QLabel(f"Ожидаемая поставка: {заявка.дата_ожидаемой_поставки:%d.%m.%Y}"))
        self.статус = QLabel(f"Статус: {заявка.статус.value}")
        self.статус.setStyleSheet("font-weight:bold;")
        инфо.addWidget(self.статус)
        self.таблица = QTableWidget(0, 4)
        self.таблица.setHorizontalHeaderLabels(["Продукт", "Прогноз", "Рекомендовано", "Утверждено"])
        self.таблица.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for _к in (1, 2, 3):
            self.таблица.horizontalHeader().setSectionResizeMode(_к, QHeaderView.ResizeToContents)
        self.таблица.verticalHeader().hide()
        self.таблица.setItemDelegateForColumn(3, ДелегатКоличества(self.таблица))
        self.показатьЗаявку()
        self.кн_утв = QPushButton("Утвердить и отправить")
        self.кн_утв.setEnabled(редактирование)
        self.кн_утв.clicked.connect(lambda *_: self.утвердитьИОтправить())    # T18
        закрыть = QPushButton("Закрыть")
        закрыть.clicked.connect(self.reject)                     # T15 / T20
        кн = QHBoxLayout()
        кн.addStretch()
        кн.addWidget(self.кн_утв)
        кн.addWidget(закрыть)
        л = QVBoxLayout(self)
        for w in (заг,):
            л.addWidget(w)
        л.addLayout(инфо)
        л.addWidget(self.таблица)
        л.addLayout(кн)

    def показатьЗаявку(self):
        self.таблица.setRowCount(len(self.заявка.позиции))
        for i, п in enumerate(self.заявка.позиции):
            знач = [self.х.товар(п.id_продукции).наименование, f"{п.прогноз_спроса:.2f}".replace(".", ","),
                    str(п.рекомендовано), str(п.утверждено)]
            for j, s in enumerate(знач):
                it = QTableWidgetItem(s)
                if j:
                    it.setTextAlignment(Qt.AlignCenter)
                if not (j == 3 and self.ред):
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                self.таблица.setItem(i, j, it)

    def утвердитьИОтправить(self):
        try:
            значения = []
            for i, позиция in enumerate(self.заявка.позиции):
                ячейка = self.таблица.item(i, 3)
                if ячейка is None:
                    raise ValueError("Не заполнено утверждённое количество")
                try:
                    количество = int(ячейка.text().strip())
                except (TypeError, ValueError):
                    raise ValueError("Утверждённое количество должно быть целым числом")
                if количество < 0:
                    raise ValueError("Утверждённое количество не может быть отрицательным")
                значения.append((позиция, количество))
            for позиция, количество in значения:
                self.управление.скорректироватьПозицию(
                    позиция.id_заявки, позиция.id_продукции, количество
                )
            self.управление.утвердитьИОтправить(self.заявка.id_заявки)
        except ValueError as exc:
            QMessageBox.warning(self, "Нельзя отправить заявку", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(
                self, "Ошибка отправки заявки",
                f"Не удалось отправить заявку.\n\n{exc}"
            )
            return
        messages.информация(self, "М1", номер=self.заявка.id_заявки)
        self.accept()
