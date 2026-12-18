"""Главное окно (S1) с вкладками «Остатки» (S1.1), «Заявки» (S1.2), «Поставки» (S1.3) и меню."""
from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (QAction, QComboBox, QDialog, QFrame, QHBoxLayout, QHeaderView, QLabel,
                             QMainWindow, QPushButton, QShortcut, QTableWidget, QTableWidgetItem,
                             QTabWidget, QVBoxLayout, QWidget)

import messages
from domain import СтатусЗаявки
from ui_delivery import ОкноОформленияПоставки, ОкноПросмотраПоставки
from ui_request import ОкноСоставаЗаявки, ОкноФормированияЗаявки


def _таблица(колонки, растянуть=0):
    т = QTableWidget(0, len(колонки))
    т.setHorizontalHeaderLabels(колонки)
    т.horizontalHeader().setSectionResizeMode(растянуть, QHeaderView.Stretch)
    т.setEditTriggers(QTableWidget.NoEditTriggers)
    т.setSelectionBehavior(QTableWidget.SelectRows)
    т.verticalHeader().hide()
    return т


def _ячейка(текст, центр=True):
    it = QTableWidgetItem(str(текст))
    if центр:
        it.setTextAlignment(Qt.AlignCenter)
    return it


class ГлавноеОкно(QMainWindow):
    def __init__(self, упр_заявкой, упр_поставкой, хранилище):
        super().__init__()
        self.упр_заявкой, self.упр_поставкой, self.х = упр_заявкой, упр_поставкой, хранилище
        self.setWindowTitle("Система прогнозирования спроса и пополнения запасов")
        self.resize(1000, 640)
        self.вкладки = QTabWidget()
        self.setCentralWidget(self.вкладки)
        self.вкладки.addTab(self._вкладкаОстатки(), "Остатки")
        self.вкладки.addTab(self._вкладкаЗаявки(), "Заявки")
        self.вкладки.addTab(self._вкладкаПоставки(), "Поставки")
        self._построитьМеню()
        self._обновить()                                          # T1: старт на «Остатки»

    # ---------- меню (Лаб. 2, табл. 2) ----------
    def _действие(self, текст, клавиши, слот, меню):
        a = QAction(текст, self)
        a.setShortcut(QKeySequence(клавиши))
        a.triggered.connect(lambda *_: слот())
        меню.addAction(a)
        return a

    def _построитьМеню(self):
        мб = self.menuBar()
        a = QAction("Остатки", self)
        a.setShortcut(QKeySequence("Alt+1"))
        a.triggered.connect(lambda: self.вкладки.setCurrentIndex(0))
        мб.addAction(a)
        self.меню_заявки = мб.addMenu("Заявки")
        self._действие("Сформировать заявку на поставку", "Ctrl+N", lambda: self.открытьФормированиеЗаявки(),
                       self.меню_заявки)
        self._действие("Список заявок", "Ctrl+L", lambda: self.вкладки.setCurrentIndex(1), self.меню_заявки)
        self.меню_поставки = мб.addMenu("Поставки")
        self.оп_оформить = self._действие("Оформить поставку…", "Ctrl+D", self.открытьОформлениеПоставки,
                                          self.меню_поставки)    # Ctrl+D как в T24, Лаб. 3 и 4
        self._действие("Список поставок", "Ctrl+H", lambda: self.вкладки.setCurrentIndex(2),
                       self.меню_поставки)
        for клавиши, меню in (("Alt+2", self.меню_заявки), ("Alt+3", self.меню_поставки)):
            sc = QShortcut(QKeySequence(клавиши), self)
            sc.activated.connect(lambda m=меню: m.popup(self.mapToGlobal(QPoint(60, 30))))

    # ---------- вкладки ----------
    def _вкладкаОстатки(self):
        w = QWidget()
        self.выбор_пекарни = QComboBox()
        for п in self.х.пекарни:
            self.выбор_пекарни.addItem(п.адрес, п.id_пекарни)
        self.выбор_пекарни.currentIndexChanged.connect(lambda: self.показатьОстатки())
        self.статистика = QLabel()
        self.статистика.setFrameShape(QFrame.Box)
        кн = QPushButton("Сформировать заявку")
        кн.clicked.connect(lambda: self.открытьФормированиеЗаявки(self.выбор_пекарни.currentData()))
        верх = QHBoxLayout()
        for x in (QLabel("Пекарня:"), self.выбор_пекарни, self.статистика):
            верх.addWidget(x)
        верх.addStretch()
        верх.addWidget(кн)
        self.уведомления = QLabel()
        self.уведомления.setWordWrap(True)
        self.уведомления.setStyleSheet("background:#fff3ef; border:1px solid #e0b4a8; padding:10px;")
        self.т_остатки = _таблица(["Продукт", "Остаток", "Норматив"])
        л = QVBoxLayout(w)
        л.addLayout(верх)
        л.addWidget(self.уведомления)
        л.addWidget(self.т_остатки)
        return w

    def _вкладкаЗаявки(self):
        w = QWidget()
        self.фильтр_статус = QComboBox()
        self.фильтр_статус.addItem("Все", None)
        for с in СтатусЗаявки:
            self.фильтр_статус.addItem(с.value, с)
        self.фильтр_пекарня = QComboBox()
        self.фильтр_пекарня.addItem("Все", None)
        for п in self.х.пекарни:
            self.фильтр_пекарня.addItem(п.адрес, п.id_пекарни)
        for f in (self.фильтр_статус, self.фильтр_пекарня):
            f.currentIndexChanged.connect(lambda: self.показатьЗаявки())
        кн = QPushButton("+ Сформировать")
        кн.clicked.connect(lambda: self.открытьФормированиеЗаявки())    # T8
        верх = QHBoxLayout()
        for x in (QLabel("Статус:"), self.фильтр_статус, QLabel("Пекарня:"), self.фильтр_пекарня):
            верх.addWidget(x)
        верх.addStretch()
        верх.addWidget(кн)
        self.т_заявки = _таблица(["№", "Пекарня", "Ожидаемая дата поставки", "Статус", "Действия"], 1)
        л = QVBoxLayout(w)
        л.addLayout(верх)
        л.addWidget(self.т_заявки)
        return w

    def _вкладкаПоставки(self):
        w = QWidget()
        self.кн_поставка = QPushButton("+ Оформить поставку")
        self.кн_поставка.clicked.connect(lambda *_: self.открытьОформлениеПоставки())   # T24
        верх = QHBoxLayout()
        верх.addStretch()
        верх.addWidget(self.кн_поставка)
        self.т_поставки = _таблица(["Номер накладной", "Заявка", "Пекарня", "Дата поставки", "Действия"], 2)
        л = QVBoxLayout(w)
        л.addLayout(верх)
        л.addWidget(self.т_поставки)
        return w

    # ---------- показ данных (операции Лаб. 3, табл. 4) ----------
    def показатьОстатки(self, id_пекарни=None):
        id_ = id_пекарни or self.выбор_пекарни.currentData()
        self.статистика.setText(f" Продаж за месяц: {self.х.продажи_за_период(id_, 30):,} шт. ".replace(",", " "))
        адрес = self.х.пекарня(id_).адрес
        р = self.х.расхождения.get(id_, [])
        self.уведомления.setVisible(bool(р))
        self.уведомления.setText("\n".join(
            f"⚠ Расхождение остатков: товар {т}, точка {адрес} — по данным системы {a}, фактически {b}"
            for т, a, b in р))
        self.т_остатки.setRowCount(len(self.х.продукция))
        for i, п in enumerate(self.х.продукция):
            self.т_остатки.setItem(i, 0, _ячейка(п.наименование, False))
            self.т_остатки.setItem(i, 1, _ячейка(self.х.остатки[(id_, п.id_продукции)]))
            self.т_остатки.setItem(i, 2, _ячейка(self.х.нормативы[(id_, п.id_продукции)]))

    def показатьЗаявки(self, статус=None, id_пекарни=None):
        статус = статус or self.фильтр_статус.currentData()
        id_пекарни = id_пекарни or self.фильтр_пекарня.currentData()
        строки = [з for з in self.х.заявки
                  if (статус is None or з.статус is статус) and (id_пекарни is None or з.id_пекарни == id_пекарни)]
        self.т_заявки.setRowCount(len(строки))
        for i, з in enumerate(строки):
            for j, s in enumerate([з.id_заявки, self.х.пекарня(з.id_пекарни).адрес,
                                   f"{(з.дата_ожидаемой_поставки or з.дата_формирования):%d.%m.%Y}", з.статус.value]):
                self.т_заявки.setItem(i, j, _ячейка(s, j != 1))
            действия = QWidget()
            hl = QHBoxLayout(действия)
            hl.setContentsMargins(4, 2, 4, 2)
            открыть = QPushButton("Открыть")
            открыть.clicked.connect(lambda _, id_=з.id_заявки: self.открытьСоставЗаявки(id_))
            hl.addWidget(открыть)
            if з.статус is СтатусЗаявки.РАССЧИТАНА:
                отм = QPushButton("Отменить")
                отм.clicked.connect(lambda _, id_=з.id_заявки: self.отменитьЗаявку(id_))
                hl.addWidget(отм)
            self.т_заявки.setCellWidget(i, 4, действия)
            self.т_заявки.setRowHeight(i, 38)

    def показатьПоставки(self):
        self.т_поставки.setRowCount(len(self.х.поставки))
        for i, п in enumerate(self.х.поставки):
            з = self.х.заявка(п.id_заявки) if any(x.id_заявки == п.id_заявки for x in self.х.заявки) else None
            адрес = self.х.пекарня(з.id_пекарни).адрес if з else "—"
            for j, s in enumerate([п.номер_накладной, f"№{п.id_заявки}", адрес, f"{п.дата_поставки:%d.%m.%Y}"]):
                self.т_поставки.setItem(i, j, _ячейка(s, j != 2))
            кнопка = QPushButton("Просмотреть")
            кнопка.clicked.connect(lambda _, id_=п.id_поставки: self.открытьПросмотрПоставки(id_))
            self.т_поставки.setCellWidget(i, 4, кнопка)
            self.т_поставки.setRowHeight(i, 38)

    def _обновить(self):
        self.показатьОстатки()
        self.показатьЗаявки()
        self.показатьПоставки()
        доступно = self.х.есть_отправленные()          # условие T24 и меню «Оформить поставку…»
        self.оп_оформить.setEnabled(доступно)
        self.кн_поставка.setEnabled(доступно)

    # ---------- переходы диалога ----------
    def открытьФормированиеЗаявки(self, id_пекарни=None):                 # T8
        окно = ОкноФормированияЗаявки(self.упр_заявкой, self.х, id_пекарни, self)
        if окно.exec_() == QDialog.Accepted:                              # T12
            self._обновить()
            self.открытьСоставЗаявки(окно.заявка.id_заявки, новая=True)

    def открытьСоставЗаявки(self, id_заявки, новая=False):                # T13 / T14
        з = self.х.заявка(id_заявки)
        ОкноСоставаЗаявки(self.упр_заявкой, self.х, з, з.статус is СтатусЗаявки.РАССЧИТАНА, новая, self).exec_()
        self._обновить()

    def открытьПросмотрПоставки(self, id_поставки):
        поставка = next((п for п in self.х.поставки if п.id_поставки == id_поставки), None)
        if поставка is not None:
            ОкноПросмотраПоставки(поставка, self.х, self).exec_()

    def открытьОформлениеПоставки(self):                                  # T24
        if not self.х.есть_отправленные():
            return
        ОкноОформленияПоставки(self.упр_поставкой, self.х, self).exec_()
        self._обновить()

    def отменитьЗаявку(self, id_заявки):                                  # T21
        if messages.подтверждение(self, "М2", номер=id_заявки):           # S8: T22 «Да» / T23 «Нет»
            self.упр_заявкой.отменитьЗаявку(id_заявки)
        self._обновить()
