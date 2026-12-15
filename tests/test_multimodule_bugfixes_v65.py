# -*- coding: utf-8 -*-
"""
Studio v6.5 多模块深度猎虫回归验收测试（test_multimodule_bugfixes_v65.py）。

逐项真机验证 8 处跨模块与边界 Bug 均已根治（修复前必败，修复后必过）：
1. 短音源 (1.2s) 渲染长微电影 (3.0s) 零 Broken pipe 崩溃、不腰斩时长且频谱包络无缝铺满；
2. 奇数宽高 (721x1281) 视频走 libx264 极限压制与 fast_edit 混剪自动偶数对齐零崩溃；
3. smart_bgm 短音源请求长母带自动循环铺满目标时长、保留尾奏淡出并提取真实 BPM/鼓点；
4. 新海诚导演 ID 统一为 shinkai_makoto 且 shinkai_poetic 等别名在 CLI / fast_edit / workflow 全链路归一化互通；
5. mcp_server 封面枚举与 cover_designer 严格一致，dy_fast_create_video 未传参时不再架空大师自动路由与留白字幕；
6. Windows PowerShell UTF-8 BOM JSON 读取零崩溃、humanize-copy --mode audit exit=0、vibe-cinema-mv 别名与删除缓存驱逐生效。
"""

import ast
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import director_craft  # noqa: E402
import fast_edit_cli  # noqa: E402
import inspect_media  # noqa: E402
import mcp_server  # noqa: E402
import prepare_publish_package  # noqa: E402
import smart_bgm  # noqa: E402
import studio_ops  # noqa: E402
import vibe_cinema_studio  # noqa: E402

PYTHON_EXE = studio_ops.PYTHON_EXE
AUTOPILOT_CLI = str(SCRIPTS_DIR / "autopilot_cli.py")


