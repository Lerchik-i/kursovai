"""Каталог сообщений М1-М4 и окна сообщений (S7, S8, S10, S11)."""
from PyQt5.QtWidgets import QMessageBox

СООБЩЕНИЯ = {
    "М1": "Заявка №{номер} отправлена поставщику",                 # S7
    "М2": "Отменить заявку №{номер}?",                              # S8
    "М3": "Ошибка данных накладной: {причина}",                     # S10
    "М4": "Поставка по накладной {накладная} оформлена",            # S11
}


def _окно(parent, значок, заголовок, текст, кнопки):
    m = QMessageBox(значок, заголовок, текст, QMessageBox.NoButton, parent)
    созданные = [m.addButton(т, QMessageBox.AcceptRole if т in ("ОК", "Да") else QMessageBox.RejectRole)
                 for т in кнопки]
    m.exec_()
    return кнопки[созданные.index(m.clickedButton())] if m.clickedButton() in созданные else None


def информация(parent, код, **kw):
    _окно(parent, QMessageBox.Information, "Информация", СООБЩЕНИЯ[код].format(**kw), ["ОК"])


def ошибка(parent, код, **kw):
    _окно(parent, QMessageBox.Critical, "Ошибка", СООБЩЕНИЯ[код].format(**kw), ["ОК"])


def подтверждение(parent, код, **kw) -> bool:
    return _окно(parent, QMessageBox.Question, "Подтверждение",
                 СООБЩЕНИЯ[код].format(**kw), ["Да", "Нет"]) == "Да"
