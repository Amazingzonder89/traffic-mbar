"""Stage-1 text: deterministic templates, RU/EN. Format «Вывод → Драйверы → Рекомендация».

Every number in the text is taken from the computed report — never invented. In stage 2 the same
inputs go to Claude (see nlg/claude.py), whose output is validated against these numbers.
"""
from __future__ import annotations


def _fmt_int(v: float, lang: str) -> str:
    v = round(v)
    if v >= 1_000_000:
        return (f"{v / 1e6:.1f} млн" if lang == "ru" else f"{v / 1e6:.1f}M").replace(".", "," if lang == "ru" else ".")
    if v >= 10_000:
        return f"{round(v / 1000):,} тыс.".replace(",", " ") if lang == "ru" else f"{round(v / 1000):,}K"
    return f"{v:,}".replace(",", " " if lang == "ru" else ",")


def _pct(v: float) -> str:
    return f"{v:+.0f}%".replace("-", "−")


H_RU = {7: "7 дней", 30: "30 дней", 90: "90 дней"}
H_EN = {7: "7 days", 30: "30 days", 90: "90 days"}


def verdict(direction: str, lang: str) -> str:
    return {
        ("up", "ru"): "Прилив", ("down", "ru"): "Отлив", ("flat", "ru"): "Штиль",
        ("up", "en"): "Rising tide", ("down", "en"): "Ebbing", ("flat", "en"): "Steady",
    }[(direction, lang)]


def summary(name: dict, h: int, point: float, yoy: float | None, vs_normal: float | None,
            drivers: list[dict], low_reliability: bool, lang: str) -> str:
    n = name[lang]
    d = ", ".join(f"{(x['label_' + lang]).split(' — ')[0].lower()} {_pct(x['pct'])}" for x in drivers[:2])
    if lang == "ru":
        s = f"{n}: в ближайшие {H_RU[h]} ожидается около {_fmt_int(point, 'ru')} прибытий"
        s += f" — {_pct(yoy)} к тому же периоду прошлого года." if yoy is not None else "."
        if d:
            s += f" Главные факторы: {d}."
        if vs_normal is not None and abs(vs_normal) >= 5:
            s += f" Это {'выше' if vs_normal > 0 else 'ниже'} обычного уровня за 3 года ({_pct(vs_normal)})."
        if low_reliability:
            s += " Точность модели здесь ниже обычной — используйте как ориентир."
        return s
    s = f"{n}: over the next {H_EN[h]} expect about {_fmt_int(point, 'en')} arrivals"
    s += f" — {_pct(yoy)} vs the same period last year." if yoy is not None else "."
    if d:
        s += f" Main factors: {d}."
    if vs_normal is not None and abs(vs_normal) >= 5:
        s += f" That is {'above' if vs_normal > 0 else 'below'} the 3-year normal ({_pct(vs_normal)})."
    if low_reliability:
        s += " Model accuracy is lower than usual here — treat it as a guide."
    return s


def recommendations(direction: str, yoy: float | None, drivers: list[dict], top_origin: tuple[str, str, float] | None,
                    bad_weather: bool, peak_weekday: str | None, lang: str) -> list[str]:
    ru, en = [], []
    if direction == "up":
        ru.append("Усильте смены и проверьте график персонала на пиковые дни" + (f" ({peak_weekday['ru']})" if peak_weekday else "") + ".")
        en.append("Add staff to shifts and check the rota for peak days" + (f" ({peak_weekday['en']})" if peak_weekday else "") + ".")
        ru.append("Увеличьте закупки ходовых позиций заранее — поставщики в сезон отвечают дольше.")
        en.append("Order best-sellers earlier — suppliers are slower in high season.")
    elif direction == "down":
        ru.append("Сократите закупки скоропортящегося и держите минимальный запас.")
        en.append("Cut perishable orders and keep minimum stock.")
        ru.append("Сделайте ставку на местных гостей и экспатов: акции в будни, события.")
        en.append("Focus on locals and expats: weekday offers and events.")
    else:
        ru.append("Поток стабильный — хорошее окно для обучения персонала и обновления меню.")
        en.append("Flow is stable — a good window for staff training and menu updates.")
    hol = next((d for d in drivers if d["kind"] == "holiday" and d["pct"] > 2), None)
    if hol:
        ru.append(f"Подготовьтесь к периоду «{hol['label_ru']}»: бронирования, запасы, праздничное предложение.")
        en.append(f"Get ready for «{hol['label_en']}»: bookings, stock, a festive offer.")
    if top_origin:
        cc_ru, cc_en, share = top_origin
        ru.append(f"Крупнейший зарубежный рынок по рейсам — {cc_ru} ({share:.0f}% международных прилётов): меню и соцсети на их языке окупаются.")
        en.append(f"Largest foreign market by flights — {cc_en} ({share:.0f}% of international arrivals): menus and socials in their language pay off.")
    if bad_weather:
        ru.append("В новостях — погодные риски: подготовьте план для крытой зоны и доставки.")
        en.append("Weather risks in the news: plan for indoor seating and delivery.")
    return (ru if lang == "ru" else en)[:4]
