import tkinter as tk
from tkinter import ttk, simpledialog

from config import (
    BG_DARK, BG_CARD, BG_LIGHT, ACCENT, YELLOW, WHITE, GRAY,
    CAT_A, CAT_B, CAT_C, RED_WARN,
    FONT_TITLE, FONT_HEAD, FONT_NORMAL, FONT_SMALL,
)
from models.inventory import (
    STOCK, WAREHOUSES, DEFAULT_WH, CATERING, register_refresh, notify_all,
    get_part, warehouse_items, warehouse_totals, part_locations, set_place,
)
from ui.dialogs import ask_transfer
from utils.formulas import get_rop, fmt

# ---- Layout constants ----
CW, CH = 680, 470

SELECT_COLOR = "#2563eb"   # рамка выбранного склада

WH_COLOR = {
    "Белая мойка": CAT_A,
    CATERING: ACCENT,
    "Европа": CAT_B,
    "Большая юрта": CAT_C,
}

# Прямоугольники складов на схеме (x1, y1, x2, y2). Кейтеринг — внутри Белой мойки.
WH_BOXES = {
    "Белая мойка":  (14, 42, 400, 424),
    CATERING:       (30, 238, 384, 410),
    "Европа":       (414, 42, 666, 224),
    "Большая юрта": (414, 242, 666, 424),
}
# порядок проверки попадания курсора: сначала вложенные
HIT_ORDER = [CATERING, "Белая мойка", "Европа", "Большая юрта"]


def _wh_at(x, y):
    for w in HIT_ORDER:
        x1, y1, x2, y2 = WH_BOXES[w]
        if x1 <= x <= x2 and y1 <= y <= y2:
            return w
    return None


