"""
models/inventory.py — управление запасами через базу данных SQLite

Таблицы:
    stock      — общий остаток каждой позиции посуды (сумма по всем складам)
    stock_loc  — остаток и «место» (полка/стеллаж) позиции на каждом складе
    parts      — позиции посуды, добавленные пользователем через программу
    movements  — журнал всех операций (приём / выдача / перемещение)

Склады:
    Белая мойка  (внутри неё отдельный подсклад «Кейтеринг»), Европа, Большая юрта
"""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from tkinter import messagebox

from data.parts_data import PARTS_DATA, INITIAL_STOCK, DATASET_ID

# ============================================================
# СКЛАДЫ
# ============================================================
CATERING = "Белая мойка / Кейтеринг"      # подсклад внутри «Белой мойки»
WAREHOUSES: list[str] = [
    "Белая мойка",
    CATERING,
    "Европа",
    "Большая юрта",
]
DEFAULT_WH = "Белая мойка"   # сюда попадает весь существующий остаток при первом запуске

# ============================================================
# ОПЕРАЦИИ
# ============================================================
OP_IN   = "📥 ПРИЁМ"
OP_OUT  = "📤 ВЫДАЧА"
OP_MOVE = "🔁 ПЕРЕМЕЩЕНИЕ"


def op_tag(op_text) -> str:
    """Тег строки для таблиц: 'in' / 'out' / 'move'."""
    s = str(op_text)
    if "ПРИЁМ" in s:
        return "in"
    if "ПЕРЕМЕЩ" in s:
        return "move"
    return "out"


# ============================================================
# ПУТЬ К ФАЙЛУ БД
# ============================================================
DB_PATH = Path(__file__).parents[1] / "posuda.db"

# ============================================================
# КЭШ: общий остаток, остаток по складам, места, журнал
# ============================================================
STOCK: dict[int, int] = {p[1]: max(0, INITIAL_STOCK.get(p[1], 0)) for p in PARTS_DATA}
STOCK_LOC: dict[int, dict[str, int]] = {}    # {part_no: {склад: кол-во}}
PLACE: dict[int, dict[str, str]] = {}        # {part_no: {склад: "полка 2"}}
MOVEMENTS: list[tuple] = []
USER_PARTS: set[int] = set()                 # номера позиций, добавленных через программу

# допущения для новых позиций — те же, что в tools/import_inventory.py
DEMAND_RATE = 0.30       # годовой расход = 30% от остатка
SIGMA_RATIO = 0.50       # σd = 50% от среднего дневного спроса
LT_DEFAULT = 7
LT_EXPENSIVE = 14
PRICE_EXPENSIVE = 1000

# ============================================================
# UI CALLBACKS — система обновления
# ============================================================
_refresh_callbacks: list = []


def register_refresh(fn):
    """UI-фрейм регистрирует свою функцию обновления."""
    _refresh_callbacks.append(fn)


def notify_all():
    """Обновить все зарегистрированные UI-фреймы."""
    for fn in _refresh_callbacks:
        try:
            fn()
        except Exception as exc:
            print(f"[notify_all] {fn}: {exc}")


# ============================================================
# СОЕДИНЕНИЕ С БД
# ============================================================
def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def _tx():
    """Транзакция: commit при успехе, rollback при ошибке, соединение закрывается."""
    conn = _connect()
    try:
        with conn:
            yield conn
    finally:
        conn.close()


