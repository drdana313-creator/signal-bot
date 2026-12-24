# -*- coding: utf-8 -*-
"""
ارسال گزارش ۶ ساعته به تلگرام
"""
import requests
from config import TELEGRAM_TOKEN, CHANNEL_ID, ADMIN_CHAT_ID
import signal_tracker as st


def _send_message(chat_id, text):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        r = requests.post(url, data={
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }, timeout=15)
        return r.ok
    except Exception:
        return False


def send_report(hours=6):
    text = st.format_report(hours)
    ok = _send_message(CHANNEL_ID, text)
    if ADMIN_CHAT_ID:
        _send_message(ADMIN_CHAT_ID, text)
    return ok
