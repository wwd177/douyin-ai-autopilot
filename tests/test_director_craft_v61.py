#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Douyin Autopilot Studio v6.1 大师级导演运镜 · 转场 · 剪辑 Skill 全栈真实行为测试套件。

覆盖真机行为验证：
1. 全局技能 cinematic-director-craft 就绪 & 6 大电影大师路由与防疲劳轮换；
2. 三频段（Kick / Snare / HiHat）真实节拍网格拟合与 R4 大 Slam 硬护栏（≤3 处且间隔 ≥16 拍）；
3. fast_edit_cli 真实渲染 12 种非线性电影运镜 + 逐切点异构转场 + 电影调色 + 宽银幕黑边 + 王家卫抽帧拖影；
4. fast_edit_cli 真实音频自动闪避（Audio Ducking / sidechaincompress）端到端出片；
5. WebGL2 HD-2D 像素电影引擎真实对比渲染 新海诚 / 王家卫 / 希区柯克 3 大风格并做像素级真实差异断言；
6. 原生 MCP `dy_director_plan` 子进程 JSON-RPC、`autopilot_cli.py director-plan`、`doctor` 与 `sidecar.json` 校验。
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import director_craft  # noqa: E402
import fast_edit_cli  # noqa: E402
from inspect_media import FFMPEG_EXE, inspect_video  # noqa: E402
import studio_ops  # noqa: E402
from vibe_cinema_studio import render_engine_preview_frame  # noqa: E402

PYTHON_EXE = sys.executable


def _make_120bpm_drum_wav(out_wav: Path, duration_sec: float = 36.0, bpm: float = 120.0) -> Path:
    """合成带 70Hz Kick、250Hz+1800Hz Snare 与 8kHz HiHat 的真实多频段节拍立体声 WAV。"""
    sr = 44100
    n = int(round(sr * duration_sec))
    t = np.arange(n, dtype=np.float32) / float(sr)
    beat_int = 60.0 / float(bpm)
    beat_idx = np.floor(t / beat_int).astype(np.int32)
    phase = np.mod(t, beat_int)

    # Kick 每拍击打，在 3 个特定强拍叠加额外 2.2x 峰值验证 R4 精准捕获
    kick_amp = np.where((beat_idx == 12) | (beat_idx == 36) | (beat_idx == 60), 0.72, 0.30)
    kick = kick_amp * np.sin(2.0 * np.pi * 70.0 * t) * np.exp(-16.0 * phase)

    # Snare 落在偶数反拍
    snare_gate = ((beat_idx % 2) == 1).astype(np.float32)
    snare = snare_gate * (
        0.18 * np.sin(2.0 * np.pi * 260.0 * t) + 0.14 * np.sin(2.0 * np.pi * 1850.0 * t)
    ) * np.exp(-22.0 * phase)

    # HiHat 半拍律动 + 和声底保证真音乐性
    half_phase = np.mod(t, beat_int * 0.5)
    hihat = 0.06 * np.sin(2.0 * np.pi * 8400.0 * t) * np.exp(-45.0 * half_phase)
    chord = (
        0.12 * np.sin(2.0 * np.pi * 261.63 * t)
        + 0.10 * np.sin(2.0 * np.pi * 329.63 * t)
        + 0.08 * np.sin(2.0 * np.pi * 392.00 * t)
    )
    sig = np.clip(kick + snare + hihat + chord, -0.95, 0.95)
    pcm = (sig * 32767.0).astype(np.int16)
    stereo = np.column_stack((pcm, pcm)).ravel()
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())
    return out_wav


