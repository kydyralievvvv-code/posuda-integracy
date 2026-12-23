import tkinter as tk
from tkinter import ttk, messagebox

from config import (
    BG_DARK, BG_CARD, BG_LIGHT, ACCENT, GREEN, GRAY, WHITE, RED_WARN,
    CAT_A, CAT_B, CAT_C,
    FONT_TITLE, FONT_HEAD, FONT_NORMAL, FONT_SMALL,
)
from data.parts_data import PARTS_DATA
from models.inventory import (
    STOCK, WAREHOUSES, DEFAULT_WH, USER_PARTS, add_part, notify_all,
    register_refresh, location_label, DEMAND_RATE, LT_DEFAULT, LT_EXPENSIVE,
    PRICE_EXPENSIVE,
)
from utils.formulas import fmt, sku


def build(parent: tk.Frame, frames: dict) -> tk.Frame:
    frame = tk.Frame(parent, bg=BG_DARK)
    frames["newpart"] = frame

    tk.Label(frame, text="Новая посуда",
             font=FONT_TITLE, bg=BG_DARK, fg=WHITE).pack(anchor="w", padx=12, pady=(10, 6))

    top = tk.Frame(frame, bg=BG_DARK)
    top.pack(fill="both", expand=True)

    # ---------------- форма ----------------
    card = tk.Frame(top, bg=BG_CARD, padx=20, pady=15)
    card.pack(side="left", fill="y", ipadx=5, anchor="n")

    tk.Label(card, text="Добавить позицию в справочник", font=FONT_HEAD,
             bg=BG_CARD, fg=WHITE).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

    def entry_row(row, label, default="", width=32):
        tk.Label(card, text=label, font=FONT_NORMAL, bg=BG_CARD, fg=GRAY
                 ).grid(row=row, column=0, sticky="w", pady=4)
        var = tk.StringVar(value=default)
        e = tk.Entry(card, textvariable=var, font=FONT_NORMAL, bg=BG_LIGHT, fg=WHITE,
                     insertbackground=WHITE, bd=0, width=width)
        e.grid(row=row, column=1, sticky="w", padx=8, pady=4, ipady=5)
        return var, e

    name_var, name_entry = entry_row(1, "Наименование *")
    price_var, _ = entry_row(2, "Цена (сом) *", "0", 14)
    qty_var, _ = entry_row(3, "Количество (ед.)", "0", 14)

    tk.Label(card, text="Склад", font=FONT_NORMAL, bg=BG_CARD, fg=GRAY
             ).grid(row=4, column=0, sticky="w", pady=4)
    wh_var = tk.StringVar(value=DEFAULT_WH)
    ttk.Combobox(card, textvariable=wh_var, values=WAREHOUSES, width=30, state="readonly"
                 ).grid(row=4, column=1, sticky="w", padx=8, pady=4)

    place_var, _ = entry_row(5, "Место (полка и т.п.)", "", 32)
    resp_var, _ = entry_row(6, "Ответственный", "", 22)

    # --- расчётные параметры (необязательно) ---
    adv_open = tk.BooleanVar(value=False)
    adv = tk.Frame(card, bg=BG_CARD)

    def toggle_adv():
        if adv_open.get():
            adv.grid(row=8, column=0, columnspan=2, sticky="w")
        else:
            adv.grid_remove()

    tk.Checkbutton(card, text="Расчётные параметры (необязательно)", variable=adv_open,
                   command=toggle_adv, font=FONT_SMALL, bg=BG_CARD, fg=GRAY,
                   activebackground=BG_CARD, selectcolor=BG_LIGHT
                   ).grid(row=7, column=0, columnspan=2, sticky="w", pady=(8, 0))

    demand_var = tk.StringVar()
    lt_var = tk.StringVar()
    for r, (lbl, var) in enumerate([("Расход в год (ед.)", demand_var),
                                    ("Срок поставки (дн.)", lt_var)]):
        tk.Label(adv, text=lbl, font=FONT_NORMAL, bg=BG_CARD, fg=GRAY
                 ).grid(row=r, column=0, sticky="w", pady=3)
        tk.Entry(adv, textvariable=var, font=FONT_NORMAL, bg=BG_LIGHT, fg=WHITE,
                 insertbackground=WHITE, bd=0, width=10
                 ).grid(row=r, column=1, sticky="w", padx=8, ipady=4)
    tk.Label(adv, text=(f"Пусто = авто: расход {int(DEMAND_RATE * 100)}% от количества в год, "
                        f"срок {LT_DEFAULT} дн. ({LT_EXPENSIVE} дн. при цене от {PRICE_EXPENSIVE} сом).\n"
                        "Нужны для EOQ / ROP и ABC-категории."),
             font=FONT_SMALL, bg=BG_CARD, fg=GRAY, justify="left"
             ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(2, 0))
    adv.grid_remove()

    status_var = tk.StringVar()
    status_lbl = tk.Label(card, textvariable=status_var, font=FONT_HEAD, bg=BG_CARD,
                          fg=GREEN, wraplength=360, justify="left")
    status_lbl.grid(row=10, column=0, columnspan=2, sticky="w", pady=(8, 0))

    def to_float(txt, field):
        try:
            return float(txt.replace(",", ".").replace(" ", ""))
        except ValueError:
            raise ValueError(f"Поле «{field}»: введите число")

    def to_int(txt, field, allow_empty=False):
        txt = txt.strip()
        if not txt and allow_empty:
            return None
        try:
            return int(txt.replace(" ", ""))
        except ValueError:
            raise ValueError(f"Поле «{field}»: введите целое число")

    def submit(event=None):
        try:
            price = to_float(price_var.get() or "0", "Цена")
            qty = to_int(qty_var.get() or "0", "Количество")
            demand = to_int(demand_var.get(), "Расход в год", allow_empty=True)
            lt = to_int(lt_var.get(), "Срок поставки", allow_empty=True)
            row = add_part(name_var.get(), price, qty, wh_var.get(), place_var.get(),
                           demand=demand, lead_time=lt, responsible=resp_var.get().strip())
        except ValueError as exc:
            status_lbl.configure(fg=RED_WARN)
            status_var.set(str(exc))
            messagebox.showerror("Ошибка", str(exc))
            return
        status_lbl.configure(fg=GREEN)
        status_var.set(f"✅ Добавлено: {row[2]}\n"
                       f"№{row[1]} · {sku(row)} · категория {row[0]} · {qty} ед. → {wh_var.get()}")
        name_var.set(""); price_var.set("0"); qty_var.set("0")
        place_var.set(""); demand_var.set(""); lt_var.set("")
        notify_all()
        name_entry.focus_set()

    tk.Button(card, text="➕  Добавить посуду", font=FONT_HEAD, bg=ACCENT, fg="#ffffff",
              bd=0, padx=16, pady=8, cursor="hand2", command=submit
              ).grid(row=9, column=0, columnspan=2, sticky="w", pady=(12, 0))
    name_entry.bind("<Return>", submit)

    # ---------------- список добавленных ----------------
    right = tk.Frame(top, bg=BG_DARK)
    right.pack(side="left", fill="both", expand=True, padx=(15, 0))
    tk.Label(right, text="Добавлено через программу", font=FONT_HEAD,
             bg=BG_DARK, fg=WHITE).pack(anchor="w", padx=12, pady=(10, 6))

    tree = ttk.Treeview(right, style="Dark.Treeview",
                        columns=("cat", "no", "name", "price", "stock", "loc"),
                        show="headings", height=18)
    for col, txt, w in [("cat", "Кат.", 45), ("no", "№", 45), ("name", "Наименование", 230),
                        ("price", "Цена", 80), ("stock", "Запас", 70),
                        ("loc", "Где лежит", 200)]:
        tree.heading(col, text=txt)
        tree.column(col, width=w, anchor="w" if col in ("name", "loc") else "center")
    sc = ttk.Scrollbar(right, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=sc.set)
    tree.tag_configure("a", foreground=CAT_A)
    tree.tag_configure("b", foreground=CAT_B)
    tree.tag_configure("c", foreground=CAT_C)
    tree.pack(side="left", fill="both", expand=True)
    sc.pack(side="right", fill="y")

    def refresh():
        for row in tree.get_children():
            tree.delete(row)
        for p in reversed([p for p in PARTS_DATA if p[1] in USER_PARTS]):
            tree.insert("", "end",
                        values=(p[0], p[1], p[2], fmt(p[3]), STOCK.get(p[1], 0),
                                location_label(p[1])),
                        tags=(p[0].lower(),))

    register_refresh(refresh)
    refresh()
    return frame