def build(parent: tk.Frame, frames: dict) -> tk.Frame:
    wh_frame = tk.Frame(parent, bg=BG_DARK)
    frames["warehouse"] = wh_frame

    head = tk.Frame(wh_frame, bg=BG_DARK)
    head.pack(fill="x")
    tk.Label(head, text="Склады",
             font=FONT_TITLE, bg=BG_DARK, fg=WHITE).pack(side="left", padx=12, pady=(10, 6))
    tk.Label(head, text="Выберите склад на схеме → перетащите позицию из списка на другой склад, "
                        "или нажмите «Переместить»",
             font=FONT_SMALL, bg=BG_DARK, fg=GRAY).pack(side="left", padx=8, pady=(14, 6))

    state = {"wh": DEFAULT_WH}

    wh_content = tk.Frame(wh_frame, bg=BG_DARK)
    wh_content.pack(fill="both", expand=True)

    # ---- Right panel: items of the selected warehouse ----
    wh_right = tk.Frame(wh_content, bg=BG_CARD, width=420)
    wh_right.pack(side="right", fill="y", padx=(10, 0))
    wh_right.pack_propagate(False)

    title_var = tk.StringVar()
    tk.Label(wh_right, textvariable=title_var, font=FONT_HEAD, bg=BG_CARD, fg=WHITE,
             wraplength=400, justify="left").pack(anchor="w", padx=10, pady=(10, 2))

    srow = tk.Frame(wh_right, bg=BG_CARD)
    srow.pack(fill="x", padx=10)
    search_var = tk.StringVar()
    tk.Entry(srow, textvariable=search_var, font=FONT_NORMAL, bg=BG_LIGHT, fg=WHITE,
             insertbackground=WHITE, bd=0).pack(side="left", fill="x", expand=True, ipady=5)
    zero_var = tk.BooleanVar(value=False)
    tk.Checkbutton(srow, text="с нулём", variable=zero_var, font=FONT_SMALL,
                   bg=BG_CARD, fg=GRAY, activebackground=BG_CARD, selectcolor=BG_LIGHT,
                   command=lambda: rebuild_list()).pack(side="left", padx=6)
    tk.Label(wh_right, text="↑ Поиск по названию / месту", font=FONT_SMALL,
             bg=BG_CARD, fg=GRAY).pack(anchor="w", padx=10)

    btn_row = tk.Frame(wh_right, bg=BG_CARD)
    btn_row.pack(fill="x", padx=10, pady=(6, 2))

    def _btn(text, cmd, bg=BG_LIGHT, fg=WHITE):
        tk.Button(btn_row, text=text, font=FONT_NORMAL, bg=bg, fg=fg, bd=0,
                  padx=7, pady=6, cursor="hand2", command=cmd).pack(side="left", padx=(0, 4))

    info_var = tk.StringVar(value="Выберите позицию в списке")
    tk.Label(wh_right, textvariable=info_var, font=("Helvetica", 9, "bold"),
             bg=BG_CARD, fg=YELLOW, wraplength=400, justify="left"
             ).pack(side="bottom", anchor="w", padx=10, pady=8)

    wh_list = ttk.Treeview(wh_right, style="Dark.Treeview",
                           columns=("no", "name", "qty", "place"),
                           show="headings", height=18, selectmode="browse")
    for col, txt, w in [("no", "№", 34), ("name", "Наименование", 190),
                        ("qty", "Кол-во", 55), ("place", "Место", 110)]:
        wh_list.heading(col, text=txt)
        wh_list.column(col, width=w, anchor="w" if col in ("name", "place") else "center")
    wh_list.pack(fill="both", expand=True, padx=5, pady=5)
    wh_list.tag_configure("danger", foreground=RED_WARN)
    wh_list.tag_configure("zero", foreground=GRAY)

    # ---- Left panel: map ----
    wh_left = tk.Frame(wh_content, bg=BG_DARK)
    wh_left.pack(side="left", fill="both", expand=True)
    canvas = tk.Canvas(wh_left, bg="#f8fafc", width=CW, height=CH,
                       highlightthickness=1, highlightbackground=BG_LIGHT)
    canvas.pack(padx=5, pady=5)

    # ------------------------------------------------------------------
    def selected_no():
        sel = wh_list.selection()
        if not sel:
            return None
        return int(wh_list.set(sel[0], "no"))

    def rebuild_list(keep_no=None):
        if keep_no is None:
            keep_no = selected_no()
        wh = state["wh"]
        for row in wh_list.get_children():
            wh_list.delete(row)
        q = search_var.get().strip().lower()
        for p, qty, place in warehouse_items(wh, with_zero=zero_var.get()):
            if q and q not in p[2].lower() and q not in place.lower():
                continue
            tags = ("danger",) if (qty > 0 and STOCK.get(p[1], 0) <= get_rop(p)) \
                else (("zero",) if qty == 0 else ())
            iid = wh_list.insert("", "end", values=(p[1], p[2], qty, place), tags=tags)
            if p[1] == keep_no:
                wh_list.selection_set(iid)
                wh_list.see(iid)
        totals = warehouse_totals()[wh]
        title_var.set(f"{wh}: {totals['items']} поз. · {fmt(totals['units'])} ед.")
        on_select()

    def draw_map():
        canvas.delete("all")
        canvas.create_rectangle(0, 0, CW, CH, fill="#f8fafc", outline="")
        canvas.create_text(CW // 2, 20, text="Склады посуды — схема (текущее состояние)",
                           font=("Helvetica", 12, "bold"), fill=WHITE)
        totals = warehouse_totals()
        for wh in ["Белая мойка", CATERING, "Европа", "Большая юрта"]:
            x1, y1, x2, y2 = WH_BOXES[wh]
            color = WH_COLOR[wh]
            sel = (wh == state["wh"])
            fill = "#e8f0fe" if sel else ("#f3eef1" if wh == CATERING else "#eef2f7")
            canvas.create_rectangle(x1, y1, x2, y2, fill=fill,
                                    outline=SELECT_COLOR if sel else color,
                                    width=4 if sel else 2,
                                    dash=() if sel else (4, 2))
            t = totals[wh]
            name = wh.split(" / ")[-1] if wh == CATERING else wh
            canvas.create_text(x1 + 12, y1 + 16, text=name, anchor="w",
                               font=("Helvetica", 12, "bold"), fill=color)
            canvas.create_text(x1 + 12, y1 + 38, anchor="w",
                               text=f"{t['items']} позиций · {fmt(t['units'])} ед.",
                               font=("Helvetica", 10), fill=WHITE)
            canvas.create_text(x1 + 12, y1 + 58, anchor="w",
                               text=f"{fmt(t['value'])} сом",
                               font=("Helvetica", 9), fill=GRAY)
            if t["danger"]:
                canvas.create_text(x1 + 12, y1 + 78, anchor="w",
                                   text=f"⚠️ {t['danger']} поз. ниже ROP",
                                   font=("Helvetica", 9, "bold"), fill=RED_WARN)
            if wh == "Белая мойка":
                canvas.create_text(x1 + 12, y1 + 100, anchor="w",
                                   text="(основной склад; подсклад «Кейтеринг» — ниже)",
                                   font=("Helvetica", 8), fill=GRAY)

        canvas.create_text(CW // 2, CH - 22, fill=GRAY, font=("Helvetica", 9),
                           text="Клик по складу — показать его посуду  ·  "
                                "Перетащите строку списка на склад — переместить")

    def on_select(event=None):
        no = selected_no()
        if no is None:
            info_var.set("Выберите позицию в списке")
            return
        p = get_part(no)
        rop_val = get_rop(p)
        stock_now = STOCK.get(no, 0)
        status = "⚠️ НУЖЕН ЗАКУП!" if stock_now <= rop_val else "✅ Норма"
        spread = "\n".join(f"   • {w}: {q} ед." + (f"  ({pl})" if pl else "")
                           for w, q, pl in part_locations(no)) or "   • нигде нет"
        info_var.set(f"🍽 {p[2]}\n📍 Где лежит:\n{spread}\n"
                     f"📊 Всего: {stock_now} ед.   🔔 ROP: {rop_val:.0f}   {status}")

    wh_list.bind("<<TreeviewSelect>>", on_select)
    search_var.trace_add("write", lambda *_: rebuild_list())

    def select_warehouse(wh):
        state["wh"] = wh
        draw_map()
        rebuild_list(keep_no=selected_no())

    # ---- клик по схеме ----
    def on_canvas_click(event):
        wh = _wh_at(event.x, event.y)
        if wh:
            select_warehouse(wh)

    canvas.bind("<Button-1>", on_canvas_click)

    # ---- действия ----
    def do_transfer(dst=None):
        no = selected_no()
        if no is None:
            info_var.set("⚠️ Сначала выберите позицию в списке")
            return
        ask_transfer(wh_frame.winfo_toplevel(), no, src=state["wh"], dst=dst)

    def do_place():
        no = selected_no()
        if no is None:
            info_var.set("⚠️ Сначала выберите позицию в списке")
            return
        p = get_part(no)
        wh = state["wh"]
        cur = next((pl for w, _, pl in part_locations(no) if w == wh), "")
        new = simpledialog.askstring(
            "Изменить место",
            f"{p[2]}\nСклад: {wh}\n\nМесто (стеллаж, полка, ячейка — любой текст):",
            initialvalue=cur, parent=wh_frame.winfo_toplevel())
        if new is None:
            return
        set_place(no, wh, new)
        notify_all()

    def do_add():
        from ui.app_window import show_frame
        show_frame("newpart")

    _btn("↔ Переместить", do_transfer, ACCENT, "#ffffff")
    _btn("📍 Место", do_place)
    _btn("➕ Новая", do_add)

    # ---- перетаскивание строки на склад ----
    drag = {"no": None, "x": 0, "y": 0, "active": False}

    def drag_start(event):
        iid = wh_list.identify_row(event.y)
        drag.update(no=int(wh_list.set(iid, "no")) if iid else None,
                    x=event.x_root, y=event.y_root, active=False)

    def drag_motion(event):
        if drag["no"] is None:
            return
        if not drag["active"] and (abs(event.x_root - drag["x"]) > 8 or
                                   abs(event.y_root - drag["y"]) > 8):
            drag["active"] = True
            wh_list.configure(cursor="hand2")
        if drag["active"]:
            cx, cy = event.x_root - canvas.winfo_rootx(), event.y_root - canvas.winfo_rooty()
            target = _wh_at(cx, cy)
            if target != drag.get("hover"):
                drag["hover"] = target
                draw_map()
                if target:
                    x1, y1, x2, y2 = WH_BOXES[target]
                    canvas.create_rectangle(x1 + 3, y1 + 3, x2 - 3, y2 - 3,
                                            outline=ACCENT, width=3)

    def drag_end(event):
        wh_list.configure(cursor="")
        no, was_active = drag["no"], drag["active"]
        drag.update(no=None, active=False, hover=None)
        if no is None or not was_active:
            return
        cx, cy = event.x_root - canvas.winfo_rootx(), event.y_root - canvas.winfo_rooty()
        target = _wh_at(cx, cy)
        draw_map()
        if target and target != state["wh"]:
            ask_transfer(wh_frame.winfo_toplevel(), no, src=state["wh"], dst=target)

    wh_list.bind("<ButtonPress-1>", drag_start, add="+")
    wh_list.bind("<B1-Motion>", drag_motion)
    wh_list.bind("<ButtonRelease-1>", drag_end, add="+")
    wh_list.bind("<Double-1>", lambda e: do_place())

    def refresh():
        draw_map()
        rebuild_list()

    register_refresh(refresh)
    draw_map()
    rebuild_list()
    return wh_frame
