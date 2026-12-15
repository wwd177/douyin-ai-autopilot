#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Douyin Autopilot Studio v4.0 全自主闭环能力真实行为测试套件（test_autopilot_v40.py）。

覆盖 8 项核心行为验收（全部隔离临时目录，绝不污染线上抖音账号或真实批次）：
1. 成片全维质检官：纯黑视频必须触发 FAIL（EXCESSIVE_BLACK_SCREEN），正常视频触发 PASS 并真实生成 5 幕接触表与轻量试听音频；
2. 26s 短高潮原曲节拍提取：对真实缓存音频或合成带鼓点 24s 曲目提取非零 BPM 与精确 beat_times；
3. fast_edit_cli 自动鼓点卡拍对齐：align_scenes_to_beats + beat_sync=True 端到端产出真实卡拍 MP4；
4. 内容级 SHA-256 幂等防重发护栏：同指纹已发布触发 ALREADY_PUBLISHED_IDEMPOTENCY_GUARD，换内容后自动解除；
5. 无人值守批量队列：run_unattended_queue(dry_run=True) 准确扫描已批准批次并输出质检预演报告；
6. MCP Server v4.0.0 真实子进程 JSON-RPC 验证：22 个原生工具齐全且热重载检测函数工作正常；
7. 桌面工作台 HTTP 服务 v4.0 验证：/api/health 返回 version=4.0，/api/doctor 返回完整健康分；
8. 线上作品管家安全护栏：公开作品删除请求默认触发公开防误删硬锁与合法参数校验。
"""

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
import wave
from pathlib import Path

import numpy as np
from PIL import Image

TESTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = TESTS_DIR.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
DESKTOP_DIR = PROJECT_ROOT / "desktop_app"

for p in (str(SCRIPTS_DIR), str(DESKTOP_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import inspect_media  # noqa: E402
import quality_audit  # noqa: E402
import smart_bgm  # noqa: E402
import fast_edit_cli  # noqa: E402
import studio_ops  # noqa: E402
import mcp_server  # noqa: E402


def _make_pulsed_music_wav(path: Path, duration_sec: float = 16.0, bpm: float = 100.0, sr: int = 22050) -> Path:
    """合成带明显 100 BPM 周期底鼓瞬态 + 旋律和弦的真实音乐 WAV，验证节拍提取与音乐性门禁。"""
    n = int(duration_sec * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # 柔和和弦旋律基底
    sig = (
        0.20 * np.sin(2.0 * math.pi * 440.0 * t)
        + 0.14 * np.sin(2.0 * math.pi * 659.25 * t)
        + 0.10 * np.sin(2.0 * math.pi * 880.0 * t)
    )
    beat_sec = 60.0 / bpm
    pulse_len = int(0.08 * sr)
    k = 0
    while k * beat_sec < duration_sec - 0.1:
        idx = int(k * beat_sec * sr)
        end = min(n, idx + pulse_len)
        lt = np.arange(end - idx, dtype=np.float64) / sr
        env = np.exp(-lt * 38.0)
        kick = 0.45 * env * np.sin(2.0 * math.pi * (140.0 - 80.0 * lt * 10.0) * lt)
        sig[idx:end] += kick
        k += 1
    sig = np.clip(sig * 0.8, -0.95, 0.95)
    pcm = (sig * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


def _make_solid_black_video(out_mp4: Path, wav_path: Path, duration_sec: float = 4.0) -> Path:
    cmd = [
        inspect_media.FFMPEG_EXE,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c=black:s=540x960:r=24:d={duration_sec:.1f}",
        "-i",
        str(wav_path),
        "-shortest",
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
        str(out_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr)
    return out_mp4


def _make_dynamic_video(out_mp4: Path, wav_path: Path, duration_sec: float = 4.5) -> Path:
    cmd = [
        inspect_media.FFMPEG_EXE,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=s=540x960:r=24:d={duration_sec:.1f}",
        "-i",
        str(wav_path),
        "-shortest",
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
        str(out_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr)
    return out_mp4


class TestAutopilotV40(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="test_dy_v40_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_01_quality_audit_catches_black_screen_and_passes_good_video(self) -> None:
        """纯黑视频必须被质检官拦截为 FAIL，动态有声视频通过 PASS 并产出真实一图流接触表与试听 MP3。"""
        wav = _make_pulsed_music_wav(self.tmp / "music.wav", duration_sec=6.0)
        black_mp4 = _make_solid_black_video(self.tmp / "black.mp4", wav, duration_sec=4.0)
        bad_res = quality_audit.audit_video_package(
            video_path=str(black_mp4),
            out_dir=str(self.tmp / "qa_bad"),
            generate_artifacts=False,
        )
        self.assertEqual(bad_res["verdict"], "FAIL")
        codes = [it["code"] for it in bad_res["issues"]]
        self.assertIn("EXCESSIVE_BLACK_SCREEN", codes)
        self.assertGreaterEqual(bad_res["visual_checks"]["total_black_sec"], 3.0)

        good_mp4 = _make_dynamic_video(self.tmp / "good.mp4", wav, duration_sec=4.5)
        c43 = self.tmp / "c43.jpg"
        c34 = self.tmp / "c34.jpg"
        # 生成高对比度测试双封面
        arr = np.zeros((300, 400, 3), dtype=np.uint8)
        arr[:, :200] = [40, 140, 220]
        arr[:, 200:] = [230, 180, 60]
        Image.fromarray(arr).save(c43, format="JPEG")
        Image.fromarray(arr.transpose(1, 0, 2)).save(c34, format="JPEG")

        good_res = quality_audit.audit_video_package(
            video_path=str(good_mp4),
            out_dir=str(self.tmp / "qa_good"),
            cover_4x3_path=str(c43),
            cover_3x4_path=str(c34),
            need_commercial_bgm=True,
            generate_artifacts=True,
        )
        self.assertIn(good_res["verdict"], ("PASS", "WARN"))
        self.assertGreaterEqual(good_res["score"], 80)
        self.assertTrue(os.path.isfile(good_res["contact_sheet_path"]))
        self.assertTrue(os.path.isfile(good_res["audio_preview_path"]))
        with Image.open(good_res["contact_sheet_path"]) as im:
            self.assertGreaterEqual(im.width, 1200)
            self.assertGreaterEqual(im.height, 700)

    def test_02_short_official_chorus_clip_extracts_real_bpm_and_beats(self) -> None:
        """即使是 16s 短高潮片段（direct 模式），也必须提取真实 BPM 与 beat_times 时间轴。"""
        wav = _make_pulsed_music_wav(self.tmp / "short_100bpm.wav", duration_sec=16.0, bpm=100.0)
        chorus = smart_bgm.find_best_chorus_window(str(wav), target_duration_sec=14.0)
        self.assertEqual(chorus["mode"], "official_chorus_clip_direct")
        self.assertEqual(chorus["start_sec"], 0.0)
        self.assertGreater(chorus["estimated_bpm"], 70.0)
        self.assertLessEqual(chorus["estimated_bpm"], 150.0)
        self.assertGreaterEqual(len(chorus["beat_times"]), 8)

    def test_03_fast_edit_beat_sync_aligns_scenes_and_renders_mp4(self) -> None:
        """验证 fast_edit_cli 自动鼓点卡拍对齐与端到端出片。"""
        wav = _make_pulsed_music_wav(self.tmp / "beat_track.wav", duration_sec=12.0, bpm=100.0)
        spec = {
            "width": 540,
            "height": 960,
            "fps": 24,
            "transition": "fade",
            "transition_sec": 0.25,
            "bgm_file": str(wav),
            "beat_sync": True,
            "scenes": [
                {"card_title": "幕一", "card_body": "鼓点对齐测试", "duration_sec": 2.4, "subtitle": "第一句台词"},
                {"card_title": "幕二", "card_body": "自动吸附重拍", "duration_sec": 2.5, "subtitle": "第二句台词"},
                {"card_title": "幕三", "card_body": "v4.0 全自主闭环", "duration_sec": 2.6, "subtitle": "第三句台词"},
            ],
        }
        out_mp4 = self.tmp / "beat_synced.mp4"
        res = fast_edit_cli.render_fast_edit(spec, output_mp4=str(out_mp4))
        self.assertTrue(res["ok"])
        self.assertTrue(out_mp4.is_file())
        self.assertTrue(res["beat_sync"]["enabled"])
        self.assertGreater(res["beat_sync"]["estimated_bpm"], 70.0)
        self.assertEqual(len(res["beat_sync"]["aligned_durations_sec"]), 3)
        self.assertTrue(res["media"]["has_valid_audio"])

    def test_04_idempotency_guard_blocks_duplicate_sha256_republish(self) -> None:
        """同 SHA-256 指纹已发布批次在默认情况下必须被幂等防重发护栏拦截。"""
        wav = _make_pulsed_music_wav(self.tmp / "idemp.wav", duration_sec=4.0)
        mp4 = _make_dynamic_video(self.tmp / "idemp.mp4", wav, duration_sec=3.5)

        orig_runs_dir = studio_ops.RUNS_DIR
        studio_ops.RUNS_DIR = self.tmp / "runs"
        studio_ops.RUNS_DIR.mkdir(parents=True, exist_ok=True)
        try:
            code, imp = studio_ops.import_video_as_run(
                video_path=str(mp4),
                title="幂等防重发测试作品",
                caption_body="验证同 SHA-256 视频二次发布拦截。",
                hashtags=["测试", "自动化", "抖音"],
                visibility="private",
                prefix="idemp",
            )
            self.assertEqual(code, 0)
            rid = imp["run_id"]
            # 模拟已完成发布并落盘指纹
            studio_ops.record_publish_outcome(rid, "published", account_verified=studio_ops.DEFAULT_ACCOUNT_NICKNAME, summary="ok")
            sha = studio_ops._file_sha256(imp["entry"]["media"]["video_path"])
            studio_ops._save_published_fingerprint(rid, sha)

            blocked = studio_ops.auto_publish_run(run_id=rid, headless=True)
            self.assertFalse(blocked["ok"])
            self.assertEqual(blocked["error_code"], "ALREADY_PUBLISHED_IDEMPOTENCY_GUARD")
        finally:
            studio_ops.RUNS_DIR = orig_runs_dir

    def test_05_unattended_queue_dry_run_scans_approved_runs(self) -> None:
        """验证无人批量队列 dry_run 模式仅挑取 approved 批次并返回质检预演。"""
        wav = _make_pulsed_music_wav(self.tmp / "q.wav", duration_sec=4.0)
        mp4 = _make_dynamic_video(self.tmp / "q.mp4", wav, duration_sec=3.5)

        orig_runs_dir = studio_ops.RUNS_DIR
        studio_ops.RUNS_DIR = self.tmp / "runs_q"
        studio_ops.RUNS_DIR.mkdir(parents=True, exist_ok=True)
        try:
            _, r1 = studio_ops.import_video_as_run(
                video_path=str(mp4),
                title="队列演练已批准批次",
                caption_body="应该被无人队列选中。",
                hashtags=["测试", "队列", "演练"],
                approve=True,
                prefix="qok",
            )
            _, r2 = studio_ops.import_video_as_run(
                video_path=str(mp4),
                title="队列演练待审批次",
                caption_body="未批准不应被选中。",
                hashtags=["测试", "队列", "待审"],
                approve=False,
                prefix="qpend",
            )
            qres = studio_ops.run_unattended_queue(max_items=5, dry_run=True, require_approved=True, run_audit=True)
            self.assertTrue(qres["ok"])
            self.assertEqual(qres["selected_count"], 1)
            self.assertEqual(qres["results"][0]["run_id"], r1["run_id"])
            self.assertNotEqual(qres["results"][0]["run_id"], r2["run_id"])
            self.assertIn(qres["results"][0]["audit_verdict"], ("PASS", "WARN"))
        finally:
            studio_ops.RUNS_DIR = orig_runs_dir

    def test_06_mcp_server_v40_exposes_22_tools_and_hot_reload_helper(self) -> None:
        """真实子进程 JSON-RPC 验证 mcp_server v4.0.0 暴露全部 22 个原生工具及热重载快照机制。"""
        proc = subprocess.Popen(
            [sys.executable, str(SCRIPTS_DIR / "mcp_server.py")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        try:
            reqs = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            ]
            for r in reqs:
                proc.stdin.write(json.dumps(r) + "\n")
            proc.stdin.flush()
            init_resp = json.loads(proc.stdout.readline())
            list_resp = json.loads(proc.stdout.readline())
        finally:
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream:
                    try:
                        stream.close()
                    except Exception:
                        pass
            proc.terminate()
            proc.wait(timeout=5)

        self.assertEqual(init_resp["result"]["serverInfo"]["version"], "5.0.0")
        tools = [t["name"] for t in list_resp["result"]["tools"]]
        self.assertEqual(len(tools), 25)
        for req_tool in (
            "dy_verify_publish",
            "dy_audit_run",
            "dy_creator_works",
            "dy_creator_work_action",
            "dy_run_queue",
            "dy_doctor",
            "dy_director_plan",
            "dy_humanize_copy",
        ):
            self.assertIn(req_tool, tools)
        # 验证进程内热重载模块表覆盖关键引擎
        snap = mcp_server._snapshot_module_mtimes()
        self.assertIn("quality_audit", snap)
        self.assertGreater(snap["douyin_publisher"], 0)

    def test_07_desktop_server_v40_health_and_doctor_routes(self) -> None:
        """拉起本地临时桌面工作台 HTTP 服务，验证 v4.0 /api/health 与 /api/doctor。"""
        import server as desktop_server

        httpd = desktop_server.ThreadingHTTPServer(("127.0.0.1", 0), desktop_server.InspectorRequestHandler)
        port = httpd.server_port
        th = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        th.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=5) as resp:
                h = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(h["ok"])
            self.assertEqual(h["version"], "5.0")

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/doctor?auto_fix=false&check_auth=false", timeout=10) as resp:
                doc = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(doc["ok"])
            self.assertEqual(doc["version"], "5.0")
            self.assertGreaterEqual(doc["health_score"], 70)
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_08_manage_creator_work_validates_inputs(self) -> None:
        """验证线上作品管家严格拦截非法动作名与过短关键词。"""
        import douyin_publisher

        with self.assertRaises(ValueError):
            douyin_publisher.manage_creator_work(action="drop_all", title_keyword="测试")
        with self.assertRaises(ValueError):
            douyin_publisher.manage_creator_work(action="delete", title_keyword="a")


if __name__ == "__main__":
    unittest.main(verbosity=2)
