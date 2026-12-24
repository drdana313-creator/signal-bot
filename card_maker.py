# -*- coding: utf-8 -*-
"""
ساخت کارت نئونی سیگنال با Pillow
"""
import os
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from config import FONT_PATH, LOGO_PATH, OUTPUT_DIR
import arabic_reshaper
from bidi.algorithm import get_display


def fa(text):
    try:
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text

# رنگ‌ها
COLOR_BG = (5, 5, 5)
COLOR_GREEN = (0, 255, 102)
COLOR_RED = (255, 43, 43)
COLOR_WHITE = (255, 255, 255)
COLOR_GRAY = (180, 180, 180)
COLOR_SL = (255, 77, 77)

CARD_W, CARD_H = 1080, 1080


def _font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except Exception:
        return ImageFont.load_default()


def _text_size(draw, text, font):
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _draw_centered(draw, text, y, font, fill):
    w, h = _text_size(draw, text, font)
    x = (CARD_W - w) // 2
    draw.text((x, y), text, font=font, fill=fill)
    return h


def _draw_right(draw, text, x_right, y, font, fill):
    w, h = _text_size(draw, text, font)
    draw.text((x_right - w, y), text, font=font, fill=fill)
    return h


def _draw_left(draw, text, x_left, y, font, fill):
    draw.text((x_left, y), text, font=font, fill=fill)


def _glow_text(img, draw, text, y, font, fill, glow_color, glow_radius=8):
    """متن با هاله‌ی نئونی (با blur روی لایه‌ی جدا)."""
    glow_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_layer)
    w, h = _text_size(draw, text, font)
    x = (CARD_W - w) // 2
    gdraw.text((x, y), text, font=font, fill=glow_color + (180,))
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(glow_radius))
    img.alpha_composite(glow_layer)
    draw.text((x, y), text, font=font, fill=fill)


def _rounded_rect(draw, xy, radius, outline, width=4, fill=None):
    draw.rounded_rectangle(xy, radius=radius, outline=outline, width=width, fill=fill)


