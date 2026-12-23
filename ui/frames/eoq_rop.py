import tkinter as tk
from tkinter import ttk, messagebox

from config import (
    BG_DARK, BG_CARD, BG_LIGHT, ACCENT, GREEN, WHITE,
    CAT_A, CAT_B, CAT_C,
    FONT_TITLE, FONT_HEAD, FONT_NORMAL, FONT_SMALL,
)
from data.parts_data import PARTS_DATA
from models.inventory import location_label, register_refresh
from utils.formulas import fmt, eoq_f, annual_cost, safety_stock, rop_f


def _make_param(parent, label, default, unit=""):
    f = tk.Frame(parent, bg=BG_CARD, padx=10, pady=8)
    f.pack(side="left", padx=5)
    tk.Label(f, text=label, font=FONT_SMALL, bg=BG_CARD, fg="#8892a4").pack()
    var = tk.StringVar(value=default)
    tk.Entry(f, textvariable=var, font=FONT_NORMAL, bg=BG_LIGHT,
             fg=WHITE, insertbackground=WHITE, width=10, bd=0).pack()
    if unit:
        tk.Label(f, text=unit, font=FONT_SMALL, bg=BG_CARD, fg="#8892a4").pack()
    return var


# ============================================================
# EOQ
# ============================================================
def build_eoq(parent: tk.Frame, frames: dict) -> tk.Frame:
    eoq_frame = tk.Frame(parent, bg=BG_DARK)
    frames["eoq"] = eoq_frame

    tk.Label(eoq_frame, text="EOQ-расчёт (оптимальный объём закупа)",
             font=FONT_TITLE, bg=BG_DARK, fg=WHITE).pack(anchor="w", padx=12, pady=(10, 6))
    tk.Label(eoq_frame, text="Q* = √(2·D·S / H)    |    TC = (D/Q)·S + (Q/2)·H",
             font=("Courier", 12), bg=BG_DARK, fg=GREEN).pack(anchor="w", padx=12, pady=(10, 8))

    p_row = tk.Frame(eoq_frame, bg=BG_DARK)
    p_row.pack(fill="x", pady=5)
    S_var = _make_param(p_row, "Затраты на заказ (S)", "800", "сом/заказ")
    i_var = _make_param(p_row, "Коэф. хранения (i)", "0.22", "% в год")

    eoq_tree = ttk.Treeview(
        eoq_frame, style="Dark.Treeview",
        columns=("cat", "name", "loc", "D", "P", "Q", "N", "TC"),
        show="headings", height=16,
    )
    for col, txt, w in [
        ("cat", "Кат.", 50), ("name", "Наименование", 215), ("loc", "Где лежит", 200),
        ("D", "Спрос (год)", 95), ("P", "Цена", 95),
        ("Q", "Q*", 80), ("N", "Заказов/год", 90), ("TC", "Год. затраты", 115),
    ]:
        eoq_tree.heading(col, text=txt)
        eoq_tree.column(col, width=w, anchor="center" if col != "name" else "w")

    sc = ttk.Scrollbar(eoq_frame, orient="vertical", command=eoq_tree.yview)
    eoq_tree.configure(yscrollcommand=sc.set)
    eoq_tree.tag_configure("a", foreground=CAT_A)
    eoq_tree.tag_configure("b", foreground=CAT_B)
    eoq_tree.tag_configure("c", foreground=CAT_C)

    def calc(silent=False):
        try:
            S = float(S_var.get()); i = float(i_var.get())
            if S <= 0 or i <= 0:
                raise ValueError
        except ValueError:
            if not silent:
                messagebox.showerror("Ошибка", "Введите корректное число!")
            return
        for row in eoq_tree.get_children():
            eoq_tree.delete(row)
        for p in sorted(PARTS_DATA, key=lambda x: x[5], reverse=True):
            D = p[4]; P = p[3]; H = i * P
            if H <= 0 or D <= 0:
                continue
            Q = eoq_f(D, S, H); Q_int = max(1, round(Q))
            n  = D / Q_int
            tc = annual_cost(D, Q_int, S, H)
            loc = location_label(p[1])
            eoq_tree.insert("", "end",
                            values=(p[0], p[2], loc, fmt(D), fmt(P),
                                    Q_int, f"{n:.1f}", fmt(int(tc))),
                            tags=(p[0].lower(),))

    tk.Button(p_row, text="  ▶  Рассчитать  ", font=FONT_HEAD,
              bg=ACCENT, fg=WHITE, bd=0, padx=10, pady=8,
              cursor="hand2", command=calc).pack(side="left", padx=15, pady=5)

    eoq_tree.pack(side="left", fill="both", expand=True, pady=5)
    sc.pack(side="right", fill="y")
    register_refresh(lambda: calc(silent=True))
    calc()
    return eoq_frame


