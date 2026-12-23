import tkinter as tk
from tkinter import ttk

from config import (
    BG_DARK, BG_CARD, BG_LIGHT, ACCENT, GREEN,
    WHITE, GRAY, FONT_NORMAL, FONT_SMALL,
)

NAV_ITEMS = [
    ("dashboard",  "Главная"),
    ("stocklist",  "Текущий запас"),
    ("movement",   "Приём / Выдача"),
    ("reports",    "Отчёт / экспорт"),
    ("abc",        "ABC-анализ"),
    ("eoq",        "EOQ-расчёт"),
    ("rop",        "ROP / страховой запас"),
    ("warehouse",  "Склады"),
    ("newpart",    "Новая посуда"),
    ("search",     "Поиск позиции"),
]

TOOLBAR_ACTIONS = [
    ("Скрыть поля", "toggle_fields"),
    ("Фильтр", "cycle_filter"),
    ("Группировка", "abc"),
    ("Сортировка", "cycle_sort"),
    ("Цвет", "toggle_color"),
    ("Поделиться и экспорт", "reports"),
    ("⌕", "focus_stock_search"),
]

# ============================================================
# ГЛАВНОЕ ОКНО
# ============================================================
root = tk.Tk()
root.title("ПОСУДА — Система управления запасами v1")
root.geometry("1440x850")
root.minsize(1220, 760)
root.configure(bg=BG_DARK)
root.resizable(True, True)
root.option_add("*Font", "Helvetica 10")

sidebar = tk.Frame(root, bg=BG_CARD, width=235, highlightthickness=1,
                   highlightbackground=BG_LIGHT)
sidebar.pack(side="left", fill="y")
sidebar.pack_propagate(False)

workspace = tk.Frame(root, bg=BG_DARK)
workspace.pack(side="left", fill="both", expand=True)

logo_frame = tk.Frame(sidebar, bg=BG_CARD, height=92)
logo_frame.pack(fill="x")
logo_frame.pack_propagate(False)
tk.Label(logo_frame, text="🍽  ПОСУДА", font=("Helvetica", 16, "bold"),
         bg=BG_CARD, fg=WHITE).pack(anchor="w", padx=16, pady=(18, 2))
tk.Label(logo_frame, text="Управление запасами посуды", font=FONT_SMALL,
         bg=BG_CARD, fg=GRAY).pack(anchor="w", padx=16)

tk.Frame(sidebar, bg=BG_LIGHT, height=1).pack(fill="x", padx=12, pady=(0, 10))
tk.Label(sidebar, text="Разделы", font=("Helvetica", 10, "bold"),
         bg=BG_CARD, fg=GRAY).pack(anchor="w", padx=16, pady=(0, 6))

base_buttons: dict[str, tk.Button] = {}
for target, tab in NAV_ITEMS:
    btn = tk.Button(
        sidebar, text=tab, font=FONT_NORMAL, bg=BG_CARD, fg=WHITE,
        bd=0, relief="flat", anchor="w", padx=14, pady=9,
        activebackground="#f1f1f1", activeforeground=WHITE,
        cursor="hand2", command=lambda k=target: show_frame(k),
    )
    btn.pack(fill="x", padx=10, pady=1)
    base_buttons[target] = btn

tk.Frame(sidebar, bg=BG_CARD).pack(fill="y", expand=True)
tk.Button(sidebar, text="Поделиться / экспорт", font=FONT_NORMAL,
          bg=ACCENT, fg="#ffffff", bd=0, relief="flat",
          padx=12, pady=8, cursor="hand2",
          command=lambda: show_frame("reports")).pack(fill="x", padx=14, pady=(8, 4))
tk.Label(sidebar, text="Складская система · 2026\nСардарбеков Калыс",
         font=FONT_SMALL, bg=BG_CARD, fg=GRAY,
         justify="left").pack(anchor="w", padx=16, pady=(6, 16))

main_area = tk.Frame(workspace, bg=BG_DARK)
main_area.pack(fill="both", expand=True)

# ---- ttk style ----
style = ttk.Style()
style.theme_use("clam")
style.configure("Dark.Treeview",
                background=BG_CARD, foreground=WHITE,
                fieldbackground=BG_CARD, rowheight=25,
                borderwidth=1, relief="flat",
                font=("Helvetica", 10))
style.configure("Dark.Treeview.Heading",
                background="#fafafa", foreground=WHITE,
                borderwidth=1, relief="flat",
                font=("Helvetica", 10, "bold"))
style.map("Dark.Treeview",
          background=[("selected", ACCENT)],
          foreground=[("selected", WHITE)])
style.configure("TCombobox",
                fieldbackground=BG_CARD, background=BG_CARD,
                foreground=WHITE, arrowcolor=WHITE,
                borderwidth=1, padding=6)

# ---- Frames registry ----
frames: dict[str, tk.Frame] = {}
current_view = tk.StringVar(value="Главная")

viewbar = tk.Frame(workspace, bg=BG_CARD, height=52,
                   highlightthickness=1, highlightbackground=BG_LIGHT)
viewbar.pack(fill="x")
viewbar.pack_propagate(False)
tk.Label(viewbar, text="☰", font=("Helvetica", 12), bg=BG_CARD, fg=GRAY).pack(side="left", padx=(22, 12))
tk.Label(viewbar, textvariable=current_view, font=("Helvetica", 10, "bold"),
         bg=BG_CARD, fg=WHITE).pack(side="left")
tk.Label(viewbar, text="⌄", font=("Helvetica", 10), bg=BG_CARD, fg=GRAY).pack(side="left", padx=(6, 0))
tk.Frame(viewbar, bg=BG_CARD).pack(side="left", fill="x", expand=True)
toolbar_buttons: dict[str, tk.Button] = {}
for label, action in TOOLBAR_ACTIONS:
    bg = "#ffe6d5" if label == "Сортировка" else BG_CARD
    btn = tk.Button(
        viewbar, text=label, font=FONT_NORMAL, bg=bg, fg=GRAY,
        bd=0, relief="flat", padx=9, pady=5,
        activebackground="#f1f1f1", activeforeground=WHITE,
        cursor="hand2", command=lambda a=action: run_toolbar_action(a),
    )
    btn.pack(side="left", padx=2)
    toolbar_buttons[label] = btn


def run_toolbar_action(action: str):
    if action == "toggle_fields":
        show_frame("stocklist")
        frames["stocklist"].event_generate("<<ToggleFields>>")
    elif action == "cycle_filter":
        show_frame("stocklist")
        frames["stocklist"].event_generate("<<CycleFilter>>")
    elif action == "cycle_sort":
        show_frame("stocklist")
        frames["stocklist"].event_generate("<<CycleSort>>")
    elif action == "toggle_color":
        show_frame("stocklist")
        frames["stocklist"].event_generate("<<ToggleColorMode>>")
    elif action == "focus_stock_search":
        show_frame("stocklist")
        frames["stocklist"].event_generate("<<FocusTableSearch>>")
    elif action == "search":
        show_frame("search")
    else:
        show_frame(action)


def show_frame(name: str):
    for f in frames.values():
        f.pack_forget()
    frames[name].pack(fill="both", expand=True, padx=0, pady=0)
    current_view.set(next((label for key, label in NAV_ITEMS if key == name), name))
    for k, b in base_buttons.items():
        b.configure(
            bg=ACCENT if k == name else BG_CARD,
            fg="#ffffff" if k == name else WHITE,
        )
