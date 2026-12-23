import math


def fmt(n):
    """Форматирование чисел через пробел: 1234567 → '1 234 567'"""
    try:
        return f"{int(n):,}".replace(",", " ")
    except (TypeError, ValueError):
        return str(n)


def sku(p):
    """Артикул (SKU) позиции: 'POS-A-001'. p — строка PARTS_DATA."""
    return f"POS-{p[0]}-{p[1]:03d}"


def eoq_f(D, S, H):
    """EOQ: Q* = sqrt(2*D*S / H)"""
    if H <= 0 or D <= 0:
        return 0
    return math.sqrt(2 * D * S / H)


def safety_stock(z, sigma_d, lt):
    """Страховой запас: SS = z * σd * sqrt(LT)"""
    return z * sigma_d * math.sqrt(lt)


def rop_f(d_daily, lt, ss):
    """Точка перезаказа: ROP = d̄ * LT + SS"""
    return d_daily * lt + ss


def annual_cost(D, Q, S, H):
    """Годовые суммарные затраты: TC = (D/Q)*S + (Q/2)*H"""
    if Q <= 0:
        return 0
    return (D / Q) * S + (Q / 2) * H


def get_rop(p):
    """
    Расчёт ROP для позиции.
    p — строка PARTS_DATA (кортеж).
    Сервис-уровень 95% (z = 1.65).
    """
    d_daily = p[4] / 365
    ss = 1.65 * p[7] * math.sqrt(p[6])
    return d_daily * p[6] + ss
