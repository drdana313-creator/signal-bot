# -*- coding: utf-8 -*-
"""
SMC Strategy (ترجمه از Pine Script v3 Hardened) برای بایننس
- Swing High/Low با pivot
- Sweep + Retest + BOS
- Order Block
- فیلترها: SuperTrend، EMA50، HTF EMA50، (اختیاری) RSI، ADX
- SL/TP با سقف/کف و R:R
"""
import binance_api as bapi

# ---- تنظیمات ----
SWING_LEN = 5
ATR_LEN = 14
ST_LEN = 10
ST_FACTOR = 2.0
EMA_LEN = 50
EXPIRY = 50
RR = 2.0
SL_MIN_PCT = 0.5
SL_MAX_PCT = 5.0
TP_CAP_ATR = 5.0


def supertrend(highs, lows, closes, period=10, factor=2.0):
    """محاسبه SuperTrend ساده‌شده (نسخه‌ی تقریبی سازگار با Pine)."""
    if len(closes) < period + 1:
        return None, None
    atr_vals = []
    for i in range(1, len(closes)):
        tr = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
        atr_vals.append(tr)
    if len(atr_vals) < period:
        return None, None
    atr_series = []
    atr_s = sum(atr_vals[:period]) / period
    atr_series.append(atr_s)
    for v in atr_vals[period:]:
        atr_s = (atr_s * (period - 1) + v) / period
        atr_series.append(atr_s)
    hl2 = [(h + l) / 2 for h, l in zip(highs, lows)]
    # ساده: باند بالا/پایین
    basic_upper = [h + factor * a for h, a in zip(hl2[-len(atr_series):], atr_series)]
    basic_lower = [l - factor * a for l, a in zip(hl2[-len(atr_series):], atr_series)]
    # SuperTrend تقریبی: بر اساس بسته شدن نسبت به basic_upper/lower
    last_close = closes[-1]
    up = basic_upper[-1]
    low = basic_lower[-1]
    if last_close > up:
        return low, -1  # روند صعودی (SuperTrend زیر قیمت)
    elif last_close < low:
        return up, 1    # روند نزولی
    else:
        return None, 0


def pivot_high(highs, left, right):
    """آخرین pivot high."""
    if len(highs) < left + right + 1:
        return None
    for i in range(len(highs) - right - 1, left, -1):
        h = highs[i]
        if all(h >= highs[i - j] for j in range(1, left + 1)) and \
           all(h >= highs[i + j] for j in range(1, right + 1)):
            return h
    return None


def pivot_low(lows, left, right):
    if len(lows) < left + right + 1:
        return None
    for i in range(len(lows) - right - 1, left, -1):
        l = lows[i]
        if all(l <= lows[i - j] for j in range(1, left + 1)) and \
           all(l <= lows[i + j] for j in range(1, right + 1)):
            return l
    return None


def analyze_smc(symbol):
    """تحلیل کامل یک نماد با منطق SMC."""
    try:
        k1 = bapi.get_klines(symbol, "1m", 200)
        if len(k1) < 100:
            return None
        highs = [k["high"] for k in k1]
        lows = [k["low"] for k in k1]
        closes = [k["close"] for k in k1]
        opens = [k["open"] for k in k1]

        # HTF 4h
        k4h = bapi.get_klines(symbol, "4h", 100)
        htf_close = k4h[-1]["close"] if k4h else None
        htf_ema = bapi.ema([k["close"] for k in k4h], 50) if k4h and len(k4h) >= 50 else None

        atr_v = bapi.atr(highs, lows, closes, ATR_LEN)
        ema_v = bapi.ema(closes, EMA_LEN)
        rsi_v = bapi.rsi(closes, 14)

        st_val, st_dir = supertrend(highs, lows, closes, ST_LEN, ST_FACTOR)

        swing_h = pivot_high(highs, SWING_LEN, SWING_LEN)
        swing_l = pivot_low(lows, SWING_LEN, SWING_LEN)

        if swing_h is None or swing_l is None:
            return None

        # Sweep (کندل قبلی جارو، کندل جاری تأیید)
        sweep_low_now = lows[-1] < swing_l and closes[-1] > swing_l
        sweep_high_now = highs[-1] > swing_h and closes[-1] < swing_h
        sweep_low_conf = sweep_low_now and closes[-1] > opens[-1]
        sweep_high_conf = sweep_high_now and closes[-1] < opens[-1]

        # BOS (شکست ساختار)
        bull_bos = closes[-1] > swing_h and closes[-2] <= swing_h
        bear_bos = closes[-1] < swing_l and closes[-2] >= swing_l

        # Order Block (از کندل sweep)
        ob_high = highs[-2] if sweep_high_conf else None
        ob_low = lows[-2] if sweep_low_conf else None

        # فیلترها
        htf_bull = htf_close and htf_ema and htf_close > htf_ema
        htf_bear = htf_close and htf_ema and htf_close < htf_ema
        trend_buy = st_dir == -1 and closes[-1] > ema_v if ema_v else False
        trend_short = st_dir == 1 and closes[-1] < ema_v if ema_v else False

        # سیگنال
        smc_buy = bull_bos and sweep_low_conf and closes[-1] > (ob_high or closes[-1])
        smc_short = bear_bos and sweep_high_conf and closes[-1] < (ob_low or closes[-1])

        buy_sig = smc_buy and trend_buy and htf_bull
        short_sig = smc_short and trend_short and htf_bear

        return {
            "symbol": symbol,
            "price": closes[-1],
            "atr": atr_v,
            "rsi": rsi_v,
            "side": "LONG" if buy_sig else ("SHORT" if short_sig else None),
            "ob_high": ob_high,
            "ob_low": ob_low,
            "st_dir": st_dir,
            "htf_bull": htf_bull,
            "htf_bear": htf_bear,
        }
    except Exception as e:
        return None
