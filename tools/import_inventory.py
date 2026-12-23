"""
tools/import_inventory.py — загрузка инвентаризации из 1С (.xls) в data/parts_data.py

Запуск (из папки posuda):
    python -m pip install xlrd
    python tools/import_inventory.py data/source/inventory_127_2026-09-26.xls

Что берётся из файла:
    наименование, цена, остаток «по факту» (если пусто — 0)

Чего в файле НЕТ, поэтому задано допущениями (см. блок ДОПУЩЕНИЯ ниже):
    годовой спрос D, срок поставки LT, разброс спроса σd
Замените допущения реальными данными, когда они появятся.

После запуска будет перезаписан data/parts_data.py.
При следующем старте программа сама сделает копию старой posuda.db
и начнёт с чистой базы (см. DATASET_ID).
"""
import math
import re
import sys
from datetime import date
from pathlib import Path

import xlrd

# ============================================================
# ДОПУЩЕНИЯ (в файле инвентаризации этих данных нет)
# ============================================================
DEMAND_RATE = 0.30      # годовой расход (бой/потери/замена) = 30% от остатка по факту
SIGMA_RATIO = 0.50      # σd = 50% от среднего дневного спроса
LT_DEFAULT = 7          # срок поставки, дней
LT_EXPENSIVE = 14       # срок поставки для позиций дороже PRICE_EXPENSIVE
PRICE_EXPENSIVE = 1000
ABC_A, ABC_B = 0.80, 0.95   # границы накопленной доли стоимости: A до 80%, B до 95%

OUT = Path(__file__).parents[1] / "data" / "parts_data.py"


def read_rows(xls_path):
    sh = xlrd.open_workbook(xls_path).sheet_by_index(0)
    # колонки найдём по заголовку, а не по номерам
    head = next(r for r in range(sh.nrows) if sh.cell_value(r, 1) == "№")
    cols = {}
    for c in range(sh.ncols):
        v = str(sh.cell_value(head, c)).strip()
        if v:
            cols[v] = c
    c_name, c_fact, c_book, c_price = (
        cols["Товар"], cols["Кол-во по факту"], cols["Кол-во по учету"], cols["Цена"])

    items, issues = [], []
    for r in range(head + 1, sh.nrows):
        n = sh.cell_value(r, 1)
        if not isinstance(n, float):
            continue
        name = re.sub(r"\s+", " ", str(sh.cell_value(r, c_name))).strip()
        fact = sh.cell_value(r, c_fact)
        book = sh.cell_value(r, c_book)
        price = sh.cell_value(r, c_price)
        fact = int(fact) if fact != "" else 0
        price = float(price) if price != "" else 0.0
        if price < 0:
            issues.append(f"№{int(n)} {name}: отрицательная цена {price} → взят модуль")
            price = abs(price)
        if price == 0:
            issues.append(f"№{int(n)} {name}: цена не указана (0)")
        if fact == 0:
            issues.append(f"№{int(n)} {name}: по факту 0 (по учёту {book:g}) → остаток 0")
        items.append(dict(src_no=int(n), name=name, price=round(price, 2), fact=fact,
                          book=int(book) if book != "" else 0))
    return items, issues


def build(items):
    for it in items:
        base = it["fact"] if it["fact"] > 0 else it["book"]
        it["D"] = max(1, round(base * DEMAND_RATE))
        it["lt"] = LT_EXPENSIVE if it["price"] >= PRICE_EXPENSIVE else LT_DEFAULT
        it["sigma"] = round(SIGMA_RATIO * it["D"] / 365, 3)
        it["annual"] = round(it["price"] * it["D"], 2)

    # ABC по накопленной доле годовой стоимости
    order = sorted(items, key=lambda x: (-x["annual"], x["name"].lower()))
    total = sum(i["annual"] for i in order) or 1
    cum = 0.0
    for it in order:
        share_before = cum / total
        it["cat"] = "A" if share_before < ABC_A else ("B" if share_before < ABC_B else "C")
        cum += it["annual"]

    # номера 1..N: сначала A, потом B, потом C, внутри по убыванию стоимости
    result = []
    no = 0
    for cat in "ABC":
        for it in (i for i in order if i["cat"] == cat):
            no += 1
            it["no"] = no
            result.append(it)
    return result


def write(items, source_name):
    dataset_id = f"supara-{Path(source_name).stem}"
    lines = [
        "# ==========================================================",
        f"# БАЗА ДАННЫХ — {len(items)} позиций посуды (инвентаризация склада «Супара»)",
        f"# Источник: {source_name}; сгенерировано tools/import_inventory.py {date.today()}",
        "# (кат, №, наименование, цена, год.спрос, год.стоим, LT дн, σd)",
        "# ВНИМАНИЕ: год.спрос, LT и σd — допущения, а не данные из 1С.",
        "# ==========================================================",
        f'DATASET_ID = "{dataset_id}"',
        "",
        "PARTS_DATA = [",
    ]
    for it in items:
        lines.append(
            f'    ({it["cat"]!r}, {it["no"]}, {it["name"]!r}, {it["price"]}, '
            f'{it["D"]}, {it["annual"]}, {it["lt"]}, {it["sigma"]}),')
    lines += ["]", "", "# Фактический остаток на дату инвентаризации (по факту)",
              "INITIAL_STOCK = {"]
    lines += [f'    {it["no"]}: {it["fact"]},' for it in items]
    lines += ["}", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Использование: python tools/import_inventory.py файл.xls")
    src = Path(sys.argv[1])
    items, issues = read_rows(src)
    items = build(items)
    write(items, src.name)
    cats = {c: sum(1 for i in items if i["cat"] == c) for c in "ABC"}
    print(f"Загружено позиций: {len(items)}  (A={cats['A']}, B={cats['B']}, C={cats['C']})")
    print(f"Стоимость по факту: {sum(i['fact'] * i['price'] for i in items):,.2f}")
    print(f"Записан файл: {OUT}")
    if issues:
        print("\nТребуют внимания:")
        print("\n".join(" - " + s for s in issues))
