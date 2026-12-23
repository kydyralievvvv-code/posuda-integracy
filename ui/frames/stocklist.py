import tkinter as tk
from tkinter import ttk

from config import (
    BG_DARK, BG_CARD, BG_LIGHT, WHITE, GRAY,
    CAT_B, CAT_C, RED_WARN,
    FONT_TITLE, FONT_NORMAL,
)
from data.parts_data import PARTS_DATA
from models.inventory import STOCK, register_refresh, location_label
from utils.formulas import fmt, get_rop, sku

ALL_COLUMNS = ("cat", "no", "sku", "name", "loc", "stock", "rop", "status", "price", "total_val")
COMPACT_COLUMNS = ("no", "name", "stock", "rop", "status")
FILTERS = ["Все", "⚠️ Ниже ROP", "A", "B", "C"]
SORTS = ["name", "stock", "rop", "status", "total_val"]


def build(parent: tk.Frame, frames: dict) -> tk.Frame:
    stock_frame = tk.Frame(parent, bg=BG_DARK)
    frames["stocklist"] = stock_frame

    tk.Label(stock_frame, text="Текущий запас",
             font=FONT_TITLE, bg=BG_DARK, fg=WHITE).pack(anchor="w", padx=12, pady=(10, 6))

    sf_filter = tk.Frame(stock_frame, bg=BG_DARK)
    sf_filter.pack(fill="x", pady=5)
    tk.Label(sf_filter, text="Поиск:", font=FONT_NORMAL, bg=BG_DARK, fg=WHITE).pack(side="left", padx=5)
    search_var = tk.StringVar()
    search_entry = tk.Entry(sf_filter, textvariable=search_var, font=FONT_NORMAL,
                            bg=BG_LIGHT, fg=WHITE, insertbackground=WHITE,
                            bd=0, width=26)
    search_entry.pack(side="left", padx=(4, 14), ipady=7)

    tk.Label(sf_filter, text="Показать:", font=FONT_NORMAL, bg=BG_DARK, fg=WHITE).pack(side="left", padx=5)
    sf_filter_var = tk.StringVar(value="Все")
    status_var = tk.StringVar(value="Все поля • без сортировки • цвет вкл")

    stock_tree = ttk.Treeview(
        stock_frame, style="Dark.Treeview",
        columns=ALL_COLUMNS,
        show="headings", height=20,
    )
    for col, txt, w in [
        ("cat", "Кат.", 50), ("no", "№", 40), ("sku", "SKU", 90),
        ("name", "Наименование посуды", 220), ("loc", "Где лежит", 200),
        ("stock", "Текущий запас", 110), ("rop", "ROP", 80),
        ("status", "Статус", 90), ("price", "Цена (сом)", 100),
        ("total_val", "Стоимость запаса", 120),
    ]:
        stock_tree.heading(col, text=txt)
        stock_tree.column(col, width=w, anchor="center" if col != "name" else "w")

    sc = ttk.Scrollbar(stock_frame, orient="vertical", command=stock_tree.yview)
    stock_tree.configure(yscrollcommand=sc.set)
    toolbar_state = {
        "compact": False,
        "color": True,
        "sort_index": -1,
        "filter_index": 0,
    }

    def apply_color_mode():
        if toolbar_state["color"]:
            stock_tree.tag_configure("danger", foreground=RED_WARN)
            stock_tree.tag_configure("warn", foreground=CAT_B)
            stock_tree.tag_configure("ok", foreground=CAT_C)
        else:
            stock_tree.tag_configure("danger", foreground=WHITE)
            stock_tree.tag_configure("warn", foreground=WHITE)
            stock_tree.tag_configure("ok", foreground=WHITE)

    def describe_toolbar_state():
        fields = "Компактно" if toolbar_state["compact"] else "Все поля"
        sort = SORTS[toolbar_state["sort_index"]] if toolbar_state["sort_index"] >= 0 else "без сортировки"
        color = "цвет вкл" if toolbar_state["color"] else "цвет выкл"
        status_var.set(f"{fields} • фильтр: {sf_filter_var.get()} • сортировка: {sort} • {color}")

    def _sort_key(row):
        sort_name = SORTS[toolbar_state["sort_index"]]
        p, stock_now, rop_val, tag, total_val = row
        if sort_name == "name":
            return p[2].lower()
        if sort_name == "stock":
            return stock_now
        if sort_name == "rop":
            return rop_val
        if sort_name == "status":
            return {"danger": 0, "warn": 1, "ok": 2}.get(tag, 3)
        if sort_name == "total_val":
            return total_val
        return p[1]

    def refresh():
        for row in stock_tree.get_children():
            stock_tree.delete(row)
        flt = sf_filter_var.get()
        query = search_var.get().strip().lower()
        rows = []
        for p in PARTS_DATA:
            stock_now = STOCK.get(p[1], 0)
            rop_val   = get_rop(p)
            loc       = location_label(p[1])
            total_val = stock_now * p[3]

            if stock_now <= rop_val:
                status = "⚠️ ЗАКАЗ!"; tag = "danger"
            elif stock_now <= rop_val * 1.5:
                status = "🟡 Мало";    tag = "warn"
            else:
                status = "✅ Норма";   tag = "ok"

            if flt == "⚠️ Ниже ROP" and tag != "danger":
                continue
            if flt in ("A", "B", "C") and p[0] != flt:
                continue
            if query and query not in p[2].lower() and query not in loc.lower() \
               and query not in sku(p).lower() and query != str(p[1]):
                continue

            rows.append((p, stock_now, rop_val, tag, total_val, loc, status))

        if toolbar_state["sort_index"] >= 0:
            rows.sort(key=lambda r: _sort_key((r[0], r[1], r[2], r[3], r[4])))

        for p, stock_now, rop_val, tag, total_val, loc, status in rows:
            stock_tree.insert("", "end",
                              values=(p[0], p[1], sku(p), p[2], loc,
                                      fmt(stock_now), f"{rop_val:.0f}",
                                      status, fmt(p[3]), fmt(total_val)),
                              tags=(tag,))
        describe_toolbar_state()

    for lbl in FILTERS:
        tk.Radiobutton(sf_filter, text=lbl, variable=sf_filter_var, value=lbl,
                       font=FONT_NORMAL, bg=BG_DARK, fg=GRAY,
                       selectcolor=BG_LIGHT, activebackground=BG_DARK,
                       command=refresh).pack(side="left", padx=8)

    search_var.trace_add("write", lambda *_: refresh())

    tk.Label(stock_frame, textvariable=status_var, font=("Helvetica", 9),
             bg=BG_DARK, fg=GRAY).pack(anchor="w", padx=12, pady=(0, 2))

    def toggle_fields(event=None):
        toolbar_state["compact"] = not toolbar_state["compact"]
        stock_tree.configure(displaycolumns=COMPACT_COLUMNS if toolbar_state["compact"] else ALL_COLUMNS)
        describe_toolbar_state()

    def cycle_filter(event=None):
        toolbar_state["filter_index"] = (FILTERS.index(sf_filter_var.get()) + 1) % len(FILTERS)
        sf_filter_var.set(FILTERS[toolbar_state["filter_index"]])
        refresh()

    def cycle_sort(event=None):
        toolbar_state["sort_index"] = (toolbar_state["sort_index"] + 1) % len(SORTS)
        refresh()

    def toggle_color(event=None):
        toolbar_state["color"] = not toolbar_state["color"]
        apply_color_mode()
        refresh()

    def focus_search(event=None):
        search_entry.focus_set()
        search_entry.select_range(0, "end")

    stock_frame.bind("<<ToggleFields>>", toggle_fields)
    stock_frame.bind("<<CycleFilter>>", cycle_filter)
    stock_frame.bind("<<CycleSort>>", cycle_sort)
    stock_frame.bind("<<ToggleColorMode>>", toggle_color)
    stock_frame.bind("<<FocusTableSearch>>", focus_search)

    stock_tree.pack(side="left", fill="both", expand=True, pady=5)
    sc.pack(side="right", fill="y")

    register_refresh(refresh)
    apply_color_mode()
    refresh()
    return stock_frame
