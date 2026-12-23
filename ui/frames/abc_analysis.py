import tkinter as tk
from tkinter import ttk

from config import (
    BG_DARK, BG_CARD, BG_LIGHT, WHITE, GRAY,
    CAT_A, CAT_B, CAT_C,
    FONT_TITLE, FONT_HEAD, FONT_SMALL,
)
from data.parts_data import PARTS_DATA
from models.inventory import location_label, register_refresh
from utils.formulas import fmt


def build(parent: tk.Frame, frames: dict) -> tk.Frame:
    abc_frame = tk.Frame(parent, bg=BG_DARK)
    frames["abc"] = abc_frame

    tk.Label(abc_frame, text="ABC-анализ",
             font=FONT_TITLE, bg=BG_DARK, fg=WHITE).pack(anchor="w", padx=12, pady=(10, 8))

    abc_stats = tk.Frame(abc_frame, bg=BG_DARK)
    abc_stats.pack(fill="x", pady=5)

    tk.Label(abc_frame, text="Все позиции (по убыванию годовой стоимости)",
             font=FONT_HEAD, bg=BG_DARK, fg=WHITE).pack(anchor="w", pady=(12, 4))

    abc_tree = ttk.Treeview(
        abc_frame, style="Dark.Treeview",
        columns=("cat", "no", "name", "loc", "price", "demand", "total", "pct", "cum"),
        show="headings", height=14,
    )
    for col, txt, w in [
        ("cat", "Кат.", 50), ("no", "№", 40), ("name", "Наименование", 215),
        ("loc", "Где лежит", 200), ("price", "Цена", 90),
        ("demand", "Год.спрос", 90), ("total", "Год.стоимость", 115),
        ("pct", "Доля %", 75), ("cum", "Накопл. %", 85),
    ]:
        abc_tree.heading(col, text=txt)
        abc_tree.column(col, width=w, anchor="center" if col != "name" else "w")

    sc = ttk.Scrollbar(abc_frame, orient="vertical", command=abc_tree.yview)
    abc_tree.configure(yscrollcommand=sc.set)
    abc_tree.pack(side="left", fill="both", expand=True)
    sc.pack(side="right", fill="y")

    abc_tree.tag_configure("a", foreground=CAT_A)
    abc_tree.tag_configure("b", foreground=CAT_B)
    abc_tree.tag_configure("c", foreground=CAT_C)

    def refresh():
        total_cost = sum(p[5] for p in PARTS_DATA) or 1
        for w in abc_stats.winfo_children():
            w.destroy()
        for cat, color in [("A", CAT_A), ("B", CAT_B), ("C", CAT_C)]:
            items = [p for p in PARTS_DATA if p[0] == cat]
            c_cost = sum(p[5] for p in items)
            pct = c_cost / total_cost * 100
            card = tk.Frame(abc_stats, bg=BG_CARD, highlightthickness=1,
                            highlightbackground=BG_LIGHT)
            card.pack(side="left", fill="both", expand=True, padx=5, ipadx=15, ipady=10)
            tk.Label(card, text=f"Категория {cat}", font=FONT_HEAD, bg=BG_CARD, fg=color).pack(pady=(8, 2))
            tk.Label(card, text=f"{len(items)} наимен.", font=("Helvetica", 20, "bold"), bg=BG_CARD, fg=WHITE).pack()
            tk.Label(card, text=f"Доля стоимости: {pct:.1f}%", font=FONT_SMALL, bg=BG_CARD, fg=GRAY).pack()
            tk.Label(card, text=f"{fmt(c_cost)} сом/год", font=FONT_SMALL, bg=BG_CARD, fg=GRAY).pack(pady=(0, 8))

        for row in abc_tree.get_children():
            abc_tree.delete(row)
        cum = 0
        for p in sorted(PARTS_DATA, key=lambda x: x[5], reverse=True):
            cum += p[5]
            pct_i   = p[5] / total_cost * 100
            cum_pct = cum  / total_cost * 100
            abc_tree.insert("", "end",
                            values=(p[0], p[1], p[2], location_label(p[1]), fmt(p[3]), fmt(p[4]),
                                    fmt(p[5]), f"{pct_i:.2f}%", f"{cum_pct:.2f}%"),
                            tags=(p[0].lower(),))

    register_refresh(refresh)
    refresh()

    return abc_frame
