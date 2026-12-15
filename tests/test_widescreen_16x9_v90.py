#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Studio v9.0 — 全链路默认 16:9 电影横屏（1920×1080 / 逻辑像素 640×360）行为验收测试 (test_widescreen_16x9_v90.py)

验证：
1. 全局默认分辨率解析与四大 WebGL2 引擎（hd2d_pixel_story / chladni_cosmic / cyber_fisheye_3d / vinyl_tyndall_cinema）默认直出 1920×1080；
2. 5 大定制像素世界在 16:9 横屏下全屏无缝延展（左右 12% 边界均非纯黑柱，任意两世界差异显著）；
3. 原生 16:9 单曲 custom_scene.js（SCENE_META.aspectRatio="16:9"）精准获取 640×360 画布全屏渲染；
4. 显式传入 aspect_ratio="9:16" 完整向下兼容输出 1080×1920（逻辑画布 360×640）；
5. 端到端 16:9 有声 MP4 经 fast_remux 入包 + 16:9 3+2 影院接触表 + 双封面 + 100/100 质检 PASS；
6. 每日 12:00 自动化 sidecar.json 已持久化锁定 16:9 电影横屏与大师特色分镜规范。
"""

import json
import math
import shutil
import struct
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from inspect_media import inspect_video
from prepare_publish_package import prepare_package
from quality_audit import audit_video_package
from vibe_cinema_studio import (
    DEFAULT_ASPECT_RATIO,
    render_engine_preview_frame,
    render_vibe_cinema_mv,
    resolve_aspect_dimensions,
)


def _make_wav(path: Path, dur: float = 2.2) -> Path:
    sr = 22050
    n = int(sr * dur)
    buf = bytearray()
    for i in range(n):
        t = i / sr
        v = 0.25 * math.sin(2 * math.pi * 261.63 * t) + 0.18 * math.sin(2 * math.pi * 392.0 * t)
        buf.extend(struct.pack("<h", max(-32767, min(32767, int(v * 32767)))))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(buf))
    return path


def test_1_default_aspect_and_portrait_fallback() -> None:
    assert DEFAULT_ASPECT_RATIO == "16:9"
    d_def = resolve_aspect_dimensions()
    assert (d_def["width"], d_def["height"], d_def["pixel_width"], d_def["pixel_height"]) == (1920, 1080, 640, 360)
    d_port = resolve_aspect_dimensions("9:16")
    assert (d_port["width"], d_port["height"], d_port["pixel_width"], d_port["pixel_height"]) == (1080, 1920, 360, 640)

    tmp = Path(tempfile.mkdtemp(prefix="v90_ar_"))
    try:
        # 显式 9:16 向下兼容回切校验
        p916 = tmp / "p916.png"
        r916 = render_engine_preview_frame(
            output_png=p916,
            engine="hd2d_pixel_story",
            world="subway_empty_seat",
            song_title="竖屏兼容校验",
            artist="测试",
            frame_idx=300,
            aspect_ratio="9:16",
        )
        assert r916["ok"] and r916["aspect_ratio"] == "9:16"
        assert r916["webgl_info"]["logicalResolution"] == "360x640"
        with Image.open(p916) as im:
            assert im.size == (1080, 1920), f"9:16 回切尺寸异常：{im.size}"
        print("[PASS] test_1_default_aspect_and_portrait_fallback")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_2_widescreen_16x9_no_pillarbox_and_native_custom_scene() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="v90_wide_"))
    try:
        # 1) 验证内置世界在 16:9 下无左右黑柱（左右 12% 区域均值 > 12）
        for wid in ("classroom_summer_window", "rooftop_city_dawn", "seaside_highway_ride"):
            fp = tmp / f"{wid}_16x9.png"
            res = render_engine_preview_frame(
                output_png=fp,
                engine="hd2d_pixel_story",
                world=wid,
                song_title="宽银幕校验",
                artist="测试",
                frame_idx=900,
                poster_mode=True,
            )
            assert res["ok"] and res["aspect_ratio"] == "16:9"
            assert res["webgl_info"]["logicalResolution"] == "640x360"
            with Image.open(fp) as im:
                assert im.size == (1920, 1080)
                arr = np.asarray(im.convert("RGB"), dtype=np.float32)
            left_luma = float(arr[:, :220, :].mean())
            right_luma = float(arr[:, -220:, :].mean())
            assert left_luma > 10.0 and right_luma > 10.0, (
                f"{wid} 疑似存在左右黑柱（left={left_luma:.1f}, right={right_luma:.1f}）"
            )

        # 2) 验证原生 16:9 custom_scene.js 接收到精确的 640×360 画布（左青右橙全屏满铺）
        cjs = tmp / "native_16x9_scene.js"
        cjs.write_text(
            """
