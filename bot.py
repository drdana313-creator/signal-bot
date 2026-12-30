import json
# -*- coding: utf-8 -*-
"""
ربات سیگنال MYCR77 — حلقه ۲۴ ساعته
"""
import time
import traceback
import requests
from datetime import datetime

from config import (
    TELEGRAM_TOKEN, CHANNEL_ID, ADMIN_CHAT_ID,
    RSI_TF, TRIGGER_TF,
    RSI_HIGH_THRESHOLD, RSI_LOW_THRESHOLD,
    LEVERAGE_TABLE,
    ATR_PERIOD, SL_ATR_MULT, TP1_ATR_MULT, TP2_ATR_MULT, TP3_ATR_MULT,
    USE_TREND_FILTER, EMA_TREND_PERIOD, VOLUME_MULT,
    SCAN_INTERVAL, REPORT_INTERVAL,
    MAX_RETRIES, RETRY_DELAY,
    EXTRA_SYMBOLS, TOP_SYMBOLS_LIMIT,
    LOG_FILE, INSTAGRAM_HASHTAGS,
)
from config import RUN_DURATION_SECONDS, DAILY_REPORT_HOUR_IR
from config import GOLDEN_RSI_HIGH, GOLDEN_RSI_LOW
from config import OPTIONAL_TREND_FILTER, SHOW_QUALITY_SCORE
import binance_api as bapi
import smc_strategy
import signal_tracker as st
import card_maker
import report
import market_report

_last_report_ts = 0
_symbols_cache = []
_symbols_cache_ts = 0
SYMBOLS_CACHE_TTL = 3600


def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def send_photo(photo_path, caption):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto"
    for attempt in range(MAX_RETRIES):
        try:
            with open(photo_path, "rb") as f:
                r = requests.post(url, data={
                    "chat_id": CHANNEL_ID,
                    "caption": caption,
                    "parse_mode": "HTML",
                }, files={"photo": f}, timeout=30)
            if r.ok:
                return True
            log(f"sendPhoto failed: {r.status_code} {r.text[:200]}")
        except Exception as e:
            log(f"sendPhoto error: {e}")
        time.sleep(RETRY_DELAY * (attempt + 1))
    return False


def pick_leverage(rsi):
    for low, high, side, lev, risk in LEVERAGE_TABLE:
        if side is None:
            continue
        if low <= rsi <= high:
            return side, lev, risk
    return None


def trend_filter_ok(info, side):
    """
    موتور ترکیبی (Confluence) برای وین‌ریت بالا:
    1) چرخش RSI 15m یا کندل خلاف جهت در 15m
    2) تأیید برگشت در 1m (RSI + کندل یا MACD)
    3) حجم بالای میانگین در 1m
    """
    if not USE_TREND_FILTER:
        return True

    rsi15 = info.get("rsi_15m")
    rsi15_prev = info.get("rsi_15m_prev")
    o15 = info.get("open_15m")
    c15 = info.get("close_15m")

    rsi1 = info.get("rsi_1m")
    rsi1_prev = info.get("rsi_1m_prev")
    o1 = info.get("open_1m")
    c1 = info.get("close_1m")
    hist = info.get("macd_hist")
    hist_prev = info.get("macd_hist_prev")

    if None in (rsi15, rsi15_prev, rsi1, rsi1_prev):
        return False

    vol_ok = info.get("volume_ok", False)
    if not vol_ok:
        return False

    if side == "SHORT":
        # RSI 15m باید از سقف برگشته باشد یا کندل 15m نزولی شود
        turn_15 = (rsi15 < rsi15_prev) or (c15 < o15)
        # در 1m هم RSI نزولی باشد و یا کندل نزولی / مکدی نزولی
        turn_1 = (rsi1 < rsi1_prev) and ((c1 < o1) or (hist is not None and hist_prev is not None and hist < hist_prev))
        return bool(turn_15 or turn_1)
    else:
        turn_15 = (rsi15 > rsi15_prev) or (c15 > o15)
        turn_1 = (rsi1 > rsi1_prev) and ((c1 > o1) or (hist is not None and hist_prev is not None and hist > hist_prev))
        return bool(turn_15 or turn_1)


