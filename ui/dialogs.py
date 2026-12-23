"""
ui/dialogs.py — небольшие окна: перемещение посуды между складами.
"""
import tkinter as tk
from datetime import datetime
from tkinter import ttk, messagebox

from config import (
    BG_CARD, BG_LIGHT, ACCENT, WHITE, GRAY, GREEN,
    FONT_HEAD, FONT_NORMAL, FONT_SMALL,
)
from models.inventory import (
    WAREHOUSES, STOCK, get_part, qty_in, transfer, notify_all,
)


def ask_transfer(parent, part_no: int, src: str | None = None,
                 dst: str | None = None) -> bool:
    """
    Окно «Переместить посуду». Возвращает True, если перемещение выполнено.
    src / dst — предвыбранные склады «Откуда» / «Куда».
    """
    p = get_part(part_no)
    if p is None:
        return False

    # источник по умолчанию — склад, где больше всего этой посуды
    if src is None:
        with_stock = [(qty_in(part_no, w), w) for w in WAREHOUSES if qty_in(part_no, w) > 0]
        src = max(with_stock)[1] if with_stock else WAREHOUSES[0]
    if dst is None or dst == src:
        dst = next((w for w in WAREHOUSES if w != src), WAREHOUSES[0])

    win = tk.Toplevel(parent)
    win.title("Переместить посуду")
    win.configure(bg=BG_CARD, padx=20, pady=16)
    win.transient(parent)
    win.resizable(False, False)

    tk.Label(win, text="Переместить посуду", font=FONT_HEAD,
             bg=BG_CARD, fg=WHITE).grid(row=0, column=0, columnspan=2, sticky="w")
    tk.Label(win, text=p[2], font=FONT_NORMAL, bg=BG_CARD, fg=ACCENT,
             wraplength=380, justify="left").grid(row=1, column=0, columnspan=2,
                                                  sticky="w", pady=(2, 10))

    src_var, dst_var = tk.StringVar(value=src), tk.StringVar(value=dst)
    qty_var, resp_var = tk.StringVar(), tk.StringVar()
    avail_var = tk.StringVar()

    def label(row, text):
        tk.Label(win, text=text, font=FONT_NORMAL, bg=BG_CARD, fg=GRAY
                 ).grid(row=row, column=0, sticky="w", pady=4)

    label(2, "Откуда:")
    src_cb = ttk.Combobox(win, textvariable=src_var, values=WAREHOUSES,
                          width=30, state="readonly")
    src_cb.grid(row=2, column=1, sticky="w", padx=8)
    tk.Label(win, textvariable=avail_var, font=FONT_SMALL, bg=BG_CARD, fg=GREEN
             ).grid(row=3, column=1, sticky="w", padx=8)

    label(4, "Куда:")
    ttk.Combobox(win, textvariable=dst_var, values=WAREHOUSES,
                 width=30, state="readonly").grid(row=4, column=1, sticky="w", padx=8)

    label(5, "Кол-во (ед.):")
    qty_row = tk.Frame(win, bg=BG_CARD)
    qty_row.grid(row=5, column=1, sticky="w", padx=8)
    qty_entry = tk.Entry(qty_row, textvariable=qty_var, font=FONT_NORMAL, bg=BG_LIGHT,
                         fg=WHITE, insertbackground=WHITE, bd=0, width=10)
    qty_entry.pack(side="left", ipady=5)
    tk.Button(qty_row, text="Всё", font=FONT_SMALL, bd=0, bg=BG_LIGHT, fg=WHITE,
              cursor="hand2", padx=8,
              command=lambda: qty_var.set(str(qty_in(part_no, src_var.get())))
              ).pack(side="left", padx=6, ipady=3)

    label(6, "Ответственный:")
    tk.Entry(win, textvariable=resp_var, font=FONT_NORMAL, bg=BG_LIGHT, fg=WHITE,
             insertbackground=WHITE, bd=0, width=26
             ).grid(row=6, column=1, sticky="w", padx=8, ipady=5)

    def on_src(*_):
        have = qty_in(part_no, src_var.get())
        avail_var.set(f"На этом складе: {have} ед.  (всего: {STOCK.get(part_no, 0)})")
        qty_var.set(str(have) if have else "")

    src_var.trace_add("write", on_src)
    on_src()

    done = {"ok": False}

    def submit():
        try:
            qty = int(qty_var.get())
        except ValueError:
            messagebox.showerror("Ошибка", "Введите количество (целое число).", parent=win)
            return
        try:
            transfer(part_no, src_var.get(), dst_var.get(), qty,
                     resp_var.get().strip() or "—", "—",
                     datetime.now().strftime("%Y-%m-%d %H:%M"))
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc), parent=win)
            return
        done["ok"] = True
        win.destroy()
        notify_all()

    btns = tk.Frame(win, bg=BG_CARD)
    btns.grid(row=7, column=0, columnspan=2, pady=(14, 0))
    tk.Button(btns, text="Переместить", font=FONT_HEAD, bg=ACCENT, fg="#ffffff",
              bd=0, padx=16, pady=7, cursor="hand2", command=submit).pack(side="left", padx=6)
    tk.Button(btns, text="Отмена", font=FONT_NORMAL, bg=BG_LIGHT, fg=WHITE,
              bd=0, padx=14, pady=7, cursor="hand2", command=win.destroy).pack(side="left", padx=6)

    win.bind("<Return>", lambda e: submit())
    win.bind("<Escape>", lambda e: win.destroy())
    qty_entry.focus_set()
    win.update_idletasks()
    try:
        win.grab_set()
    except tk.TclError:
        pass
    parent.wait_window(win)
    return done["ok"]