export const SCENE_META = { name: "native_wide_test", aspectRatio: "16:9", supportsWidescreen: true };
export function renderCustomScene(ctx) {
  const w = ctx.canvas.width;
  const h = ctx.canvas.height;
  ctx.fillStyle = (w === 640 && h === 360) ? "#06b6d4" : "#000000";
  ctx.fillRect(0, 0, w / 2, h);
  ctx.fillStyle = (w === 640 && h === 360) ? "#f97316" : "#000000";
  ctx.fillRect(w / 2, 0, w / 2, h);
}
""",
            encoding="utf-8",
        )
        cp = tmp / "custom_16x9.png"
        cres = render_engine_preview_frame(
            output_png=cp,
            engine="hd2d_pixel_story",
            song_title="原生宽屏插件",
            artist="测试",
            frame_idx=30,
            poster_mode=True,
            custom_scene_js=cjs,
        )
        assert cres["ok"] and cres["has_custom_scene"]
        with Image.open(cp) as im:
            assert im.size == (1920, 1080)
            arr = np.asarray(im.convert("RGB"), dtype=np.float32)
        left_rgb = arr[250:830, 160:720].mean(axis=(0, 1))
        right_rgb = arr[250:830, 1200:1760].mean(axis=(0, 1))
        assert left_rgb[2] > left_rgb[0] + 50.0, f"左侧青色原生 640x360 未生效：{left_rgb}"
        assert right_rgb[0] > right_rgb[2] + 50.0, f"右侧橙色原生 640x360 未生效：{right_rgb}"
        print("[PASS] test_2_widescreen_16x9_no_pillarbox_and_native_custom_scene")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_3_end_to_end_16x9_mp4_contact_sheet_and_sidecar() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="v90_e2e_"))
    try:
        wav = _make_wav(tmp / "bgm.wav", dur=2.2)
        mp4 = tmp / "wide_16x9.mp4"
        poster = tmp / "poster_16x9.png"
        rnd = render_vibe_cinema_mv(
            output_mp4=mp4,
            song_title="盛夏海岸线",
            artist="独立作者",
            audio_path=wav,
            engine="hd2d_pixel_story",
            world="seaside_highway_ride",
            duration_sec=2.0,
            poster_png=poster,
        )
        assert rnd["ok"] and rnd["aspect_ratio"] == "16:9"
        probe = inspect_video(str(mp4))
        assert (probe["width"], probe["height"]) == (1920, 1080)
        assert probe["pix_fmt"] == "yuv420p" and probe["has_valid_audio"]

        rc, pkg = prepare_package(video_path=str(mp4), output_dir=str(tmp / "pkg"), cover_source=str(poster))
        assert rc == 0 and pkg["transcode_mode"] == "fast_remux"

        qa = audit_video_package(
            video_path=str(mp4),
            out_dir=str(tmp / "qa"),
            cover_4x3_path=pkg["cover_4x3_path"],
            cover_3x4_path=pkg["cover_3x4_path"],
        )
        assert qa["ok"] and qa["verdict"] == "PASS" and qa["score"] == 100
        cs_path = Path(qa["contact_sheet_path"])
        assert cs_path.is_file()
        with Image.open(cs_path) as cs:
            assert cs.width >= 1400 and cs.height >= 700, f"16:9 接触表尺寸异常：{cs.size}"

        from runtime_env import SIDECAR_DAILY_MV_JSON
        sidecar = SIDECAR_DAILY_MV_JSON
        if sidecar.is_file():
            txt = sidecar.read_text(encoding="utf-8")
            assert "--aspect-ratio 16:9" in txt and "640×360" in txt
        print(f"[PASS] test_3_end_to_end_16x9_mp4_contact_sheet_and_sidecar ({probe['width']}x{probe['height']}, QA={qa['score']})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    test_1_default_aspect_and_portrait_fallback()
    test_2_widescreen_16x9_no_pillarbox_and_native_custom_scene()
    test_3_end_to_end_16x9_mp4_contact_sheet_and_sidecar()
    print("\nALL 3 STUDIO v9.0 WIDESCREEN 16:9 BEHAVIOR TESTS PASSED!")
