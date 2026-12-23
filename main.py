"""
ПОСУДА — Система управления запасами посуды v1
Складская система · Сардарбеков Калыс · 2026
(на базе дипломной методики: ABC, EOQ, ROP/SS)

Запуск:
    python main.py
"""
import sys
import os

# Корень проекта в sys.path
sys.path.insert(0, os.path.dirname(__file__))

from models.inventory import load_state, save_state, migrate_from_json
from ui.app_window import root, main_area, frames, show_frame

# ---- ПРЕДВАРИТЕЛЬНАЯ загрузка сохранённых данных ----
# (до построения фреймов — чтобы таблица истории заполнилась корректно)
load_state()
migrate_from_json()   # если есть posuda.state.json — один раз перенесёт в SQLite

# ---- Построение всех фреймов ----
from ui.frames import dashboard, movement, stocklist, reports, abc_analysis
from ui.frames import eoq_rop, warehouse, search, newpart

dashboard.build(main_area, frames)
movement.build(main_area, frames)
stocklist.build(main_area, frames)
reports.build(main_area, frames)
abc_analysis.build(main_area, frames)
eoq_rop.build_eoq(main_area, frames)
eoq_rop.build_rop(main_area, frames)
warehouse.build(main_area, frames)
newpart.build(main_area, frames)
search.build(main_area, frames)

# ---- Показать главную страницу ----
show_frame("dashboard")


def on_close():
    save_state()
    root.destroy()


root.protocol("WM_DELETE_WINDOW", on_close)
root.mainloop()
