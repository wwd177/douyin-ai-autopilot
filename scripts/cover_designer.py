# -*- coding: utf-8 -*-
"""
爆款花字双封面引擎（Cover Designer）。

借鉴开源 Douyin Cover Builder 理念，针对已分别裁切好的 4:3 横封面与 3:4 竖封面，
在各自画面安全区内智能断行压印高点击率中文粗体花字与副标题角标，杜绝文字被二次裁切。
"""

import os
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont

COVER_STYLES: List[Dict[str, str]] = [
    {
        "id": "none",
        "name": "纯享原画（无花字）",
        "desc": "不叠加任何文字，完整保留画面原貌",
    },
    {
        "id": "cyber",
        "name": "霓虹赛博 · 青粉发光",
        "desc": "暗角遮罩 + 青色胶囊角标 + 纯白青粉双层描边大字",
    },
    {
        "id": "gold",
        "name": "黑金大片 · 醒目爆款",
        "desc": "电影渐变暗底 + 黑金角标 + 暖金质感粗黑描边大字",
    },
    {
        "id": "cinema",
        "name": "电影独白 · 胶片质感",
        "desc": "上下柔和压暗 + 高对比电影白字 + 琥珀副标题",
    },
    {
        "id": "warm",
        "name": "治愈贴纸 · 奶油圆角",
        "desc": "奶油白半透圆角卡片 + 炭黑粗体大字 + 珊瑚粉徽章",
    },
]

COVER_STYLE_IDS = {item["id"] for item in COVER_STYLES}

_BOLD_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\Dengb.ttf",
    r"C:\Windows\Fonts\msyh.ttc",
]

_REGULAR_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]


def load_chinese_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    """按优先级加载 Windows 中文字体，确保抖音封面粗体大字清晰无乱码。"""
    candidates = _BOLD_FONT_CANDIDATES if bold else _REGULAR_FONT_CANDIDATES
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, max(12, int(size)))
            except Exception:
                continue
    return ImageFont.load_default()


def _text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, stroke_width: int = 0) -> Tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    return max(1, bbox[2] - bbox[0]), max(1, bbox[3] - bbox[1])


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont,
    max_width: int,
    max_lines: int = 2,
    stroke_width: int = 0,
) -> List[str]:
    """按像素宽度将中英文混合标题智能断行，最多 max_lines 行，超长尾部优雅截断。"""
    cleaned = " ".join(str(text or "").replace("\r", "\n").splitlines()).strip()
    if not cleaned:
        return []

    lines: List[str] = []
    cur = ""
    for idx, ch in enumerate(cleaned):
        candidate = cur + ch
        w, _ = _text_size(draw, candidate, font, stroke_width=stroke_width)
        if w <= max_width or not cur:
            cur = candidate
        else:
            lines.append(cur.strip())
            if len(lines) >= max_lines:
                # 将剩余内容截断并补省略号，同时确保不超过 max_width
                last = lines[-1]
                while last:
                    test_last = last + "…"
                    lw, _ = _text_size(draw, test_last, font, stroke_width=stroke_width)
                    if lw <= max_width:
                        lines[-1] = test_last
                        break
                    last = last[:-1]
                return lines
            cur = ch

    if cur.strip():
        lines.append(cur.strip())

    return lines[:max_lines]


def _build_bottom_gradient(width: int, height: int, start_ratio: float, max_alpha: int, rgb: Tuple[int, int, int] = (7, 10, 18)) -> Image.Image:
    """生成由透明平滑过渡到底部暗色的 RGBA 渐变层，增强花字与底图对比度。"""
    grad = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(grad)
    y0 = int(height * start_ratio)
    span = max(1, height - y0)
    for y in range(y0, height):
        t = (y - y0) / float(span)
        # 缓动曲线让上方过渡自然、底部更扎实
        alpha = int(max_alpha * (t ** 1.35))
        draw.line([(0, y), (width, y)], fill=(rgb[0], rgb[1], rgb[2], alpha))
    return grad


def _build_top_gradient(width: int, height: int, end_ratio: float, max_alpha: int) -> Image.Image:
    grad = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(grad)
    y1 = max(1, int(height * end_ratio))
    for y in range(0, y1):
        t = 1.0 - (y / float(y1))
        alpha = int(max_alpha * (t ** 1.4))
        draw.line([(0, y), (width, y)], fill=(6, 9, 16, alpha))
    return grad