def build_signal_text(sig, with_hashtags=False):
    lines = []
    if sig.get("golden"):
        lines.append("⭐ سیگنال طلایی ⭐")
        lines.append("")
    if SHOW_QUALITY_SCORE and sig.get("score") is not None:
        lines.append(f"🏅 امتیاز کیفیت: {sig['score']} از 4")
        lines.append("")
    emoji = "🟢" if sig["side"] == "LONG" else "🔴"
    lines.append(f"\u200e#{sig['symbol']} - {sig['side']} {emoji}")
    lines.append("")
    lines.append(f"📍 قیمت فعلی: {sig['entry']:.6g}")
    lines.append(f"📊 RSI فعلی: {sig['rsi']:.1f}")
    lines.append("")
    lines.append(f"🛑 حد ضرر: {sig['sl']:.6g}")
    lines.append("")
    lines.append(f"🎯 تارگت 1: {sig['tp1']:.6g}")
    lines.append(f"🎯 تارگت 2: {sig['tp2']:.6g}")
    lines.append(f"🎯 تارگت 3: {sig['tp3']:.6g}")
    lines.append("")
    tv_url = f"https://www.tradingview.com/chart/?symbol=BINANCE:{sig['symbol']}"
    lines.append(f'📈 <a href="{tv_url}">مشاهده چارت در تریدینگ‌ویو</a>')
    lines.append("")
    lines.append(f"⚖️ اهرم: x{sig['leverage']}")
    lines.append(f"💡 سطح ریسک: {sig['risk']}")
    lines.append("")
    lines.append('📣 کانال سیگنال: <a href="https://t.me/Mycr77_Signals">@Mycr77_Signals</a>')
    if with_hashtags:
        lines.append("")
        lines.append(INSTAGRAM_HASHTAGS)
    return "\n".join("\u200f" + l if l else l for l in lines)


def process_symbol(symbol):
    """تشخیص سیگنال با استراتژی SMC."""
    try:
        res = smc_strategy.analyze_smc(symbol)
    except Exception:
        return
    if not res or not res.get("side"):
        return

    side = res["side"]
    price = res["price"]
    atr1 = res.get("atr") or 0
    if atr1 <= 0:
        return

    try:
        changed = st.update_status(symbol, price)
        for item in changed:
            log(f"status change: {item['symbol']} → {item['status']} ({item['result']})")
    except Exception:
        pass

    rsi_val = res.get("rsi") or 50.0
    if not st.can_emit(symbol, side, rsi_val, price):
        return

    pick = pick_leverage(rsi_val) or (side, 15, "بالا")
    _, lev, risk = pick

    if side == "LONG":
        sl = price - SL_ATR_MULT * atr1
        tp1 = price + TP1_ATR_MULT * atr1
        tp2 = price + TP2_ATR_MULT * atr1
        tp3 = price + TP3_ATR_MULT * atr1
    else:
        sl = price + SL_ATR_MULT * atr1
        tp1 = price - TP1_ATR_MULT * atr1
        tp2 = price - TP2_ATR_MULT * atr1
        tp3 = price - TP3_ATR_MULT * atr1

    golden = bool(rsi_val >= GOLDEN_RSI_HIGH or rsi_val <= GOLDEN_RSI_LOW)
    score = 0

    sig = {
        "symbol": symbol,
        "side": side,
        "entry": price,
        "sl": sl,
        "tp1": tp1,
        "tp2": tp2,
        "tp3": tp3,
        "leverage": lev,
        "rsi": rsi_val,
        "risk": risk,
        "golden": golden,
        "score": score,
    }

    try:
        card_path = card_maker.make_card(sig)
    except Exception as e:
        log(f"card error {symbol}: {e}")
        return

    text = build_signal_text(sig, with_hashtags=False)
    st.add_signal(sig)
    ok = send_photo(card_path, text)
    if ok:
        log(f"signal sent: {symbol} {side} x{lev} rsi={rsi_val:.1f}")
    else:
        log(f"signal send FAILED: {symbol} {side}")


