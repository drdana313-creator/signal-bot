import os
# -*- coding: utf-8 -*-
"""
تنظیمات ربات سیگنال MYCR77
"""

# ===== تلگرام =====
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
CHANNEL_ID = os.environ.get("CHANNEL_ID", "-1004297271281")
ADMIN_CHAT_ID = os.environ.get("ADMIN_CHAT_ID", "")

# ===== بایننس =====
BINANCE_BASE = "https://data-api.binance.vision"
QUOTE_ASSET = "USDT"
EXTRA_SYMBOLS = ["PAXGUSDT"]

# ===== تایم‌فریم‌ها =====
RSI_TF = "15m"
TRIGGER_TF = "1m"
TREND_TF = "5m"

# ===== پارامترهای RSI =====
RSI_PERIOD = 14
RSI_SHORT_PERIOD = 9

# ===== جدول اهرم بر اساس RSI (15m) =====
# (حد پایین، حد بالا، جهت، اهرم، سطح ریسک)
LEVERAGE_TABLE = [
    (90.0, 100.0, "SHORT", 35, "متوسط"),
    (80.0, 90.0, "SHORT", 25, "کم"),
    (70.0, 80.0, "SHORT", 15, "بالا"),
    (30.0, 70.0, None, 0, None),
    (15.0, 30.0, "LONG", 15, "بالا"),
    (10.0, 15.0, "LONG", 25, "کم"),
    (0.0, 10.0, "LONG", 35, "متوسط"),
]

# ===== شرط صدور سیگنال =====
RSI_HIGH_THRESHOLD = 70.0
RSI_LOW_THRESHOLD = 30.0

# ===== ATR و TP/SL =====
ATR_PERIOD = 14
SL_ATR_MULT = 1.5
TP1_ATR_MULT = 0.8
TP2_ATR_MULT = 1.5
TP3_ATR_MULT = 2.5

# ===== فیلتر تأیید روند =====
USE_TREND_FILTER = True
EMA_TREND_PERIOD = 20
VOLUME_MA_PERIOD = 20
VOLUME_MULT = 1.0

# ===== ضدتکرار =====
MIN_TIME_BETWEEN_SIGNALS = 10 * 60
MIN_RSI_DELTA = 4.0
MIN_PRICE_CHANGE_PCT = 0.5

# ===== حلقه و گزارش =====
SCAN_INTERVAL = 180
REPORT_INTERVAL = 4 * 3600  # هر 4 ساعت
MAX_RETRIES = 3
RETRY_DELAY = 5

# ===== مسیرها =====
FONT_PATH = "fonts/Vazirmatn-Bold.ttf"
LOGO_PATH = "logo.jpg"
OUTPUT_DIR = "output"
SIGNALS_JSON = "signals.json"
LOG_FILE = "bot.log"

# ===== هشتگ‌های اینستاگرام =====
INSTAGRAM_HASHTAGS = "#crypto #signals #bitcoin #trading #binance #forex #gold #mycr77"

TOP_SYMBOLS_LIMIT = 200

RUN_DURATION_SECONDS = 5 * 3600 + 30 * 60

GOLDEN_RSI_HIGH = 80.0
GOLDEN_RSI_LOW = 15.0

OPTIONAL_TREND_FILTER = False  # اگر True شود، EMA50>EMA200 روی 15m شرط می‌شود
SHOW_QUALITY_SCORE = True

DAILY_REPORT_HOUR_IR = 12  # ساعت 12 ظهر به وقت ایران برای گزارش 24 ساعته
