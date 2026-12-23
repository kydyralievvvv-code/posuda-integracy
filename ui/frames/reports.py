import csv
import shutil
import sqlite3
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import ttk, messagebox, filedialog

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from config import (
    BG_DARK, BG_CARD, BG_LIGHT, ACCENT, GREEN, YELLOW, WHITE, GRAY,
    CAT_A, CAT_B, CAT_C, RED_WARN,
    FONT_TITLE, FONT_HEAD, FONT_NORMAL, FONT_SMALL,
)
from data.parts_data import PARTS_DATA
from models.inventory import DB_PATH, STOCK, MOVEMENTS, register_refresh, location_label, op_tag, warehouse_items, WAREHOUSES
from utils.formulas import fmt, eoq_f, get_rop, sku


EXPORT_DIR = Path(__file__).parents[2] / "exports"


def _status_for_part(part):
    stock_now = STOCK.get(part[1], 0)
    rop_val = get_rop(part)
    if stock_now <= rop_val:
        return "Нужен закуп", "danger"
    if stock_now <= rop_val * 1.5:
        return "Мало", "warn"
    return "Норма", "ok"


def _order_qty(part):
    holding = 0.22 * part[3]
    return max(1, round(eoq_f(part[4], 800, holding)))


def _ask_export_path(filename):
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return filedialog.asksaveasfilename(
        title="Сохранить файл",
        initialfile=f"{filename}_{stamp}.xlsx",
        defaultextension=".xlsx",
        filetypes=[
            ("Файл Excel", "*.xlsx"),
            ("Файл CSV", "*.csv"),
        ],
    )


def _write_csv(path, headers, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        writer.writerows(rows)
    return path


def _write_xlsx(path, sheet_name, headers, rows):
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]

    ws.append(headers)
    for row in rows:
        ws.append(row)

    header_fill = PatternFill("solid", fgColor="F7EDF2")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="1F2328")
        cell.fill = header_fill

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    for column_cells in ws.columns:
        values = [str(cell.value) if cell.value is not None else "" for cell in column_cells]
        width = min(max(max(len(value) for value in values) + 2, 10), 40)
        ws.column_dimensions[get_column_letter(column_cells[0].column)].width = width

    wb.save(path)
    return path


def _save_export(filename, sheet_name, headers, rows):
    selected = _ask_export_path(filename)
    if not selected:
        return None

    path = Path(selected)
    if path.suffix.lower() == ".csv":
        return _write_csv(path, headers, rows)
    if path.suffix.lower() != ".xlsx":
        path = path.with_suffix(".xlsx")
    return _write_xlsx(path, sheet_name, headers, rows)


def _backup_db(dst):
    try:
        with sqlite3.connect(DB_PATH) as source, sqlite3.connect(dst) as target:
            source.backup(target)
    except sqlite3.Error:
        shutil.copy2(DB_PATH, dst)
    return dst


