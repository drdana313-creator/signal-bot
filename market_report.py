# -*- coding: utf-8 -*-
import time
import requests
import binance_api as bapi

TGJU_BASE = "https://api.tgju.org/v1/market/indicator/summary-table-data/"

TGJU_ITEMS = [
    ("price_eur", "یورو"),
    ("price_dollar_rl", "دلار آمریکا"),
    ("crypto-tether-irr", "تتر"),
    ("price_gbp", "پوند انگلیس"),
    ("price_aed", "درهم امارات"),
    ("price_cny", "یوآن چین"),
    ("price_try", "لیر ترکیه"),
    ("price_kwd", "دینار کویت"),
    ("price_iqd", "دینار عراق (هر ۱۰۰۰)"),
    ("geram18", "طلای ۱۸ عیار (هر گرم)"),
    ("sekee", "سکه امامی"),
    ("sekee_bahar", "سکه بهار آزادی"),
    ("sekke_nim", "نیم سکه"),
    ("sekke_rob", "ربع سکه"),
    ("sekke_gerami", "سکه گرمی"),
]


def _tgju_price(slug):
    try:
        r = requests.get(TGJU_BASE + slug, timeout=10)
        j = r.json()
        data = j.get("data") or []
        if not data:
            return None
        # ستون اول معمولاً آخرین قیمت است
        raw = data[0][0]
        num = raw.replace(",", "").strip()
        return float(num)
    except Exception:
        return None


def _fmt(n):
    return f"{int(n):,}"


def build_iran_market_text():
    lines = []
    for slug, label in TGJU_ITEMS:
        p = _tgju_price(slug)
        if p is None:
            continue
        emoji = "✅" if label == "یورو" else ("🔸" if "سکه" not in label and "طلا" not in label else "🔹")
        lines.append(f"{emoji} {label} : {_fmt(p)}")
    now = time.localtime(time.time() + 3 * 3600 + 1800)
    lines.append(f"⏰ ساعت : {time.strftime('%H:%M', now)}")
    lines.append(f"📅 تاریخ : {time.strftime('%Y/%m/%d', now)} (میلادی)")
    return "\n".join(lines)


def build_top20_text():
    try:
        syms = bapi.get_top_usdt_symbols(20)
        lines = ["💹 ۲۰ ارز برتر بازار (حجم ۲۴ ساعته)", ""]
        for i, s in enumerate(syms, 1):
            try:
                k = bapi.get_klines(s, "15m", 100)
                price = k[-1]["close"]
                prev = k[0]["close"]
                chg = (price - prev) / prev * 100 if prev else 0
                rsi_v = bapi.rsi([x["close"] for x in k], 14)
                arrow = "📈" if chg >= 0 else "📉"
                rsi_str = f"{rsi_v:.0f}" if rsi_v is not None else "-"
                lines.append(f"{i}. {s}")
                lines.append(f"   💵 {price:.6g} | {arrow} {chg:+.2f}% | RSI {rsi_str}")
                lines.append("")
            except Exception:
                continue
        return "\n".join(lines)
    except Exception as e:
        return f"خطا در دریافت ۲۰ ارز برتر: {e}"


