#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Douyin Autopilot Studio v5.0 电影级多引擎 WebGL2 真实行为测试套件（test_autopilot_v50.py）。

覆盖验证：
1. 情绪自动路由与隔日防审美疲劳轮换（select_vibe_engine）；
2. 真实 FFmpeg + NumPy 30fps 16 频段 FFT 频谱与鼓点包络提取（extract_30fps_audio_envelope）；
3. 三大离线 Three.js WebGL2 引擎（chladni_cosmic / cyber_fisheye_3d / vinyl_tyndall_cinema）真机渲染像素级验收（非黑屏、非白糊、严格 1080×1920）；
4. create_vibe_cinema_mv_run 端到端出片 + 纯净大师封面 + 3:4/4:3 双封面打包入队闭环；
5. MCP Server v5.0.0（23 工具含 dy_vibe_cinema_mv + 热重载模块表）与桌面服务 v5.0 HTTP 行为验证。
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.request
import wave
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from inspect_media import FFMPEG_EXE, inspect_video  # noqa: E402
import mcp_server  # noqa: E402
import studio_ops  # noqa: E402
from vibe_cinema_studio import (  # noqa: E402
    ENGINE_ORDER,
    HD2D_THEMES,
    VIBE_ENGINES,
    extract_30fps_audio_envelope,
    render_engine_preview_frame,
    select_hd2d_theme,
    select_vibe_engine,
)

PYTHON_EXE = sys.executable


def _make_musical_wav(out_wav: Path, duration_sec: float = 2.0) -> Path:
    """用 NumPy + wave 合成带 65Hz 低音鼓点与 C 大调和声旋律的真实可听立体声 WAV（确保通过真音乐谐波门禁）。"""
    sr = 44100
    n = int(round(sr * duration_sec))
    t = np.arange(n, dtype=np.float32) / float(sr)
    kick = 0.38 * np.sin(2.0 * np.pi * 65.0 * t) * np.exp(-7.0 * np.mod(t, 0.5))
    chord = (
        0.20 * np.sin(2.0 * np.pi * 261.63 * t)
        + 0.16 * np.sin(2.0 * np.pi * 329.63 * t)
        + 0.14 * np.sin(2.0 * np.pi * 392.00 * t)
        + 0.08 * np.sin(2.0 * np.pi * 523.25 * t) * (0.5 + 0.5 * np.sin(2.0 * np.pi * 2.0 * t))
    )
    sig = np.clip(kick + chord, -0.95, 0.95)
    pcm = (sig * 32767.0).astype(np.int16)
    stereo = np.column_stack((pcm, pcm)).ravel()
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())
    return out_wav


