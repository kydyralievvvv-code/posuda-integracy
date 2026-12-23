import tkinter as tk
from tkinter import ttk
from datetime import datetime

from config import (
    BG_DARK, BG_CARD, BG_LIGHT,
    GREEN, YELLOW, WHITE, GRAY, CAT_C, RED_WARN,
    FONT_TITLE, FONT_HEAD, FONT_SMALL,
)
from data.parts_data import PARTS_DATA
from models.inventory import STOCK, MOVEMENTS, register_refresh, location_label, op_tag, warehouse_totals, WAREHOUSES
from utils.formulas import fmt, get_rop


def build(parent: tk.Frame, frames: dict) -> tk.Frame:
    dash = tk.Frame(parent, bg=BG_DARK)
    frames["dashboard"] = dash

    tk.Label(dash, text="Главная",
             font=FONT_TITLE, bg=BG_DARK, fg=WHITE).pack(anchor="w", padx=12, pady=(10, 8))

    # ---- KPI row ----
    kpi_row = tk.Frame(dash, bg=BG_DARK)
    kpi_row.pack(fill="x", pady=5)

    def make_kpi(parent, title, value, color, sub):
        card = tk.Frame(parent, bg=BG_CARD, highlightthickness=1,
                        highlightbackground=BG_LIGHT)
        card.pack(side="left", fill="both", expand=True, padx=4, ipadx=8, ipady=8)
        tk.Label(card, text=title, font=FONT_SMALL, bg=BG_CARD, fg=GRAY).pack(pady=(6, 1))
        lbl = tk.Label(card, text=value, font=("Helvetica", 14, "bold"), bg=BG_CARD, fg=color)
        lbl.pack()
        sub_lbl = tk.Label(card, text=sub, font=FONT_SMALL, bg=BG_CARD, fg=GRAY)
        sub_lbl.pack(pady=(1, 6))
        return lbl, sub_lbl

    make_kpi(kpi_row, "Всего позиций", str(len(PARTS_DATA)), GREEN, "наименований")
    lbl_stock_value, _ = make_kpi(kpi_row, "Стоимость склада", "0 сом", YELLOW, "запас на складе")
    lbl_warn, _ = make_kpi(kpi_row, "⚠️  Ниже ROP", "0", RED_WARN, "позиций — нужен закуп!")
    lbl_moves, _ = make_kpi(kpi_row, "Операций", "0", GREEN, "за сегодня")

    # ---- Warning tree ----
    tk.Label(dash, text="Позиции ниже точки перезаказа (ROP)",
             font=FONT_HEAD, bg=BG_DARK, fg=RED_WARN).pack(anchor="w", pady=(12, 4))

    warn_tree = ttk.Treeview(
        dash, style="Dark.Treeview",
        columns=("cat", "name", "loc", "stock", "rop", "diff"),
        show="headings", height=7,
    )
    for col, txt, w in [
        ("cat", "Кат.", 50), ("name", "Наименование посуды", 240),
        ("loc", "Где лежит", 200), ("stock", "Текущий запас", 110),
        ("rop", "Уровень ROP", 100), ("diff", "Разница", 80),
    ]:
        warn_tree.heading(col, text=txt)
        warn_tree.column(col, width=w, anchor="center" if col != "name" else "w")
    warn_tree.pack(fill="x", pady=3)
    warn_tree.tag_configure("danger", foreground=RED_WARN)

    # ---- Last movements ----
    tk.Label(dash, text="Последние операции",
             font=FONT_HEAD, bg=BG_DARK, fg=WHITE).pack(anchor="w", pady=(12, 4))

    move_tree = ttk.Treeview(
        dash, style="Dark.Treeview",
        columns=("dt", "name", "op", "qty", "balance", "resp"),
        show="headings", height=6,
    )
    for col, txt, w in [
        ("dt", "Дата/Время", 130), ("name", "Наименование посуды", 250),
        ("op", "Операция", 130), ("qty", "Кол-во", 70),
        ("balance", "Остаток", 70), ("resp", "Ответственный", 120),
    ]:
        move_tree.heading(col, text=txt)
        move_tree.column(col, width=w,
                         anchor="center" if col not in ("name", "resp") else "w")
    move_tree.pack(fill="x", pady=3)
    move_tree.tag_configure("in", foreground=CAT_C)
    move_tree.tag_configure("out", foreground=RED_WARN)
    move_tree.tag_configure("move", foreground=YELLOW)

    def refresh():
        warn_count = sum(1 for p in PARTS_DATA if STOCK.get(p[1], 0) <= get_rop(p))
        today = datetime.now().strftime("%Y-%m-%d")
        today_moves = sum(1 for m in MOVEMENTS if m[0].startswith(today))
        stock_value = sum(STOCK.get(p[1], 0) * p[3] for p in PARTS_DATA)
        lbl_stock_value.configure(text=fmt(stock_value) + " сом")
        lbl_warn.configure(text=str(warn_count), fg=RED_WARN if warn_count > 0 else CAT_C)
        lbl_moves.configure(text=str(today_moves))

        for row in warn_tree.get_children():
            warn_tree.delete(row)
        for p in PARTS_DATA:
            stock_now = STOCK.get(p[1], 0)
            rop_val = get_rop(p)
            if stock_now <= rop_val:
                diff = stock_now - rop_val
                loc = location_label(p[1])
                warn_tree.insert("", "end",
                                 values=(p[0], p[2], loc,
                                         fmt(stock_now), f"{rop_val:.0f}", f"{diff:.0f}"),
                                 tags=("danger",))

        for row in move_tree.get_children():
            move_tree.delete(row)
        for m in reversed(MOVEMENTS[-8:]):
            tag = op_tag(m[3])
            move_tree.insert("", "end",
                             values=(m[0], m[2], m[3], m[4], m[5], m[7]),
                             tags=(tag,))

    register_refresh(refresh)
    refresh()
    return dash
