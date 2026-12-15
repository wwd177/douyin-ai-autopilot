#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
真实播放数据复盘闭环与 16:9 多平台解耦交付行为验收测试 (test_growth_and_decoupling.py)
"""

import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request
import wave
from pathlib import Path

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from analytics_feedback import (
    analyze_works_feedback,
    ingest_creator_works,
    parse_metric_int,
    parse_metric_pct,
)
from multi_platform_export import export_multi_platform_bundle
from studio_ops import RUNS_DIR, import_video_as_run


def _make_16x9_sample_mp4_and_cover(tmp_dir: Path) -> tuple[Path, Path]:
    from inspect_media import FFMPEG_EXE

    mp4 = tmp_dir / "sample_16x9.mp4"
    wav = tmp_dir / "tone.wav"
    sr = 22050
    buf = bytearray()
    for i in range(int(sr * 1.5)):
        v = 0.25 * math.sin(2 * math.pi * 293.66 * (i / sr))
        buf.extend(struct.pack("<h", int(v * 32767)))
    with wave.open(str(wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(buf))

    subprocess.run(
        [
            FFMPEG_EXE, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30:duration=1.5",
            "-i", str(wav),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
            str(mp4),
        ],
        check=True,
    )
    cover = tmp_dir / "cover_src.png"
    im = Image.new("RGB", (1920, 1080), (24, 38, 72))
    im.save(cover)
    return mp4, cover


def test_1_analytics_parsing_ingestion_and_experiment_branching() -> None:
    assert parse_metric_int("-") is None
    assert parse_metric_int("168") == 168
    assert parse_metric_int("1.2w") == 12000
    assert parse_metric_pct("-") is None
    assert parse_metric_pct("60.49%") == 60.49
    assert parse_metric_pct("0%") == 0.0

    tmp = Path(tempfile.mkdtemp(prefix="metrics_test_"))
    try:
        hist_fp = tmp / "works_metrics_history.json"
        # 1) 真实低完播、高跳出场景（还原线上《发如雪》60.49% / 0% 与《座位》38.46% / 7.69%）
        sample_works = [
            {
                "title": "把回忆拼好给你 · 隔着雨窗各画半颗心 #把回忆拼好给你 #像素动画",
                "publish_time": "2026年12月12日 20:40",
                "visibility": "公开",
                "is_private": False,
                "review_state": "审核中",
                "metrics": {"play": "-", "like": "-", "finish_rate": "-", "bounce_2s_rate": "-"},
            },
            {
                "title": "凌晨画完这段雨夜车站，配《座位》刚好 #座位 #像素画",
                "publish_time": "2026年12月11日 17:38",
                "visibility": "公开",
                "is_private": False,
                "review_state": "已发布",
                "metrics": {"play": "9", "like": "0", "finish_rate": "7.69%", "bounce_2s_rate": "38.46%"},
            },
            {
                "title": "60秒大师导演版《发如雪》 #发如雪 #像素动画",
                "publish_time": "2026年12月10日 20:54",
                "visibility": "公开",
                "is_private": False,
                "review_state": "已发布",
                "metrics": {"play": "168", "like": "5", "finish_rate": "0%", "bounce_2s_rate": "60.49%"},
            },
            {
                "title": "私密测试草稿",
                "publish_time": "2026年12月09日 21:00",
                "visibility": "仅自己可见",
                "is_private": True,
                "review_state": "已发布",
                "metrics": {"play": "1", "like": "0", "finish_rate": "100%", "bounce_2s_rate": "0%"},
            },
        ]
        r1 = ingest_creator_works(sample_works, history_path=hist_fp, observed_at="2026-12-12 21:20:00")
        assert r1["ok"] and r1["added"] == 4 and r1["updated"] == 0
        rep = r1["report"]
        # 私密稿和审核中作品不污染统计池，仅统计 2 条已曝光公开作品
        assert rep["evaluated_count"] == 2
        assert rep["pending_count"] == 1
        assert rep["status"] == "needs_hook_and_duration_fix"
        nxt = rep["next_experiment"]
        assert nxt["hook_strategy"] == "instant_0s_action_hook"
        assert nxt["title_delay_sec"] == 0.0
        assert nxt["recommended_duration_sec"] == 25.0
        assert nxt["enable_ab_short_test"] is True

        # 2) 二次幂等更新不重复增加记录，仅更新快照
        r2 = ingest_creator_works(sample_works, history_path=hist_fp, observed_at="2026-12-12 22:00:00")
        assert r2["added"] == 0 and r2["updated"] == 4 and r2["total_works"] == 4

        # 3) 正向胜出分支验证（高完播 + 低跳出 -> 不再压回 25s）
        winner_rep = analyze_works_feedback([
            {
                "title": "胜出测试作品",
                "publish_time": "2026年12月15日 12:05",
                "is_private": False,
                "latest_metrics": {"play": 1850, "like": 140, "finish_rate_pct": 34.5, "bounce_2s_rate_pct": 24.0},
            }
        ])
        assert winner_rep["status"] == "winner"
        assert winner_rep["next_experiment"]["winner_signal"] is True
        assert winner_rep["next_experiment"]["recommended_duration_sec"] == 38.0

        # 4) 零数据冷启动边界验证
        cold_rep = analyze_works_feedback([])
        assert cold_rep["status"] == "cold_start" and cold_rep["evaluated_count"] == 0
        print("[PASS] test_1_analytics_parsing_ingestion_and_experiment_branching")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_2_multi_platform_16x9_bundle_export() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="mp_export_test_"))
    try:
        mp4, cover = _make_16x9_sample_mp4_and_cover(tmp)
        bundle = export_multi_platform_bundle(
            video_path=mp4,
            cover_source=cover,
            export_root=tmp / "exports",
            title="把回忆拼好给你 · 16:9 像素短片",
            caption_body="傍晚画完隔着玻璃碰指尖这一段，顺着原唱听着挺舒服。",
            hashtags=["把回忆拼好给你", "王贰浪", "像素动画"],
            song_title="把回忆拼好给你",
            artist="王贰浪",
        )
        assert bundle["ok"] is True
        assert bundle["source_media"]["resolution"] == "1920x1080"
        assert bundle["source_media"]["aspect_ratio"] == "16:9"
        assert len(bundle["source_media"]["video_sha256"]) == 64

        bili = bundle["platforms"]["bilibili"]
        assert Path(bili["video_file"]).is_file()
        assert Path(bili["cover_file"]).is_file()
        assert bili["cover_size"] == [1920, 1080], f"B 站 16:9 封面尺寸异常：{bili['cover_size']}"
        assert (Path(bili["video_file"]).parent / "README_UPLOAD.txt").is_file()
        assert len(bili["tags"]) >= 4

        dy = bundle["platforms"]["douyin"]
        assert Path(dy["cover_4x3_file"]).is_file() and Path(dy["cover_3x4_file"]).is_file()
        assert dy["cover_4x3_size"][0] > dy["cover_4x3_size"][1]
        assert dy["cover_3x4_size"][1] > dy["cover_3x4_size"][0]

        xhs = bundle["platforms"]["xiaohongshu"]
        assert Path(xhs["cover_3x4_file"]).is_file()
        assert len(xhs["title"]) <= 20
        assert Path(bundle["manifest_path"]).is_file()
        print("[PASS] test_2_multi_platform_16x9_bundle_export (bilibili=1920x1080, douyin=4:3+3:4, xhs=3:4)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_3_cli_and_desktop_api_integration() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="cli_growth_test_"))
    created_run_id = ""
    srv = None
    try:
        # 1) CLI metrics-report 子进程验证
        p_mr = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "autopilot_cli.py"), "metrics-report"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        assert p_mr.returncode == 0, f"metrics-report 失败：{p_mr.stderr}"
        mr_data = json.loads(p_mr.stdout)
        assert mr_data["ok"] is True and "next_experiment" in mr_data

        # 2) 创建临时 16:9 批次并经 CLI export-platforms 导出
        mp4, cover = _make_16x9_sample_mp4_and_cover(tmp)
        code, imp = import_video_as_run(
            video_path=str(mp4),
            title="跨平台导出集成测试",
            caption_body="测试 16:9 通用多平台导出链路。",
            hashtags=["像素动画", "音乐MV"],
            cover_source=str(cover),
            overlay_style="none",
            prefix="testmp",
            approve=False,
        )
        assert code == 0 and imp["ok"]
        created_run_id = imp["run_id"]

        p_ep = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "autopilot_cli.py"), "export-platforms", "--run-id", created_run_id],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        assert p_ep.returncode == 0, f"export-platforms CLI 失败：{p_ep.stderr}"
        ep_data = json.loads(p_ep.stdout)
        assert ep_data["ok"] is True
        assert set(ep_data["bundle"]["platforms"].keys()) == {"bilibili", "douyin", "xiaohongshu"}

        # 3) 桌面服务 /api/metrics-report 与 /api/export-platforms 真实 HTTP 验收
        srv = subprocess.Popen(
            [sys.executable, str(PROJECT_ROOT / "desktop_app" / "server.py"), "--port", "0", "--no-autoshutdown"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
        )
        assert srv.stdout is not None
        boot = json.loads(srv.stdout.readline())
        base_url = boot["url"]
        with urllib.request.urlopen(f"{base_url}api/metrics-report", timeout=5) as resp:
            h_mr = json.loads(resp.read().decode("utf-8"))
            assert h_mr["ok"] is True and "next_experiment" in h_mr

        req = urllib.request.Request(
            f"{base_url}api/export-platforms",
            data=json.dumps({"run_id": created_run_id, "platforms": ["bilibili", "xiaohongshu"]}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            h_ep = json.loads(resp.read().decode("utf-8"))
            assert h_ep["ok"] is True and set(h_ep["bundle"]["platforms"].keys()) == {"bilibili", "xiaohongshu"}

        print("[PASS] test_3_cli_and_desktop_api_integration")
    finally:
        if srv is not None:
            srv.terminate()
            srv.wait(timeout=5)
            if srv.stdout:
                srv.stdout.close()
            if srv.stderr:
                srv.stderr.close()
        if created_run_id and (RUNS_DIR / created_run_id).is_dir():
            shutil.rmtree(RUNS_DIR / created_run_id, ignore_errors=True)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    test_1_analytics_parsing_ingestion_and_experiment_branching()
    test_2_multi_platform_16x9_bundle_export()
    test_3_cli_and_desktop_api_integration()
    print("\nALL 3 GROWTH ANALYTICS & MULTI-PLATFORM DECOUPLING TESTS PASSED!")