class TestDirectorCraftV61(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dy_v61_dir_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_01_skill_installed_and_six_master_directors_router(self) -> None:
        """验证全局大师技能与参考圣经安装完好，6 大电影大师路由与防疲劳轮换精确有效。"""
        skill_dir = director_craft.SKILL_DIRECTOR_MD.parent
        self.assertTrue(director_craft.SKILL_DIRECTOR_MD.is_file())
        self.assertTrue((skill_dir / "references" / "master-directors.md").is_file())
        self.assertTrue((skill_dir / "references" / "camera-and-transitions.md").is_file())

        p_shinkai = director_craft.select_director_profile("发如雪", artist="周杰伦", mood_hint="古风唯美")
        self.assertEqual(p_shinkai["id"], "shinkai_makoto")
        self.assertFalse(p_shinkai["rotated"])

        p_wong = director_craft.select_director_profile("恋人", artist="李荣浩", mood_hint="港风深夜雨夜复古")
        self.assertEqual(p_wong["id"], "wong_kar_wai")
        self.assertGreater(p_wong["step_print"], 0.2)

        p_nolan = director_craft.select_director_profile("孤勇者", mood_hint="燃曲史诗高燃")
        self.assertEqual(p_nolan["id"], "nolan_imax")

        p_kurosawa = director_craft.select_director_profile("浪人琵琶", mood_hint="武侠江湖水墨")
        self.assertEqual(p_kurosawa["id"], "kurosawa_epic")

        # 昨日已用 shinkai_makoto 时自动防疲劳轮换
        p_rot = director_craft.select_director_profile("发如雪", artist="周杰伦", recent_directors=["shinkai_makoto"])
        self.assertNotEqual(p_rot["id"], "shinkai_makoto")
        self.assertTrue(p_rot["rotated"])

    def test_02_three_band_beat_plan_and_r4_slam_guard(self) -> None:
        """验证三频段鼓点网格拟合精度与 R4 大冲击硬护栏（≤3 处且间隔 ≥16 拍）。"""
        wav = _make_120bpm_drum_wav(self.tmp / "drums_120bpm.wav", duration_sec=36.0, bpm=120.0)
        bp = director_craft.analyze_director_beat_plan(str(wav), r4_max_slams=3, min_slam_gap_beats=16)

        self.assertTrue(bp["ok"])
        self.assertGreaterEqual(bp["bpm"], 114.0)
        self.assertLessEqual(bp["bpm"], 126.0)
        self.assertTrue(bp["r4_guard"]["compliant"])
        slams = bp["slam_hits"]
        self.assertGreaterEqual(len(slams), 2)
        self.assertLessEqual(len(slams), 3)
        # 严格验证相邻大 Slam 间隔 ≥ 16 拍（R4 硬门禁）
        for i in range(1, len(slams)):
            self.assertGreaterEqual(slams[i]["beat"] - slams[i - 1]["beat"], 16)
        self.assertGreaterEqual(len(bp["snare_cut_points"]), 8)

        # 联动 build_director_shotlist 生成完整分镜并过 6 项审美门禁
        plan = director_craft.build_director_shotlist(
            song_title="星际孤勇",
            mood_hint="史诗燃曲",
            director_style="nolan_imax",
            duration_sec=36.0,
            scene_count=6,
            audio_path=str(wav),
        )
        self.assertEqual(plan["aesthetic_audit"]["verdict"], "PASS")
        self.assertEqual(plan["aesthetic_audit"]["score"], 100)
        self.assertEqual(len(plan["shots"]), 6)

    def test_03_fast_edit_master_motions_heterogeneous_transitions_and_grading(self) -> None:
        """验证 fast_edit_cli 真实渲染多种大师非线性运镜、逐切点异构转场、王家卫调色、抽帧拖影与宽银幕黑边。"""
        wav = _make_120bpm_drum_wav(self.tmp / "bgm_short.wav", duration_sec=10.0, bpm=120.0)
        spec = {
            "width": 540,
            "height": 960,
            "fps": 24,
            "director_style": "wong_kar_wai",
            "bgm_file": str(wav),
            "beat_sync": True,
            "scenes": [
                {"card_title": "第一幕 · 希区柯克变焦", "motion": "dolly_zoom", "transition_out": "whip_left", "duration_sec": 2.2, "subtitle": "心理失重推拉"},
                {"card_title": "第二幕 · 高速右甩镜", "motion": "whip_pan_right", "transition_out": "fadewhite", "duration_sec": 2.2, "subtitle": "动态空间横切"},
                {"card_title": "第三幕 · 电影摇臂升空", "motion": "crane_up", "transition_out": "radial", "duration_sec": 2.2, "subtitle": "旋焦径向揭示"},
                {"card_title": "第四幕 · 呼吸缓推尾声", "motion": "breathing_dolly", "duration_sec": 2.2, "subtitle": "胶片暖光落幕"},
            ],
        }
        out_mp4 = self.tmp / "director_master_edit.mp4"
        res = fast_edit_cli.render_fast_edit(spec, output_mp4=str(out_mp4))
        self.assertTrue(res["ok"])
        self.assertTrue(out_mp4.is_file())
        self.assertEqual(res["director_style"], "wong_kar_wai")
        self.assertEqual(res["color_grade"], "wong")
        self.assertTrue(res["letterbox"])
        self.assertGreater(res["step_print"], 0.2)
        self.assertEqual(res["transitions_used"], ["whip_left", "fadewhite", "radial"])
        self.assertEqual(res["director_plan"]["aesthetic_audit"]["verdict"], "PASS")

        probe = inspect_video(str(out_mp4))
        self.assertEqual(probe["width"], 540)
        self.assertEqual(probe["height"], 960)
        self.assertTrue(probe["has_valid_audio"])
        self.assertGreater(probe["duration_sec"], 6.0)

    def test_04_fast_edit_audio_ducking_with_voiceover_and_bgm(self) -> None:
        """验证视频自带人声分镜 + 外部 BGM 开启广播级 Audio Ducking（sidechaincompress）真实成功出片。"""
        vo_wav = _make_120bpm_drum_wav(self.tmp / "vo.wav", duration_sec=3.5, bpm=90.0)
        bgm_wav = _make_120bpm_drum_wav(self.tmp / "bgm.wav", duration_sec=5.0, bpm=120.0)
        vo_clip = self.tmp / "vo_clip.mp4"
        # 生成带真实音轨的测试视频片段
        proc = subprocess.run(
            [
                FFMPEG_EXE, "-y", "-loglevel", "error",
                "-f", "lavfi", "-i", "testsrc2=size=540x960:rate=24:duration=3.2",
                "-i", str(vo_wav),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-shortest", str(vo_clip),
            ],
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

        out_mp4 = self.tmp / "ducked_out.mp4"
        res = fast_edit_cli.render_fast_edit(
            {
                "width": 540,
                "height": 960,
                "fps": 24,
                "bgm_file": str(bgm_wav),
                "audio_ducking": True,
                "director_style": "nolan_imax",
                "scenes": [{"path": str(vo_clip), "duration_sec": 3.0}],
            },
            output_mp4=str(out_mp4),
        )
        self.assertTrue(res["ok"])
        self.assertTrue(res["audio_ducking"])
        self.assertEqual(res["bgm"]["bgm_source"], "custom_file_ducked")
        probe = inspect_video(str(out_mp4))
        self.assertTrue(probe["has_valid_audio"])

    def test_05_webgl2_hd2d_different_director_styles_produce_real_visual_diff(self) -> None:
        """真机 WebGL2 渲染同一画面在 3 大电影大师流派下的实图，验证着色器调色、畸变与抽帧残影真实生效。"""
        arrays = {}
        for style in ("shinkai_makoto", "wong_kar_wai", "hitchcock_vertigo"):
            out_png = self.tmp / f"style_{style}.png"
            res = render_engine_preview_frame(
                output_png=out_png,
                engine="hd2d_pixel_story",
                palette="snow_pavilion",
                song_title="发如雪 · 拾年",
                artist="周杰伦",
                frame_idx=1650,
                duration_sec=60.0,
                director_style=style,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["director_style"], style)
            self.assertEqual(res["webgl_info"]["directorVersion"], "6.2")
            self.assertEqual(res["webgl_info"]["directorStyle"], style)
            with Image.open(out_png) as img:
                self.assertEqual(img.size, (1920, 1080))
                arr = np.asarray(img.convert("RGB"), dtype=np.float32)
                self.assertGreater(float(arr.mean()), 15.0)
                self.assertGreater(float(arr.std()), 22.0)
                arrays[style] = arr

        # 验证不同电影大师风格产生肉眼显著的像素级光学/调色差异（绝非空壳参数！）
        mad_shinkai_wong = float(np.mean(np.abs(arrays["shinkai_makoto"] - arrays["wong_kar_wai"])))
        mad_shinkai_hitch = float(np.mean(np.abs(arrays["shinkai_makoto"] - arrays["hitchcock_vertigo"])))
        self.assertGreater(mad_shinkai_wong, 4.0, f"王家卫 vs 新海诚差异过小: {mad_shinkai_wong:.2f}")
        self.assertGreater(mad_shinkai_hitch, 4.0, f"希区柯克 vs 新海诚差异过小: {mad_shinkai_hitch:.2f}")

    def test_06_mcp_dy_director_plan_cli_and_doctor_health(self) -> None:
        """验证原生 MCP `dy_director_plan`、`autopilot_cli.py director-plan`、`doctor` 与 `sidecar.json` 全绿。"""
        reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "dy_director_plan",
                    "arguments": {
                        "song_title": "发如雪",
                        "artist": "周杰伦",
                        "director_style": "kurosawa_epic",
                        "duration_sec": 60.0,
                        "scene_count": 8,
                    },
                },
            },
        ]
        proc = subprocess.run(
            [PYTHON_EXE, str(SCRIPTS_DIR / "mcp_server.py")],
            input="\n".join(json.dumps(r) for r in reqs) + "\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 2)
        payload = json.loads(lines[1]["result"]["content"][0]["text"])
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["director_profile"]["id"], "kurosawa_epic")
        self.assertEqual(payload["aesthetic_audit"]["verdict"], "PASS")

        # 验证 CLI director-plan
        cli_proc = subprocess.run(
            [
                PYTHON_EXE,
                str(SCRIPTS_DIR / "autopilot_cli.py"),
                "director-plan",
                "--song-title",
                "告白气球",
                "--mood-hint",
                "轻快童话甜",
                "--director-style",
                "auto",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
        )
        self.assertEqual(cli_proc.returncode, 0, cli_proc.stderr)
        cli_data = json.loads(cli_proc.stdout)
        self.assertEqual(cli_data["director_profile"]["id"], "wes_anderson")

        # 验证 doctor 包含 director_craft_skill 且健康分 100
        doc = studio_ops.run_autopilot_doctor(auto_fix=False, check_auth=False)
        self.assertEqual(doc["health_score"], 100)
        dep_map = {d["id"]: d for d in doc["dependencies"]}
        self.assertIn("director_craft_skill", dep_map)
        self.assertTrue(dep_map["director_craft_skill"]["ok"])

        # 验证 sidecar.json 语法完好且包含 director-plan 与 dy_director_plan
        from runtime_env import SIDECAR_DAILY_MV_JSON
        sc_path = SIDECAR_DAILY_MV_JSON
        if sc_path.is_file():
            sc_data = json.loads(sc_path.read_text(encoding="utf-8"))
            self.assertIn("director-plan", sc_data["args"][-1])
            self.assertIn("mcp(douyin-autopilot_douyin-autopilot/dy_director_plan)", sc_data["agent_permissions"]["access_grants"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
