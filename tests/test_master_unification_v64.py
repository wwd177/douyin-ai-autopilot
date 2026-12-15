# -*- coding: utf-8 -*-
"""
Studio v6.4 全模块大师级 Skill 100% 贯通真实行为验收测试（test_master_unification_v64.py）。

覆盖全部 5 处新打通断点（零 Mock 占位，真机 WebGL2 / FFmpeg / HTTP Server 执行）：
1. 3D 抽象三引擎 (cinema_engine.js) 接入 6 大电影大师光学 LUT/抽帧/黑边 与 artisanRestraint 留白去黑框；
2. fast_edit_cli 留白极简无框字幕 (minimal) 与 studio_ops 默认大师路由 + 真人起草；
3. quality_audit 大师导演审美 + 真人去 AI 味双维审片；
4. desktop_app/server.py 新增 /api/director-plan、/api/humanize-copy、/api/runs/humanize-copy 及前端控件核验；
5. workflow.py normalize_args / sanitize_plan 接入大师导演参数与 ROBOTIC 文案自动洗白；
6. douyin_publisher.py 临发布最后一道 ROBOTIC_COPY_BLOCKED 零浏览器硬拦截守门。
"""

import ast
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from typing import Any, Dict

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
DESKTOP_DIR = ROOT / "desktop_app"
for p in (str(SCRIPTS_DIR), str(DESKTOP_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import director_craft  # noqa: E402
import douyin_publisher  # noqa: E402
import fast_edit_cli  # noqa: E402
import inspect_media  # noqa: E402
import quality_audit  # noqa: E402
import studio_ops  # noqa: E402
import vibe_cinema_studio  # noqa: E402


def _make_musical_mp4(out_mp4: Path, duration: float = 2.5) -> Path:
    cmd = [
        inspect_media.FFMPEG_EXE,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=size=720x1280:rate=30:duration={duration:.2f}",
        "-f",
        "lavfi",
        "-i",
        f"aevalsrc=0.28*sin(2*PI*440*t)+0.20*sin(2*PI*554.37*t)+0.16*sin(2*PI*659.25*t):s=44100:d={duration:.2f}",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-ar",
        "44100",
        "-shortest",
        str(out_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not out_mp4.is_file():
        raise RuntimeError(f"生成测试视频失败：{proc.stderr}")
    return out_mp4


def _http_json(url: str, payload: Dict[str, Any] = None) -> Dict[str, Any]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
        method="POST" if data is not None else "GET",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


class TestMasterUnificationV64(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="test_master_v64_"))
        self.created_runs = []

    def tearDown(self) -> None:
        for rid in self.created_runs:
            rdir = ROOT / "runs" / rid
            if rdir.is_dir():
                shutil.rmtree(rdir, ignore_errors=True)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_01_3d_cinema_engine_director_lut_and_artisan_restraint(self) -> None:
        """验证 3D 抽象三引擎 (cinema_engine.js) 真实生效留白去黑框终端与六大电影大师光学 LUT。"""
        # A. 对比 chladni_cosmic 在 t=1.0s (frame=30)：留白模式无黑框终端/顶栏徽章/底部声波条，旧模板有显著差异
        p_rest = self.tmp / "chladni_restraint_on.png"
        p_raw = self.tmp / "chladni_restraint_off.png"
        r_on = vibe_cinema_studio.render_engine_preview_frame(
            output_png=p_rest,
            engine="chladni_cosmic",
            song_title="发如雪",
            artist="周杰伦",
            frame_idx=30,
            director_style="shinkai_poetic",
            artisan_restraint=True,
        )
        r_off = vibe_cinema_studio.render_engine_preview_frame(
            output_png=p_raw,
            engine="chladni_cosmic",
            song_title="发如雪",
            artist="周杰伦",
            frame_idx=30,
            director_style="shinkai_poetic",
            artisan_restraint=False,
        )
        self.assertEqual(r_on["webgl_info"].get("directorVersion"), "6.4")
        self.assertTrue(r_on["webgl_info"].get("artisanRestraint"))
        self.assertFalse(r_off["webgl_info"].get("artisanRestraint"))

        a_on = np.asarray(Image.open(p_rest).convert("RGB"), dtype=np.float32)
        a_off = np.asarray(Image.open(p_raw).convert("RGB"), dtype=np.float32)
        # 中心终端区域 (y: 560..880, x: 100..980) 必须有真实显著差异
        term_diff = float(np.mean(np.abs(a_on[560:880, 100:980] - a_off[560:880, 100:980])))
        self.assertGreater(term_diff, 4.0, f"3D 引擎留白模式未能剥离黑框终端 (diff={term_diff:.2f})")

        # B. 对比 cyber_fisheye_3d 同一帧在 王家卫 vs 韦斯安德森 大师调色下的真实视觉差异
        p_wkw = self.tmp / "cyber_wkw.png"
        p_wes = self.tmp / "cyber_wes.png"
        vibe_cinema_studio.render_engine_preview_frame(
            output_png=p_wkw,
            engine="cyber_fisheye_3d",
            song_title="花样年华",
            artist="梁朝伟",
            frame_idx=120,
            director_style="wong_kar_wai",
            artisan_restraint=True,
        )
        vibe_cinema_studio.render_engine_preview_frame(
            output_png=p_wes,
            engine="cyber_fisheye_3d",
            song_title="布达佩斯",
            artist="配乐",
            frame_idx=120,
            director_style="wes_anderson",
            artisan_restraint=True,
        )
        arr_wkw = np.asarray(Image.open(p_wkw).convert("RGB"), dtype=np.float32)
        arr_wes = np.asarray(Image.open(p_wes).convert("RGB"), dtype=np.float32)
        grade_diff = float(np.mean(np.abs(arr_wkw - arr_wes)))
        self.assertGreater(grade_diff, 3.5, f"3D 引擎不同大师流派 LUT 未生效 (diff={grade_diff:.2f})")

    def test_02_fast_edit_minimal_restraint_and_studio_ops_defaults(self) -> None:
        """验证 fast_edit_cli 留白无框字幕 (minimal) 与 studio_ops 默认自动大师路由 + 真人起草。"""
        spec = {
            "width": 720,
            "height": 1280,
            "fps": 30,
            "bgm_preset": "healing_piano",
            "scenes": [
                {"card_title": "雪夜旧亭", "subtitle": "雪落无声", "duration_sec": 1.8},
                {"card_title": "长夜孤灯", "subtitle": "一盏灯亮到天明", "duration_sec": 1.8},
            ],
        }
        res = studio_ops.run_fast_edit_and_import(
            spec=spec,
            import_as_run=True,
            visibility="private",
        )
        self.assertTrue(res["ok"])
        rid = res["run_id"]
        self.created_runs.append(rid)

        fe = res["fast_edit"]
        self.assertEqual(fe.get("subtitle_style"), "minimal")
        self.assertTrue(fe.get("artisan_restraint"))
        self.assertIn(fe.get("director_style"), director_craft.DIRECTOR_PROFILES)

        entry = res["entry"]
        self.assertEqual(entry.get("director_style"), fe.get("director_style"))
        self.assertTrue(entry["checks"]["human_copy_ok"], f"默认起草文案未过真人门禁：{entry['checks']}")
        self.assertGreaterEqual(entry["checks"]["human_copy_score"], 85)

    def test_03_quality_audit_master_double_check(self) -> None:
        """验证 quality_audit 同时审计物理画质 + 真人去 AI 味 + 大师导演编排。"""
        mp4 = _make_musical_mp4(self.tmp / "qa_src.mp4", duration=2.5)
        good_plan = director_craft.build_director_shotlist(
            song_title="发如雪",
            artist="周杰伦",
            director_style="shinkai_poetic",
            duration_sec=20.0,
            scene_count=4,
        )
        # 1) 严重机器味文案 + 封面工程黑话必须被质检官精准检出扣分
        qa_bad = quality_audit.audit_video_package(
            video_path=str(mp4),
            out_dir=str(self.tmp / "qa_bad"),
            generate_artifacts=False,
            title="发如雪 v6.2 大师导演终极升级版！",
            caption_body="本次采用 WebGL2 13-tap 1080p 渲染，BPM 卡点与 R4 护栏全面升级，戴上耳机震撼体验，你最喜欢哪一帧？",
            hashtags=["AIGC", "VibeCoding", "黑科技", "教程"],
            cover_title="v6.2 大师版",
            cover_subtitle="AI 1080p 直出",
            director_plan=good_plan,
        )
        self.assertIsNotNone(qa_bad.get("human_copy_audit"))
        self.assertEqual(qa_bad["human_copy_audit"]["verdict"], "ROBOTIC")
        bad_codes = [it["code"] for it in qa_bad["issues"]]
        self.assertIn("ROBOTIC_COPY_DETECTED", bad_codes)
        self.assertIsNotNone(qa_bad.get("director_aesthetic_audit"))
        self.assertTrue(qa_bad["director_aesthetic_audit"]["ok"])

        # 1.5) 违背 R4（>3处大冲击）+ 廉价未知运镜的劣质导演方案必须触发 DIRECTOR_AESTHETIC_WARN
        bad_dir_plan = {
            "shots": [
                {"duration_sec": 0.4, "motion": "cheap_linear_zoom", "transition_out": "fade", "is_camera_slam": True},
                {"duration_sec": 1.0, "motion": "cheap_linear_zoom", "transition_out": "fade", "is_camera_slam": True},
                {"duration_sec": 1.0, "motion": "cheap_linear_zoom", "transition_out": "fade", "is_camera_slam": True},
                {"duration_sec": 0.5, "motion": "cheap_linear_zoom", "transition_out": "none", "is_camera_slam": True},
            ],
            "subtitle_height_ratio": 0.03,
        }
        qa_bad_dir = quality_audit.audit_video_package(
            video_path=str(mp4),
            out_dir=str(self.tmp / "qa_bad_dir"),
            generate_artifacts=False,
            director_plan=bad_dir_plan,
        )
        self.assertFalse(qa_bad_dir["director_aesthetic_audit"]["ok"])
        self.assertIn("DIRECTOR_AESTHETIC_WARN", [it["code"] for it in qa_bad_dir["issues"]])

        # 2) 真人克制文案 + 良好导演方案应获得满分通过零机器味警告
        qa_good = quality_audit.audit_video_package(
            video_path=str(mp4),
            out_dir=str(self.tmp / "qa_good"),
            generate_artifacts=False,
            title="昨晚听发如雪画了一段雪夜小人",
            caption_body="亭子外面的雪改了两遍，发出来存个档。",
            hashtags=["像素动画", "发如雪", "手绘"],
            director_plan=good_plan,
        )
        self.assertEqual(qa_good["human_copy_audit"]["verdict"], "HUMAN")
        good_codes = [it["code"] for it in qa_good["issues"]]
        self.assertNotIn("ROBOTIC_COPY_DETECTED", good_codes)
        self.assertNotIn("COPY_NEEDS_HUMAN_POLISH", good_codes)

    def test_04_desktop_server_director_and_humanize_routes(self) -> None:
        """真机启动桌面端临时 HTTP 服务，验证导演编排、文案审计与一键去 AI 味重写全链路。"""
        import server as desktop_server

        # 找空闲端口
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]

        httpd = desktop_server.ThreadingHTTPServer(("127.0.0.1", port), desktop_server.InspectorRequestHandler)
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        try:
            # 1) 验证 /api/director-plan
            dres = _http_json(
                f"{base}/api/director-plan",
                {"song_title": "发如雪", "artist": "周杰伦", "director_style": "kurosawa_epic", "duration_sec": 60.0},
            )
            self.assertTrue(dres.get("ok"))
            self.assertEqual(dres["director_profile"]["id"], "kurosawa_epic")

            # 2) 验证 /api/humanize-copy (audit + craft)
            ha = _http_json(
                f"{base}/api/humanize-copy",
                {
                    "mode": "audit",
                    "title": "发如雪 v6.4 大师终极震撼版！",
                    "caption_body": "WebGL2 1080p BPM 13-tap 全面升级，戴上耳机你最喜欢哪一秒？",
                },
            )
            self.assertEqual(ha.get("verdict"), "ROBOTIC")

            hc = _http_json(
                f"{base}/api/humanize-copy",
                {"mode": "craft", "song_title": "发如雪", "artist": "周杰伦", "persona": "late_night_artisan"},
            )
            self.assertTrue(hc["audit"]["is_human_like"])

            # 3) 导入一条故意塞满机器味的批次，调用 /api/runs/humanize-copy 一键洗白并核实持久化
            mp4 = _make_musical_mp4(self.tmp / "desk_src.mp4", duration=2.0)
            rc, imp = studio_ops.import_video_as_run(
                video_path=str(mp4),
                title="发如雪 v6.4 史诗级大师重制版！",
                caption_body="本次采用 WebGL2 1080p BPM 13-tap 升级，戴上耳机看这一帧，你最喜欢哪一秒？",
                hashtags=["AIGC", "VibeCoding", "黑科技"],
                overlay_style="gold",
                overlay_title="v6.4 大师版",
                overlay_subtitle="AI 1080p 直出",
                visibility="private",
            )
            self.assertEqual(rc, 0)
            rid = imp["run_id"]
            self.created_runs.append(rid)
            self.assertFalse(imp["entry"]["checks"]["human_copy_ok"])

            hrun = _http_json(f"{base}/api/runs/humanize-copy", {"run_id": rid, "persona": "auto"})
            self.assertTrue(hrun["ok"])
            self.assertLess(hrun["before_score"], 75)
            self.assertGreaterEqual(hrun["after_score"], 85)
            self.assertTrue(hrun["entry"]["checks"]["human_copy_ok"])
            self.assertNotIn("1080p", hrun["entry"]["media"]["cover_overlay"].get("subtitle", "").lower())

            # 4) 验证前端静态资源包含导演选择与一键去 AI 味交互元素
            html = urllib.request.urlopen(f"{base}/index.html", timeout=5).read().decode("utf-8")
            js = urllib.request.urlopen(f"{base}/app.js", timeout=5).read().decode("utf-8")
            self.assertIn("cmdDirectorStyle", html)
            self.assertIn("cmdArtisanRestraint", html)
            self.assertIn("btnHumanizeRunCopy", js)
            self.assertIn("/api/runs/humanize-copy", js)
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_05_workflow_py_normalize_and_sanitize_human_guard(self) -> None:
        """验证 workflow.py 的 normalize_args 与 sanitize_plan 原生支持导演参数与脏文案自动洗白。"""
        src = (ROOT / "workflow.py").read_text(encoding="utf-8")
        tree = ast.parse(src, filename="workflow.py")
        # 仅编译到 sanitize_plan 定义完成（跳过运行时顶层 await main 逻辑）
        kept_nodes = []
        for node in tree.body:
            kept_nodes.append(node)
            if isinstance(node, ast.FunctionDef) and node.name == "sanitize_plan":
                break
        mod_ast = ast.Module(body=kept_nodes, type_ignores=[])
        ns: Dict[str, Any] = {"__file__": str(ROOT / "workflow.py")}
        exec(compile(mod_ast, str(ROOT / "workflow.py"), "exec"), ns)

        cfg = ns["normalize_args"]({"topic": "雪夜古亭", "director_style": "wong_kar_wai"})
        self.assertEqual(cfg["director_style"], "wong_kar_wai")
        self.assertTrue(cfg["artisan_restraint"])

        # 非法导演名必须精准报错
        with self.assertRaises(ValueError):
            ns["normalize_args"]({"director_style": "unknown_director_xyz"})

        # 脏文案必须被 sanitize_plan 自动洗白到 HUMAN
        dirty = {
            "title": "雪夜古亭 v6.4 大师导演终极重制版！",
            "caption_body": "采用 WebGL2 1080p BPM 13-tap 全面升级，戴上耳机你最喜欢哪一帧？",
            "hashtags": ["AIGC", "黑科技", "VibeCoding"],
        }
        cleaned = ns["sanitize_plan"](dirty, cfg)
        self.assertTrue(cleaned["human_copy_audit"]["is_human_like"], f"sanitize_plan 未洗白脏文案：{cleaned}")
        self.assertGreaterEqual(cleaned["human_copy_audit"]["human_score"], 85)
        self.assertEqual(cleaned["director_style"], "wong_kar_wai")

    def test_06_publisher_last_mile_robotic_copy_hard_gate(self) -> None:
        """验证 douyin_publisher 临发布前在零浏览器启动下直接拦截严重机器味 (ROBOTIC) 文案。"""
        mp4 = _make_musical_mp4(self.tmp / "pub_guard.mp4", duration=1.5)
        res = douyin_publisher.publish_run_unattended(
            video_path=str(mp4),
            title="发如雪 v6.4 大师级导演终极震撼版！",
            caption_body="本次采用 WebGL2 1080p 13-tap 与 BPM R4 护栏全面重构，戴上耳机感受史诗级画质，你最喜欢哪一秒？",
            hashtags=["AIGC", "VibeCoding", "黑科技", "教程"],
            visibility="private",
            headless=True,
            enforce_human_copy=True,
        )
        self.assertFalse(res["ok"])
        self.assertEqual(res["status"], "blocked")
        self.assertEqual(res["error_code"], "ROBOTIC_COPY_BLOCKED")
        self.assertLess(res["human_copy_audit"]["human_score"], 65)


if __name__ == "__main__":
    unittest.main(verbosity=2)
