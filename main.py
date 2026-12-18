"""Точка входа. Необработанные ошибки показываются пользователю и записываются в журнал."""
import logging
import sys
import traceback
from pathlib import Path

from PyQt5.QtWidgets import QApplication, QMessageBox

from control import УправлениеЗаявкой, УправлениеПоставкой
from postgres_storage import ХранилищеPostgreSQL
from ui_main import ГлавноеОкно

LOG_FILE = Path(__file__).with_name("bakery_errors.log")
logging.basicConfig(
    filename=str(LOG_FILE), level=logging.ERROR,
    format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8"
)


def обработчик_ошибок(тип, значение, трейс):
    """Показывает диалог вместо молчаливого завершения при исключении."""
    подробности = "".join(traceback.format_exception(тип, значение, трейс))
    logging.error("Необработанная ошибка приложения:\n%s", подробности)
    приложение = QApplication.instance()
    if приложение is not None:
        QMessageBox.critical(
            None, "Ошибка приложения",
            "Произошла непредвиденная ошибка. Приложение продолжит работу, "
            "если это безопасно. Подробности записаны в bakery_errors.log.\n\n"
            f"{тип.__name__}: {значение}"
        )
    else:
        sys.stderr.write(подробности)


sys.excepthook = обработчик_ошибок


class ПриложениеПекарни(QApplication):
    def __init__(self, argv):
        super().__init__(argv)
        self.setStyle("Fusion")
        self.хранилище = None
        try:
            self.хранилище = ХранилищеPostgreSQL()
            self.окно = ГлавноеОкно(
                УправлениеЗаявкой(self.хранилище),
                УправлениеПоставкой(self.хранилище),
                self.хранилище
            )
        except Exception:
            if self.хранилище is not None:
                self.хранилище.закрыть()
            raise

    def запустить(self) -> int:
        self.окно.show()
        try:
            return self.exec_()
        finally:
            if self.хранилище is not None:
                self.хранилище.закрыть()


if __name__ == "__main__":
    try:
        sys.exit(ПриложениеПекарни(sys.argv).запустить())
    except Exception as exc:
        logging.exception("Не удалось запустить приложение")
        app = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.critical(
            None, "Не удалось запустить приложение",
            "Проверьте подключение к PostgreSQL и настройки базы данных.\n\n"
            f"Подробности: {exc}\n\nЖурнал: {LOG_FILE}"
        )
        sys.exit(1)
