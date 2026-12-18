"""Вспомогательные виджеты интерфейса."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QSpinBox, QStyledItemDelegate


class ДелегатКоличества(QStyledItemDelegate):
    """Редактор ячеек таблицы для ввода целого неотрицательного количества."""

    def __init__(self, parent=None, минимум=0, максимум=1_000_000):
        super().__init__(parent)
        self.минимум = минимум
        self.максимум = максимум

    def createEditor(self, parent, option, index):
        редактор = QSpinBox(parent)
        редактор.setRange(self.минимум, self.максимум)
        редактор.setKeyboardTracking(False)
        редактор.setAlignment(Qt.AlignCenter)
        return редактор

    def setEditorData(self, editor, index):
        значение = index.model().data(index, Qt.EditRole)
        if значение is None:
            значение = index.data(Qt.DisplayRole)
        try:
            число = int(str(значение).strip())
        except (TypeError, ValueError):
            число = self.минимум
        editor.setValue(max(self.минимум, min(self.максимум, число)))

    def setModelData(self, editor, model, index):
        editor.interpretText()
        model.setData(index, editor.value(), Qt.EditRole)

    def updateEditorGeometry(self, editor, option, index):
        editor.setGeometry(option.rect)