# ============================================================
# СОЗДАНИЕ ТАБЛИЦ (если не существуют)
# ============================================================
def _create_tables():
    with _tx() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS stock (
                part_no   INTEGER PRIMARY KEY,
                quantity  INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS stock_loc (
                part_no   INTEGER NOT NULL,
                warehouse TEXT    NOT NULL,
                quantity  INTEGER NOT NULL DEFAULT 0,
                place     TEXT    NOT NULL DEFAULT '',
                PRIMARY KEY (part_no, warehouse)
            );

            CREATE TABLE IF NOT EXISTS parts (
                part_no   INTEGER PRIMARY KEY,
                cat       TEXT    NOT NULL,
                name      TEXT    NOT NULL,
                price     REAL    NOT NULL,
                demand    INTEGER NOT NULL,
                lead_time INTEGER NOT NULL,
                sigma     REAL    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS movements (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                dt          TEXT    NOT NULL,
                part_no     INTEGER NOT NULL,
                part_name   TEXT    NOT NULL,
                operation   TEXT    NOT NULL,
                qty         INTEGER NOT NULL,
                balance     INTEGER NOT NULL,
                location    TEXT,
                responsible TEXT,
                note        TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_movements_dt
                ON movements (dt DESC);

            CREATE INDEX IF NOT EXISTS idx_movements_part
                ON movements (part_no);

            CREATE TABLE IF NOT EXISTS meta (
                key   TEXT PRIMARY KEY,
                value TEXT
            );
        """)


def _reset_if_new_dataset():
    """
    Если в базе остались данные другого набора позиций (например, старые
    35 позиций), делает копию posuda_old_<время>.db и очищает данные,
    чтобы старые остатки не легли на новые номера позиций.
    """
    import shutil
    from datetime import datetime

    conn = _connect()
    try:
        row = conn.execute("SELECT value FROM meta WHERE key='dataset'").fetchone()
        current = row["value"] if row else None
        if current == DATASET_ID:
            return
        has_data = (conn.execute("SELECT COUNT(*) FROM stock").fetchone()[0]
                    or conn.execute("SELECT COUNT(*) FROM movements").fetchone()[0])
        if has_data:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            old_copy = DB_PATH.with_name(f"posuda_old_{stamp}.db")
            dst = sqlite3.connect(old_copy)
            try:
                conn.backup(dst)
            except sqlite3.Error:
                dst.close()
                shutil.copy2(DB_PATH, old_copy)
            else:
                dst.close()
            print(f"[reset] старая база сохранена: {old_copy.name}")
        conn.execute("DELETE FROM stock")
        conn.execute("DELETE FROM stock_loc")
        conn.execute("DELETE FROM parts")
        conn.execute("DELETE FROM movements")
        conn.execute("DELETE FROM sqlite_sequence WHERE name='movements'")
        conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('dataset', ?)",
                     (DATASET_ID,))
        conn.commit()
    finally:
        conn.close()


# ============================================================
# ЗАГРУЗКА
# ============================================================
def load_state():
    """
    Загрузить кэш (позиции, остатки, места, журнал) из БД.
    Если БД нет — создаёт со стартовыми значениями.
    Старая база (без складов) переносится автоматически: весь остаток
    попадает на склад «Белая мойка», дальше его можно переместить.
    """
    _create_tables()
    _reset_if_new_dataset()

    with _tx() as conn:
        # --- позиции, добавленные пользователем ---
        known = {p[1] for p in PARTS_DATA}
        for r in conn.execute("SELECT * FROM parts ORDER BY part_no").fetchall():
            if r["part_no"] not in known:
                PARTS_DATA.append((r["cat"], r["part_no"], r["name"], r["price"],
                                   r["demand"], round(r["price"] * r["demand"], 2),
                                   r["lead_time"], r["sigma"]))
                STOCK.setdefault(r["part_no"], 0)
            USER_PARTS.add(r["part_no"])

        # --- общий остаток ---
        rows = conn.execute("SELECT part_no, quantity FROM stock").fetchall()
        if rows:
            for row in rows:
                if row["part_no"] in STOCK:
                    STOCK[row["part_no"]] = max(0, row["quantity"])
        else:
            conn.executemany(
                "INSERT OR IGNORE INTO stock (part_no, quantity) VALUES (?, ?)",
                [(no, qty) for no, qty in STOCK.items()],
            )

        # --- остатки по складам ---
        STOCK_LOC.clear()
        PLACE.clear()
        for r in conn.execute(
                "SELECT part_no, warehouse, quantity, place FROM stock_loc").fetchall():
            STOCK_LOC.setdefault(r["part_no"], {})[r["warehouse"]] = max(0, r["quantity"])
            PLACE.setdefault(r["part_no"], {})[r["warehouse"]] = r["place"] or ""

        # миграция: позиции без записей по складам → всё в «Белую мойку»
        for no in list(STOCK):
            if no not in STOCK_LOC:
                qty = STOCK[no]
                conn.execute(
                    "INSERT OR IGNORE INTO stock_loc (part_no, warehouse, quantity, place) "
                    "VALUES (?, ?, ?, '')", (no, DEFAULT_WH, qty))
                STOCK_LOC[no] = {DEFAULT_WH: qty}
                PLACE[no] = {DEFAULT_WH: ""}

        # источник истины — остатки по складам
        for no in STOCK:
            total = sum(STOCK_LOC.get(no, {}).values())
            if STOCK[no] != total:
                STOCK[no] = total
                conn.execute("UPDATE stock SET quantity = ? WHERE part_no = ?", (total, no))

        rows = conn.execute("""
            SELECT dt, part_no, part_name, operation,
                   qty, balance, location, responsible, note
            FROM movements
            ORDER BY id ASC
        """).fetchall()
        MOVEMENTS[:] = [tuple(row) for row in rows]


# ============================================================
# ЗАПРОСЫ К КЭШУ
# ============================================================
def get_part(part_no: int):
    return next((p for p in PARTS_DATA if p[1] == part_no), None)


def qty_in(part_no: int, warehouse: str) -> int:
    return STOCK_LOC.get(part_no, {}).get(warehouse, 0)


def place_of(part_no: int, warehouse: str) -> str:
    return PLACE.get(part_no, {}).get(warehouse, "")


def part_locations(part_no: int) -> list[tuple[str, int, str]]:
    """[(склад, кол-во, место)] в порядке WAREHOUSES, только где есть остаток."""
    locs = STOCK_LOC.get(part_no, {})
    return [(w, locs[w], place_of(part_no, w))
            for w in WAREHOUSES if locs.get(w, 0) > 0]


def location_label(part_no: int) -> str:
    """Короткая строка «где лежит» для таблиц."""
    here = part_locations(part_no)
    if not here:
        # остатка нет нигде — показываем склад, к которому позиция привязана
        known = [w for w in WAREHOUSES if w in STOCK_LOC.get(part_no, {})]
        return known[0] if known else "—"
    if len(here) == 1:
        w, _, place = here[0]
        return f"{w} · {place}" if place else w
    return " · ".join(f"{w} {q}" for w, q, _ in here)


def warehouse_items(warehouse: str, with_zero: bool = False):
    """Позиции склада: [(part, qty, place)]. Нулевые — только если with_zero
    или у них задано место."""
    result = []
    for p in PARTS_DATA:
        locs = STOCK_LOC.get(p[1], {})
        if warehouse not in locs:
            continue
        qty = locs[warehouse]
        place = place_of(p[1], warehouse)
        if qty > 0 or with_zero or place:
            result.append((p, qty, place))
    return result


def warehouse_totals() -> dict[str, dict]:
    """Сводка по складам: позиций, единиц, стоимость, позиций ниже ROP."""
    from utils.formulas import get_rop
    res = {w: {"items": 0, "units": 0, "value": 0.0, "danger": 0} for w in WAREHOUSES}
    for p in PARTS_DATA:
        for w, q in STOCK_LOC.get(p[1], {}).items():
            if q > 0 and w in res:
                res[w]["items"] += 1
                res[w]["units"] += q
                res[w]["value"] += q * p[3]
                if STOCK.get(p[1], 0) <= get_rop(p):
                    res[w]["danger"] += 1
    return res


# ============================================================
# ЗАПИСЬ: вспомогательное
# ============================================================
def _upsert_loc(conn, part_no, warehouse, qty=None, place=None):
    conn.execute(
        "INSERT OR IGNORE INTO stock_loc (part_no, warehouse, quantity, place) "
        "VALUES (?, ?, 0, '')", (part_no, warehouse))
    if qty is not None:
        conn.execute("UPDATE stock_loc SET quantity = ? WHERE part_no = ? AND warehouse = ?",
                     (qty, part_no, warehouse))
    if place is not None:
        conn.execute("UPDATE stock_loc SET place = ? WHERE part_no = ? AND warehouse = ?",
                     (place, part_no, warehouse))


def _check_wh(warehouse):
    if warehouse not in WAREHOUSES:
        raise ValueError(f"Неизвестный склад: {warehouse}")


def _log(conn, dt, no, name, op, qty, balance, location, resp, note):
    conn.execute("""
        INSERT INTO movements
            (dt, part_no, part_name, operation, qty, balance,
             location, responsible, note)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (dt, no, name, op, qty, balance, location, resp, note))
    MOVEMENTS.append((dt, no, name, op, qty, balance, location, resp, note))


# ============================================================
# ПРИЁМ / ВЫДАЧА
# ============================================================
def apply_operation(part_no: int, op: str, warehouse: str, qty: int,
                    responsible: str, note: str, dt: str) -> int:
    """
    Приём (op='IN') или выдача (op='OUT') на конкретном складе.
    Возвращает новый ОБЩИЙ остаток. При ошибке — ValueError с текстом для пользователя.
    """
    _check_wh(warehouse)
    p = get_part(part_no)
    if p is None:
        raise ValueError("Позиция не найдена")
    if qty <= 0:
        raise ValueError("Количество должно быть 1 или больше")

    here = qty_in(part_no, warehouse)
    if op == "OUT":
        if here < qty:
            raise ValueError(
                f"Недостаточно на складе «{warehouse}»!\n"
                f"Там: {here} ед., запрошено: {qty} ед.")
        new_here, new_total, op_text = here - qty, STOCK[part_no] - qty, OP_OUT
    else:
        new_here, new_total, op_text = here + qty, STOCK[part_no] + qty, OP_IN

    with _tx() as conn:
        _upsert_loc(conn, part_no, warehouse, qty=new_here)
        conn.execute("UPDATE stock SET quantity = ? WHERE part_no = ?", (new_total, part_no))
        _log(conn, dt, part_no, p[2], op_text, qty, new_total, warehouse, responsible, note)

    STOCK_LOC.setdefault(part_no, {})[warehouse] = new_here
    PLACE.setdefault(part_no, {}).setdefault(warehouse, "")
    STOCK[part_no] = new_total
    return new_total


# ============================================================
# ПЕРЕМЕЩЕНИЕ МЕЖДУ СКЛАДАМИ
# ============================================================
def transfer(part_no: int, src: str, dst: str, qty: int,
             responsible: str, note: str, dt: str) -> None:
    _check_wh(src)
    _check_wh(dst)
    p = get_part(part_no)
    if p is None:
        raise ValueError("Позиция не найдена")
    if src == dst:
        raise ValueError("Склады «Откуда» и «Куда» совпадают")
    if qty <= 0:
        raise ValueError("Количество должно быть 1 или больше")
    have = qty_in(part_no, src)
    if have < qty:
        raise ValueError(f"На складе «{src}» только {have} ед.")

    new_src, new_dst = have - qty, qty_in(part_no, dst) + qty
    with _tx() as conn:
        _upsert_loc(conn, part_no, src, qty=new_src)
        _upsert_loc(conn, part_no, dst, qty=new_dst)
        _log(conn, dt, part_no, p[2], OP_MOVE, qty, STOCK[part_no],
             f"{src} → {dst}", responsible, note)

    STOCK_LOC[part_no][src] = new_src
    STOCK_LOC[part_no][dst] = new_dst
    PLACE.setdefault(part_no, {}).setdefault(src, "")
    PLACE[part_no].setdefault(dst, "")


def set_place(part_no: int, warehouse: str, place: str) -> None:
    """Изменить «место» позиции на складе (стеллаж, полка, ячейка — текст)."""
    _check_wh(warehouse)
    place = " ".join(place.split())
    with _tx() as conn:
        _upsert_loc(conn, part_no, warehouse, place=place)
    STOCK_LOC.setdefault(part_no, {}).setdefault(warehouse, 0)
    PLACE.setdefault(part_no, {})[warehouse] = place


# ============================================================
# НОВАЯ ПОСУДА
# ============================================================
def classify(annual_cost: float) -> str:
    """ABC-категория новой позиции — по границам, которые уже есть в справочнике."""
    min_a = min((p[5] for p in PARTS_DATA if p[0] == "A"), default=None)
    min_b = min((p[5] for p in PARTS_DATA if p[0] == "B"), default=None)
    if min_a is not None and annual_cost >= min_a:
        return "A"
    if min_b is not None and annual_cost >= min_b:
        return "B"
    return "C"


def add_part(name: str, price: float, qty: int, warehouse: str, place: str = "",
             demand: int | None = None, lead_time: int | None = None,
             responsible: str = "", dt: str | None = None) -> tuple:
    """
    Добавить новую позицию посуды. Возвращает строку для PARTS_DATA.
    demand / lead_time необязательны: если не заданы — считаются по тем же
    допущениям, что и при загрузке из 1С (30% от остатка в год; 7/14 дней).
    """
    from datetime import datetime

    name = " ".join(str(name).split())
    if not name:
        raise ValueError("Введите наименование посуды")
    if any(p[2].lower() == name.lower() for p in PARTS_DATA):
        raise ValueError(f"Позиция «{name}» уже есть в списке")
    if price < 0:
        raise ValueError("Цена не может быть отрицательной")
    if qty < 0:
        raise ValueError("Количество не может быть отрицательным")
    _check_wh(warehouse)

    if demand is None:
        demand = max(1, round(qty * DEMAND_RATE))
    if demand <= 0:
        raise ValueError("Годовой расход должен быть больше 0")
    if lead_time is None:
        lead_time = LT_EXPENSIVE if price >= PRICE_EXPENSIVE else LT_DEFAULT
    if lead_time <= 0:
        raise ValueError("Срок поставки должен быть больше 0 дней")

    sigma = round(SIGMA_RATIO * demand / 365, 3)
    annual = round(price * demand, 2)
    cat = classify(annual)
    no = max((p[1] for p in PARTS_DATA), default=0) + 1
    place = " ".join(place.split())
    dt = dt or datetime.now().strftime("%Y-%m-%d %H:%M")

    with _tx() as conn:
        conn.execute(
            "INSERT INTO parts (part_no, cat, name, price, demand, lead_time, sigma) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (no, cat, name, price, demand, lead_time, sigma))
        conn.execute("INSERT INTO stock (part_no, quantity) VALUES (?, 0)", (no,))
        _upsert_loc(conn, no, warehouse, qty=0, place=place)

    row = (cat, no, name, price, demand, annual, lead_time, sigma)
    PARTS_DATA.append(row)
    USER_PARTS.add(no)
    STOCK[no] = 0
    STOCK_LOC[no] = {warehouse: 0}
    PLACE[no] = {warehouse: place}

    if qty > 0:
        apply_operation(no, "IN", warehouse, qty, responsible or "—", "Новая позиция", dt)
    return row


# ============================================================
# СТАТИСТИКА ИЗ БД (через SQL)
# ============================================================
def get_movement_stats() -> dict:
    """Сводная статистика по операциям."""
    with _tx() as conn:
        total = conn.execute("SELECT COUNT(*) FROM movements").fetchone()[0]
        in_count = conn.execute(
            "SELECT COUNT(*) FROM movements WHERE operation LIKE '%ПРИЁМ%'"
        ).fetchone()[0]
        out_count = conn.execute(
            "SELECT COUNT(*) FROM movements WHERE operation LIKE '%ВЫДАЧА%'"
        ).fetchone()[0]
        move_count = conn.execute(
            "SELECT COUNT(*) FROM movements WHERE operation LIKE '%ПЕРЕМЕЩ%'"
        ).fetchone()[0]
        today_count = conn.execute(
            "SELECT COUNT(*) FROM movements WHERE dt LIKE ?",
            (f"{__import__('datetime').date.today()}%",),
        ).fetchone()[0]
    return {
        "total":      total,
        "in_count":   in_count,
        "out_count":  out_count,
        "move_count": move_count,
        "today":      today_count,
    }


def get_movements_for_part(part_no: int) -> list[tuple]:
    """Все операции по конкретной позиции."""
    with _tx() as conn:
        rows = conn.execute("""
            SELECT dt, part_no, part_name, operation,
                   qty, balance, location, responsible, note
            FROM movements
            WHERE part_no = ?
            ORDER BY id DESC
        """, (part_no,)).fetchall()
    return [tuple(row) for row in rows]


# ============================================================
# МИГРАЦИЯ ИЗ СТАРОГО JSON (один раз)
# ============================================================
def migrate_from_json():
    """
    Если есть posuda.state.json — переносит данные в SQLite,
    затем переименовывает json в .bak. Остатки попадают в «Белую мойку».
    """
    import json
    json_path = Path(__file__).parents[1] / "posuda.state.json"
    if not json_path.exists():
        return
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        with _tx() as conn:
            for key, val in data.get("stock", {}).items():
                no, qty = int(key), max(0, int(val))
                if no not in STOCK:
                    continue
                conn.execute("UPDATE stock SET quantity = ? WHERE part_no = ?", (qty, no))
                conn.execute("UPDATE stock_loc SET quantity = 0 WHERE part_no = ?", (no,))
                _upsert_loc(conn, no, DEFAULT_WH, qty=qty)
                STOCK[no] = qty
                STOCK_LOC[no] = {w: 0 for w in STOCK_LOC.get(no, {})}
                STOCK_LOC[no][DEFAULT_WH] = qty
                PLACE.setdefault(no, {}).setdefault(DEFAULT_WH, "")
            for row in data.get("movements", []):
                if isinstance(row, list) and len(row) >= 9:
                    conn.execute("""
                        INSERT INTO movements
                            (dt, part_no, part_name, operation, qty,
                             balance, location, responsible, note)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, row[:9])
        json_path.rename(json_path.with_suffix(".json.bak"))
        print("[migration] posuda.state.json → posuda.db миграция завершена")
    except Exception as exc:
        print(f"[migration] Ошибка: {exc}")


# ============================================================
# SAVE STATE — для обратной совместимости
# ============================================================
def save_state():
    """
    Записать все текущие значения в БД.
    Операции пишутся автоматически, поэтому эта функция — резервная.
    """
    try:
        with _tx() as conn:
            conn.executemany(
                "UPDATE stock SET quantity = ? WHERE part_no = ?",
                [(qty, no) for no, qty in STOCK.items()],
            )
    except Exception as exc:
        messagebox.showerror("Ошибка", f"Ошибка записи в БД:\n{exc}")