def build(parent: tk.Frame, frames: dict) -> tk.Frame:
    rep = tk.Frame(parent, bg=BG_DARK)
    frames["reports"] = rep

    tk.Label(rep, text="Отчёт и экспорт",
             font=FONT_TITLE, bg=BG_DARK, fg=WHITE).pack(anchor="w", padx=12, pady=(10, 6))
    tk.Label(rep, text="Управленческая сводка: план закупа, стоимость запаса и журнал движений.",
             font=FONT_NORMAL, bg=BG_DARK, fg=GRAY).pack(anchor="w", padx=12, pady=(10, 8))

    kpi_row = tk.Frame(rep, bg=BG_DARK)
    kpi_row.pack(fill="x", pady=5)

    kpi_labels = {}

    def make_kpi(key, title, color, sub):
        card = tk.Frame(kpi_row, bg=BG_CARD, highlightthickness=1,
                        highlightbackground=BG_LIGHT)
        card.pack(side="left", fill="x", expand=True, padx=4, ipadx=8, ipady=8)
        tk.Label(card, text=title, font=FONT_SMALL, bg=BG_CARD, fg=GRAY).pack(pady=(7, 2))
        lbl = tk.Label(card, text="0", font=("Helvetica", 16, "bold"), bg=BG_CARD, fg=color)
        lbl.pack()
        tk.Label(card, text=sub, font=FONT_SMALL, bg=BG_CARD, fg=GRAY).pack(pady=(1, 7))
        kpi_labels[key] = lbl

    make_kpi("value", "Стоимость склада", GREEN, "сом")
    make_kpi("order", "Нужен закуп", RED_WARN, "позиций")
    make_kpi("warn", "Мало запаса", YELLOW, "позиций")
    make_kpi("moves", "Операций", ACCENT, "в журнале")

    action_row = tk.Frame(rep, bg=BG_DARK)
    action_row.pack(fill="x", pady=(8, 5))

    status_var = tk.StringVar(value="")
    tk.Label(rep, textvariable=status_var, font=FONT_SMALL,
             bg=BG_DARK, fg=GREEN).pack(anchor="w", padx=12)

    def info_export(path):
        if path:
            status_var.set(f"Файл сохранён: {path.name}")

    def export_stock():
        rows = []
        for p in PARTS_DATA:
            status, _ = _status_for_part(p)
            stock_now = STOCK.get(p[1], 0)
            rows.append([
                p[0], sku(p), p[1], p[2], location_label(p[1]), stock_now,
                f"{get_rop(p):.0f}", status, p[3], stock_now * p[3],
            ])
        path = _save_export(
            "otchet_zapasa",
            "Запас",
            ["категория", "sku", "номер", "наименование", "где_лежит", "запас", "rop", "статус", "цена", "стоимость_запаса"],
            rows,
        )
        info_export(path)

    def export_orders():
        rows = []
        for p in PARTS_DATA:
            status, tag = _status_for_part(p)
            if tag == "ok":
                continue
            rows.append([
                p[0], sku(p), p[1], p[2], location_label(p[1]), STOCK.get(p[1], 0),
                f"{get_rop(p):.0f}", _order_qty(p), status,
            ])
        path = _save_export(
            "plan_zakupa",
            "План закупа",
            ["категория", "sku", "номер", "наименование", "где_лежит", "запас", "rop", "рекомендуемый_объём", "статус"],
            rows,
        )
        info_export(path)

    def export_movements():
        path = _save_export(
            "zhurnal_dvizhenii",
            "Журнал движений",
            ["дата_время", "номер", "наименование", "операция", "кол-во", "остаток", "склад", "ответственный", "примечание"],
            MOVEMENTS,
        )
        info_export(path)

    def export_by_warehouse():
        rows = []
        for w in WAREHOUSES:
            for p, qty, place in warehouse_items(w):
                rows.append([w, place, sku(p), p[1], p[2], qty, p[3], qty * p[3]])
        path = _save_export(
            "ostatki_po_skladam",
            "По складам",
            ["склад", "место", "sku", "номер", "наименование", "кол-во", "цена", "стоимость"],
            rows,
        )
        info_export(path)

    def backup_db():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        selected = filedialog.asksaveasfilename(
            title="Сохранить backup базы",
            initialfile=f"posuda_backup_{stamp}.db",
            defaultextension=".db",
            filetypes=[("База SQLite", "*.db")],
        )
        if selected:
            info_export(_backup_db(Path(selected)))

    for text, command, color in [
        ("Запас → файл", export_stock, BG_LIGHT),
        ("План закупа → файл", export_orders, BG_LIGHT),
        ("По складам → файл", export_by_warehouse, BG_LIGHT),
        ("Журнал → файл", export_movements, ACCENT),
        ("Backup базы", backup_db, BG_CARD),
    ]:
        tk.Button(action_row, text=text, font=FONT_HEAD,
                  bg=color, fg=WHITE,
                  bd=0, padx=14, pady=8, cursor="hand2",
                  command=command).pack(side="left", padx=5)

    body = tk.Frame(rep, bg=BG_DARK)
    body.pack(fill="both", expand=True, pady=(5, 0))

    left = tk.Frame(body, bg=BG_DARK)
    left.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg=BG_DARK)
    right.pack(side="left", fill="both", expand=True, padx=(12, 0))

    tk.Label(left, text="План закупа", font=FONT_HEAD, bg=BG_DARK, fg=WHITE).pack(anchor="w")
    order_tree = ttk.Treeview(
        left, style="Dark.Treeview",
        columns=("cat", "name", "loc", "stock", "rop", "q", "status"),
        show="headings", height=17,
    )
    for col, txt, w in [
        ("cat", "Кат.", 45), ("name", "Наименование", 210), ("loc", "Где лежит", 200),
        ("stock", "Запас", 70), ("rop", "ROP", 65), ("q", "Q*", 60),
        ("status", "Статус", 95),
    ]:
        order_tree.heading(col, text=txt)
        order_tree.column(col, width=w, anchor="center" if col != "name" else "w")
    order_tree.tag_configure("danger", foreground=RED_WARN)
    order_tree.tag_configure("warn", foreground=YELLOW)
    order_tree.pack(fill="both", expand=True, pady=(4, 0))

    tk.Label(right, text="Последние операции", font=FONT_HEAD, bg=BG_DARK, fg=WHITE).pack(anchor="w")
    move_tree = ttk.Treeview(
        right, style="Dark.Treeview",
        columns=("dt", "name", "op", "qty", "balance", "resp"),
        show="headings", height=17,
    )
    for col, txt, w in [
        ("dt", "Дата", 115), ("name", "Наименование", 195), ("op", "Операция", 125),
        ("qty", "Кол-во", 55), ("balance", "Остаток", 65), ("resp", "Ответств.", 90),
    ]:
        move_tree.heading(col, text=txt)
        move_tree.column(col, width=w, anchor="center" if col not in ("name", "resp") else "w")
    move_tree.tag_configure("in", foreground=CAT_C)
    move_tree.tag_configure("out", foreground=CAT_A)
    move_tree.tag_configure("move", foreground=YELLOW)
    move_tree.pack(fill="both", expand=True, pady=(4, 0))

    def refresh():
        total_value = sum(STOCK.get(p[1], 0) * p[3] for p in PARTS_DATA)
        danger = warn = 0
        for p in PARTS_DATA:
            _, tag = _status_for_part(p)
            danger += tag == "danger"
            warn += tag == "warn"
        kpi_labels["value"].configure(text=f"{fmt(total_value)}")
        kpi_labels["order"].configure(text=str(danger))
        kpi_labels["warn"].configure(text=str(warn))
        kpi_labels["moves"].configure(text=str(len(MOVEMENTS)))

        for row in order_tree.get_children():
            order_tree.delete(row)
        for p in PARTS_DATA:
            status, tag = _status_for_part(p)
            if tag == "ok":
                continue
            order_tree.insert(
                "", "end",
                values=(p[0], p[2], location_label(p[1]), STOCK.get(p[1], 0),
                        f"{get_rop(p):.0f}", _order_qty(p), status),
                tags=(tag,),
            )

        for row in move_tree.get_children():
            move_tree.delete(row)
        for m in reversed(MOVEMENTS[-50:]):
            tag = op_tag(m[3])
            move_tree.insert("", "end",
                             values=(m[0], m[2], m[3], m[4], m[5], m[7]),
                             tags=(tag,))

    register_refresh(refresh)
    refresh()
    return rep
