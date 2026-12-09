"""Report text: deterministic templates in Russian, English and Vietnamese. «Вывод → Факторы → Что делать».

Every number in the text is taken from the computed report — never invented. No paid LLM is used:
templates are free, instant and cannot hallucinate. Plain words over metaphors: the reader is a venue
owner deciding on staff and stock, not an analyst.
"""
from __future__ import annotations

from ..i18n import LANGS, compact, pct

_fmt_int = compact  # kept for callers that still import the old name
_pct = pct

HZ = {"ru": {7: "7 дней", 30: "30 дней", 90: "90 дней"},
      "en": {7: "7 days", 30: "30 days", 90: "90 days"},
      "vi": {7: "7 ngày", 30: "30 ngày", 90: "90 ngày"}}

VERDICT = {"ru": {"up": "Рост", "down": "Спад", "flat": "Стабильно"},
           "en": {"up": "Rising", "down": "Falling", "flat": "Steady"},
           "vi": {"up": "Tăng", "down": "Giảm", "flat": "Ổn định"}}

WEEKDAYS = {"ru": ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"],
            "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
            "vi": ["thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật"]}


def verdict(direction: str, lang: str) -> str:
    return VERDICT[lang][direction]


def _label(d: dict, lang: str) -> str:
    return d.get(f"label_{lang}") or d.get("label_en") or d["label_ru"]


def summary(name: dict, h: int, point: float, yoy: float | None, vs_normal: float | None,
            drivers: list[dict], low_reliability: bool, lang: str) -> str:
    n = name.get(lang) or name["en"]
    d = ", ".join(f"{_label(x, lang).split(' — ')[0].lower()} {pct(x['pct'])}" for x in drivers[:2])
    above = vs_normal is not None and vs_normal > 0
    if lang == "ru":
        s = f"{n}: в ближайшие {HZ['ru'][h]} ожидается около {compact(point, 'ru')} прибытий"
        s += f" — {pct(yoy)} к тому же периоду прошлого года." if yoy is not None else "."
        if d:
            s += f" Главные факторы: {d}."
        if vs_normal is not None and abs(vs_normal) >= 5:
            s += f" Это {'выше' if above else 'ниже'} обычного уровня за 3 года ({pct(vs_normal)})."
        if low_reliability:
            s += " Точность модели здесь ниже обычной — используйте как ориентир."
        return s
    if lang == "vi":
        s = f"{n}: trong {HZ['vi'][h]} tới dự kiến đón khoảng {compact(point, 'vi')} lượt khách"
        s += f" — {pct(yoy)} so với cùng kỳ năm trước." if yoy is not None else "."
        if d:
            s += f" Yếu tố chính: {d}."
        if vs_normal is not None and abs(vs_normal) >= 5:
            s += f" Mức này {'cao hơn' if above else 'thấp hơn'} mức bình thường của 3 năm gần đây ({pct(vs_normal)})."
        if low_reliability:
            s += " Độ chính xác của mô hình ở đây thấp hơn thường lệ — chỉ nên dùng để tham khảo."
        return s
    s = f"{n}: over the next {HZ['en'][h]} expect about {compact(point, 'en')} arrivals"
    s += f" — {pct(yoy)} vs the same period last year." if yoy is not None else "."
    if d:
        s += f" Main factors: {d}."
    if vs_normal is not None and abs(vs_normal) >= 5:
        s += f" That is {'above' if above else 'below'} the 3-year normal ({pct(vs_normal)})."
    if low_reliability:
        s += " Model accuracy is lower than usual here — treat it as a guide."
    return s


