# -*- coding: utf-8 -*-
"""
اتصال به بایننس و محاسبه‌ی اندیکاتورها (بدون نیاز به کتابخانه‌ی سنگین)
"""
import time
import requests
from config import BINANCE_BASE
BINANCE_BASES = [BINANCE_BASE, "https://api.binance.com"]

_session = requests.Session()
_session.headers.update({"User-Agent": "MYCR77-SignalBot/1.0"})


def _get(path, params=None, retries=2):
    last_err = None
    for base in BINANCE_BASES:
        url = base + path
        for attempt in range(retries):
            try:
                r = _session.get(url, params=params, timeout=8)
                r.raise_for_status()
                return r.json()
            except Exception as e:
                last_err = e
                time.sleep(1 + attempt)
    raise last_err


def get_all_usdt_symbols():
    """همه‌ی جفت‌ارزهای USDT که در بایننس فعال هستند."""
    info = _get("/api/v3/exchangeInfo")
    symbols = []
    for s in info.get("symbols", []):
        if (
            s.get("quoteAsset") == "USDT"
            and s.get("status") == "TRADING"
            and s.get("isSpotTradingAllowed")
        ):
            symbols.append(s["symbol"])
    return symbols


def get_klines(symbol, interval, limit=100):
    """کندل‌ها را برمی‌گرداند: لیست دیکشنری با open/high/low/close/volume."""
    data = _get(
        "/api/v3/klines",
        {"symbol": symbol, "interval": interval, "limit": limit},
    )
    out = []
    for k in data:
        out.append({
            "open_time": k[0],
            "open": float(k[1]),
            "high": float(k[2]),
            "low": float(k[3]),
            "close": float(k[4]),
            "volume": float(k[5]),
            "close_time": k[6],
        })
    return out


def get_price(symbol):
    """قیمت لحظه‌ای."""
    data = _get("/api/v3/ticker/price", {"symbol": symbol})
    return float(data["price"])


# ================= اندیکاتورها =================

def rsi(closes, period=14):
    """RSI استاندارد (Wilder). آخرین مقدار را برمی‌گرداند."""
    if len(closes) < period + 1:
        return None
    gains = []
    losses = []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def rsi_series(closes, period=14):
    """سری RSI برای چند کندل آخر (برای تشخیص جهت)."""
    if len(closes) < period + 2:
        return []
    out = []
    for end in range(period + 1, len(closes) + 1):
        out.append(rsi(closes[:end], period))
    return out


def atr(highs, lows, closes, period=14):
    """ATR (Wilder). آخرین مقدار."""
    if len(closes) < period + 1:
        return None
    trs = []
    for i in range(1, len(closes)):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        trs.append(tr)
    atr_val = sum(trs[:period]) / period
    for i in range(period, len(trs)):
        atr_val = (atr_val * (period - 1) + trs[i]) / period
    return atr_val


def ema(values, period):
    """EMA؛ آخرین مقدار."""
    if len(values) < period:
        return None
    k = 2.0 / (period + 1)
    ema_val = sum(values[:period]) / period
    for v in values[period:]:
        ema_val = v * k + ema_val * (1 - k)
    return ema_val


def macd(closes, fast=12, slow=26, signal=9):
    """MACD؛ آخرین (macd, signal, hist)."""
    if len(closes) < slow + signal:
        return None, None, None
    def _ema_series(vals, p):
        k = 2.0 / (p + 1)
        e = vals[0]
        out = [e]
        for v in vals[1:]:
            e = v * k + e * (1 - k)
            out.append(e)
        return out
    ema_fast = _ema_series(closes, fast)
    ema_slow = _ema_series(closes, slow)
    macd_line = [f - s for f, s in zip(ema_fast, ema_slow)]
    sig_line = _ema_series(macd_line[slow - 1:], signal)
    m = macd_line[-1]
    s = sig_line[-1]
    return m, s, m - s


def bbands(closes, period=20, num_std=2.0):
    if len(closes) < period:
        return None, None, None
    window = closes[-period:]
    mid = sum(window) / period
    var = sum((x - mid) ** 2 for x in window) / period
    std = var ** 0.5
    return mid + num_std * std, mid, mid - num_std * std