# ================== Manual Telegram Query & Approval ==================
_manual_offset = None
_pending_publish = {}


def _is_admin(user_id):
    return bool(ADMIN_CHAT_ID) and str(user_id) == str(ADMIN_CHAT_ID)


def _tg_send_message(chat_id, text):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        r = requests.post(
            url,
            data={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
            timeout=15
        )
        return r.ok
    except Exception:
        return False


def _tg_answer_callback(cb_id, text=""):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/answerCallbackQuery"
    try:
        requests.post(
            url,
            data={"callback_query_id": cb_id, "text": text},
            timeout=10
        )
    except Exception:
        pass


def _tg_send_photo(chat_id, photo_path, caption, reply_markup=None):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto"
    data = {"chat_id": chat_id, "caption": caption, "parse_mode": "HTML"}
    if reply_markup is not None:
        data["reply_markup"] = json.dumps(reply_markup)
    try:
        with open(photo_path, "rb") as f:
            r = requests.post(
                url, data=data, files={"photo": f}, timeout=30
            )
        try:
            return r.json()
        except Exception:
            return {"ok": False}
    except Exception as e:
        log(f"send_photo error: {e}")
        return {"ok": False}


def _normalize_symbol(text):
    t = (text or "").strip().upper()
    if not t:
        return None
    return t if t.endswith("USDT") else t + "USDT"


def pick_direction_any(rsi15, ema50, ema200):
    if rsi15 is None:
        return None
    pick = pick_leverage(rsi15)
    if pick:
        return pick
    if ema50 is not None and ema200 is not None:
        return ("LONG", 10, "متوسط") if ema50 > ema200 else ("SHORT", 10, "متوسط")
    return ("LONG", 10, "متوسط") if rsi15 >= 50 else ("SHORT", 10, "متوسط")


def analyze_manual_symbol(raw_symbol, chat_id):
    symbol = _normalize_symbol(raw_symbol)
    if not symbol:
        _tg_send_message(chat_id, "نام ارز نامعتبر است.")
        return

    info = bapi.analyze_symbol_full(symbol, RSI_TF, TRIGGER_TF)
    if not info:
        _tg_send_message(chat_id, f"ارز {symbol} پیدا نشد یا دیتای کافی ندارد.")
        return

    price = info["price"]
    rsi15 = info["rsi_15m"]
    rsi1 = info.get("rsi_1m")
    atr1 = info.get("atr_1m")
    ema50 = info.get("ema50_15m")
    ema200 = info.get("ema200_15m")

    if atr1 is None or atr1 <= 0:
        _tg_send_message(chat_id, f"{symbol}: ATR معتبر نیست.")
        return

    pick = pick_direction_any(rsi15, ema50, ema200)
    if not pick:
        _tg_send_message(chat_id, f"{symbol}: جهت مشخص نشد.")
        return

    side, lev, risk = pick

    if side == "LONG":
        sl = price - SL_ATR_MULT * atr1
        tp1 = price + TP1_ATR_MULT * atr1
        tp2 = price + TP2_ATR_MULT * atr1
        tp3 = price + TP3_ATR_MULT * atr1
    else:
        sl = price + SL_ATR_MULT * atr1
        tp1 = price - TP1_ATR_MULT * atr1
        tp2 = price - TP2_ATR_MULT * atr1
        tp3 = price - TP3_ATR_MULT * atr1

    sig = {
        "symbol": symbol,
        "side": side,
        "entry": price,
        "sl": sl,
        "tp1": tp1,
        "tp2": tp2,
        "tp3": tp3,
        "leverage": lev,
        "rsi": rsi15,
        "risk": risk,
        "golden": bool(
            rsi15 is not None and
            (rsi15 >= GOLDEN_RSI_HIGH or rsi15 <= GOLDEN_RSI_LOW)
        )
    }

    try:
        card_path = card_maker.make_card(sig)
    except Exception as e:
        log(f"manual card error: {e}")
        _tg_send_message(chat_id, "خطا در ساخت کارت سیگنال.")
        return

    trend_line = ""
    if ema50 is not None and ema200 is not None:
        trend_line = "\nروند 15m: " + (
            "صعودی" if ema50 > ema200 else "نزولی"
        )

    rsi1_text = f"{rsi1:.1f}" if rsi1 is not None else "ناموجود"
    truth = (
        f"وضعیت واقعی:\nRSI 15m: {rsi15:.1f}"
        f"\nRSI 1m: {rsi1_text}{trend_line}"
    )
    signal_text = build_signal_text(sig, with_hashtags=False)
    text = signal_text + "\n\n" + truth + "\n\nبرای ارسال به کانال تایید کنید:"

    uid = str(int(time.time() * 1000))
    _pending_publish[uid] = {
        "path": card_path,
        "text": signal_text,
        "chat_id": str(chat_id)
    }

    markup = {
        "inline_keyboard": [[
            {
                "text": "✅ تایید و ارسال به کانال",
                "callback_data": f"pub:{uid}"
            },
            {
                "text": "❌ لغو",
                "callback_data": f"cancel:{uid}"
            }
        ]]
    }

    res = _tg_send_photo(chat_id, card_path, text, reply_markup=markup)
    if not (res.get("ok") and res.get("result")):
        _pending_publish.pop(uid, None)
        _tg_send_message(chat_id, "خطا در ارسال پیش‌نمایش کارت.")


def check_manual_commands():
    global _manual_offset

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getUpdates"
    params = {"timeout": 0}
    if _manual_offset is not None:
        params["offset"] = _manual_offset

    try:
        r = requests.get(url, params=params, timeout=15)
        data = r.json()
    except Exception as e:
        log(f"manual updates error: {e}")
        return

    if not data.get("ok"):
        return

    for u in data.get("result", []):
        _manual_offset = u["update_id"] + 1

        msg = u.get("message") or {}
        if msg:
            chat = msg.get("chat") or {}
            sender = msg.get("from") or {}
            text = msg.get("text") or ""
            chat_id = chat.get("id")
            sender_id = sender.get("id")

            if chat.get("type") == "private" and text:
                if not _is_admin(sender_id) or not _is_admin(chat_id):
                    _tg_send_message(chat_id, "⛔ دسترسی این بخش فقط برای مدیر ربات است.")
                    continue

                t = text.strip()
                sym = None

                if t.startswith("/"):
                    parts = t.split(maxsplit=1)
                    if parts[0].split("@")[0].lower() in ("/check", "/signal", "/s"):
                        if len(parts) >= 2:
                            sym = parts[1].strip()
                        else:
                            _tg_send_message(chat_id, "مثال: /check BTC")
                            continue
                    else:
                        continue
                else:
                    sym = t

                try:
                    analyze_manual_symbol(sym, chat_id)
                except Exception as e:
                    log(f"manual analyze error: {e}")
                    _tg_send_message(chat_id, "خطا در تحلیل دستی؛ دوباره تلاش کنید.")

        cq = u.get("callback_query")
        if cq:
            cb_msg = cq.get("message") or {}
            cb_chat = cb_msg.get("chat") or {}
            chat_id = cb_chat.get("id")
            msg_id = cb_msg.get("message_id")
            sender_id = (cq.get("from") or {}).get("id")
            data_cb = cq.get("data") or ""

            if not _is_admin(sender_id) or not _is_admin(chat_id):
                _tg_answer_callback(cq.get("id"), "⛔ فقط مدیر اجازه دارد.")
                continue

            _tg_answer_callback(cq.get("id"))

            if data_cb.startswith("pub:"):
                uid = data_cb.split(":", 1)[1]
                item = _pending_publish.get(uid)

                if not item or item.get("chat_id") != str(chat_id):
                    _tg_send_message(chat_id, "سیگنال منقضی شده؛ دوباره ارز را بفرستید.")
                    continue

                res = _tg_send_photo(CHANNEL_ID, item["path"], item["text"])

                if res.get("ok"):
                    _pending_publish.pop(uid, None)
                    _tg_send_message(chat_id, "✅ سیگنال در کانال ارسال شد.")
                    try:
                        requests.post(
                            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/editMessageReplyMarkup",
                            data={
                                "chat_id": chat_id,
                                "message_id": msg_id,
                                "reply_markup": json.dumps({"inline_keyboard": []})
                            },
                            timeout=10
                        )
                    except Exception as e:
                        log(f"edit keyboard error: {e}")
                else:
                    _tg_send_message(chat_id, "❌ ارسال به کانال ناموفق بود؛ دوباره تلاش کنید.")

            elif data_cb.startswith("cancel:"):
                uid = data_cb.split(":", 1)[1]
                item = _pending_publish.get(uid)

                if not item or item.get("chat_id") != str(chat_id):
                    _tg_send_message(chat_id, "این پیش‌نمایش معتبر نیست یا منقضی شده است.")
                    continue

                _pending_publish.pop(uid, None)
                try:
                    requests.post(
                        f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/deleteMessage",
                        data={"chat_id": chat_id, "message_id": msg_id},
                        timeout=10
                    )
                except Exception as e:
                    log(f"delete preview error: {e}")

def maybe_daily_report():
    try:
        now_utc = time.gmtime()
        ir_hour = (now_utc.tm_hour + 3) % 24 + (1 if now_utc.tm_min >= 30 else 0)
        today_key = time.strftime("%Y-%m-%d", now_utc)
        if ir_hour == DAILY_REPORT_HOUR_IR and _daily_report_day != today_key:
            report.send_report(24)
            log("daily 24h report sent")
            globals()["_daily_report_day"] = today_key
    except Exception as e:
        log(f"daily report error: {e}")


_manual_offset = None
_pending_publish = {}


def _drain_updates_at_start():
    global _manual_offset
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getUpdates"
    try:
        r = requests.get(url, params={"timeout": 0}, timeout=15)
        data = r.json()
        if data.get("ok"):
            res = data.get("result", [])
            if res:
                _manual_offset = res[-1]["update_id"] + 1
    except Exception:
        pass


def _tg_send_message(chat_id, text):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        r = requests.post(url, data={"chat_id": chat_id, "text": text, "parse_mode": "HTML"}, timeout=15)
        return r.ok
    except Exception:
        return False


def _tg_answer_callback(cb_id, text=""):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/answerCallbackQuery"
    try:
        requests.post(url, data={"callback_query_id": cb_id, "text": text}, timeout=10)
    except Exception:
        pass


def _tg_send_photo(chat_id, photo_path, caption, reply_markup=None):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto"
    data = {"chat_id": chat_id, "caption": caption, "parse_mode": "HTML"}
    if reply_markup is not None:
        data["reply_markup"] = json.dumps(reply_markup)
    try:
        with open(photo_path, "rb") as f:
            r = requests.post(url, data=data, files={"photo": f}, timeout=30)
        try:
            return r.json()
        except Exception:
            return {"ok": False}
    except Exception as e:
        log(f"send_photo error: {e}")
        return {"ok": False}


def _normalize_symbol(text):
    t = (text or "").strip().upper()
    if not t:
        return None
    return t if t.endswith("USDT") else t + "USDT"


def pick_direction_any(rsi15, ema50, ema200):
    if rsi15 is None:
        return None
    pick = pick_leverage(rsi15)
    if pick:
        return pick
    if ema50 is not None and ema200 is not None:
        return ("LONG", 10, "متوسط") if ema50 > ema200 else ("SHORT", 10, "متوسط")
    return ("LONG", 10, "متوسط") if rsi15 >= 50 else ("SHORT", 10, "متوسط")


def analyze_manual_symbol(raw_symbol, chat_id):
    symbol = _normalize_symbol(raw_symbol)
    if not symbol:
        _tg_send_message(chat_id, "نام ارز نامعتبر است.")
        return
    info = bapi.analyze_symbol_full(symbol, RSI_TF, TRIGGER_TF)
    if not info:
        _tg_send_message(chat_id, f"ارز {symbol} پیدا نشد یا دیتای کافی ندارد.")
        return
    price = info["price"]
    rsi15 = info["rsi_15m"]
    rsi1 = info.get("rsi_1m")
    atr1 = info.get("atr_1m")
    ema50 = info.get("ema50_15m")
    ema200 = info.get("ema200_15m")
    if atr1 is None or atr1 <= 0:
        _tg_send_message(chat_id, f"{symbol}: ATR معتبر نیست.")
        return
    pick = pick_direction_any(rsi15, ema50, ema200)
    if not pick:
        _tg_send_message(chat_id, f"{symbol}: جهت مشخص نشد.")
        return
    side, lev, risk = pick
    if side == "LONG":
        sl = price - SL_ATR_MULT * atr1
        tp1 = price + TP1_ATR_MULT * atr1
        tp2 = price + TP2_ATR_MULT * atr1
        tp3 = price + TP3_ATR_MULT * atr1
    else:
        sl = price + SL_ATR_MULT * atr1
        tp1 = price - TP1_ATR_MULT * atr1
        tp2 = price - TP2_ATR_MULT * atr1
        tp3 = price - TP3_ATR_MULT * atr1
    golden = bool(rsi15 is not None and (rsi15 >= GOLDEN_RSI_HIGH or rsi15 <= GOLDEN_RSI_LOW))
    sig = {"symbol": symbol, "side": side, "entry": price, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3,
           "leverage": lev, "rsi": rsi15, "risk": risk, "golden": golden}
    try:
        card_path = card_maker.make_card(sig)
    except Exception as e:
        _tg_send_message(chat_id, f"خطا در ساخت کارت: {e}")
        return
    trend_note = ""
    if ema50 is not None and ema200 is not None:
        trend_note = " | روند 15m: " + ("صعودی" if ema50 > ema200 else "نزولی")
    truth = f"وضعیت واقعی: RSI 15m={rsi15:.1f} | RSI 1m={rsi1:.1f}{trend_note}"
    text = build_signal_text(sig, with_hashtags=False) + "\n\n" + truth + "\n\nبرای ارسال به کانال تایید کنید:"
    uid = str(int(time.time() * 1000))
    _pending_publish[uid] = {"path": card_path, "text": build_signal_text(sig, with_hashtags=False)}
    markup = {"inline_keyboard": [[{"text": "✅ تایید و ارسال به کانال", "callback_data": f"pub:{uid}"}, {"text": "❌ لغو", "callback_data": f"cancel:{uid}"}]]}
    res = _tg_send_photo(chat_id, card_path, text, reply_markup=markup)
    if not (res.get("ok") and res.get("result")):
        _tg_send_message(chat_id, "خطا در ارسال پیش‌نمایش کارت.")


def check_manual_commands():
    global _manual_offset
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getUpdates"
    params = {"timeout": 0}
    if _manual_offset is not None:
        params["offset"] = _manual_offset
    try:
        r = requests.get(url, params=params, timeout=15)
        data = r.json()
    except Exception:
        return
    if not data.get("ok"):
        return
    for u in data.get("result", []):
        _manual_offset = u["update_id"] + 1
        msg = u.get("message") or {}
        if msg:
            chat = msg.get("chat") or {}
            text = msg.get("text") or ""
            chat_id = chat.get("id")
            if chat.get("type") == "private" and text:
                t = text.strip()
                sym = None
                if t.startswith("/"):
                    parts = t.split(maxsplit=1)
                    if parts[0].lower() in ("/check", "/signal", "/s"):
                        if len(parts) >= 2:
                            sym = parts[1].strip()
                        else:
                            _tg_send_message(chat_id, "مثال: /check BTC")
                            continue
                    else:
                        continue
                else:
                    sym = t
                try:
                    analyze_manual_symbol(sym, chat_id)
                except Exception as e:
                    log(f"manual analyze error: {e}")
        cq = u.get("callback_query")
        if cq:
            _tg_answer_callback(cq.get("id"))
            data_cb = cq.get("data") or ""
            cb_msg = cq.get("message") or {}
            chat_id = cb_msg.get("chat", {}).get("id")
            msg_id = cb_msg.get("message_id")
            if data_cb.startswith("pub:"):
                uid = data_cb.split(":", 1)[1] if ":" in data_cb else str(msg_id)
                item = _pending_publish.pop(uid, None)
                if not item:
                    _tg_send_message(chat_id, "سیگنال منقضی شده؛ دوباره ارز را بفرستید.")
                    continue
                res = _tg_send_photo(CHANNEL_ID, item["path"], item["text"])
                if res.get("ok"):
                    _tg_send_message(chat_id, "✅ سیگنال در کانال ارسال شد.")
                else:
                    _tg_send_message(chat_id, "❌ ارسال به کانال ناموفق بود.")
            elif data_cb.startswith("cancel:"):
                uid = data_cb.split(":", 1)[1] if ":" in data_cb else None
                if uid is not None:
                    _pending_publish.pop(uid, None)
                try:
                    requests.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/deleteMessage",
                                  data={"chat_id": chat_id, "message_id": msg_id}, timeout=10)
                except Exception:
                    pass