def recommendations(direction: str, yoy: float | None, drivers: list[dict], top_origin: dict | None,
                    bad_weather: bool, peak_weekday: int | None, lang: str, big_event: dict | None = None) -> list[str]:
    """Up to four short, practical steps. `top_origin` = {"name": {lang: …}, "share": %}, `big_event` = the most
    significant event in the window (from the events engine) or None."""
    out = {l: [] for l in LANGS}
    add = lambda ru, en, vi: [out[l].append(t) for l, t in zip(LANGS, (ru, en, vi))]  # noqa: E731
    wd = {l: f" ({WEEKDAYS[l][peak_weekday]})" if peak_weekday is not None else "" for l in LANGS}
    if direction == "up":
        add(f"Усильте смены и проверьте график персонала на пиковые дни{wd['ru']}.",
            f"Add staff to shifts and check the rota for peak days{wd['en']}.",
            f"Tăng cường nhân sự và rà soát lịch ca cho những ngày cao điểm{wd['vi']}.")
        add("Закажите ходовые позиции заранее — в сезон поставщики отвечают дольше.",
            "Order best-sellers early — suppliers are slower in high season.",
            "Đặt trước các mặt hàng bán chạy — vào mùa cao điểm nhà cung cấp giao hàng chậm hơn.")
    elif direction == "down":
        add("Сократите закупки скоропортящегося и держите минимальный запас.",
            "Cut perishable orders and keep minimum stock.",
            "Giảm nhập hàng tươi sống, chỉ giữ mức tồn kho tối thiểu.")
        add("Сделайте ставку на местных гостей и экспатов: акции в будни, события.",
            "Focus on locals and expats: weekday offers and events.",
            "Tập trung vào khách địa phương và người nước ngoài sống tại đây: ưu đãi ngày thường, tổ chức sự kiện.")
    else:
        add("Поток стабильный — хорошее окно для обучения персонала и обновления меню.",
            "Flow is stable — a good window for staff training and menu updates.",
            "Lượng khách ổn định — thời điểm tốt để đào tạo nhân viên và làm mới thực đơn.")
    if big_event:
        n = big_event["name"]
        add(f"Главное событие периода — «{n['ru']}» ({big_event['when']['ru']}): заранее усильте смену и запасы на эти дни.",
            f"The key event of the period is «{n['en']}» ({big_event['when']['en']}): add staff and stock for those days in advance.",
            f"Sự kiện nổi bật của giai đoạn này là «{n['vi']}» ({big_event['when']['vi']}): tăng ca và dự trữ hàng cho những ngày đó từ sớm.")
    else:
        hol = next((d for d in drivers if d["kind"] == "holiday" and d["pct"] > 2), None)
        if hol:
            add(f"Подготовьтесь к периоду «{_label(hol, 'ru')}»: бронирования, запасы, праздничное предложение.",
                f"Get ready for «{_label(hol, 'en')}»: bookings, stock, a festive offer.",
                f"Chuẩn bị cho dịp «{_label(hol, 'vi')}»: nhận đặt bàn, dự trữ hàng, chuẩn bị ưu đãi dịp lễ.")
    if top_origin:
        nm, share = top_origin["name"], f"{top_origin['share']:.0f}"
        add(f"Крупнейший зарубежный рынок по рейсам — {nm['ru']} ({share}% международных прилётов): меню и соцсети на их языке окупаются.",
            f"Largest foreign market by flights — {nm['en']} ({share}% of international arrivals): menus and socials in their language pay off.",
            f"Thị trường nước ngoài lớn nhất theo chuyến bay là {nm['vi']} ({share}% lượt bay quốc tế): thực đơn và mạng xã hội bằng tiếng của họ sẽ mang lại hiệu quả.")
    if bad_weather:
        add("В новостях — погодные риски: подготовьте план для крытой зоны и доставки.",
            "Weather risks in the news: plan for indoor seating and delivery.",
            "Tin tức có cảnh báo thời tiết: chuẩn bị phương án khu vực trong nhà và giao hàng.")
    return out[lang][:4]


def event_tip(ev: dict, lang: str) -> str:
    """One line for «Что делать»: the biggest event of the period and how many extra people it may bring."""
    n, w = ev["name"][lang], ev["when"][lang]
    inf = ev.get("inflow")
    extra = compact(inf["extra"], lang) if inf and inf["extra"] >= 500 and not ev["in_forecast"] else None
    if lang == "ru":
        return f"{w} — «{n}»" + (f": ожидается около +{extra} приезжих сверх прогноза" if extra else "") + ". Усильте смену и запасы на эти дни, сделайте предложение под событие."
    if lang == "vi":
        return f"{w} — «{n}»" + (f": dự kiến thêm khoảng {extra} lượt khách ngoài dự báo" if extra else "") + ". Tăng ca, dự trữ hàng cho những ngày này và chuẩn bị ưu đãi theo sự kiện."
    return f"{w} — «{n}»" + (f": about +{extra} extra visitors on top of the forecast" if extra else "") + ". Add staff and stock for those days and prepare an event offer."
