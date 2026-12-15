# -*- coding: utf-8 -*-
"""
生成抖音 AI 工作台专属霓虹青粉应用图标（desktop_app/app.ico，含多尺寸 ICO 图层）。
"""

from pathlib import Path
from PIL import Image, ImageDraw


def build_icon_image(size: int = 256) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    margin = int(size * 0.06)
    radius = int(size * 0.24)
    box = [margin, margin, size - margin, size - margin]

    # 深邃夜空圆角底板 + 霓虹渐变边框
    draw.rounded_rectangle(box, radius=radius, fill=(12, 16, 28, 255), outline=(37, 244, 238, 245), width=max(4, size // 32))
    inner = [margin + size // 28, margin + size // 28, size - margin - size // 28, size - margin - size // 28]
    draw.rounded_rectangle(inner, radius=max(8, radius - size // 28), outline=(254, 44, 85, 220), width=max(3, size // 48))

    # 居中双色错位霓虹播放键（抖音经典青/粉错位光晕 + 纯白主体）
    cx = int(size * 0.52)
    cy = int(size * 0.50)
    tri_h = int(size * 0.44)
    tri_w = int(size * 0.38)
    off = max(4, int(size * 0.032))

    def _tri(dx: int, dy: int):
        return [
            (cx - tri_w // 2 + dx, cy - tri_h // 2 + dy),
            (cx - tri_w // 2 + dx, cy + tri_h // 2 + dy),
            (cx + tri_w // 2 + dx, cy + dy),
        ]

    draw.polygon(_tri(-off, -off // 2), fill=(37, 244, 238, 235))
    draw.polygon(_tri(off, off // 2), fill=(254, 44, 85, 235))
    draw.polygon(_tri(0, 0), fill=(255, 255, 255, 255))

    # 右上角 AI 星光菱形点缀
    sx, sy, sr = int(size * 0.77), int(size * 0.25), max(8, int(size * 0.075))
    star = [(sx, sy - sr), (sx + sr // 2, sy), (sx, sy + sr), (sx - sr // 2, sy)]
    draw.polygon(star, fill=(37, 244, 238, 255))
    return img


def main() -> None:
    out_ico = Path(__file__).resolve().parent / "app.ico"
    base = build_icon_image(256)
    base.save(
        out_ico,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"ICON_GENERATED={out_ico}")


if __name__ == "__main__":
    main()