def make_card(signal):
    """
    signal: dict با کلیدهای:
      symbol, side (LONG/SHORT), entry, sl, tp1, tp2, tp3,
      leverage, rsi, risk, rsi_tf_label
    خروجی: مسیر فایل PNG ذخیره‌شده
    """
    side = signal["side"]
    is_long = side == "LONG"
    accent = COLOR_GREEN if is_long else COLOR_RED
    accent_dim = (0, 255, 102, 60) if is_long else (255, 43, 43, 60)

    img = Image.new("RGBA", (CARD_W, CARD_H), COLOR_BG + (255,))
    draw = ImageDraw.Draw(img)

    # === پس‌زمینه: هاله‌ی نئونی بالا ===
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([CARD_W//2 - 400, -350, CARD_W//2 + 400, 450], fill=accent + (90,))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img.alpha_composite(glow)
    draw = ImageDraw.Draw(img)

    # === قاب اصلی ===
    _rounded_rect(draw, (40, 40, CARD_W - 40, CARD_H - 40), 48, accent, width=6)

    # === لوگو ===
    logo_size = 230
    logo_x = (CARD_W - logo_size) // 2
    logo_y = 90
    try:
        logo = Image.open(LOGO_PATH).convert("RGBA")
        logo = logo.resize((logo_size, logo_size), Image.LANCZOS)
        # ماسک دایره‌ای
        mask = Image.new("L", (logo_size, logo_size), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, logo_size, logo_size], fill=255)
        img.paste(logo, (logo_x, logo_y), mask)
        draw.ellipse([logo_x, logo_y, logo_x + logo_size, logo_y + logo_size],
                     outline=accent, width=8)
    except Exception:
        draw.ellipse([logo_x, logo_y, logo_x + logo_size, logo_y + logo_size],
                     outline=accent, width=8)

    # === نوشته‌های کناری لوگو ===
    f_side = _font(30)
    left_words = ["HIGH", "WIN", "RATE"]
    right_words = ["VIP", "PRO", "TRADER"]
    y0 = logo_y + 30
    for i, wtext in enumerate(left_words):
        _draw_right(draw, wtext, logo_x - 30, y0 + i * 55, f_side, accent)
    for i, wtext in enumerate(right_words):
        _draw_left(draw, wtext, logo_x + logo_size + 30, y0 + i * 55, f_side, accent)

    # === برند تگ ===
    f_brand = _font(26)
    brand = "MYCR77 SIGNALS  •  CRYPTO ALERTS"
    bw, bh = _text_size(draw, brand, f_brand)
    bx = (CARD_W - bw) // 2
    by = logo_y + logo_size + 30
    draw.rounded_rectangle([bx - 20, by - 8, bx + bw + 20, by + bh + 10],
                           radius=24, outline=accent, width=2)
    draw.text((bx, by), brand, font=f_brand, fill=accent)

    # === عنوان سیگنال ===
    f_title = _font(72)
    title = f"#{signal['symbol']} - {side}"
    title_y = by + bh + 60
    _glow_text(img, draw, title, title_y, f_title, COLOR_WHITE, accent, 12)
    draw = ImageDraw.Draw(img)

    # خطوط کنار عنوان
    line_y = title_y + 45
    draw.line([80, line_y, 220, line_y], fill=accent, width=4)
    draw.line([CARD_W - 220, line_y, CARD_W - 80, line_y], fill=accent, width=4)

    # === پنل اطلاعات (دو ستونه) ===
    panel_x1, panel_y1 = 70, title_y + 110
    panel_x2, panel_y2 = CARD_W - 70, CARD_H - 70
    _rounded_rect(draw, (panel_x1, panel_y1, panel_x2, panel_y2), 36, accent, width=4)

    f_label = _font(30)
    f_value = _font(44)
    f_value_small = _font(36)

    # ستون راست: نقطه ورود + حد ضرر
    right_x = panel_x2 - 40
    col_r_y = panel_y1 + 30

    def row_rtb(label, value, y, value_color):
        _draw_right(draw, label, right_x, y, f_label, COLOR_GRAY)
        _draw_right(draw, value, right_x, y + 40, f_value, value_color)

    row_rtb(fa("نقطه ورود:"), f"{signal['entry']:.6g}", col_r_y, accent)
    row_rtb(fa("حد ضرر:"), f"{signal['sl']:.6g}", col_r_y + 130, COLOR_SL)

    # ستون چپ: تارگت‌ها
    left_x = panel_x1 + 40
    col_l_y = panel_y1 + 30

    def row_ltr(label, value, y):
        _draw_left(draw, label, left_x, y, f_label, COLOR_GRAY)
        _draw_left(draw, f"{value:.6g}", left_x, y + 40, f_value, accent)

    row_ltr(fa("تارگت 1:"), signal["tp1"], col_l_y)
    row_ltr(fa("تارگت 2:"), signal["tp2"], col_l_y + 90)
    row_ltr(fa("تارگت 3:"), signal["tp3"], col_l_y + 180)

    # خط جداکننده وسط
    mid_x = (panel_x1 + panel_x2) // 2
    draw.line([mid_x, panel_y1 + 20, mid_x, panel_y2 - 120], fill=accent, width=1)

    # === بخش پایین: اهرم، RSI، ریسک ===
    f_mini_l = _font(24)
    f_mini_v = _font(32)
    bottom_y = panel_y2 - 100
    draw.line([panel_x1 + 20, bottom_y - 20, panel_x2 - 20, bottom_y - 20],
              fill=accent, width=1)

    third = (panel_x2 - panel_x1) // 3

    # اهرم
    lx = panel_x1 + third // 2
    _draw_centered_at(draw, fa("اهرم:"), lx, bottom_y, f_mini_l, COLOR_GRAY)
    _draw_centered_at(draw, f"x{signal['leverage']}", lx, bottom_y + 35, f_mini_v, (255, 179, 0))

    # RSI
    rx = panel_x1 + third + third // 2
    _draw_centered_at(draw, "RSI:", rx, bottom_y, f_mini_l, COLOR_GRAY)
    _draw_centered_at(draw, f"{signal['rsi']:.1f}", rx, bottom_y + 35, f_mini_v, (192, 132, 252))

    # سطح ریسک
    sx = panel_x1 + 2 * third + third // 2
    _draw_centered_at(draw, fa("سطح ریسک:"), sx, bottom_y, f_mini_l, COLOR_GRAY)
    _draw_centered_at(draw, fa(signal["risk"]), sx, bottom_y + 35, f_mini_v, accent)

    # === ذخیره ===
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_path = os.path.join(OUTPUT_DIR, f"{signal['symbol']}_{side}_{ts}.png")
    img.convert("RGB").save(out_path, "PNG")
    return out_path


def _draw_centered_at(draw, text, cx, y, font, fill):
    w, h = _text_size(draw, text, font)
    draw.text((cx - w // 2, y), text, font=font, fill=fill)
