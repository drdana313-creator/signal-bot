# -*- coding: utf-8 -*-
"""
ساخت کارت نئونی سیگنال با Pillow (مطابق طرح تاییدشده عکس سوم)
"""
import os
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import arabic_reshaper
from bidi.algorithm import get_display
from config import FONT_PATH, LOGO_PATH, OUTPUT_DIR

COLOR_BG    = (5, 5, 5)
COLOR_NEON  = (0, 255, 102)   # سبز نئون ثابت (قاب، هاله، پنل، اعداد ورود و تارگت)
COLOR_RED   = (255, 43, 43)   # قرمز برای تاکید در SHORT
COLOR_WHITE = (255, 255, 255)
COLOR_GRAY  = (180, 180, 180)
COLOR_SL    = (255, 77, 77)   # قرمز حد ضرر
COLOR_GOLD  = (255, 179, 0)
COLOR_PURPLE= (192, 132, 252)

CARD_W, CARD_H = 720, 720


def fa(text):
    try:
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        try:
            return arabic_reshaper.reshape(text)[::-1]
        except Exception:
            return text


def _font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except Exception:
        return ImageFont.load_default()


def _is_raqm(font):
    try:
        return "RAQM" in str(getattr(font, "layout_engine", ""))
    except Exception:
        return False


def _text_size(draw, text, font):
    kwargs = {}
    if _is_raqm(font):
        kwargs["direction"] = "ltr"
    try:
        bbox = draw.textbbox((0, 0), text, font=font, **kwargs)
    except Exception:
        bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _draw_text(draw, xy, text, font=None, fill=None):
    kwargs = {}
    if font is not None and _is_raqm(font):
        kwargs["direction"] = "ltr"
    try:
        draw.text(xy, text, font=font, fill=fill, **kwargs)
    except Exception:
        draw.text(xy, text, font=font, fill=fill)


def _draw_right(draw, text, x_right, y, font, fill):
    w, h = _text_size(draw, text, font)
    _draw_text(draw, (x_right - w, y), text, font=font, fill=fill)
    return h


def _draw_left(draw, text, x_left, y, font, fill):
    _draw_text(draw, (x_left, y), text, font=font, fill=fill)


