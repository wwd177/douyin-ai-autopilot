#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Studio v7.0「一歌一世界 · 反流水线定制导演架构」端到端真机行为验收测试（test_bespoke_worlds_v70.py）。

验证目标：
1. 6 首不同曲风自动路由至 6 大截然不同的空间透视世界与迥异叙事结局弧 + 四维反重复护栏生效；
2. 真实分段能量音频驱动 phases 转折点（real_audio_sections）；
3. 真机 WebGL2 渲染 5 套新世界 1080×1920 实图，数学级验证任意两世界像素平均绝对差 > 20（绝非换皮！）；
4. 单曲专属 custom_scene.js ES Module 热插拔零复用真实渲染生效；
5. 6 大世界独立创作者去 AI 味文案互不撞句且真人度 >= 95 (HUMAN)；
6. CLI song-bible 与 vibe-cinema --world 端到端产出 1080×1920 yuv420p 有声 MP4 与纯净封面。
"""

import json
import math
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Dict, List

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from humanizer_craft import craft_human_douyin_copy  # noqa: E402
from inspect_media import inspect_video  # noqa: E402
from song_director_bible import (  # noqa: E402
    BESPOKE_WORLDS,
    WORLD_ORDER,
    build_song_creative_bible,
)
from vibe_cinema_studio import render_engine_preview_frame  # noqa: E402


def _make_staged_wav(path: Path, duration_sec: float = 12.0, sr: int = 22050) -> Path:
    """合成前轻、中强、尾轻的真实动态音乐信号（含清晰三和弦，确保能测出副歌高峰）。"""
    n = int(round(duration_sec * sr))
    t = np.arange(n, dtype=np.float32) / float(sr)
    # 0~3.5s 轻柔主歌，3.5~9.5s 强副歌，9.5~12s 轻柔尾奏
    env = np.where(t < 3.5, 0.18, np.where(t < 9.5, 0.85, 0.20)).astype(np.float32)
    beat = 0.72 + 0.28 * np.maximum(0.0, np.sin(2.0 * math.pi * 2.0 * t))
    sig = (
        0.50 * np.sin(2.0 * math.pi * 220.0 * t)
        + 0.30 * np.sin(2.0 * math.pi * 329.63 * t)
        + 0.20 * np.sin(2.0 * math.pi * 440.0 * t)
    ) * env * beat
    pcm = np.clip(sig * 28000.0, -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


def test_1_bespoke_song_routing_and_anti_formula_guard() -> None:
    songs = [
        ("座位", "承桓", "末班地铁 分手 空座", "subway_empty_seat", "bittersweet_departure"),
        ("奔腾", "周深", "山海 自由 破晓公路", "seaside_highway_ride", "soaring_journey"),
        ("晴天", "周杰伦", "教室 课桌 窗边 夏天 青春", "classroom_summer_window", "nostalgic_summer"),
        ("失眠夜空", "唱作人", "深夜天台 失眠 城市灯火 流星", "rooftop_city_dawn", "solitary_nocturne"),
        ("雨夜街角", "唱作人", "零点便利店 下雨 斑马线 橘猫", "midnight_convenience_rain", "solitary_nocturne"),
        ("发如雪", "周杰伦", "古风 红梅 青丝 琵琶 江湖", "snow_pavilion", "epic_reunion"),
    ]
    seen_worlds = set()
    for title, artist, mood, exp_world, exp_arc in songs:
        bible = build_song_creative_bible(
            song_title=title,
            artist=artist,
            mood_hint=mood,
            recent_history=[],
        )
        assert bible["ok"] is True
        assert bible["world"] == exp_world, f"{title} 期望世界 {exp_world}，实际 {bible['world']}"
        assert bible["narrative_arc"] == exp_arc, f"{title} 期望结局弧 {exp_arc}，实际 {bible['narrative_arc']}"
        seen_worlds.add(bible["world"])
    assert len(seen_worlds) == 6, f"6 首歌必须映射到 6 个不同世界，实际 {seen_worlds}"

    # 验证四维反重复护栏：当上一期刚用完 subway_empty_seat 时，中性歌曲自动避开撞景
    b_rot = build_song_creative_bible(
        song_title="无名小调",
        artist="独立作者",
        mood_hint="纯音乐",
        recent_history=[{"world": "subway_empty_seat", "director_style": "wong_kar_wai"}],
    )
    assert b_rot["world"] != "subway_empty_seat", "反流水线护栏应避开上期同一世界"
    assert b_rot["world_rotated"] is True
    print("[PASS] test_1_bespoke_song_routing_and_anti_formula_guard")


def test_2_real_audio_energy_phase_bounds() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="v70_audio_"))
    try:
        wav = _make_staged_wav(tmp_dir / "staged.wav", duration_sec=12.0)
        bible = build_song_creative_bible(
            song_title="奔腾",
            artist="周深",
            mood_hint="海岸公路",
            duration_sec=12.0,
            audio_path=str(wav),
            recent_history=[],
        )
        phases = bible["phases"]
        assert phases["source"] == "real_audio_sections", f"期望真实音频段落驱动，实际 {phases}"
        assert 0.15 <= phases["climax_start"] <= 0.55
        assert phases["climax_peak"] > phases["climax_start"]
        assert phases["outro_start"] > phases["climax_peak"]
        print(f"[PASS] test_2_real_audio_energy_phase_bounds (phases={phases})")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_3_webgl2_five_bespoke_worlds_pixel_distinctness() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="v70_worlds_"))
    try:
        new_worlds = [w for w in WORLD_ORDER if w != "snow_pavilion"]
        arrays: Dict[str, np.ndarray] = {}
        for wid in new_worlds:
            png = tmp_dir / f"{wid}.png"
            res = render_engine_preview_frame(
                output_png=png,
                engine="hd2d_pixel_story",
                song_title=BESPOKE_WORLDS[wid]["name"],
                artist="独立作者",
                world=wid,
                frame_idx=1140,
                poster_mode=True,
                duration_sec=60.0,
                artisan_restraint=True,
            )
            assert res["ok"] is True and res["world"] == wid
            assert res["webgl_info"]["worldEngineVersion"] == "7.0"
            assert res["webgl_info"]["world"] == wid
            with Image.open(png) as im:
                assert im.size == (1920, 1080), f"{wid} 分辨率异常：{im.size}"
                arr = np.asarray(im.convert("RGB"), dtype=np.float32)
            mean_lum = float(arr.mean())
            std_lum = float(arr.std())
            assert 12.0 < mean_lum < 235.0, f"{wid} 亮度异常（疑似黑屏或过曝）：mean={mean_lum:.1f}"
            assert std_lum > 18.0, f"{wid} 对比度不足：std={std_lum:.1f}"
            arrays[wid] = arr[::8, ::8, :]  # 下采样加速成对矩阵比较

        # 数学铁证：任意两套世界之间的像素平均绝对差（MAD）必须显著 > 20（绝非换色换皮！）
        min_mad = 999.0
        for i in range(len(new_worlds)):
            for j in range(i + 1, len(new_worlds)):
                wa, wb = new_worlds[i], new_worlds[j]
                mad = float(np.mean(np.abs(arrays[wa] - arrays[wb])))
                min_mad = min(min_mad, mad)
                assert mad > 20.0, f"{wa} 与 {wb} 画面差异过小（MAD={mad:.2f}），疑似流水线雷同！"
        print(f"[PASS] test_3_webgl2_five_bespoke_worlds_pixel_distinctness (5 worlds, min_MAD={min_mad:.2f})")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_4_custom_scene_js_hot_plugin_renders_unique_pixels() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="v70_custom_"))
    try:
        custom_js = tmp_dir / "my_unique_song_scene.js"
        custom_js.write_text(
            """
