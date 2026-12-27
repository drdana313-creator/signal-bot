# -*- coding: utf-8 -*-
"""
ثبت سیگنال‌ها، جلوگیری از تکرار، و پیگیری وضعیت
"""
import json
import os
import time
from datetime import datetime
from config import (
    SIGNALS_JSON,
    MIN_TIME_BETWEEN_SIGNALS,
    MIN_RSI_DELTA,
    MIN_PRICE_CHANGE_PCT,
)


def _load():
    if not os.path.exists(SIGNALS_JSON):
        return []
    try:
        with open(SIGNALS_JSON, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _save(signals):
    with open(SIGNALS_JSON, "w", encoding="utf-8") as f:
        json.dump(signals, f, ensure_ascii=False, indent=2)


def can_emit(symbol, side, rsi, price):
    """
    آیا می‌توان برای این جفت‌ارز سیگنال جدید صادر کرد؟
    - حداقل فاصله‌ی زمانی از آخرین سیگنال همان جفت‌ارز
    - حداقل فاصله‌ی RSI
    - حداقل تغییر قیمت
    """
    signals = _load()
    now = time.time()

    # آخرین سیگنال این جفت‌ارز
    last = None
    for s in reversed(signals):
        if s.get("symbol") == symbol:
            last = s
            break

    if last is None:
        return True

    # ۱. فاصله‌ی زمانی
    last_ts = last.get("ts", 0)
    if now - last_ts < MIN_TIME_BETWEEN_SIGNALS:
        return False

    # ۲. فاصله‌ی RSI (فقط اگر جهت یکی باشد)
    if last.get("side") == side:
        last_rsi = last.get("rsi", 0)
        if abs(rsi - last_rsi) < MIN_RSI_DELTA:
            return False

    # ۳. تغییر قیمت
    last_price = last.get("entry", 0)
    if last_price > 0:
        change_pct = abs(price - last_price) / last_price * 100
        if change_pct < MIN_PRICE_CHANGE_PCT:
            return False

    return True


def add_signal(signal):
    """سیگنال جدید را ثبت می‌کند (با ts و وضعیت open)."""
    signals = _load()
    sig = dict(signal)
    sig["ts"] = time.time()
    sig["status"] = "open"        # open / tp1 / tp2 / tp3 / sl
    sig["result"] = None          # win / loss / None
    sig["closed_at"] = None
    signals.append(sig)
    # فقط ۵۰۰ سیگنال آخر را نگه دار
    signals = signals[-500:]
    _save(signals)
    return sig


def update_status(symbol, current_price):
    """
    به‌روزرسانی وضعیت سیگنال‌های باز.
    رسیدن به TP1 به بعد = برد (Win) برای محاسبه وین‌ریت واقعی اسکالپ.
    """
    signals = _load()
    changed = []
    for s in signals:
        if s.get("symbol") != symbol or s.get("status") != "open":
            continue
        side = s["side"]
        sl = s["sl"]
        tp1, tp2, tp3 = s["tp1"], s["tp2"], s["tp3"]

        if side == "LONG":
            if current_price <= sl:
                s["status"] = "sl"
                s["result"] = "loss"
                s["closed_at"] = time.time()
                changed.append(s)
            elif current_price >= tp3:
                s["status"] = "tp3"
                s["result"] = "win"
                s["closed_at"] = time.time()
                changed.append(s)
            elif current_price >= tp2:
                s["status"] = "tp2"
                s["result"] = "win"
                changed.append(s)
            elif current_price >= tp1:
                s["status"] = "tp1"
                s["result"] = "win"
                changed.append(s)
        else:
            if current_price >= sl:
                s["status"] = "sl"
                s["result"] = "loss"
                s["closed_at"] = time.time()
                changed.append(s)
            elif current_price <= tp3:
                s["status"] = "tp3"
                s["result"] = "win"
                s["closed_at"] = time.time()
                changed.append(s)
            elif current_price <= tp2:
                s["status"] = "tp2"
                s["result"] = "win"
                changed.append(s)
            elif current_price <= tp1:
                s["status"] = "tp1"
                s["result"] = "win"
                changed.append(s)

    if changed:
        _save(signals)
    return changed


def get_stats(last_hours=24):
    """آمار سیگنال‌های N ساعت گذشته."""
    signals = _load()
    now = time.time()
    cutoff = now - last_hours * 3600
    recent = [s for s in signals if s.get("ts", 0) >= cutoff]

    total = len(recent)
    wins = sum(1 for s in recent if s.get("result") == "win" or s.get("status") in ("tp1","tp2","tp3"))
    losses = sum(1 for s in recent if s.get("result") == "loss" or s.get("status") == "sl")
    open_count = sum(1 for s in recent if s.get("status") == "open")
    closed = wins + losses
    win_rate = (wins / closed * 100) if closed > 0 else 0

    return {
        "total": total,
        "wins": wins,
        "losses": losses,
        "open": open_count,
        "win_rate": round(win_rate, 1),
        "recent": recent,
    }


def format_report(last_hours=6):
    """متن گزارش ۶ ساعته."""
    stats = get_stats(last_hours)
    lines = []
    lines.append("📊 گزارش سیگنال‌های MYCR77")
    lines.append(f"⏱ بازه: {last_hours} ساعت گذشته")
    lines.append("")
    lines.append(f"📌 کل سیگنال‌ها: {stats['total']}")
    lines.append(f"✅ سودده: {stats['wins']}")
    lines.append(f"❌ ضررده: {stats['losses']}")
    lines.append(f"🟡 باز: {stats['open']}")
    lines.append(f"📈 نرخ برد: {stats['win_rate']}%")
    lines.append("")
    if stats["recent"]:
        lines.append("🔹 آخرین سیگنال‌ها:")
        for s in stats["recent"][-5:]:
            emoji = "🟢" if s["side"] == "LONG" else "🔴"
            status = s.get("status", "open")
            result = s.get("result") or "—"
            lines.append(f"{emoji} {s['symbol']} | {s['side']} | {status} | {result}")
    return "\n".join(lines)


def get_open_symbols():
    signals = _load()
    syms = set()
    for s in signals:
        if s.get("status") == "open":
            syms.add(s["symbol"])
    return list(syms)
