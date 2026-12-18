"""Окно оформления и просмотра поставки."""
from datetime import datetime, timedelta

from PyQt5.QtCore import QDate, Qt
from PyQt5.QtWidgets import (
    QComboBox, QDateEdit, QDialog, QFormLayout, QHBoxLayout,
    QHeaderView, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout
)

import messages
from control import ОшибкаНакладной
from widgets import ДелегатКоличества
from domain import СтатусЗаявки

ФОРМАТ = "%d.%m.%Y %H:%M"


class ОкноОформленияПоставки(QDialog):
    def __init__(self, управление, хранилище, parent=None):
        super().__init__(parent)
        self.управление, self.х = управление, хранилище
        self.setWindowTitle("Оформление поставки")
        self.setMinimumSize(860, 480)

        self.заявка = QComboBox()
        for з in хранилище.заявки:
            if з.статус is СтатусЗаявки.ОТПРАВЛЕНА:
                пекарня = хранилище.пекарня(з.id_пекарни)
                self.заявка.addItem(
                    f"№{з.id_заявки} — {пекарня.адрес} (отправлена)", з.id_заявки
                )

        self.номер = QLineEdit()
        self.номер.setPlaceholderText("НК-00000")
        self.дата = QDateEdit(QDate.currentDate())
        self.дата.setDisplayFormat("dd.MM.yyyy")
        self.дата.setCalendarPopup(True)

        шапка = QHBoxLayout()
        шапка.addWidget(self.номер)
        шапка.addWidget(self.дата)
        форма = QFormLayout()
        форма.addRow("Заявка:", self.заявка)
        форма.addRow("Номер накладной / дата поставки:", шапка)

        self.таблица = QTableWidget(0, 4)
        self.таблица.setHorizontalHeaderLabels([
            "Продукт", "Заказано", "Фактически привезено", "Годен до"
        ])
        self.таблица.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for колонка in (1, 2, 3):
            self.таблица.horizontalHeader().setSectionResizeMode(
                колонка, QHeaderView.ResizeToContents
            )
        self.таблица.verticalHeader().hide()
        self.таблица.setItemDelegateForColumn(2, ДелегатКоличества(self.таблица))

        self.заявка.currentIndexChanged.connect(lambda *_: self.выбратьЗаявку())
        self.дата.dateChanged.connect(lambda *_: self.обновитьСрокиГодности())

        сохранить, отмена = QPushButton("Сохранить"), QPushButton("Отмена")
        сохранить.clicked.connect(lambda *_: self.сохранить())
        отмена.clicked.connect(self.reject)
        кнопки = QHBoxLayout()
        кнопки.addStretch()
        кнопки.addWidget(сохранить)
        кнопки.addWidget(отмена)

        layout = QVBoxLayout(self)
        layout.addLayout(форма)
        layout.addWidget(self.таблица)
        layout.addLayout(кнопки)
        self.выбратьЗаявку()

    def выбратьЗаявку(self):
        try:
            id_заявки = self.заявка.currentData()
            self.таблица.setRowCount(0)
            if id_заявки is None:
                return
            заявка = self.х.заявка(id_заявки)
            self.таблица.setRowCount(len(заявка.позиции))
            for i, позиция in enumerate(заявка.позиции):
                товар = self.х.товар(позиция.id_продукции)
                значения = [товар.наименование, str(позиция.утверждено),
                            str(позиция.утверждено), ""]
                for j, значение in enumerate(значения):
                    ячейка = QTableWidgetItem(значение)
                    if j:
                        ячейка.setTextAlignment(Qt.AlignCenter)
                    if j < 2:
                        ячейка.setFlags(ячейка.flags() & ~Qt.ItemIsEditable)
                    self.таблица.setItem(i, j, ячейка)
            self.обновитьСрокиГодности()
        except Exception as exc:
            messages.ошибка(self, "М3", причина=f"не удалось загрузить заявку: {exc}")

    def обновитьСрокиГодности(self):
        id_заявки = self.заявка.currentData()
        if id_заявки is None:
            return
        заявка = self.х.заявка(id_заявки)
        начало = datetime.combine(
            self.дата.date().toPyDate(), datetime.min.time()
        ) + timedelta(hours=6)
        for i, позиция in enumerate(заявка.позиции):
            товар = self.х.товар(позиция.id_продукции)
            срок = начало + timedelta(hours=товар.срок_годности_ч)
            ячейка = self.таблица.item(i, 3)
            if ячейка is None:
                ячейка = QTableWidgetItem()
                ячейка.setTextAlignment(Qt.AlignCenter)
                self.таблица.setItem(i, 3, ячейка)
            ячейка.setText(срок.strftime(ФОРМАТ))

    def сохранить(self):
        try:
            номер = self.номер.text().strip()
            if not номер:
                raise ValueError("не указан номер накладной")
            id_заявки = self.заявка.currentData()
            if id_заявки is None:
                raise ValueError("нет отправленной заявки для оформления")
            заявка = self.х.заявка(id_заявки)
            дата_поставки = self.дата.date().toPyDate()
            начало = datetime.combine(дата_поставки, datetime.min.time()) + timedelta(hours=6)
            позиции = []
            for i, позиция in enumerate(заявка.позиции):
                товар = self.х.товар(позиция.id_продукции)
                поле_количества = self.таблица.item(i, 2)
                поле_срока = self.таблица.item(i, 3)
                if поле_количества is None or поле_срока is None:
                    raise ValueError(f"не заполнена строка товара «{товар.наименование}»")
                try:
                    количество = int(поле_количества.text().strip())
                except (TypeError, ValueError):
                    raise ValueError(f"количество товара «{товар.наименование}» должно быть целым числом")
                if количество < 0:
                    raise ValueError(f"количество товара «{товар.наименование}» не может быть отрицательным")
                try:
                    годен_до = datetime.strptime(поле_срока.text().strip(), ФОРМАТ)
                except ValueError:
                    raise ValueError(f"неверный формат срока годности товара «{товар.наименование}»")
                if годен_до <= начало:
                    raise ValueError(f"срок годности товара «{товар.наименование}» должен быть позже даты выпечки")
                if количество > 0:
                    позиции.append((позиция.id_продукции, количество, годен_до))
            if not позиции:
                raise ValueError("нельзя оформить поставку: фактическое количество всех товаров равно нулю")
            self.управление.оформитьПоставку(
                заявка.id_заявки, номер, дата_поставки, позиции
            )
        except ОшибкаНакладной as exc:
            messages.ошибка(self, exc.код, **exc.kw)
            return
        except ValueError as exc:
            messages.ошибка(self, "М3", причина=str(exc))
            return
        except Exception as exc:
            messages.ошибка(self, "М3", причина=f"не удалось сохранить поставку: {exc}")
            return
        messages.информация(self, "М4", накладная=номер)
        self.accept()