export const SCENE_META = { name: "neon_magenta_emerald_test", version: "1.0" };
export function renderCustomScene(ctx, t, duration, audio, state, cam, glowAnchors, posterMode, script) {
  // 上半屏高饱和翠绿，下半屏高饱和品红——数学可验证唯一单曲热插拔渲染！
  ctx.fillStyle = "#10b981";
  ctx.fillRect(0, 0, 360, 320);
  ctx.fillStyle = "#ec4899";
  ctx.fillRect(0, 320, 360, 320);
  ctx.fillStyle = "#fde047";
  ctx.fillRect(140, 280, 80, 80);
}
""",
            encoding="utf-8",
        )
        png = tmp_dir / "custom_out.png"
        res = render_engine_preview_frame(
            output_png=png,
            engine="hd2d_pixel_story",
            song_title="单曲热插拔测试",
            artist="独立作者",
            frame_idx=30,
            poster_mode=True,
            duration_sec=10.0,
            director_style="shinkai_makoto",
            custom_scene_js=custom_js,
        )
        assert res["ok"] is True
        assert res["has_custom_scene"] is True
        assert res["webgl_info"]["hasCustomScene"] is True
        with Image.open(png) as im:
            arr = np.asarray(im.convert("RGB"), dtype=np.float32)
        h_img, w_img = arr.shape[:2]
        top_rgb = arr[int(h_img * 0.14):int(h_img * 0.30), int(w_img * 0.35):int(w_img * 0.65)].mean(axis=(0, 1))
        bot_rgb = arr[int(h_img * 0.72):int(h_img * 0.88), int(w_img * 0.35):int(w_img * 0.65)].mean(axis=(0, 1))
        # 上半区绿色通道必须显著高于红色通道；下半区红色通道必须显著高于绿色通道
        assert top_rgb[1] > top_rgb[0] + 40.0, f"自定义翠绿上半区未生效：{top_rgb}"
        assert bot_rgb[0] > bot_rgb[1] + 40.0, f"自定义品红下半区未生效：{bot_rgb}"
        print(f"[PASS] test_4_custom_scene_js_hot_plugin_renders_unique_pixels (top={top_rgb.round(1)}, bot={bot_rgb.round(1)})")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_5_humanizer_copy_for_all_six_worlds() -> None:
    titles: List[str] = []
    for wid in WORLD_ORDER:
        crafted = craft_human_douyin_copy(
            song_title="测试情歌",
            artist="独立歌手",
            theme=wid,
            persona="late_night_diary",
            seed=42,
        )
        assert crafted["ok"] is True
        score = crafted["audit"]["human_score"]
        assert score >= 95, f"{wid} 文案真人度不足：{score} ({crafted})"
        titles.append(crafted["title"])
    assert len(set(titles)) == len(WORLD_ORDER), f"6 大世界文案标题不应重复：{titles}"
    print("[PASS] test_5_humanizer_copy_for_all_six_worlds")


def test_6_cli_song_bible_and_end_to_end_bespoke_mp4() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="v70_cli_"))
    try:
        # 1) CLI song-bible
        p1 = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "autopilot_cli.py"),
                "song-bible",
                "--song-title",
                "座位",
                "--artist",
                "承桓",
                "--mood-hint",
                "末班地铁 分手 空座位",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert p1.returncode == 0, f"song-bible CLI 失败：{p1.stderr}"
        bible = json.loads(p1.stdout)
        assert bible["ok"] is True and bible["world"] == "subway_empty_seat"

        # 2) CLI vibe-cinema --world 端到端产出 2 秒 1080×1920 有声 MP4
        wav = _make_staged_wav(tmp_dir / "bgm.wav", duration_sec=3.0)
        out_dir = tmp_dir / "mv_out"
        p2 = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "autopilot_cli.py"),
                "vibe-cinema",
                "--song-title",
                "座位",
                "--artist",
                "承桓",
                "--audio",
                str(wav),
                "--world",
                "subway_empty_seat",
                "--narrative-arc",
                "bittersweet_departure",
                "--duration",
                "2.0",
                "--output-dir",
                str(out_dir),
                "--no-import",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert p2.returncode == 0, f"vibe-cinema CLI 失败：{p2.stderr}"
        res = json.loads(p2.stdout)
        assert res["ok"] is True
        rnd = res["render"]
        assert rnd["world"] == "subway_empty_seat"
        assert rnd["narrative_arc"] == "bittersweet_departure"
        mp4 = Path(rnd["video_path"])
        poster = Path(rnd["poster_clean_path"])
        assert mp4.is_file() and poster.is_file()
        probe = inspect_video(str(mp4))
        assert probe["width"] == 1920 and probe["height"] == 1080
        assert probe["pix_fmt"] == "yuv420p"
        assert probe["has_valid_audio"] is True
        print(f"[PASS] test_6_cli_song_bible_and_end_to_end_bespoke_mp4 ({mp4.stat().st_size // 1024} KiB, yuv420p)")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    test_1_bespoke_song_routing_and_anti_formula_guard()
    test_2_real_audio_energy_phase_bounds()
    test_3_webgl2_five_bespoke_worlds_pixel_distinctness()
    test_4_custom_scene_js_hot_plugin_renders_unique_pixels()
    test_5_humanizer_copy_for_all_six_worlds()
    test_6_cli_song_bible_and_end_to_end_bespoke_mp4()
    print("\nALL 6 BESPOKE WORLDS v7.0 BEHAVIOR TESTS PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