def apply_cover_overlay(
    img: Image.Image,
    title: str = "",
    subtitle: str = "",
    style: str = "none",
    aspect_tag: str = "3:4",
) -> Image.Image:
    """在已裁切的 4:3 或 3:4 封面图上按安全区压印高点击率中文花字。"""
    style_clean = (style or "none").strip().lower()
    title_clean = str(title or "").strip()
    subtitle_clean = str(subtitle or "").strip()

    if style_clean not in COVER_STYLE_IDS or style_clean == "none":
        return img
    if not title_clean and not subtitle_clean:
        return img

    base = img.convert("RGBA")
    w, h = base.size
    is_landscape = aspect_tag == "4:3" or (w > h)

    # 字号与安全区按画幅自适应
    title_size = max(28, int(w * (0.066 if is_landscape else 0.075)))
    sub_size = max(18, int(title_size * 0.44))
    stroke_w = max(3, int(title_size * 0.085))
    max_text_w = int(w * (0.84 if is_landscape else 0.82))

    title_font = load_chinese_font(title_size, bold=True)
    sub_font = load_chinese_font(sub_size, bold=True)

    probe_draw = ImageDraw.Draw(base)
    title_lines = _wrap_text(probe_draw, title_clean, title_font, max_text_w, max_lines=2, stroke_width=stroke_w)
    if len(subtitle_clean) > 22:
        subtitle_clean = subtitle_clean[:21] + "…"

    # 样式配色方案
    if style_clean == "cyber":
        base = Image.alpha_composite(base, _build_bottom_gradient(w, h, 0.42, 205, (8, 12, 24)))
        title_fill = (255, 255, 255, 255)
        stroke_fill = (12, 18, 34, 255)
        glow_fill = (37, 244, 238, 170)
        accent_shadow = (254, 44, 85, 190)
        pill_bg = (37, 244, 238, 235)
        pill_fg = (9, 13, 24, 255)
        pill_border = (255, 255, 255, 190)
    elif style_clean == "gold":
        base = Image.alpha_composite(base, _build_bottom_gradient(w, h, 0.38, 225, (10, 8, 6)))
        title_fill = (255, 218, 102, 255)
        stroke_fill = (20, 14, 6, 255)
        glow_fill = (245, 158, 11, 140)
        accent_shadow = (0, 0, 0, 210)
        pill_bg = (24, 20, 14, 230)
        pill_fg = (255, 224, 130, 255)
        pill_border = (245, 190, 66, 240)
    elif style_clean == "cinema":
        base = Image.alpha_composite(base, _build_top_gradient(w, h, 0.22, 145))
        base = Image.alpha_composite(base, _build_bottom_gradient(w, h, 0.45, 215, (6, 8, 14)))
        title_fill = (248, 250, 252, 255)
        stroke_fill = (10, 12, 18, 235)
        glow_fill = None
        accent_shadow = (0, 0, 0, 195)
        pill_bg = (245, 158, 11, 225)
        pill_fg = (15, 18, 26, 255)
        pill_border = (255, 243, 199, 180)
    else:  # warm
        base = Image.alpha_composite(base, _build_bottom_gradient(w, h, 0.50, 130, (24, 18, 16)))
        title_fill = (30, 27, 24, 255)
        stroke_fill = (255, 252, 246, 255)
        glow_fill = None
        accent_shadow = None
        pill_bg = (254, 79, 106, 240)
        pill_fg = (255, 255, 255, 255)
        pill_border = (255, 255, 255, 210)

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # 计算文字整体高度，安放在黄金安全区（避开底部信息栏和顶部状态栏）
    line_gap = max(10, int(title_size * 0.24))
    line_metrics: List[Tuple[str, int, int]] = []
    total_title_h = 0
    max_line_w = 0
    for idx, line in enumerate(title_lines):
        lw, lh = _text_size(draw, line, title_font, stroke_width=stroke_w)
        line_metrics.append((line, lw, lh))
        max_line_w = max(max_line_w, lw)
        total_title_h += lh + (line_gap if idx > 0 else 0)

    pill_h = 0
    pill_w = 0
    sub_tw = 0
    sub_th = 0
    pill_pad_x = max(18, int(sub_size * 0.72))
    pill_pad_y = max(8, int(sub_size * 0.34))
    if subtitle_clean:
        sub_tw, sub_th = _text_size(draw, subtitle_clean, sub_font, stroke_width=0)
        pill_w = min(int(w * 0.82), sub_tw + pill_pad_x * 2)
        pill_h = sub_th + pill_pad_y * 2

    pill_gap = max(14, int(title_size * 0.32)) if (subtitle_clean and title_lines) else 0
    block_h = pill_h + pill_gap + total_title_h
    center_y = int(h * (0.72 if is_landscape else 0.67))
    start_y = max(int(h * 0.14), min(h - block_h - int(h * 0.10), center_y - block_h // 2))

    # 治愈贴纸风格：绘制圆角半透奶油白底板
    if style_clean == "warm":
        card_pad_x = max(28, int(w * 0.045))
        card_pad_y = max(22, int(title_size * 0.42))
        card_w = min(int(w * 0.90), max(max_line_w, pill_w) + card_pad_x * 2)
        card_x0 = (w - card_w) // 2
        card_y0 = start_y - card_pad_y
        card_x1 = card_x0 + card_w
        card_y1 = start_y + block_h + card_pad_y
        radius = max(22, int(title_size * 0.42))
        # 柔和投影
        draw.rounded_rectangle(
            [card_x0 + 4, card_y0 + 8, card_x1 + 4, card_y1 + 8],
            radius=radius,
            fill=(0, 0, 0, 75),
        )
        draw.rounded_rectangle(
            [card_x0, card_y0, card_x1, card_y1],
            radius=radius,
            fill=(255, 250, 240, 232),
            outline=(255, 214, 176, 240),
            width=3,
        )

    cur_y = start_y

    # 绘制副标题胶囊角标
    if subtitle_clean:
        px0 = (w - pill_w) // 2
        py0 = cur_y
        px1 = px0 + pill_w
        py1 = py0 + pill_h
        draw.rounded_rectangle(
            [px0, py0, px1, py1],
            radius=pill_h // 2,
            fill=pill_bg,
            outline=pill_border,
            width=2,
        )
        sb = draw.textbbox((0, 0), subtitle_clean, font=sub_font)
        sx = px0 + (pill_w - (sb[2] - sb[0])) // 2 - sb[0]
        sy = py0 + (pill_h - (sb[3] - sb[1])) // 2 - sb[1]
        draw.text((sx, sy), subtitle_clean, font=sub_font, fill=pill_fg)
        cur_y += pill_h + pill_gap

    # 绘制主标题大字
    for line, lw, lh in line_metrics:
        tb = draw.textbbox((0, 0), line, font=title_font, stroke_width=stroke_w)
        tx = (w - (tb[2] - tb[0])) // 2 - tb[0]
        ty = cur_y - tb[1]

        if accent_shadow:
            offset_x = max(3, int(title_size * 0.06))
            offset_y = max(4, int(title_size * 0.08))
            draw.text(
                (tx + offset_x, ty + offset_y),
                line,
                font=title_font,
                fill=accent_shadow,
                stroke_width=stroke_w,
                stroke_fill=accent_shadow,
            )

        if glow_fill:
            g_off = max(2, int(title_size * 0.04))
            draw.text(
                (tx - g_off, ty - g_off // 2),
                line,
                font=title_font,
                fill=glow_fill,
                stroke_width=max(1, stroke_w - 1),
                stroke_fill=glow_fill,
            )

        actual_stroke = 2 if style_clean == "warm" else stroke_w
        draw.text(
            (tx, ty),
            line,
            font=title_font,
            fill=title_fill,
            stroke_width=actual_stroke,
            stroke_fill=stroke_fill,
        )
        cur_y += lh + line_gap

    # 电影独白与黑金风格增加精致左右装饰短线
    if style_clean in ("gold", "cinema") and title_lines:
        accent_color = (245, 190, 66, 220) if style_clean == "gold" else (248, 250, 252, 165)
        bar_w = max(56, int(w * 0.14))
        bar_y = cur_y + max(6, int(title_size * 0.12))
        if bar_y < h - 18:
            bx0 = (w - bar_w) // 2
            draw.rounded_rectangle([bx0, bar_y, bx0 + bar_w, bar_y + 5], radius=3, fill=accent_color)

    merged = Image.alpha_composite(base, overlay)
    return merged.convert("RGB")
