import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

from config import (
    BG_DARK, BG_CARD, BG_LIGHT,
    GREEN, YELLOW, WHITE, GRAY, CAT_A, CAT_C,
    FONT_TITLE, FONT_HEAD, FONT_NORMAL, FONT_SMALL,
)
from data.parts_data import PARTS_DATA
from models.inventory import (
    STOCK, MOVEMENTS, WAREHOUSES, DEFAULT_WH, apply_operation, notify_all,
    register_refresh, op_tag, get_part, part_locations, qty_in,
)
from utils.formulas import fmt, get_rop, eoq_f


def build(parent: tk.Frame, frames: dict) -> tk.Frame:
    mov_frame = tk.Frame(parent, bg=BG_DARK)
    frames["movement"] = mov_frame

    tk.Label(mov_frame, text="Приём / Выдача",
             font=FONT_TITLE, bg=BG_DARK, fg=WHITE).pack(anchor="w", padx=12, pady=(10, 6))

    mov_top = tk.Frame(mov_frame, bg=BG_DARK)
    mov_top.pack(fill="x", pady=5)

    # ---- Form card ----
    form_card = tk.Frame(mov_top, bg=BG_CARD, padx=20, pady=15)
    form_card.pack(side="left", fill="y", ipadx=5)

    tk.Label(form_card, text="Выбор операции:", font=FONT_HEAD,
             bg=BG_CARD, fg=WHITE).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

    op_var = tk.StringVar(value="IN")
    tk.Radiobutton(form_card, text="📥  Приём (поступила новая посуда)",
                   variable=op_var, value="IN", font=FONT_NORMAL,
                   bg=BG_CARD, fg=CAT_C, selectcolor=BG_LIGHT,
                   activebackground=BG_CARD, activeforeground=CAT_C
                   ).grid(row=1, column=0, columnspan=2, sticky="w", pady=3)
    tk.Radiobutton(form_card, text="📤  Выдача (посуда выдана / бой)",
                   variable=op_var, value="OUT", font=FONT_NORMAL,
                   bg=BG_CARD, fg=CAT_A, selectcolor=BG_LIGHT,
                   activebackground=BG_CARD, activeforeground=CAT_A
                   ).grid(row=2, column=0, columnspan=2, sticky="w", pady=3)

    tk.Frame(form_card, bg=BG_LIGHT, height=1).grid(
        row=3, column=0, columnspan=2, sticky="ew", pady=10)

    tk.Label(form_card, text="Позиция:", font=FONT_NORMAL,
             bg=BG_CARD, fg=GRAY).grid(row=4, column=0, sticky="w", pady=4)
    part_names = [f"{p[1]}. {p[2]}" for p in PARTS_DATA]
    mov_part_var = tk.StringVar()
    mov_part_cb = ttk.Combobox(form_card, textvariable=mov_part_var,
                                values=part_names, width=32, state="readonly")
    mov_part_cb.grid(row=4, column=1, sticky="w", padx=8, pady=4)

    def _info_row(row, label, var, color):
        tk.Label(form_card, text=label, font=FONT_NORMAL,
                 bg=BG_CARD, fg=GRAY).grid(row=row, column=0, sticky="w", pady=4)
        tk.Label(form_card, textvariable=var,
                 font=("Helvetica", 13, "bold") if row == 5 else FONT_NORMAL,
                 bg=BG_CARD, fg=color).grid(row=row, column=1, sticky="w", padx=8)

    stock_now_var = tk.StringVar(value="—")
    rop_now_var   = tk.StringVar(value="—")
    loc_now_var   = tk.StringVar(value="—")
    _info_row(5, "Текущий запас:", stock_now_var, YELLOW)
    _info_row(6, "Уровень ROP:",   rop_now_var,   GRAY)
    _info_row(7, "По складам:",    loc_now_var,   GREEN)

    tk.Label(form_card, text="Склад операции:", font=FONT_NORMAL,
             bg=BG_CARD, fg=GRAY).grid(row=8, column=0, sticky="w", pady=4)
    wh_var = tk.StringVar(value=DEFAULT_WH)
    ttk.Combobox(form_card, textvariable=wh_var, values=WAREHOUSES,
                 width=32, state="readonly").grid(row=8, column=1, sticky="w", padx=8, pady=4)

    def _selected_no():
        sel = mov_part_cb.get()
        return int(sel.split(".")[0]) if sel else None

    def on_part_select(event=None, pick_wh=True):
        no = _selected_no()
        p = get_part(no) if no is not None else None
        if not p:
            return
        stock_now_var.set(f"{STOCK.get(no, 0)} ед.")
        rop_now_var.set(f"{get_rop(p):.0f} ед.")
        here = part_locations(no)
        loc_now_var.set("\n".join(f"{w}: {q} ед." + (f" ({pl})" if pl else "")
                                  for w, q, pl in here) or "нет на складах")
        if pick_wh and here:
            wh_var.set(here[0][0])     # по умолчанию — склад, где посуда лежит

    mov_part_cb.bind("<<ComboboxSelected>>", on_part_select)

    def _entry_row(row, label, default, width):
        tk.Label(form_card, text=label, font=FONT_NORMAL,
                 bg=BG_CARD, fg=GRAY).grid(row=row, column=0, sticky="w", pady=4)
        var = tk.StringVar(value=default)
        tk.Entry(form_card, textvariable=var, font=FONT_NORMAL,
                 bg=BG_LIGHT, fg=WHITE, insertbackground=WHITE,
                 bd=0, width=width).grid(row=row, column=1, sticky="w",
                                         padx=8, pady=4, ipady=5)
        return var

    qty_var  = _entry_row(9,  "Кол-во (ед.):",   "1",  12)
    resp_var = _entry_row(10, "Ответственный:",  "",   20)
    note_var = _entry_row(11, "Примечание:",     "",   28)

    tk.Label(form_card, text="Правило выдачи: FIFO (первым пришёл — первым ушёл)\n"
                             "Перенос между складами — в разделе «Склады»",
             font=FONT_SMALL, bg=BG_CARD, fg=GRAY, justify="left").grid(
        row=14, column=0, columnspan=2, sticky="w", pady=(2, 0))

    status_var = tk.StringVar(value="")
    status_lbl = tk.Label(form_card, textvariable=status_var,
                          font=FONT_HEAD, bg=BG_CARD, fg=GREEN, wraplength=300)
    status_lbl.grid(row=13, column=0, columnspan=2, pady=8)

    def do_operation():
        no = _selected_no()
        if no is None:
            messagebox.showerror("Ошибка", "Выберите позицию!")
            return
        try:
            qty = int(qty_var.get())
            if qty <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Ошибка", "Введите корректное число (1 или больше)!")
            return

        p  = get_part(no)
        op = op_var.get()
        note = note_var.get().strip() or "—"
        resp = resp_var.get().strip() or "—"
        wh = wh_var.get()
        now = datetime.now().strftime("%Y-%m-%d %H:%M")

        try:
            new_balance = apply_operation(no, op, wh, qty, resp, note, now)
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return

        op_text = MOVEMENTS[-1][3]
        color = CAT_A if op == "OUT" else CAT_C

        mov_tree.insert("", 0,
                        values=(now, p[2], wh, op_text, qty, new_balance, resp, note),
                        tags=(op_tag(op_text),))

        status_var.set(f"✅ {op_text}: {p[2]} — {qty} ед.\n"
                       f"Склад «{wh}»: {qty_in(no, wh)} ед.  |  Всего: {new_balance} ед.")
        status_lbl.configure(fg=color)

        qty_var.set("1")
        note_var.set("")
        resp_var.set("")
        notify_all()
        on_part_select(pick_wh=False)

        rop_val = get_rop(p)
        if STOCK[no] <= rop_val:
            rop_q = max(1, round(eoq_f(p[4], 800, 0.22 * p[3])))
            messagebox.showwarning("⚠️ Сигнал ROP!",
                f"{p[2]}\n\nТекущий запас: {STOCK[no]} ед.\n"
                f"Уровень ROP: {rop_val:.0f} ед.\n\n"
                f"🔔 Пора делать закуп!\nРекомендуемый Q*: {rop_q} ед.")

    btn_row = tk.Frame(form_card, bg=BG_CARD)
    btn_row.grid(row=12, column=0, columnspan=2, pady=10)
    tk.Button(btn_row, text="📥  Приём", font=FONT_HEAD,
              bg=BG_LIGHT, fg=WHITE, bd=0, padx=15, pady=8, cursor="hand2",
              command=lambda: [op_var.set("IN"),  do_operation()]).pack(side="left", padx=5)
    tk.Button(btn_row, text="📤  Выдача", font=FONT_HEAD,
              bg=BG_LIGHT, fg=WHITE, bd=0, padx=15, pady=8, cursor="hand2",
              command=lambda: [op_var.set("OUT"), do_operation()]).pack(side="left", padx=5)

    # ---- History tree ----
    hist_frame = tk.Frame(mov_top, bg=BG_DARK)
    hist_frame.pack(side="left", fill="both", expand=True, padx=(15, 0))
    tk.Label(hist_frame, text="История операций",
             font=FONT_HEAD, bg=BG_DARK, fg=WHITE).pack(anchor="w", padx=12, pady=(10, 6))

    mov_tree = ttk.Treeview(
        hist_frame, style="Dark.Treeview",
        columns=("dt", "name", "loc", "op", "qty", "stock", "resp", "note"),
        show="headings", height=18,
    )
    for col, txt, w in [
        ("dt", "Дата/Время", 130), ("name", "Наименование посуды", 175),
        ("loc", "Склад", 150), ("op", "Операция", 125),
        ("qty", "Кол-во", 65), ("stock", "Остаток", 65),
        ("resp", "Ответственный", 100), ("note", "Примечание", 110),
    ]:
        mov_tree.heading(col, text=txt)
        mov_tree.column(col, width=w,
                        anchor="center" if col not in ("name", "note", "resp") else "w")

    sc = ttk.Scrollbar(hist_frame, orient="vertical", command=mov_tree.yview)
    mov_tree.configure(yscrollcommand=sc.set)
    mov_tree.pack(side="left", fill="both", expand=True)
    sc.pack(side="right", fill="y")
    mov_tree.tag_configure("in",  foreground=CAT_C)
    mov_tree.tag_configure("out", foreground=CAT_A)
    mov_tree.tag_configure("move", foreground=YELLOW)

    for m in reversed(MOVEMENTS):
        mov_tree.insert("", "end",
                        values=(m[0], m[2], m[6], m[3], m[4], m[5], m[7], m[8]),
                        tags=(op_tag(m[3]),))

    def refresh():
        """Новая посуда / изменения остатков из других разделов."""
        names = [f"{p[1]}. {p[2]}" for p in PARTS_DATA]
        mov_part_cb.configure(values=names)
        if mov_part_cb.get() and mov_part_cb.get() not in names:
            mov_part_cb.set("")
        on_part_select(pick_wh=False)
        # журнал: добавляем строки, появившиеся без этой формы (перемещения, новая посуда)
        shown = len(mov_tree.get_children())
        if shown != len(MOVEMENTS):
            for row in mov_tree.get_children():
                mov_tree.delete(row)
            for m in reversed(MOVEMENTS):
                mov_tree.insert("", "end",
                                values=(m[0], m[2], m[6], m[3], m[4], m[5], m[7], m[8]),
                                tags=(op_tag(m[3]),))

    register_refresh(refresh)
    return mov_frame