def update_open_signals():
    """بررسی سیگنال‌های باز و به‌روزرسانی وضعیت TP/SL"""
    try:
        open_syms = st.get_open_symbols()
    except Exception:
        return
    for sym in open_syms:
        try:
            price = bapi.get_price(sym)
            changed = st.update_status(sym, price)
            for item in changed:
                log(f"status change: {item['symbol']} → {item['status']} ({item['result']})")
        except Exception as e:
            log(f"update open {sym} error: {e}")


def main():
    global _last_report_ts
    log("=== MYCR77 Signal Bot started ===")
    _last_report_ts = time.time()
    start_ts = time.time()
    _drain_updates_at_start()

    while True:
        try:
            if time.time() - start_ts >= RUN_DURATION_SECONDS:
                log("run duration reached, exiting cleanly")
                break

            update_open_signals()
            maybe_daily_report()
            check_manual_commands()

            symbols = get_symbols()
            if not symbols:
                log("no symbols, retry later")
                for _ in range(max(1, SCAN_INTERVAL // 10)):
                    time.sleep(10)
                    check_manual_commands()
                continue

            for idx, sym in enumerate(symbols):
                try:
                    process_symbol(sym)
                except Exception as e:
                    log(f"process {sym} error: {e}")
                time.sleep(0.05)
                if idx % 10 == 0:
                    check_manual_commands()

            if time.time() - _last_report_ts >= REPORT_INTERVAL:
                try:
                    report.send_report(4)
                    log("report sent")
                except Exception as e:
                    log(f"report error: {e}")
                try:
                    iran_text = market_report.build_iran_market_text()
                    top20_text = market_report.build_top20_text()
                    _tg_send_message(CHANNEL_ID, iran_text)
                    _tg_send_message(CHANNEL_ID, top20_text)
                    log("market report sent")
                except Exception as e:
                    log(f"market report error: {e}")
                _last_report_ts = time.time()

        except KeyboardInterrupt:
            log("stopped by user")
            break
        except Exception as e:
            log(f"main loop error: {e}\n{traceback.format_exc()}")

        for _ in range(max(1, SCAN_INTERVAL // 10)):
            time.sleep(10)
            check_manual_commands()


if __name__ == "__main__":
    main()
