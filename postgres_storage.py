"""Хранилище PostgreSQL для системы пекарен."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import os

import psycopg2
from psycopg2 import errors
from psycopg2.extras import RealDictCursor

from domain import (Пекарня, Продукция, Заявка, ПозицияЗаявки, Поставка, СтатусЗаявки)

_TO_DB = {
    СтатусЗаявки.РАССЧИТАНА: "calculated",
    СтатусЗаявки.ОТПРАВЛЕНА: "sent",
    СтатусЗаявки.ВЫПОЛНЕНА: "completed",
    СтатусЗаявки.ЧАСТИЧНО_ВЫПОЛНЕНА: "partially_completed",
    СтатусЗаявки.ПРОСРОЧЕНА: "overdue",
    СтатусЗаявки.ОТМЕНЕНА: "cancelled",
}
_FROM_DB = {v: k for k, v in _TO_DB.items()}

class ХранилищеPostgreSQL:
    def __init__(self):
        self.conn = psycopg2.connect(
            host=os.getenv("BAKERY_DB_HOST", "localhost"),
            port=os.getenv("BAKERY_DB_PORT", "5432"),
            dbname=os.getenv("BAKERY_DB_NAME", "bakery"),
            user=os.getenv("BAKERY_DB_USER", "postgres"),
            password=os.getenv("BAKERY_DB_PASSWORD", "00000000"),
        )
        self.conn.autocommit = False
        self.перезагрузить()

    def закрыть(self):
        if self.conn and not self.conn.closed:
            self.conn.close()

    def _fetch(self, sql, params=()):
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    def _one(self, sql, params=()):
        rows = self._fetch(sql, params)
        return rows[0] if rows else None

    def перезагрузить(self):
        self.пекарни = [Пекарня(r['bakery_id'], r['address']) for r in self._fetch("SELECT bakery_id,address FROM bakery ORDER BY bakery_id")]
        self.продукция = [Продукция(r['product_id'], r['name'], float(r['price']), r['shelf_life_hours']) for r in self._fetch("SELECT product_id,name,price,shelf_life_hours FROM product ORDER BY product_id")]
        self.нормативы, self.остатки = {}, {}
        for r in self._fetch("SELECT product_id,bakery_id,norm_quantity FROM stock_norm"):
            self.нормативы[(r['bakery_id'], r['product_id'])] = r['norm_quantity']
        for r in self._fetch("""SELECT bakery_id,product_id,COALESCE(SUM(remaining),0) AS qty
                              FROM batch WHERE expires_at > CURRENT_TIMESTAMP
                              GROUP BY bakery_id,product_id"""):
            self.остатки[(r['bakery_id'], r['product_id'])] = int(r['qty'])
        for b in self.пекарни:
            for p in self.продукция:
                self.остатки.setdefault((b.id_пекарни,p.id_продукции),0)
                self.нормативы.setdefault((b.id_пекарни,p.id_продукции),0)
        self.спрос_в_день = {p.id_продукции: 0 for p in self.продукция}
        self.продажи = {}
        for r in self._fetch("""SELECT se.bakery_id, ba.product_id, s.sale_date::date AS d,
                                     SUM(si.quantity) AS qty
                              FROM sale s JOIN seller se ON se.seller_id=s.seller_id
                              JOIN sale_item si ON si.sale_id=s.sale_id
                              JOIN batch ba ON ba.batch_id=si.batch_id
                              GROUP BY se.bakery_id,ba.product_id,s.sale_date::date"""):
            self.продажи[(r['bakery_id'],r['product_id'],r['d'])] = int(r['qty'])
            self.спрос_в_день[r['product_id']] += int(r['qty'])
        self.расхождения = {b.id_пекарни: [] for b in self.пекарни}
        self.заявки=[]
        for r in self._fetch("SELECT * FROM request ORDER BY request_id DESC"):
            items=[ПозицияЗаявки(r['request_id'],x['product_id'],float(x['forecast_demand']),x['recommended'],x['approved'])
                   for x in self._fetch("SELECT * FROM request_item WHERE request_id=%s ORDER BY product_id",(r['request_id'],))]
            self.заявки.append(Заявка(r['request_id'],r['bakery_id'],r['created_date'],_FROM_DB[r['status']],items,r['request_date']))
        self.поставки=[]
        for r in self._fetch("SELECT * FROM delivery ORDER BY delivery_id DESC"):
            rows=self._fetch("SELECT product_id,quantity,expires_at FROM batch WHERE delivery_id=%s ORDER BY batch_id",(r['delivery_id'],))
            positions=[(x['product_id'],x['quantity'],x['expires_at']) for x in rows]
            self.поставки.append(Поставка(r['delivery_id'],r['request_id'],r['invoice_number'],r['delivery_date'],positions))
        self.conn.commit()

    def тип_дня(self, d):
        row=self._one("SELECT day_type FROM calendar_day WHERE calendar_date=%s",(d,))
        if row:
            return 'выходной' if row['day_type'] in ('weekend','holiday','pre_holiday') else 'будний'
        return 'выходной' if d.weekday() >= 5 else 'будний'

    def продажи_за_период(self, id_пекарни, дней):
        return sum(q for (b,p,d),q in self.продажи.items() if b==id_пекарни and d >= date.today()-timedelta(days=дней) and d < date.today())

    def пекарня(self,id_): return next(x for x in self.пекарни if x.id_пекарни==id_)
    def товар(self,id_): return next(x for x in self.продукция if x.id_продукции==id_)
    def заявка(self,id_): return next(x for x in self.заявки if x.id_заявки==id_)
    def есть_отправленные(self): return any(x.статус is СтатусЗаявки.ОТПРАВЛЕНА for x in self.заявки)

    def сохранить_заявку(self, заявка):
        дата = заявка.дата_ожидаемой_поставки or заявка.дата_формирования
        try:
            with self.conn:
                with self.conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO request(bakery_id,request_date,created_date,status) "
                        "VALUES (%s,%s,%s,%s) RETURNING request_id",
                        (заявка.id_пекарни, дата, заявка.дата_формирования, _TO_DB[заявка.статус]),
                    )
                    заявка.id_заявки = cur.fetchone()[0]
                    for p in заявка.позиции:
                        p.id_заявки = заявка.id_заявки
                        cur.execute(
                            "INSERT INTO request_item VALUES (%s,%s,%s,%s,%s)",
                            (заявка.id_заявки, p.id_продукции, p.прогноз_спроса,
                             p.рекомендовано, p.утверждено),
                        )
        except errors.UniqueViolation as exc:
            # Частичный уникальный индекс запрещает две активные заявки
            # одной пекарни на одну ожидаемую дату поставки.
            self.conn.rollback()
            if getattr(exc.diag, "constraint_name", "") == "ux_request_bakery_date_active":
                raise ValueError(
                    f"Для выбранной пекарни на {дата:%d.%m.%Y} уже существует активная заявка. "
                    "Откройте её во вкладке «Заявки», отмените старую заявку или выберите другую дату."
                ) from None
            raise
        self.заявки.insert(0, заявка)

    def сохранить_позицию(self,p):
        with self.conn.cursor() as cur:
            cur.execute("UPDATE request_item SET approved=%s WHERE request_id=%s AND product_id=%s",(p.утверждено,p.id_заявки,p.id_продукции))
        self.conn.commit()

    def сохранить_статус(self,z):
        with self.conn.cursor() as cur:
            cur.execute("UPDATE request SET status=%s WHERE request_id=%s",(_TO_DB[z.статус],z.id_заявки))
        self.conn.commit()

    def сохранить_поставку(self, delivery, bakery_id, позиции):
        """Сохраняет поставку и партии атомарно с проверкой данных."""
        проверенные = []
        baked_at = datetime.combine(delivery.дата_поставки, time(6, 0))
        for product_id, qty, expires in позиции:
            try:
                qty = int(qty)
            except (TypeError, ValueError):
                raise ValueError("Количество товара должно быть целым числом") from None
            if qty <= 0:
                raise ValueError("Количество товара в партии должно быть больше нуля")
            if isinstance(expires, date) and not isinstance(expires, datetime):
                expires = datetime.combine(expires, time(23, 59))
            if not isinstance(expires, datetime):
                raise ValueError("Срок годности должен быть корректной датой и временем")
            if expires <= baked_at:
                raise ValueError(f"Срок годности товара ID {product_id} должен быть позже даты выпечки")
            проверенные.append((int(product_id), qty, expires))
        if not проверенные:
            raise ValueError("Нельзя сохранить пустую поставку")

        try:
            with self.conn:
                with self.conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO delivery(request_id,invoice_number,delivery_date) "
                        "VALUES (%s,%s,%s) RETURNING delivery_id",
                        (delivery.id_заявки, delivery.номер_накладной, delivery.дата_поставки)
                    )
                    delivery.id_поставки = cur.fetchone()[0]
                    for product_id, qty, expires in проверенные:
                        cur.execute(
                            "INSERT INTO batch(delivery_id,bakery_id,product_id,baked_at,expires_at,quantity,remaining) "
                            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                            (delivery.id_поставки, bakery_id, product_id, baked_at, expires, qty, qty)
                        )
        except errors.CheckViolation as exc:
            self.conn.rollback()
            raise ValueError(
                "База данных отклонила данные партии: "
                f"{getattr(exc.diag, 'message_primary', 'нарушено ограничение CHECK')}"
            ) from None
        except errors.UniqueViolation as exc:
            self.conn.rollback()
            raise ValueError(
                "Нарушена уникальность данных поставки. Проверьте номер накладной."
            ) from None
        except Exception:
            self.conn.rollback()
            raise

        self.поставки.insert(0, delivery)
        for product_id, qty, expires in проверенные:
            if expires > datetime.now():
                key = (bakery_id, product_id)
                self.остатки[key] = self.остатки.get(key, 0) + qty