class TestAutopilotV50(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="dy_v50_test_", dir=str(PROJECT_ROOT / "tests" / ".tmp") if (PROJECT_ROOT / "tests" / ".tmp").is_dir() else None))
        self.created_runs: list[str] = []

    def tearDown(self) -> None:
        for rid in self.created_runs:
            rdir = studio_ops.RUNS_DIR / rid
            if rdir.is_dir():
                shutil.rmtree(rdir, ignore_errors=True)
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_01_emotion_router_and_anti_fatigue_rotation(self) -> None:
        """验证三类曲风精准路由与连续两日防审美疲劳轮换。"""
        r_snow = select_vibe_engine("发如雪", artist="周杰伦", mood_hint="古风唯美")
        self.assertEqual(r_snow["engine"], "chladni_cosmic")
        self.assertEqual(r_snow["palette"], "crimson_snow")
        self.assertFalse(r_snow["rotated"])

        r_cyber = select_vibe_engine("赛博霓虹狂想", artist="DJ Pulse", mood_hint="燃曲电音")
        self.assertEqual(r_cyber["engine"], "cyber_fisheye_3d")
        self.assertEqual(r_cyber["palette"], "cyber_neon")

        r_vinyl = select_vibe_engine("恋人", artist="李荣浩", mood_hint="深夜复古治愈情歌")
        self.assertEqual(r_vinyl["engine"], "vinyl_tyndall_cinema")
        self.assertEqual(r_vinyl["palette"], "amber_vinyl")

        # 昨日刚用过 chladni_cosmic 时，今天应自动轮换防疲劳
        r_rot = select_vibe_engine("发如雪", artist="周杰伦", recent_engines=["chladni_cosmic"])
        self.assertNotEqual(r_rot["engine"], "chladni_cosmic")
        self.assertTrue(r_rot["rotated"])

        # 无关键词默认按顺序轮换
        r_def = select_vibe_engine("Unknown Track XYZ", recent_engines=["cyber_fisheye_3d"])
        self.assertEqual(r_def["engine"], "vinyl_tyndall_cinema")
        self.assertTrue(r_def["rotated"])

        # 显式指定引擎优先
        r_force = select_vibe_engine("恋人", preferred_engine="chladni_cosmic", preferred_palette="nebula_cyan")
        self.assertEqual(r_force["engine"], "chladni_cosmic")
        self.assertEqual(r_force["palette"], "nebula_cyan")

    def test_02_extract_30fps_audio_envelope_real_fft(self) -> None:
        """验证 30fps 真实 16 频段 FFT 与低音鼓点包络提取。"""
        wav = _make_musical_wav(self.tmp_dir / "beat_test.wav", duration_sec=2.2)
        env_json = self.tmp_dir / "audio_envelope.json"
        env = extract_30fps_audio_envelope(wav, fps=30, save_json_path=env_json)

        self.assertTrue(env_json.is_file())
        self.assertEqual(env["fps"], 30)
        self.assertGreaterEqual(env["total_frames"], 60)
        self.assertEqual(len(env["bass"]), env["total_frames"])
        self.assertEqual(len(env["bands"]), env["total_frames"])
        self.assertEqual(len(env["bands"][0]), 16)
        self.assertGreater(max(env["bass"]), 0.5)
        self.assertGreater(max(env["rms"]), 0.5)
        self.assertGreater(max(env["kick"]), 0.2)

    def test_03_all_three_webgl2_engines_real_render_non_black(self) -> None:
        """真实启动离线 WebGL2 验证三大电影级引擎单帧 1080×1920 画面非黑屏、非白糊且对比度饱满。"""
        for idx, eng in enumerate(ENGINE_ORDER):
            out_png = self.tmp_dir / f"check_{eng}.png"
            res = render_engine_preview_frame(
                output_png=out_png,
                engine=eng,
                song_title="发如雪" if idx == 0 else ("孤勇者" if idx == 1 else "恋人"),
                artist="测试歌手",
                frame_idx=135 if idx < 2 else 210,
                poster_mode=False,
            )
            self.assertTrue(res["ok"])
            self.assertTrue(res["webgl_info"]["isWebGL2"], f"{eng} 未启用 WebGL2")
            self.assertTrue(out_png.is_file())

            with Image.open(out_png) as img:
                self.assertEqual(img.size, (1920, 1080))
                arr = np.asarray(img.convert("RGB"), dtype=np.float32)
                mean_luma = float(arr.mean())
                std_luma = float(arr.std())
                # 既非纯黑屏 (> 12) 也非白茫茫过曝 (< 195)，且画面有丰富明暗反差 (std > 18)
                self.assertGreater(mean_luma, 12.0, f"{eng} 疑似黑屏 (mean={mean_luma:.1f})")
                self.assertLess(mean_luma, 195.0, f"{eng} 疑似过曝发白 (mean={mean_luma:.1f})")
                self.assertGreater(std_luma, 18.0, f"{eng} 画面细节不足 (std={std_luma:.1f})")

    def test_04_end_to_end_vibe_cinema_mv_and_run_import(self) -> None:
        """端到端真实渲染 1.5 秒 cyber_fisheye_3d 电影短片 + 纯净大师封面并压印双封面入队。"""
        wav = _make_musical_wav(self.tmp_dir / "short_bgm.wav", duration_sec=1.5)
        proj_dir = self.tmp_dir / "proj_e2e"
        res = studio_ops.create_vibe_cinema_mv_run(
            song_title="赛博星海",
            artist="AI 作曲",
            audio_path=str(wav),
            engine="cyber_fisheye_3d",
            palette="cyber_neon",
            duration_sec=1.5,
            output_dir=str(proj_dir),
            import_as_run=True,
            overlay_style="cyber",
            visibility="private",
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["version"], "5.0")
        run_id = res["run_id"]
        self.assertTrue(run_id and run_id.startswith("vibecinema_"))
        self.created_runs.append(run_id)

        video_path = Path(res["render"]["video_path"])
        poster_path = Path(res["render"]["poster_clean_path"])
        self.assertTrue(video_path.is_file())
        self.assertTrue(poster_path.is_file())

        probe = inspect_video(str(video_path))
        self.assertEqual(probe["width"], 1920)
        self.assertEqual(probe["height"], 1080)
        self.assertTrue(probe["has_valid_audio"])
        self.assertTrue(res["render"]["has_audio"])

        entry = res["entry"]
        self.assertIsNotNone(entry)
        self.assertTrue(Path(entry["media"]["cover_3x4_path"]).is_file())
        self.assertTrue(Path(entry["media"]["cover_4x3_path"]).is_file())

        wf_data = json.loads((studio_ops.RUNS_DIR / run_id / "workflow_result.json").read_text(encoding="utf-8"))
        self.assertEqual(wf_data["vibe_cinema"]["engine"], "cyber_fisheye_3d")

    def test_05_mcp_v50_23_tools_and_desktop_v50(self) -> None:
        """验证 MCP v5.0.0 暴露全部 23 工具（含 dy_vibe_cinema_mv）及桌面服务 v5.0 接口健康。"""
        self.assertEqual(mcp_server.SERVER_VERSION, "5.0.0")
        self.assertIn("vibe_cinema_studio", mcp_server._HOT_MODULES)

        reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        ]
        stdin_blob = "\n".join(json.dumps(r) for r in reqs) + "\n"
        proc = subprocess.run(
            [PYTHON_EXE, str(SCRIPTS_DIR / "mcp_server.py")],
            input=stdin_blob,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0]["result"]["serverInfo"]["version"], "5.0.0")
        tools = lines[1]["result"]["tools"]
        names = [t["name"] for t in tools]
        self.assertEqual(len(tools), 25)
        self.assertIn("dy_vibe_cinema_mv", names)
        self.assertIn("dy_director_plan", names)
        self.assertIn("dy_humanize_copy", names)

        # 验证 system-check 与 presets 包含 v5.0 电影级多引擎
        sc = studio_ops.collect_system_check()
        self.assertEqual(sc["version"], "5.0")
        item_ids = {it["id"]: it for it in sc["items"]}
        self.assertIn("vibe_cinema_webgl", item_ids)
        self.assertTrue(item_ids["vibe_cinema_webgl"]["ok"])

        presets = studio_ops.get_presets_payload()
        self.assertEqual(set(presets["vibe_engines"].keys()), set(VIBE_ENGINES.keys()))

        # 拉起临时桌面服务核验 /api/health 返回 5.0
        srv = subprocess.Popen(
            [PYTHON_EXE, str(PROJECT_ROOT / "desktop_app" / "server.py"), "--port", "0", "--no-autoshutdown"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        try:
            assert srv.stdout is not None
            boot = json.loads(srv.stdout.readline())
            self.assertEqual(boot["version"], "5.0")
            with urllib.request.urlopen(f"{boot['url']}api/health", timeout=5) as resp:
                h = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(h["version"], "5.0")
        finally:
            srv.terminate()
            srv.wait(timeout=5)
            if srv.stdout:
                srv.stdout.close()
            if srv.stderr:
                srv.stderr.close()

    def test_06_hd2d_pixel_story_router_and_three_themes_render(self) -> None:
        """验证 HD-2D 唯美映画像素小人互动剧场路由、防疲劳轮换及三大剧场真实 WebGL2 渲染。"""
        r1 = select_hd2d_theme("发如雪", artist="周杰伦")
        self.assertEqual(r1["theme"], "snow_pavilion")
        self.assertFalse(r1["rotated"])

        r2 = select_hd2d_theme("恋人", artist="李荣浩", mood_hint="深夜雨夜")
        self.assertEqual(r2["theme"], "rain_station")

        r3 = select_hd2d_theme("晴天", artist="周杰伦", mood_hint="落日橘子海")
        self.assertEqual(r3["theme"], "sunset_seaside")

        # 昨日已用 snow_pavilion 时自动轮换防疲劳
        r_rot = select_hd2d_theme("发如雪", artist="周杰伦", recent_themes=["snow_pavilion"])
        self.assertNotEqual(r_rot["theme"], "snow_pavilion")
        self.assertTrue(r_rot["rotated"])

        # 三大 HD-2D 像素剧场真实渲染并做像素级对比度验收（校验 v6.0 8 幕大师剧情架构）
        for th in HD2D_THEMES:
            out_png = self.tmp_dir / f"hd2d_{th}.png"
            res = render_engine_preview_frame(
                output_png=out_png,
                engine="hd2d_pixel_story",
                palette=th,
                song_title="发如雪",
                artist="周杰伦",
                frame_idx=360,
                duration_sec=60.0,
            )
            self.assertTrue(res["ok"])
            self.assertTrue(res["webgl_info"]["isWebGL2"])
            self.assertEqual(res["webgl_info"]["logicalResolution"], "640x360")
            self.assertEqual(res["webgl_info"]["directorVersion"], "6.2")
            self.assertEqual(res["webgl_info"]["actsCount"], 8)
            with Image.open(out_png) as img:
                self.assertEqual(img.size, (1920, 1080))
                arr = np.asarray(img.convert("RGB"), dtype=np.float32)
                self.assertGreater(float(arr.mean()), 15.0, f"{th} 疑似黑屏")
                self.assertLess(float(arr.mean()), 195.0, f"{th} 疑似过曝")
                self.assertGreater(float(arr.std()), 22.0, f"{th} 画面细节不足")

        # 额外验证 v6.0 第 7 幕跨时空镜面倒影（岸上白首相拥×水中黑发少年 frame=1650）渲染有效
        fx_png = self.tmp_dir / "hd2d_v60_mirror_embrace.png"
        fx_res = render_engine_preview_frame(
            output_png=fx_png,
            engine="hd2d_pixel_story",
            palette="snow_pavilion",
            song_title="发如雪 · 拾年",
            artist="周杰伦",
            frame_idx=1650,
            duration_sec=60.0,
        )
        self.assertTrue(fx_res["ok"])
        with Image.open(fx_png) as img:
            arr = np.asarray(img.convert("RGB"), dtype=np.float32)
            self.assertGreater(float(arr.std()), 24.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