class ОкноПросмотраПоставки(QDialog):
    """Просмотр оформленной поставки без возможности редактирования."""
    def __init__(self, поставка, хранилище, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Поставка {поставка.номер_накладной}")
        self.setMinimumSize(720, 420)
        заявка = next((з for з in хранилище.заявки
                       if з.id_заявки == поставка.id_заявки), None)
        адрес = хранилище.пекарня(заявка.id_пекарни).адрес if заявка else "—"
        форма = QFormLayout()
        данные = [("Номер накладной:", поставка.номер_накладной),
                  ("Номер заявки:", str(поставка.id_заявки)),
                  ("Пекарня:", адрес),
                  ("Дата поставки:", поставка.дата_поставки.strftime("%d.%m.%Y"))]
        for подпись, значение in данные:
            поле = QLineEdit(str(значение))
            поле.setReadOnly(True)
            форма.addRow(подпись, поле)
        self.таблица = QTableWidget(0, 3)
        self.таблица.setHorizontalHeaderLabels(["Продукт", "Фактически привезено", "Годен до"])
        self.таблица.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.таблица.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.таблица.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.таблица.verticalHeader().hide()
        self.таблица.setEditTriggers(QTableWidget.NoEditTriggers)
        строки = поставка.позиции or []
        self.таблица.setRowCount(len(строки))
        for i, (id_товара, количество, годен_до) in enumerate(строки):
            товар = хранилище.товар(id_товара)
            значения = [товар.наименование, str(количество),
                        годен_до.strftime("%d.%m.%Y %H:%M") if hasattr(годен_до, "strftime") else str(годен_до)]
            for j, значение in enumerate(значения):
                ячейка = QTableWidgetItem(значение)
                if j:
                    ячейка.setTextAlignment(Qt.AlignCenter)
                self.таблица.setItem(i, j, ячейка)
        закрыть = QPushButton("Закрыть")
        закрыть.clicked.connect(self.accept)
        низ = QHBoxLayout()
        низ.addStretch()
        низ.addWidget(закрыть)
        layout = QVBoxLayout(self)
        layout.addLayout(форма)
        layout.addWidget(self.таблица)
        layout.addLayout(низ)
