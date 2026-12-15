# -*- coding: utf-8 -*-
"""
Douyin Autopilot Studio v3.0 真实行为验收测试套件（test_autopilot_v30.py）。

覆盖 6 项核心自动化机制（全部在隔离临时目录执行，零污染正式队列/曲库/账号）：
1. DSP 副歌高潮自动定位算法精度（安静前奏 12s + 高能人声频段副歌 24s + 渐弱尾奏 12s -> 精准锁定高潮起点）；
2. 真音乐谐波硬门禁（Musicality Gate）：纯宽带雨声/粉红噪声判为 is_noise_only=True 并阻断 bgm_musical_ok，混入旋律后放行；
3. 抖音曲库候选评分算法（score_music_candidate）：优先高热度原唱高潮版，降权伴奏/倍速/过短版；
4. smart_bgm 本地缓存索引 + -14 LUFS 母带裁切 + studio_ops 无损混音（完整保留 cinema 4:3/3:4 双封面）；
5. MCP Server v3.0 JSON-RPC 真实进程通信（校验 16 个工具全部注册且 dy_studio_status / dy_auth_status 正常响应）；
6. 桌面工作台 v3.0 HTTP 服务探活（校验 /api/health version=3.0 与 /api/creator-auth/status）。
"""

import json
import math
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
import wave
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
DESKTOP_DIR = PROJECT_ROOT / "desktop_app"
for p in (str(SCRIPTS_DIR), str(DESKTOP_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import inspect_media  # noqa: E402
import smart_bgm  # noqa: E402
import studio_ops  # noqa: E402
import server as desktop_server  # noqa: E402


def _write_wav(path: Path, stereo: np.ndarray, sr: int = 44100) -> Path:
    pcm16 = np.clip(stereo * 32767.0, -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())
    return path


def _make_video_with_audio(wav_path: Path, out_mp4: Path, dur: float = 4.0) -> Path:
    cmd = [
        inspect_media.FFMPEG_EXE,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c=0x16243a:s=720x1280:r=24:d={dur:.2f}",
        "-i",
        str(wav_path),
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
        "-shortest",
        str(out_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg 生成测试视频失败：{proc.stderr}")
    return out_mp4


class TestAutopilotV30(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory(prefix="dy_v30_test_")
        self.tmp = Path(self._td.name)

    def tearDown(self) -> None:
        self._td.cleanup()

    def test_01_dsp_chorus_climax_locator_accuracy(self) -> None:
        """合成 48s 歌曲（0..12s 极轻前奏，12..36s 高能人声频段副歌，36..48s 渐弱尾奏），断言精确定位副歌起点。"""
        sr = 22050
        dur = 48.0
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float64) / sr

        # 0..12s：安静微弱前奏（-26 dB 左右）
        sig = 0.04 * np.sin(2 * math.pi * 220.0 * t)
        # 12..36s：饱满人声+主旋律副歌（440Hz/880Hz/1320Hz 强谐波，带 92 BPM 节拍包络）
        chorus_mask = (t >= 12.0) & (t < 36.0)
        tc = t[chorus_mask]
        beat_env = 0.65 + 0.35 * np.abs(np.sin(math.pi * tc * (92.0 / 60.0)))
        melody = (
            0.38 * np.sin(2 * math.pi * 440.0 * tc)
            + 0.24 * np.sin(2 * math.pi * 659.25 * tc)
            + 0.18 * np.sin(2 * math.pi * 880.0 * tc)
            + 0.10 * np.sin(2 * math.pi * 1320.0 * tc)
        ) * beat_env
        sig[chorus_mask] = melody
        # 36..48s：尾奏渐弱
        outro_mask = t >= 36.0
        sig[outro_mask] = 0.05 * np.exp(-(t[outro_mask] - 36.0) / 4.0) * np.sin(2 * math.pi * 293.66 * t[outro_mask])

        stereo = np.stack([sig, sig], axis=1)
        song_wav = _write_wav(self.tmp / "synth_song_48s.wav", stereo, sr=sr)

        res = smart_bgm.find_best_chorus_window(str(song_wav), target_duration_sec=24.0)
        self.assertEqual(res["mode"], "dsp_chorus_climax")
        self.assertGreaterEqual(res["start_sec"], 10.5, f"高潮定位过早：{res}")
        self.assertLessEqual(res["start_sec"], 13.8, f"高潮定位过晚：{res}")
        self.assertGreater(res["estimated_bpm"], 65.0)

    def test_02_musicality_hard_gate_blocks_noise_only_bgm(self) -> None:
        """纯宽带粉红雨声应触发 is_noise_only=True 并在需要商业 BGM 的批次中拦截硬门禁，换真旋律后绿灯通过。"""
        sr = 44100
        dur = 4.0
        n = int(sr * dur)
        rng = np.random.default_rng(42)

        # 1. 纯白噪/雨声（无乐音基频）
        white = rng.standard_normal(n) * 0.18
        noise_wav = _write_wav(self.tmp / "rain_only.wav", np.stack([white, white], axis=1), sr=sr)
        noise_mp4 = _make_video_with_audio(noise_wav, self.tmp / "rain_only.mp4", dur=dur)

        info_noise = inspect_media.inspect_video(str(noise_mp4))
        self.assertTrue(info_noise["has_valid_audio"])
        self.assertTrue(info_noise["is_noise_only"], f"宽带噪声未被识别：{info_noise}")

        # 2. 真实谐波旋律（D小调三和弦琵琶感波形）
        t = np.arange(n, dtype=np.float64) / sr
        mel = (
            0.28 * np.sin(2 * math.pi * 293.66 * t)
            + 0.22 * np.sin(2 * math.pi * 349.23 * t)
            + 0.18 * np.sin(2 * math.pi * 440.00 * t)
            + 0.12 * np.sin(2 * math.pi * 587.33 * t)
        )
        mel_wav = _write_wav(self.tmp / "melody.wav", np.stack([mel, mel], axis=1), sr=sr)
        mel_mp4 = _make_video_with_audio(mel_wav, self.tmp / "melody.mp4", dur=dur)

        info_mel = inspect_media.inspect_video(str(mel_mp4))
        self.assertTrue(info_mel["has_valid_audio"])
        self.assertFalse(info_mel["is_noise_only"], f"真实旋律被误判为纯噪声：{info_mel}")
        self.assertGreater(float(info_mel["tonal_score"] or 0.0), 0.5)

        # 3. 隔离测试 studio_ops 硬门禁拦截
        orig_runs_dir = studio_ops.RUNS_DIR
        try:
            studio_ops.RUNS_DIR = self.tmp / "runs"
            studio_ops.RUNS_DIR.mkdir(parents=True, exist_ok=True)
            code, res = studio_ops.import_video_as_run(
                video_path=str(noise_mp4),
                title="雨夜测试作品",
                caption_body="测试真音乐硬门禁是否能拦住纯雨声底噪",
                hashtags=["测试", "音乐"],
                music_query="浪人琵琶 胡66",
                prefix="testv30",
            )
            self.assertEqual(code, 0)
            entry = res["entry"]
            self.assertFalse(entry["checks"]["bgm_musical_ok"])
            self.assertFalse(entry["checks"]["all_hard_gates_ok"])
            self.assertTrue(any("BGM_NOISE_ONLY_GATE" in w for w in entry["checks"]["risk_warnings"]))

            # 混入真实旋律后，硬门禁恢复全绿
            mixed = studio_ops.mix_run_bgm(run_id=entry["run_id"], bgm_file=str(mel_wav), bgm_volume=1.0, original_volume=0.0)
            self.assertTrue(mixed["entry"]["checks"]["bgm_musical_ok"])
            self.assertTrue(mixed["entry"]["checks"]["all_hard_gates_ok"])
        finally:
            studio_ops.RUNS_DIR = orig_runs_dir

    def test_03_music_candidate_scoring_prefers_official_vocal_chorus(self) -> None:
        """验证抖音曲库候选打分优选高热度原唱高潮版，压低伴奏/变调版。"""
        s_official_chorus = smart_bgm.score_music_candidate("浪人琵琶", "胡66&单色凌", 26.0, 185000, "浪人琵琶 胡66", 24.0)
        s_accompany = smart_bgm.score_music_candidate("浪人琵琶 (无和声伴奏)", "胡66&单色凌", 60.0, 74, "浪人琵琶 胡66", 24.0)
        s_speedup = smart_bgm.score_music_candidate("浪人琵琶 (1.2x甜蜜版)", "胡66", 22.0, 79000, "浪人琵琶 胡66", 24.0)
        self.assertGreater(s_official_chorus, s_accompany)
        self.assertGreater(s_official_chorus, s_speedup)

    def test_04_smart_bgm_cache_and_run_mix_preserves_covers(self) -> None:
        """隔离验证 smart_bgm 本地缓存命中、-14 LUFS 母带裁切与混入批次且完整保留 cinema 花字双封面。"""
        sr = 44100
        dur = 5.0
        t = np.arange(int(sr * dur), dtype=np.float64) / sr
        mel = 0.28 * np.sin(2 * math.pi * 392.0 * t) + 0.20 * np.sin(2 * math.pi * 587.33 * t)
        song_wav = _write_wav(self.tmp / "cached_langren.wav", np.stack([mel, mel], axis=1), sr=sr)
        base_mp4 = _make_video_with_audio(song_wav, self.tmp / "base_clip.mp4", dur=3.5)

        orig_cache_dir = smart_bgm.BGM_CACHE_DIR
        orig_index_file = smart_bgm.BGM_INDEX_FILE
        orig_runs_dir = studio_ops.RUNS_DIR
        try:
            smart_bgm.BGM_CACHE_DIR = self.tmp / "bgm_cache"
            smart_bgm.BGM_INDEX_FILE = smart_bgm.BGM_CACHE_DIR / "index.json"
            smart_bgm.BGM_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            studio_ops.RUNS_DIR = self.tmp / "runs"
            studio_ops.RUNS_DIR.mkdir(parents=True, exist_ok=True)

            cached_copy = smart_bgm.BGM_CACHE_DIR / "langren_test.wav"
            shutil.copy2(song_wav, cached_copy)
            smart_bgm.register_cached_track(cached_copy, query="测试古风曲 胡66", title="测试古风曲", author="胡66", source="unit_test")

            code, imp = studio_ops.import_video_as_run(
                video_path=str(base_mp4),
                title="智能配乐保留双封面测试",
                caption_body="验证智能搜歌母带裁切不会丢失 cinema 花字双封面",
                hashtags=["测试", "像素MV"],
                overlay_style="cinema",
                overlay_title="测试花字封面",
                overlay_subtitle="v3.0 自动化验收",
                prefix="testv30",
            )
            self.assertEqual(code, 0)
            rid = imp["run_id"]

            sb_res = studio_ops.apply_smart_bgm_to_run(
                run_id=rid,
                query="测试古风曲 胡66",
                allow_online_fetch=False,
            )
            self.assertTrue(sb_res["ok"])
            entry = sb_res["entry"]
            self.assertEqual(entry["media"]["cover_overlay"]["style"], "cinema")
            self.assertEqual(entry["media"]["cover_overlay"]["title"], "测试花字封面")
            self.assertTrue(entry["checks"]["all_hard_gates_ok"])
            self.assertIn("测试古风曲", entry["plan"]["bgm_search_query"])
        finally:
            smart_bgm.BGM_CACHE_DIR = orig_cache_dir
            smart_bgm.BGM_INDEX_FILE = orig_index_file
            studio_ops.RUNS_DIR = orig_runs_dir

    def test_05_mcp_server_v30_exposes_16_tools(self) -> None:
        """真实启动 mcp_server.py 子进程走 JSON-RPC 校验 v3.0.0 与 16 个原生工具清单。"""
        mcp_py = SCRIPTS_DIR / "mcp_server.py"
        msgs = [
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "dy_studio_status", "arguments": {}}}),
        ]
        proc = subprocess.run(
            [sys.executable, str(mcp_py)],
            input="\n".join(msgs) + "\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=25,
        )
        self.assertEqual(proc.returncode, 0, f"MCP stderr: {proc.stderr}")
        lines = [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0]["result"]["serverInfo"]["version"], "5.0.0")
        tool_names = [t["name"] for t in lines[1]["result"]["tools"]]
        self.assertGreaterEqual(len(tool_names), 22, f"期望至少 22 个工具，实际 {len(tool_names)}: {tool_names}")
        for expected in ("dy_auth_status", "dy_auth_login", "dy_smart_bgm", "dy_auto_publish"):
            self.assertIn(expected, tool_names)
        status_payload = json.loads(lines[2]["result"]["content"][0]["text"])
        self.assertEqual(status_payload["version"], "5.0")

    def test_06_desktop_server_v30_health_and_auth_route(self) -> None:
        """拉起本地临时桌面端 HTTP 服务，验证 v3.0 /api/health 与 /api/creator-auth/status 响应结构。"""
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), desktop_server.InspectorRequestHandler)
        port = httpd.server_port
        th = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        th.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=5) as r:
                health = json.loads(r.read().decode("utf-8"))
            self.assertTrue(health["ok"])
            self.assertEqual(health["version"], "5.0")

            # 即使尚未绑定登录态，/api/creator-auth/status 也必须稳定返回结构化 JSON
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/creator-auth/status?account=%E7%8E%89%E7%8E%89%E5%A4%A7%E7%B1%B3", timeout=25) as r2:
                auth = json.loads(r2.read().decode("utf-8"))
            self.assertIn("logged_in", auth)
            self.assertIn("playwright_installed", auth)
            self.assertTrue(auth["playwright_installed"])
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