def _draw_centered_at(draw, text, cx, y, font, fill):
    w, h = _text_size(draw, text, font)
    _draw_text(draw, (cx - w // 2, y), text, font=font, fill=fill)


def _rounded_rect(draw, xy, radius, outline, width=4, fill=None):
    draw.rounded_rectangle(xy, radius=radius, outline=outline, width=width, fill=fill)


def make_card(signal):
    side = signal["side"]
    is_long = side == "LONG"

    # رنگ سبز قاب/پنل/اعداد همیشه ثابت است
    neon = COLOR_NEON
    # رنگ تاکیدی: LONG سبز، SHORT قرمز
    accent = COLOR_NEON if is_long else COLOR_RED

    img = Image.new("RGBA", (CARD_W, CARD_H), COLOR_BG + (255,))
    draw = ImageDraw.Draw(img)

    # هاله نئونی بالای کارت (همیشه سبز)
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([CARD_W // 2 - 270, -230, CARD_W // 2 + 270, 300], fill=neon + (80,))
    glow = glow.filter(ImageFilter.GaussianBlur(80))
    img.alpha_composite(glow)
    draw = ImageDraw.Draw(img)

    # قاب بیرونی (همیشه سبز)
    _rounded_rect(draw, (26, 26, CARD_W - 26, CARD_H - 26), 32, neon, width=4)

    # لوگو (حلقه دور لوگو همیشه سبز)
    logo_size = 150
    logo_x = (CARD_W - logo_size) // 2
    logo_y = 60
    try:
        logo = Image.open(LOGO_PATH).convert("RGBA")
        logo = logo.resize((logo_size, logo_size), Image.LANCZOS)
        mask = Image.new("L", (logo_size, logo_size), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, logo_size, logo_size], fill=255)
        img.paste(logo, (logo_x, logo_y), mask)
        draw.ellipse([logo_x, logo_y, logo_x + logo_size, logo_y + logo_size],
                     outline=neon, width=5)
    except Exception:
        draw.ellipse([logo_x, logo_y, logo_x + logo_size, logo_y + logo_size],
                     outline=neon, width=5)

    # نوشته‌های کناری لوگو (در SHORT قرمز، در LONG سبز)
    f_side = _font(20)
    left_words = ["HIGH", "WIN", "RATE"]
    right_words = ["VIP", "PRO", "TRADER"]
    y0 = logo_y + 20
    for i, wtext in enumerate(left_words):
        _draw_right(draw, wtext, logo_x - 20, y0 + i * 38, f_side, accent)
    for i, wtext in enumerate(right_words):
        _draw_left(draw, wtext, logo_x + logo_size + 20, y0 + i * 38, f_side, accent)

    # برند تگ (در SHORT قرمز، در LONG سبز)
    f_brand = _font(18)
    brand = "MYCR77 SIGNALS  •  CRYPTO ALERTS"
    bw, bh = _text_size(draw, brand, f_brand)
    bx = (CARD_W - bw) // 2
    by = logo_y + logo_size + 20
    draw.rounded_rectangle([bx - 14, by - 5, bx + bw + 14, by + bh + 7],
                           radius=16, outline=accent, width=2)
    _draw_text(draw, (bx, by), brand, font=f_brand, fill=accent)

    # عنوان: #SYMBOL سفید، کلمه LONG/SHORT با رنگ accent و خطوط دو طرف accent
    f_title = _font(48)
    title_y = by + bh + 35
    prefix = f"#{signal['symbol']} - "
    suffix = side
    w1, _ = _text_size(draw, prefix, f_title)
    w2, _ = _text_size(draw, suffix, f_title)
    total_w = w1 + w2
    x_start = (CARD_W - total_w) // 2

    title_glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    tgd = ImageDraw.Draw(title_glow)
    _draw_text(tgd, (x_start, title_y), prefix, font=f_title, fill=neon + (120,))
    _draw_text(tgd, (x_start + w1, title_y), suffix, font=f_title, fill=accent + (180,))
    title_glow = title_glow.filter(ImageFilter.GaussianBlur(8))
    img.alpha_composite(title_glow)
    draw = ImageDraw.Draw(img)

    _draw_text(draw, (x_start, title_y), prefix, font=f_title, fill=COLOR_WHITE)
    _draw_text(draw, (x_start + w1, title_y), suffix, font=f_title, fill=accent)

    line_y = title_y + 30
    draw.line([55, line_y, 145, line_y], fill=accent, width=3)
    draw.line([CARD_W - 145, line_y, CARD_W - 55, line_y], fill=accent, width=3)

    # پنل داخلی (قاب همیشه سبز)
    panel_x1, panel_y1 = 46, title_y + 72
    panel_x2, panel_y2 = CARD_W - 46, CARD_H - 46
    _rounded_rect(draw, (panel_x1, panel_y1, panel_x2, panel_y2), 24, neon, width=3)

    f_label = _font(20)
    f_value = _font(30)

    # ستون راست: نقطه ورود (سبز) و حد ضرر (قرمز)
    right_x = panel_x2 - 28
    col_r_y = panel_y1 + 22

    def row_rtb(label, value, y, value_color):
        _draw_right(draw, label, right_x, y, f_label, COLOR_GRAY)
        _draw_right(draw, value, right_x, y + 26, f_value, value_color)

    row_rtb(fa("نقطه ورود:"), f"{signal['entry']:.6g}", col_r_y, neon)
    row_rtb(fa("حد ضرر:"), f"{signal['sl']:.6g}", col_r_y + 86, COLOR_SL)

    # ستون چپ: تارگت‌ها (همیشه سبز)
    left_x = panel_x1 + 28
    col_l_y = panel_y1 + 22

    def row_ltr(label, value, y):
        _draw_left(draw, label, left_x, y, f_label, COLOR_GRAY)
        _draw_left(draw, f"{value:.6g}", left_x, y + 26, f_value, neon)

    row_ltr(fa("تارگت 1:"), signal["tp1"], col_l_y)
    row_ltr(fa("تارگت 2:"), signal["tp2"], col_l_y + 60)
    row_ltr(fa("تارگت 3:"), signal["tp3"], col_l_y + 120)

    mid_x = (panel_x1 + panel_x2) // 2
    draw.line([mid_x, panel_y1 + 14, mid_x, panel_y2 - 80], fill=neon, width=1)

    # بخش پایین: اهرم (طلایی)، RSI (بنفش)، سطح ریسک (سبز)
    f_mini_l = _font(17)
    f_mini_v = _font(22)
    bottom_y = panel_y2 - 68
    draw.line([panel_x1 + 14, bottom_y - 14, panel_x2 - 14, bottom_y - 14],
              fill=neon, width=1)

    third = (panel_x2 - panel_x1) // 3

    lx = panel_x1 + third // 2
    _draw_centered_at(draw, fa("اهرم:"), lx, bottom_y, f_mini_l, COLOR_GRAY)
    _draw_centered_at(draw, f"x{signal['leverage']}", lx, bottom_y + 24, f_mini_v, COLOR_GOLD)

    rx = panel_x1 + third + third // 2
    _draw_centered_at(draw, "RSI:", rx, bottom_y, f_mini_l, COLOR_GRAY)
    _draw_centered_at(draw, f"{signal['rsi']:.1f}", rx, bottom_y + 24, f_mini_v, COLOR_PURPLE)

    sx = panel_x1 + 2 * third + third // 2
    _draw_centered_at(draw, fa("سطح ریسک:"), sx, bottom_y, f_mini_l, COLOR_GRAY)
    _draw_centered_at(draw, fa(signal["risk"]), sx, bottom_y + 24, f_mini_v, neon)

    # ذخیره
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_path = os.path.join(OUTPUT_DIR, f"{signal['symbol']}_{side}_{ts}.jpg")
    img.convert("RGB").save(out_path, "JPEG", quality=90, optimize=True)
    return out_path