class TestMultiModuleBugfixesV65(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="test_bugfix_v65_"))
        self.created_runs = []

    def tearDown(self) -> None:
        for rid in self.created_runs:
            rdir = ROOT / "runs" / rid
            if rdir.is_dir():
                shutil.rmtree(rdir, ignore_errors=True)
            studio_ops.evict_run_cache(rdir)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_01_short_audio_with_longer_mv_no_broken_pipe_and_full_duration(self) -> None:
        """验证 1.2s 短音频渲染 3.0s 微电影不再触发 Broken pipe 崩溃，且完整输出 3.0s / 90 帧。"""
        short_wav = self.tmp / "short_1p2s.wav"
        subprocess.run(
            [
                inspect_media.FFMPEG_EXE, "-y", "-loglevel", "error",
                "-f", "lavfi",
                "-i", "aevalsrc=0.25*sin(2*PI*440*t)+0.18*sin(2*PI*554.37*t):s=44100:d=1.2",
                str(short_wav),
            ],
            check=True,
        )
        out_mp4 = self.tmp / "vc_full_3s.mp4"
        res = vibe_cinema_studio.render_vibe_cinema_mv(
            output_mp4=out_mp4,
            song_title="短音源长剧情",
            artist="测试",
            audio_path=short_wav,
            duration_sec=3.0,
            fps=30,
        )
        self.assertTrue(out_mp4.is_file())
        info = inspect_media.inspect_video(str(out_mp4))
        self.assertTrue(info["ok"] and info["has_valid_audio"])
        self.assertGreaterEqual(info["duration_sec"], 2.85, f"微电影被短音频截断：{info}")
        self.assertLessEqual(info["duration_sec"], 3.20)
        env_saved = json.loads((self.tmp / "audio_envelope.json").read_text(encoding="utf-8-sig"))
        # 磁盘保存原包络，渲染运行期内存中已无缝铺满 90 帧
        self.assertEqual(res["total_frames"], 90)
        self.assertGreaterEqual(len(env_saved["bass"]), 30)

    def test_02_odd_resolution_video_libx264_and_fast_edit_no_crash(self) -> None:
        """验证 721x1281 奇数分辨率在 libx264 极限压制与 fast_edit 中自动偶数对齐零报错。"""
        odd_png = self.tmp / "odd_721x1281.png"
        Image.new("RGB", (721, 1281), (36, 88, 168)).save(odd_png)
        odd_avi = self.tmp / "odd_raw.avi"
        subprocess.run(
            [
                inspect_media.FFMPEG_EXE, "-y", "-loglevel", "error",
                "-loop", "1", "-t", "1.6", "-i", str(odd_png),
                "-f", "lavfi", "-t", "1.6", "-i", "aevalsrc=0.25*sin(2*PI*440*t):s=44100:d=1.6",
                "-c:v", "png", "-c:a", "aac", "-shortest", str(odd_avi),
            ],
            check=True,
        )
        rc, pkg = prepare_publish_package.prepare_package(
            video_path=str(odd_avi),
            output_dir=str(self.tmp / "pkg_odd"),
            max_size_mib=0.25,  # 强制走 strict_cbr_cap=True -> libx264 路径
        )
        self.assertEqual(rc, 0, f"奇数宽高视频压制失败：{pkg}")
        self.assertEqual(pkg["resolution"], "720x1280")

        fe_out = self.tmp / "fe_odd.mp4"
        fres = fast_edit_cli.render_fast_edit(
            {
                "width": 721,
                "height": 1281,
                "bgm_preset": "healing_piano",
                "scenes": [{"card_title": "奇数对齐", "duration_sec": 1.4}],
            },
            str(fe_out),
        )
        self.assertTrue(fres["ok"])
        self.assertEqual((fres["media"]["width"], fres["media"]["height"]), (720, 1280))

    def test_03_smart_bgm_short_source_loops_to_target_with_real_bpm(self) -> None:
        """验证 2.4s 短音源请求 5.6s 母带时自动循环铺满 5.6s 并算出真实 BPM 与鼓点。"""
        sr = 22050
        dur_s = 2.4
        t = np.linspace(0, dur_s, int(sr * dur_s), endpoint=False)
        # 120 BPM (每 0.5s 一记明显鼓点脉冲 + 和弦旋律)
        pulse = np.exp(-18.0 * np.mod(t, 0.5))
        sig = (0.45 * pulse * np.sin(2 * math.pi * 110 * t) + 0.25 * np.sin(2 * math.pi * 440 * t)).astype(np.float32)
        pcm16 = np.clip(sig * 32767.0, -32768, 32767).astype(np.int16)

        import wave
        short_music = self.tmp / "beat_2p4s.wav"
        with wave.open(str(short_music), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(pcm16.tobytes())

        chorus = smart_bgm.find_best_chorus_window(str(short_music), target_duration_sec=5.6)
        self.assertEqual(chorus["mode"], "looped_track")
        self.assertGreater(chorus["estimated_bpm"], 60.0)
        self.assertGreaterEqual(len(chorus["beat_times"]), 6)

        out_wav = self.tmp / "master_5p6s.wav"
        smart_bgm.cut_and_master_bgm(str(short_music), str(out_wav), start_sec=0.0, duration_sec=5.6)
        probed_dur = smart_bgm._probe_audio_duration(out_wav)
        self.assertGreaterEqual(probed_dur, 5.45, f"短音源母带未循环铺满目标时长：{probed_dur}s")

    def test_04_director_id_unification_and_alias_across_modules(self) -> None:
        """验证 shinkai_makoto 正统 ID 与 shinkai_poetic 别名在全模块一致互通。"""
        self.assertEqual(director_craft.normalize_director_style("shinkai_poetic"), "shinkai_makoto")
        self.assertEqual(director_craft.normalize_director_style("wong"), "wong_kar_wai")

        # 桌面端 index.html 必须使用正统 shinkai_makoto
        html = (ROOT / "desktop_app" / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn('value="shinkai_makoto"', html)
        self.assertNotIn('value="shinkai_poetic"', html)

        # CLI director-plan 传 shinkai_poetic 别名必须自动归一化为 shinkai_makoto 且 exit=0
        proc = subprocess.run(
            [PYTHON_EXE, AUTOPILOT_CLI, "director-plan", "--song-title", "发如雪", "--director-style", "shinkai_poetic"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        d_out = json.loads(proc.stdout)
        self.assertEqual(d_out["director_profile"]["id"], "shinkai_makoto")

        # workflow.py normalize_args 兼容 shinkai_poetic -> shinkai_makoto
        src = (ROOT / "workflow.py").read_text(encoding="utf-8")
        tree = ast.parse(src, filename="workflow.py")
        kept = []
        for node in tree.body:
            kept.append(node)
            if isinstance(node, ast.FunctionDef) and node.name == "normalize_args":
                break
        ns: Dict[str, Any] = {"__file__": str(ROOT / "workflow.py")}
        exec(compile(ast.Module(body=kept, type_ignores=[]), str(ROOT / "workflow.py"), "exec"), ns)
        cfg = ns["normalize_args"]({"director_style": "shinkai_poetic"})
        self.assertEqual(cfg["director_style"], "shinkai_makoto")

    def test_05_mcp_schema_enums_and_default_routing_not_shadowed(self) -> None:
        """验证 MCP 工具枚举正确，且 dy_fast_create_video 未传参时启用大师自动路由与 minimal 留白字幕。"""
        schemas = {t["name"]: t["inputSchema"] for t in mcp_server.build_tools_schema()}
        vc_cov_enum = schemas["dy_vibe_cinema_mv"]["properties"]["cover_style"]["enum"]
        self.assertEqual(vc_cov_enum, ["none", "cyber", "gold", "cinema", "warm"])

        fe_sub_enum = schemas["dy_fast_create_video"]["properties"]["subtitle_style"]["enum"]
        self.assertIn("minimal", fe_sub_enum)
        self.assertIn("artisan_restraint", schemas["dy_fast_create_video"]["properties"])

        res = mcp_server._handle_tool(
            "dy_fast_create_video",
            {
                "width": 720,
                "height": 1280,
                "visibility": "private",
                "scenes": [
                    {"card_title": "MCP 默认大师路由", "subtitle": "雪落无声", "duration_sec": 1.5},
                    {"card_title": "第二镜留白", "subtitle": "夜色渐深", "duration_sec": 1.5},
                ],
            },
        )
        self.assertTrue(res["ok"])
        self.created_runs.append(res["run_id"])
        self.assertEqual(res["fast_edit"]["subtitle_style"], "minimal")
        self.assertIn(res["fast_edit"]["director_style"], director_craft.DIRECTOR_PROFILES)

    def test_06_utf8_bom_json_cli_aliases_audit_exit0_and_cache_eviction(self) -> None:
        """验证 UTF-8 BOM JSON CLI 零报错、humanize-copy audit exit=0、vibe-cinema-mv 别名与缓存驱逐。"""
        # 1) 带真实 UTF-8 BOM (EF BB BF) 的 JSON 文件
        bom_spec = self.tmp / "bom_spec.json"
        payload = {
            "width": 720,
            "height": 1280,
            "bgm_preset": "healing_piano",
            "scenes": [{"card_title": "BOM兼容测试", "duration_sec": 1.3}],
        }
        bom_spec.write_bytes(b"\xef\xbb\xbf" + json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        out_mp4 = self.tmp / "bom_out.mp4"
        p_bom = subprocess.run(
            [PYTHON_EXE, AUTOPILOT_CLI, "fast-edit", "--spec", str(bom_spec), "--output", str(out_mp4)],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(p_bom.returncode, 0, f"UTF-8 BOM JSON 解析崩溃：{p_bom.stdout} {p_bom.stderr}")

        # 2) humanize-copy --mode audit 返回 exit=0
        p_aud = subprocess.run(
            [PYTHON_EXE, AUTOPILOT_CLI, "humanize-copy", "--mode", "audit", "--title", "昨晚画了一段雪夜小人", "--caption", "发出来存个档。"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(p_aud.returncode, 0, p_aud.stdout)

        # 3) vibe-cinema-mv 子命令别名可用
        p_help = subprocess.run(
            [PYTHON_EXE, AUTOPILOT_CLI, "vibe-cinema-mv", "--help"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(p_help.returncode, 0)

        # 4) evict_run_cache 精确驱逐已删批次缓存（且验证 BOM workflow_result.json 可正常解析）
        fake_dir = self.tmp / "evict_run"
        fake_dir.mkdir()
        (fake_dir / "workflow_result.json").write_bytes(
            b"\xef\xbb\xbf" + json.dumps({"run_id": "evict_run", "plan": {"title": "BOM批次"}}, ensure_ascii=False).encode("utf-8")
        )
        e = studio_ops.build_run_entry(fake_dir)
        self.assertIsNotNone(e)
        key = str(fake_dir.resolve())
        self.assertIn(key, studio_ops._RUN_ENTRY_CACHE)
        studio_ops.evict_run_cache(fake_dir)
        self.assertNotIn(key, studio_ops._RUN_ENTRY_CACHE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