def analyze_symbol(symbol, rsi_tf, trigger_tf):
    """
    تحلیل دو مرحله‌ای با ترکیب ابزارها (Confluence):
    1) RSI 15m >= 80 یا <= 15
    2) چرخش RSI 15m یا کندل خلاف جهت در 15m
    3) تأیید برگشت در 1m (RSI + کندل + MACD)
    4) حجم بالای میانگین در 1m
    """
    try:
        k15 = get_klines(symbol, rsi_tf, limit=100)
        if len(k15) < 50:
            return None

        closes15 = [k["close"] for k in k15]
        opens15 = [k["open"] for k in k15]
        rsi15 = rsi(closes15, 14)
        rsi15_prev = rsi(closes15[:-1], 14)
        ema50_15 = ema(closes15, 50)
        ema200_15 = ema(closes15, 200) if len(closes15) >= 200 else None
        if rsi15 is None or rsi15_prev is None:
            return None

        if not (rsi15 >= 70.0 or rsi15 <= 30.0):
            return None

        k1 = get_klines(symbol, trigger_tf, limit=50)
        if len(k1) < 30:
            return None

        closes1 = [k["close"] for k in k1]
        opens1 = [k["open"] for k in k1]
        highs1 = [k["high"] for k in k1]
        lows1 = [k["low"] for k in k1]
        vols1 = [k["volume"] for k in k1]

        rsi1_series = rsi_series(closes1, 9)
        if len(rsi1_series) < 2:
            return None
        rsi1 = rsi1_series[-1]
        rsi1_prev = rsi1_series[-2]

        atr1 = atr(highs1, lows1, closes1, 14)
        if atr1 is None or atr1 <= 0:
            return None

        ema20_1 = ema(closes1, 20)
        vol_ma = sum(vols1[-20:]) / 20
        vol_ok = vols1[-1] >= vol_ma * 1.3

        _, _, hist = macd(closes1)
        _, _, hist_prev = macd(closes1[:-1])

        bb_up, bb_mid, bb_low = bbands(closes15, 20, 2.0)

        return {
            "symbol": symbol,
            "price": closes1[-1],
            "open_1m": opens1[-1],
            "close_1m": closes1[-1],
            "rsi_15m": rsi15,
            "rsi_15m_prev": rsi15_prev,
            "open_15m": opens15[-1],
            "close_15m": closes15[-1],
            "rsi_1m": rsi1,
            "rsi_1m_prev": rsi1_prev,
            "atr_1m": atr1,
            "ema20_1m": ema20_1,
            "volume_ok": vol_ok,
            "macd_hist": hist,
            "macd_hist_prev": hist_prev,
            "bb_upper": bb_up,
            "bb_lower": bb_low,
        }
    except Exception:
        return None


def get_top_usdt_symbols(limit=300):
    tickers = _get("/api/v3/ticker/24hr")
    rows = []
    for t in tickers:
        sym = t.get("symbol", "")
        if not sym.endswith("USDT"):
            continue
        if any(x in sym for x in ("UPUSDT", "DOWNUSDT", "BULLUSDT", "BEARUSDT")):
            continue
        if sym in ("USDCUSDT", "FDUSDUSDT", "TUSDUSDT", "BUSDUSDT", "DAIUSDT"):
            continue
        try:
            qv = float(t.get("quoteVolume", 0))
        except Exception:
            qv = 0
        if qv > 0:
            rows.append((qv, sym))
    rows.sort(reverse=True)
    return [s for _, s in rows[:limit]]


def analyze_symbol_full(symbol, rsi_tf, trigger_tf):
    try:
        k15 = get_klines(symbol, rsi_tf, limit=100)
        if len(k15) < 50:
            return None
        closes15 = [k["close"] for k in k15]
        opens15 = [k["open"] for k in k15]
        rsi15 = rsi(closes15, 14)
        rsi15_prev = rsi(closes15[:-1], 14)
        if rsi15 is None:
            return None
        ema50_15 = ema(closes15, 50)
        ema200_15 = ema(closes15, 200) if len(closes15) >= 200 else None

        k1 = get_klines(symbol, trigger_tf, limit=50)
        if len(k1) < 30:
            return None
        closes1 = [k["close"] for k in k1]
        opens1 = [k["open"] for k in k1]
        highs1 = [k["high"] for k in k1]
        lows1 = [k["low"] for k in k1]
        vols1 = [k["volume"] for k in k1]

        rsi1_series = rsi_series(closes1, 9)
        rsi1 = rsi1_series[-1] if rsi1_series else None
        rsi1_prev = rsi1_series[-2] if len(rsi1_series) >= 2 else None
        atr1 = atr(highs1, lows1, closes1, 14)
        ema20_1 = ema(closes1, 20)
        vol_ma = sum(vols1[-20:]) / 20
        vol_ok = vols1[-1] >= vol_ma * 1.0
        _, _, hist = macd(closes1)
        _, _, hist_prev = macd(closes1[:-1]) if len(closes1) > 40 else (None, None, None)

        return {
            "symbol": symbol,
            "price": closes1[-1],
            "open_1m": opens1[-1],
            "close_1m": closes1[-1],
            "rsi_15m": rsi15,
            "rsi_15m_prev": rsi15_prev,
            "open_15m": opens15[-1],
            "close_15m": closes15[-1],
            "rsi_1m": rsi1,
            "rsi_1m_prev": rsi1_prev,
            "atr_1m": atr1,
            "ema20_1m": ema20_1,
            "volume_ok": vol_ok,
            "macd_hist": hist,
            "macd_hist_prev": hist_prev,
            "bb_upper": None,
            "bb_lower": None,
            "ema50_15m": ema50_15,
            "ema200_15m": ema200_15,
        }
    except Exception:
        return None
