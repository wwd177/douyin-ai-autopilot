#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Studio v8.0「GitHub 开源标杆全栈进化」端到端真机行为验收测试 (test_studio_v80.py)

验收 5 大核心进化：
1. 真实音乐功能结构分割 (Foote SSM + Chroma) 与 LRC/纯文本歌词按人声区间自动对齐；
2. 音乐先导多景别导演总谱 (director_score.json) 合同门禁校验 + Character Bank 跨镜服装锁定；
3. 同一首歌内多景别真实切镜（建立远景 -> 微距车票特写 -> 副歌高潮 -> 雨窗情绪特写），像素 MAD 铁证；
4. GPU 4×4 Bayer 有序像素抖动着色器真实生效（对比 bayer=0.0 vs bayer=0.45 细腻颗粒感）；
5. 单曲作品集插件库 (songs/<slug>/) 持久化 + CLI analyze-structure / director-score / songs-list 全通；
6. 桌面工作台 /api/songs、/api/director-score、/api/presets 8 套特写注册与多特写真机渲染验证。
"""

import json
import math
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
import wave
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
DESKTOP_DIR = PROJECT_ROOT / "desktop_app"
for p in (SCRIPTS_DIR, DESKTOP_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from director_score_engine import (  # noqa: E402
    LYRIC_CLOSEUP_CATALOG,
    build_director_score,
    list_song_portfolios,
    save_song_portfolio,
    validate_director_score,
)
from music_structure_analyzer import (  # noqa: E402
    align_lyrics_to_structure,
    analyze_music_structure,
)
from song_director_bible import build_song_creative_bible  # noqa: E402
from vibe_cinema_studio import render_engine_preview_frame  # noqa: E402


def _make_multistage_song_wav(path: Path, sr: int = 22050) -> Path:
    """合成 18s 清晰多结构音乐：0~4s 轻前奏 -> 4~9s 主歌 -> 9~15s 强和声副歌 -> 15~18s 轻尾奏。"""
    dur = 18.0
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / float(sr)
    sig = np.zeros(n, dtype=np.float32)

    m_intro = t < 4.0
    m_verse = (t >= 4.0) & (t < 9.0)
    m_chorus = (t >= 9.0) & (t < 15.0)
    m_outro = t >= 15.0

    # 不同段落使用不同和声根音 + 不同织体能量，测试 SSM 棋盘核结构识别能力
    sig[m_intro] = 0.14 * np.sin(2 * math.pi * 220.0 * t[m_intro])
    sig[m_verse] = (
        0.34 * np.sin(2 * math.pi * 261.63 * t[m_verse])
        + 0.22 * np.sin(2 * math.pi * 392.0 * t[m_verse])
    )
    beat = 0.72 + 0.28 * np.maximum(0.0, np.sin(2 * math.pi * 2.0 * t[m_chorus]))
    sig[m_chorus] = (
        0.55 * np.sin(2 * math.pi * 329.63 * t[m_chorus])
        + 0.42 * np.sin(2 * math.pi * 440.0 * t[m_chorus])
        + 0.30 * np.sin(2 * math.pi * 659.25 * t[m_chorus])
        + 0.28 * np.sin(2 * math.pi * 110.0 * t[m_chorus])
    ) * beat
    sig[m_outro] = 0.15 * np.sin(2 * math.pi * 220.0 * t[m_outro]) * np.linspace(1.0, 0.2, int(np.sum(m_outro)))

    pcm = np.clip(sig * 26000.0, -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


def test_1_foote_ssm_music_structure_and_lyrics_alignment() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="v80_struct_"))
    try:
        wav = _make_multistage_song_wav(tmp_dir / "song.wav")
        struct = analyze_music_structure(str(wav), duration_sec=18.0)
        assert struct["ok"] is True
        assert struct["analyzer"] == "foote_ssm_chroma_v80"
        segs = struct["segments"]
        labels = [s["label"] for s in segs]
        assert "chorus" in labels, f"应识别出副歌段落：{labels}"
        cw = struct["climax_window"]
        assert 6.5 <= cw["start_sec"] <= 13.5, f"副歌高潮窗口偏移异常：{cw}"

        # LRC 对齐测试
        lrc_res = align_lyrics_to_structure(
            "[00:04.20]第一句主歌\n[00:09.10]副歌高潮来了\n[00:15.20]尾声晚安",
            audio_path=str(wav),
            duration_sec=18.0,
            structure=struct,
        )
        assert lrc_res["mode"] == "lrc_parsed" and lrc_res["count"] == 3

        # 纯文本自动按人声结构排布测试（应跳过纯器乐前奏）
        plain_res = align_lyrics_to_structure(
            "第一句缓缓响起\n第二句情绪推进\n第三句副歌爆发\n第四句慢慢安静",
            audio_path=str(wav),
            duration_sec=18.0,
            structure=struct,
        )
        assert plain_res["mode"] == "vocal_structure_aligned" and plain_res["count"] == 4
        assert plain_res["lyrics"][0]["start"] >= 1.2, "纯文本歌词不应在 0s 纯器乐前奏提前弹出"
        print(f"[PASS] test_1_foote_ssm_music_structure_and_lyrics_alignment (labels={labels}, climax={cw})")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_2_director_score_contract_and_character_bank() -> None:
    sc_subway = build_director_score(
        song_title="座位",
        artist="承桓",
        world="subway_empty_seat",
        narrative_arc="bittersweet_departure",
        mood_hint="末班地铁 车票 下雨车窗 告别",
        duration_sec=60.0,
    )
    assert sc_subway["validation"]["ok"] is True, f"总谱门禁未过：{sc_subway['validation']}"
    assert sc_subway["shot_count"] >= 5
    assert sc_subway["character_bank"]["lead"]["scarf"].startswith("#")

    sc_summer = build_director_score(
        song_title="晴天",
        artist="周杰伦",
        world="classroom_summer_window",
        narrative_arc="nostalgic_summer",
        mood_hint="教室 磁带 纸飞机 青春 夏天",
        duration_sec=60.0,
    )
    assert sc_summer["validation"]["ok"] is True
    assert sc_subway["selected_closeups"]["primary"] != sc_summer["selected_closeups"]["primary"], (
        "两首不同曲风的专属微距特写应当不同"
    )

    # 反向合同门禁测试：故意制造连续重复景别应被 validate_director_score 拦截为 FAIL
    broken = dict(sc_subway)
    broken["shots"] = [dict(sc_subway["shots"][0]), dict(sc_subway["shots"][0])]
    bad_val = validate_director_score(broken)
    assert bad_val["ok"] is False and bad_val["verdict"] == "FAIL"
    print(
        f"[PASS] test_2_director_score_contract_and_character_bank "
        f"(subway_cu={sc_subway['selected_closeups']['primary']}, summer_cu={sc_summer['selected_closeups']['primary']})"
    )


def test_3_webgl2_single_song_multishot_real_cut_distinctness() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="v80_multishot_"))
    try:
        bible = build_song_creative_bible(
            song_title="座位",
            artist="承桓",
            mood_hint="末班地铁 空座位 车票 下雨车窗",
            duration_sec=60.0,
            recent_history=[],
            bayer_dither=0.24,
            enable_multishot=True,
        )
        shots = bible["director_score"]["shots"]
        # 选出 1 个远景世界镜头 + 1 个主微距特写 + 1 个次微距特写
        world_shot = next(s for s in shots if s["render_mode"] == "world")
        cu_shots = [s for s in shots if s["render_mode"] == "closeup"]
        assert len(cu_shots) >= 1, "60s 歌曲应至少包含微距特写镜头"

        picked = [world_shot, cu_shots[0]]
        if len(cu_shots) >= 2:
            picked.append(cu_shots[1])

        arrs = []
        for idx, sh in enumerate(picked):
            mid_t = (sh["start_sec"] + sh["end_sec"]) * 0.5
            png = tmp_dir / f"shot_{idx}.png"
            res = render_engine_preview_frame(
                output_png=png,
                engine="hd2d_pixel_story",
                song_title="座位",
                artist="承桓",
                frame_idx=int(round(mid_t * 30)),
                poster_mode=False,
                duration_sec=60.0,
                story_script=bible["story_script"],
                bayer_dither=0.24,
            )
            assert res["ok"] is True
            assert res["webgl_info"]["studioVersion"] == "8.0"
            assert res["webgl_info"]["multishotCount"] == len(shots)
            with Image.open(png) as im:
                assert im.size == (1920, 1080)
                arrs.append(np.asarray(im.convert("RGB"), dtype=np.float32)[::8, ::8, :])

        # 同一首歌内「世界景别」vs「微距特写」像素平均绝对差必须显著 > 20.0
        mad_world_cu = float(np.mean(np.abs(arrs[0] - arrs[1])))
        assert mad_world_cu > 20.0, f"同歌多景别切镜差异过小（MAD={mad_world_cu:.2f}）"
        print(f"[PASS] test_3_webgl2_single_song_multishot_real_cut_distinctness (world_vs_closeup_MAD={mad_world_cu:.2f})")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_4_webgl2_bayer_ordered_dithering_real_shader_effect() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="v80_bayer_"))
    try:
        png_off = tmp_dir / "bayer_0.png"
        png_on = tmp_dir / "bayer_on.png"
        r0 = render_engine_preview_frame(
            output_png=png_off,
            engine="hd2d_pixel_story",
            song_title="晴天",
            artist="周杰伦",
            world="classroom_summer_window",
            frame_idx=400,
            poster_mode=True,
            duration_sec=60.0,
            bayer_dither=0.0,
        )
        r1 = render_engine_preview_frame(
            output_png=png_on,
            engine="hd2d_pixel_story",
            song_title="晴天",
            artist="周杰伦",
            world="classroom_summer_window",
            frame_idx=400,
            poster_mode=True,
            duration_sec=60.0,
            bayer_dither=0.45,
        )
        assert r0["webgl_info"]["bayerDither"] == 0.0
        assert abs(r1["webgl_info"]["bayerDither"] - 0.45) < 0.01
        with Image.open(png_off) as i0, Image.open(png_on) as i1:
            a0 = np.asarray(i0.convert("RGB"), dtype=np.float32)
            a1 = np.asarray(i1.convert("RGB"), dtype=np.float32)
        mad = float(np.mean(np.abs(a0 - a1)))
        assert 0.25 < mad < 16.0, f"Bayer 像素抖动效果异常（期望细腻颗粒微差，实际 MAD={mad:.3f}）"
        print(f"[PASS] test_4_webgl2_bayer_ordered_dithering_real_shader_effect (MAD={mad:.3f})")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_5_song_portfolio_persistence_and_cli_subcommands() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="v80_port_"))
    try:
        score = build_director_score(
            song_title="海风纸飞机",
            artist="独立作者",
            world="seaside_highway_ride",
            narrative_arc="soaring_journey",
            duration_sec=60.0,
        )
        saved = save_song_portfolio(
            song_title="海风纸飞机",
            artist="独立作者",
            director_score=score,
            portfolio_root=tmp_dir,
        )
        assert saved["ok"] is True
        assert Path(saved["director_score_path"]).is_file()
        assert Path(saved["character_bank_path"]).is_file()
        assert Path(saved["manifest_path"]).is_file()

        listed = list_song_portfolios(portfolio_root=tmp_dir)
        assert listed["count"] == 1 and listed["songs"][0]["world"] == "seaside_highway_ride"

        # 实弹校验 CLI analyze-structure / director-score / songs-list
        p1 = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "autopilot_cli.py"), "analyze-structure", "--duration", "45"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        assert p1.returncode == 0 and json.loads(p1.stdout)["ok"] is True

        p2 = subprocess.run(
            [
                sys.executable, str(SCRIPTS_DIR / "autopilot_cli.py"), "director-score",
                "--song-title", "星夜摩天轮", "--mood-hint", "摩天轮 深夜天台", "--duration", "60",
            ],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        assert p2.returncode == 0
        ds_out = json.loads(p2.stdout)
        assert ds_out["ok"] is True and ds_out["director_score"]["validation"]["verdict"] == "PASS"

        p3 = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "autopilot_cli.py"), "songs-list"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        assert p3.returncode == 0 and json.loads(p3.stdout)["ok"] is True
        print("[PASS] test_5_song_portfolio_persistence_and_cli_subcommands")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_6_desktop_server_v80_routes_and_extra_closeups_render() -> None:
    import server as desk_server

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), desk_server.InspectorRequestHandler)
    port = httpd.server_port
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    th.start()
    tmp_dir = Path(tempfile.mkdtemp(prefix="v80_desk_"))
    try:
        # 1) GET /api/presets 含全部 8 套微距特写
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/presets", timeout=10) as resp:
            presets = json.loads(resp.read().decode("utf-8"))
        assert len(presets.get("lyric_closeups") or {}) == len(LYRIC_CLOSEUP_CATALOG) == 8

        # 2) GET /api/songs
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/songs", timeout=10) as resp:
            songs_res = json.loads(resp.read().decode("utf-8"))
        assert songs_res["ok"] is True

        # 3) POST /api/director-score
        payload = json.dumps({"song_title": "民谣吉他", "mood_hint": "吉他 弹唱 咖啡 深夜", "duration_sec": 60}).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/director-score",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            ds = json.loads(resp.read().decode("utf-8"))
        assert ds["ok"] is True and ds["director_score"]["validation"]["ok"] is True

        # 4) 补测吉他琴弦 & 热咖啡 2 套特写零报错非黑屏渲染
        for cid in ("closeup_guitar_strings", "closeup_coffee_steam"):
            b = build_song_creative_bible(song_title="吉他与咖啡", mood_hint="天台", preferred_world="rooftop_city_dawn", recent_history=[])
            sc = b["story_script"]
            sc["directorScore"]["shots"] = [{
                "shot_index": 1, "section_label": "pre_chorus", "shot_type": "prop_closeup",
                "render_mode": "closeup", "closeup_id": cid,
                "start_sec": 0.0, "end_sec": 60.0, "start_ratio": 0.0, "end_ratio": 1.0,
                "zoom_from": 1.02, "zoom_to": 1.06, "pan_x": 0.0, "pan_y": 0.0, "transition_in": "fade_in",
            }]
            png = tmp_dir / f"{cid}.png"
            r = render_engine_preview_frame(
                output_png=png, engine="hd2d_pixel_story", song_title="吉他与咖啡",
                world="rooftop_city_dawn", frame_idx=300, poster_mode=False, story_script=sc,
            )
            assert r["ok"] is True
            with Image.open(png) as im:
                arr = np.asarray(im.convert("RGB"), dtype=np.float32)
            assert 12.0 < float(arr.mean()) < 235.0 and float(arr.std()) > 16.0
        print("[PASS] test_6_desktop_server_v80_routes_and_extra_closeups_render")
    finally:
        httpd.shutdown()
        httpd.server_close()
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    test_1_foote_ssm_music_structure_and_lyrics_alignment()
    test_2_director_score_contract_and_character_bank()
    test_3_webgl2_single_song_multishot_real_cut_distinctness()
    test_4_webgl2_bayer_ordered_dithering_real_shader_effect()
    test_5_song_portfolio_persistence_and_cli_subcommands()
    test_6_desktop_server_v80_routes_and_extra_closeups_render()
    print("\nALL 6 STUDIO v8.0 GITHUB-INSPIRED BEHAVIOR TESTS PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