# ============================================================
# ROP
# ============================================================
Z_MAP = {
    "90%  (z=1.28)": 1.28, "95%  (z=1.65)": 1.65,
    "97%  (z=1.88)": 1.88, "98%  (z=2.05)": 2.05,
    "99%  (z=2.33)": 2.33,
}


def build_rop(parent: tk.Frame, frames: dict) -> tk.Frame:
    rop_frame = tk.Frame(parent, bg=BG_DARK)
    frames["rop"] = rop_frame

    tk.Label(rop_frame, text="ROP и страховой запас",
             font=FONT_TITLE, bg=BG_DARK, fg=WHITE).pack(anchor="w", padx=12, pady=(10, 6))
    tk.Label(rop_frame, text="SS = z·σd·√LT    |    ROP = d̄·LT + SS",
             font=("Courier", 12), bg=BG_DARK, fg=GREEN).pack(anchor="w", padx=12, pady=(10, 8))

    rop_param = tk.Frame(rop_frame, bg=BG_DARK)
    rop_param.pack(fill="x", pady=5)
    tk.Label(rop_param, text="Уровень сервиса:", font=FONT_NORMAL,
             bg=BG_DARK, fg=WHITE).pack(side="left", padx=5)
    service_var = tk.StringVar(value="95%  (z=1.65)")
    ttk.Combobox(rop_param, textvariable=service_var, width=18,
                 values=list(Z_MAP.keys()), state="readonly").pack(side="left", padx=5)

    rop_tree = ttk.Treeview(
        rop_frame, style="Dark.Treeview",
        columns=("cat", "name", "loc", "d", "lt", "sigma", "ss", "rop"),
        show="headings", height=16,
    )
    for col, txt, w in [
        ("cat", "Кат.", 50), ("name", "Наименование", 210), ("loc", "Где лежит", 200),
        ("d", "d̄/день", 90), ("lt", "LT(дн)", 75),
        ("sigma", "σd", 65), ("ss", "SS", 90), ("rop", "ROP", 90),
    ]:
        rop_tree.heading(col, text=txt)
        rop_tree.column(col, width=w, anchor="center" if col != "name" else "w")

    sc = ttk.Scrollbar(rop_frame, orient="vertical", command=rop_tree.yview)
    rop_tree.configure(yscrollcommand=sc.set)
    rop_tree.tag_configure("a", foreground=CAT_A)
    rop_tree.tag_configure("b", foreground=CAT_B)
    rop_tree.tag_configure("c", foreground=CAT_C)

    def calc():
        z = Z_MAP.get(service_var.get(), 1.65)
        for row in rop_tree.get_children():
            rop_tree.delete(row)
        for p in sorted(PARTS_DATA, key=lambda x: x[5], reverse=True):
            D = p[4]; lt = p[6]; sigma_d = p[7]
            d_daily = D / 365
            ss = safety_stock(z, sigma_d, lt)
            r  = rop_f(d_daily, lt, ss)
            loc = location_label(p[1])
            rop_tree.insert("", "end",
                            values=(p[0], p[2], loc,
                                    f"{d_daily:.2f}", lt,
                                    f"{sigma_d}", f"{ss:.1f}", f"{r:.1f}"),
                            tags=(p[0].lower(),))

    tk.Button(rop_param, text="  ▶  Рассчитать  ", font=FONT_HEAD,
              bg=ACCENT, fg=WHITE, bd=0, padx=10, pady=6,
              cursor="hand2", command=calc).pack(side="left", padx=15)

    rop_tree.pack(side="left", fill="both", expand=True, pady=5)
    sc.pack(side="right", fill="y")
    register_refresh(calc)
    calc()
    return rop_frame
