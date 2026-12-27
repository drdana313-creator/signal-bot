import os
# -*- coding: utf-8 -*-
"""
تنظیمات ربات سیگنال MYCR77
"""

# ===== تلگرام =====
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")   # ← اینجا توکن ربات را بگذار
CHANNEL_ID = os.environ.get("CHANNEL_ID", "-1004297271281")           # آیدی کانال
ADMIN_CHAT_ID = None                     # اگر خواستی گزارش به چت خصوصی هم برود، آیدی عددی بگذار

# ===== بایننس =====
BINANCE_BASE = "https://data-api.binance.vision"
QUOTE_ASSET = "USDT"
# جفت‌ارزهای خاص (طلا و ...). اگر خالی باشد، همه‌ی جفت‌های USDT رصد می‌شوند
EXTRA_SYMBOLS = ["PAXGUSDT"]  # طلا (PAXG) روی بایننس

# ===== تایم‌فریم‌ها =====
RSI_TF = "15m"       # تایم‌فریم RSI اصلی
TRIGGER_TF = "1m"    # تایم‌فریم تریگر و تأیید
TREND_TF = "5m"      # تایم‌فریم فیلتر روند (اختیاری)

# ===== پارامترهای RSI =====
RSI_PERIOD = 14
RSI_SHORT_PERIOD = 9  # برای تریگر 1m

# ===== جدول اهرم بر اساس RSI (15m) =====
# (حد پایین، حد بالا، جهت، اهرم، سطح ریسک)
LEVERAGE_TABLE = [
    (90.0, 100.0, "SHORT", 35, "متوسط"),
    (80.0, 90.0,  "SHORT", 25, "کم"),
    (70.0, 80.0,  "SHORT", 15, "بالا"),
    (30.0, 70.0,  None,    0,  None),
    (15.0, 30.0,  "LONG",  15, "بالا"),
    (10.0, 15.0,  "LONG",  25, "کم"),
    (0.0,  10.0,  "LONG",  35, "متوسط"),
]

# شرط صدور سیگنال: RSI باید > 80 یا < 15 باشد (خود 80 و 15 هم شامل)
RSI_HIGH_THRESHOLD = 70.0
RSI_LOW_THRESHOLD = 30.0

# ===== ATR و TP/SL =====
ATR_PERIOD = 14
SL_ATR_MULT = 1.5
TP1_ATR_MULT = 0.8
TP2_ATR_MULT = 1.5
TP3_ATR_MULT = 2.5

# ===== فیلتر تأیید روند (1m) =====
USE_TREND_FILTER = False
EMA_TREND_PERIOD = 20     # EMA 20 روی 1m
VOLUME_MA_PERIOD = 20     # میانگین حجم 20 کندل
VOLUME_MULT = 1.0         # حجم باید > 1.2× میانگین باشد

# ===== ضدتکرار =====
MIN_TIME_BETWEEN_SIGNALS = 3 * 60
MIN_RSI_DELTA = 2.0                  # حداقل 8 واحد RSI فاصله
MIN_PRICE_CHANGE_PCT = 0.2           # حداقل 1% تغییر قیمت

# ===== حلقه و گزارش =====
SCAN_INTERVAL = 180          # هر 30 ثانیه بازار چک شود
REPORT_INTERVAL = 5 * 3600  # هر 5 ساعت (قبل از پایان 6 ساعته اجرای گیت‌هاب)
MAX_RETRIES = 3
RETRY_DELAY = 5             # ثانیه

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
