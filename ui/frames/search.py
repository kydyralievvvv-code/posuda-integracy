import tkinter as tk
from tkinter import ttk, messagebox

from config import (
    BG_DARK, BG_CARD, BG_LIGHT, ACCENT, WHITE, GRAY,
    CAT_A, CAT_B, CAT_C,
    FONT_TITLE, FONT_HEAD, FONT_NORMAL,
)
from data.parts_data import PARTS_DATA
from models.inventory import STOCK, location_label, register_refresh
from utils.formulas import fmt, eoq_f, safety_stock, rop_f, get_rop, sku


def build(parent: tk.Frame, frames: dict) -> tk.Frame:
    search_frame = tk.Frame(parent, bg=BG_DARK)
    frames["search"] = search_frame

    tk.Label(search_frame, text="Поиск позиции",
             font=FONT_TITLE, bg=BG_DARK, fg=WHITE).pack(anchor="w", padx=12, pady=(10, 8))

    s_row = tk.Frame(search_frame, bg=BG_DARK)
    s_row.pack(fill="x", pady=5)
    tk.Label(s_row, text="Наименование / SKU:", font=FONT_NORMAL,
             bg=BG_DARK, fg=WHITE).pack(side="left", padx=5)
    search_entry = tk.Entry(s_row, font=FONT_NORMAL, bg=BG_CARD, fg=WHITE,
                            insertbackground=WHITE, bd=0, width=26)
    search_entry.pack(side="left", padx=5, ipady=6)
    tk.Label(s_row, text="Категория:", font=FONT_NORMAL,
             bg=BG_DARK, fg=WHITE).pack(side="left", padx=(10, 5))
    filter_var = tk.StringVar(value="Все")
    ttk.Combobox(s_row, textvariable=filter_var,
                 values=["Все", "A", "B", "C"],
                 width=8, state="readonly").pack(side="left", padx=5)

    search_tree = ttk.Treeview(
        search_frame, style="Dark.Treeview",
        columns=("cat", "sku", "name", "loc", "price", "demand", "annual",
                 "Q", "rop", "ss", "stock", "status"),
        show="headings", height=17,
    )
    for col, txt, w in [
        ("cat", "Кат.", 45), ("sku", "SKU", 90), ("name", "Наименование", 175),
        ("loc", "Где лежит", 200), ("price", "Цена", 80), ("demand", "Год.спрос", 80),
        ("annual", "Год.стоим.", 95), ("Q", "Q*", 55), ("rop", "ROP", 60),
        ("ss", "SS", 55), ("stock", "Запас", 70), ("status", "Статус", 85),
    ]:
        search_tree.heading(col, text=txt)
        search_tree.column(col, width=w, anchor="center" if col != "name" else "w")

    sc = ttk.Scrollbar(search_frame, orient="vertical", command=search_tree.yview)
    search_tree.configure(yscrollcommand=sc.set)
    search_tree.tag_configure("a", foreground=CAT_A)
    search_tree.tag_configure("b", foreground=CAT_B)
    search_tree.tag_configure("c", foreground=CAT_C)

    def do_search(silent=False):
        q = search_entry.get().strip().lower()
        cf = filter_var.get()
        for row in search_tree.get_children():
            search_tree.delete(row)
        results = [p for p in PARTS_DATA
                   if (not q or q in p[2].lower() or q in sku(p).lower())
                   and (cf == "Все" or p[0] == cf)]
        if not results:
            if not silent:
                messagebox.showinfo("Результат", "Позиция не найдена.")
            return
        for p in results:
            D = p[4]; P = p[3]; lt = p[6]; sig_d = p[7]; H = 0.22 * P
            Q_opt   = max(1, round(eoq_f(D, 800, H))) if H > 0 else 0
            d_daily = D / 365
            ss_val  = safety_stock(1.65, sig_d, lt)
            rop_val = rop_f(d_daily, lt, ss_val)
            loc     = location_label(p[1])
            stock_now = STOCK.get(p[1], 0)
            status  = "⚠️ ЗАКАЗ!" if stock_now <= rop_val else "✅ OK"
            search_tree.insert("", "end",
                               values=(p[0], sku(p), p[2], loc, fmt(P), fmt(D),
                                       fmt(p[5]), Q_opt, f"{rop_val:.0f}",
                                       f"{ss_val:.0f}", stock_now, status),
                               tags=(p[0].lower(),))

    tk.Button(s_row, text="Поиск", font=FONT_HEAD, bg=ACCENT, fg=WHITE,
              bd=0, padx=12, pady=6, cursor="hand2",
              command=do_search).pack(side="left", padx=10)
    tk.Button(s_row, text="Показать все", font=FONT_NORMAL, bg=BG_CARD, fg=GRAY,
              bd=0, padx=8, pady=6, cursor="hand2",
              command=lambda: [search_entry.delete(0, "end"),
                               filter_var.set("Все"),
                               do_search()]).pack(side="left", padx=5)

    search_tree.pack(side="left", fill="both", expand=True, pady=5)
    sc.pack(side="right", fill="y")
    search_entry.bind("<Return>", lambda e: do_search())
    register_refresh(lambda: do_search(silent=True))
    do_search()
    return search_frame
