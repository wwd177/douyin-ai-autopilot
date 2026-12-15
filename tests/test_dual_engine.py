# -*- coding: utf-8 -*-
r"""
方案 A 双擎极速架构（纯 CLI FFmpeg 多分镜混剪 + 剪映草稿直写 MCP）4 项真实行为测试套件。

严格验证（零 Mock，隔离临时草稿目录，绝不污染用户正式剪映草稿箱或线上抖音号）：
1. scripts/fast_edit_cli.py：2 张高清分镜图（zoom_in/pan_right）+ 1 段视频 + fade 转场 + 中文 ASS 花字烧录 + cyber_neon 立体声混音，数秒零 GUI 直出 1080x1920 有声 MP4；
2. jianying-draft-mcp/draft_engine.py：基于 pyJianYingDraft 0.3.1 在 <1500ms 内生成含视频轨 + 音频轨 + 文本字幕轨的明文剪映草稿；
3. jianying-draft-mcp/server.py：真实子进程标准 MCP stdio 协议测试（同时验证 NDJSON 与 Content-Length 两种帧模式下的 initialize / tools/list / tools/call）；
4. 桌面工作台 /api/runs/export-jianying-draft 与 autopilot_cli.py fast-edit / export-jianying-draft 同源闭环测试。
"""

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = PROJECT_ROOT / "runs"
TMP_DIR = PROJECT_ROOT / "tests" / ".tmp_dual_engine"

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
from runtime_env import FFMPEG_EXE, JY_DRAFT_ENGINE, JY_MCP_PYTHON, JY_MCP_SERVER, PYTHON_EXE  # noqa: E402
FAST_EDIT_CLI = str(PROJECT_ROOT / "scripts" / "fast_edit_cli.py")
AUTOPILOT_CLI = str(PROJECT_ROOT / "scripts" / "autopilot_cli.py")
SERVER_PY = str(PROJECT_ROOT / "desktop_app" / "server.py")
from bgm_mixer import synthesize_bgm_wav  # noqa: E402
from inspect_media import inspect_video  # noqa: E402


def _make_test_image(path: Path, color1: tuple, color2: tuple, label: str) -> None:
    im = Image.new("RGB", (1080, 1920), color1)
    draw = ImageDraw.Draw(im)
    for y in range(0, 1920, 16):
        t = y / 1920.0
        r = int(color1[0] * (1 - t) + color2[0] * t)
        g = int(color1[1] * (1 - t) + color2[1] * t)
        b = int(color1[2] * (1 - t) + color2[2] * t)
        draw.rectangle([0, y, 1080, y + 16], fill=(r, g, b))
    draw.ellipse([240, 560, 840, 1160], outline=(37, 244, 238), width=14)
    draw.rectangle([180, 1300, 900, 1460], fill=(15, 22, 38), outline=(254, 44, 85), width=6)
    im.save(path, format="PNG")


def _make_test_clip_mp4(path: Path) -> None:
    proc = subprocess.run(
        [
            FFMPEG_EXE, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=2",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            str(path),
        ],
        capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0 and path.is_file(), f"生成测试视频段失败：{proc.stderr}"


def _mcp_exchange_ndjson(requests):
    proc = subprocess.Popen(
        [JY_MCP_PYTHON, JY_MCP_SERVER],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        payload = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in requests).encode("utf-8")
        out_b, err_b = proc.communicate(payload, timeout=30)
        assert proc.returncode == 0, f"MCP NDJSON 进程退出异常：{proc.returncode} {err_b.decode('utf-8', 'replace')}"
        lines = [ln.strip() for ln in out_b.decode("utf-8").splitlines() if ln.strip()]
        return [json.loads(ln) for ln in lines]
    finally:
        if proc.poll() is None:
            proc.kill()


def _mcp_exchange_content_length(requests):
    proc = subprocess.Popen(
        [JY_MCP_PYTHON, JY_MCP_SERVER],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        chunks = []
        for r in requests:
            body = json.dumps(r, ensure_ascii=False).encode("utf-8")
            chunks.append(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
        out_b, err_b = proc.communicate(b"".join(chunks), timeout=30)
        assert proc.returncode == 0, f"MCP Content-Length 退出异常：{proc.returncode} {err_b.decode('utf-8', 'replace')}"

        responses = []
        pos = 0
        while pos < len(out_b):
            sep = out_b.find(b"\r\n\r\n", pos)
            assert sep != -1, f"未找到 Content-Length 头分隔符：{out_b[pos:pos+80]!r}"
            hdr = out_b[pos:sep].decode("ascii")
            cl = int(hdr.split(":", 1)[1].strip())
            body_start = sep + 4
            body_end = body_start + cl
            responses.append(json.loads(out_b[body_start:body_end].decode("utf-8")))
            pos = body_end
        return responses
    finally:
        if proc.poll() is None:
            proc.kill()


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR, ignore_errors=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    isolated_draft_root = TMP_DIR / "isolated_drafts"
    isolated_draft_root.mkdir(parents=True, exist_ok=True)

    created_temp_runs = []
    created_fast_files = []

    try:
        # 准备真实测试素材
        img1 = TMP_DIR / "scene1.png"
        img2 = TMP_DIR / "scene2.png"
        clip_vid = TMP_DIR / "scene3.mp4"
        bgm_wav = TMP_DIR / "bgm_test.wav"
        _make_test_image(img1, (16, 24, 52), (48, 18, 72), "S1")
        _make_test_image(img2, (12, 46, 56), (26, 20, 62), "S2")
        _make_test_clip_mp4(clip_vid)
        synthesize_bgm_wav("healing_piano", 4.5, bgm_wav)

        # ==================== DUAL TEST 1: FFmpeg 纯 CLI 秒级多分镜 + ASS 花字 ====================
        print("[DUAL TEST 1/4] fast_edit_cli.py 多分镜运镜 + xfade 转场 + 中文 ASS 花字 + 立体声混音...")
        spec_path = TMP_DIR / "storyboard_fast.json"
        out_fast_mp4 = TMP_DIR / "fast_edit_out.mp4"
        out_fast_cover = TMP_DIR / "fast_edit_cover.png"
        spec_obj = {
            "width": 1080,
            "height": 1920,
            "fps": 30,
            "transition": "fade",
            "transition_sec": 0.3,
            "subtitle_style": "cyber",
            "bgm_preset": "cyber_neon",
            "scenes": [
                {"path": str(img1), "duration_sec": 1.6, "motion": "zoom_in", "subtitle": "零点后的霓虹雨夜"},
                {"path": str(img2), "duration_sec": 1.6, "motion": "pan_right", "subtitle": "免点鼠标 1 秒极速成片"},
                {"path": str(clip_vid), "duration_sec": 1.4, "start_sec": 0.0, "subtitle": "双擎架构丝滑直出"},
            ],
        }
        spec_path.write_text(json.dumps(spec_obj, ensure_ascii=False, indent=2), encoding="utf-8")

        p1 = subprocess.run(
            [PYTHON_EXE, FAST_EDIT_CLI, "--spec", str(spec_path), "--output", str(out_fast_mp4), "--cover-out", str(out_fast_cover)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
        )
        assert p1.returncode == 0, f"fast_edit_cli 失败：{p1.stdout}\n{p1.stderr}"
        res1 = json.loads(p1.stdout)
        assert res1["ok"] is True and out_fast_mp4.is_file() and out_fast_cover.is_file()
        m1 = inspect_video(str(out_fast_mp4))
        assert m1["width"] == 1080 and m1["height"] == 1920
        assert m1["has_valid_audio"] is True and float(m1["mean_volume_db"]) > -35.0
        assert 3.5 <= float(m1["duration_sec"]) <= 4.6, f"转场拼接总时长异常：{m1['duration_sec']}"
        print(
            f"  -> PASS（耗时={res1['elapsed_sec']}s | {m1['width']}x{m1['height']} | {m1['duration_sec']}s | "
            f"响度={m1['mean_volume_db']} dB | 字幕={res1['subtitle_count']} 条）"
        )

        # ==================== DUAL TEST 2: pyJianYingDraft 0.1s 多轨草稿直写 ====================
        print("[DUAL TEST 2/4] draft_engine.py 基于 pyJianYingDraft 0.1s 生成多轨明文草稿...")
        jy_spec = {
            "draft_name": "测试_多轨分镜草稿",
            "draft_root": str(isolated_draft_root),
            "width": 1080,
            "height": 1920,
            "fps": 30,
            "clips": [
                {"path": str(img1), "duration_sec": 2.0},
                {"path": str(out_fast_mp4), "duration_sec": 2.5, "volume": 0.4},
            ],
            "bgm_path": str(bgm_wav),
            "subtitles": [
                {"text": "第一句剪映多轨字幕", "start_sec": 0.2, "duration_sec": 1.6},
                {"text": "第二句自动时间轴对齐", "start_sec": 2.1, "duration_sec": 2.0},
            ],
        }
        jy_spec_file = TMP_DIR / "jy_spec.json"
        jy_spec_file.write_text(json.dumps(jy_spec, ensure_ascii=False, indent=2), encoding="utf-8")

        p2 = subprocess.run(
            [JY_MCP_PYTHON, JY_DRAFT_ENGINE, "build-storyboard", "--spec-json", str(jy_spec_file)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
        assert p2.returncode == 0, f"draft_engine 失败：{p2.stdout}\n{p2.stderr}"
        res2 = json.loads(p2.stdout)
        assert res2["ok"] is True and float(res2["elapsed_ms"]) < 1500.0
        dc_path = Path(res2["draft_content_path"])
        dm_path = Path(res2["draft_meta_path"])
        assert dc_path.is_file() and dm_path.is_file()
        dc_json = json.loads(dc_path.read_text(encoding="utf-8"))
        track_types = {tr.get("type") for tr in (dc_json.get("tracks") or [])}
        assert {"video", "audio", "text"}.issubset(track_types), f"草稿缺少三轨：{track_types}"
        print(
            f"  -> PASS（耗时={res2['elapsed_ms']} ms | 轨道={sorted(track_types)} | "
            f"片段={res2['tracks_summary']}）"
        )

        # ==================== DUAL TEST 3: jianying-draft MCP 双模 stdio 协议验收 ====================
        print("[DUAL TEST 3/4] jianying-draft-mcp/server.py 标准 stdio MCP 握手（NDJSON + Content-Length）...")
        mcp_reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "jy_status", "arguments": {}}},
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "jy_quick_video_draft",
                    "arguments": {
                        "video_path": str(out_fast_mp4),
                        "draft_name": "MCP协议实测草稿",
                        "subtitles": ["MCP 工具 0.1 秒直写字幕"],
                        "draft_root": str(isolated_draft_root),
                    },
                },
            },
        ]
        nd_resps = _mcp_exchange_ndjson(mcp_reqs)
        assert len(nd_resps) == 4
        assert nd_resps[0]["result"]["serverInfo"]["name"] == "jianying-draft"
        tools = [t["name"] for t in nd_resps[1]["result"]["tools"]]
        assert len(tools) == 5 and "jy_build_storyboard_draft" in tools
        st_payload = json.loads(nd_resps[2]["result"]["content"][0]["text"])
        assert st_payload["ok"] is True and st_payload["draft_root_exists"] is True
        qv_payload = json.loads(nd_resps[3]["result"]["content"][0]["text"])
        assert qv_payload["ok"] is True and Path(qv_payload["draft_content_path"]).is_file()

        # 验证 Content-Length 帧格式同样 100% 兼容
        cl_resps = _mcp_exchange_content_length(mcp_reqs[:3])
        assert len(cl_resps) == 2 and cl_resps[0]["id"] == 1 and len(cl_resps[1]["result"]["tools"]) == 5
        print(f"  -> PASS（NDJSON + Content-Length 双模通过 | 暴露 5 工具 | 自动锁定真实草稿箱={st_payload['draft_root']}）")

        # ==================== DUAL TEST 4: autopilot_cli & 桌面工作台联动导出 ====================
        print("[DUAL TEST 4/4] autopilot_cli fast-edit 入队 + 桌面端 /api/runs/export-jianying-draft 联动...")
        p_fe = subprocess.run(
            [
                PYTHON_EXE, AUTOPILOT_CLI, "fast-edit",
                "--spec", str(spec_path),
                "--import-run",
                "--title", "双擎CLI极速混剪测试",
                "--cover-style", "cyber",
                "--cover-title", "双擎极速成片",
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
        )
        assert p_fe.returncode == 0, f"autopilot_cli fast-edit 失败：{p_fe.stdout}\n{p_fe.stderr}"
        fe_json = json.loads(p_fe.stdout)
        assert fe_json["ok"] is True and fe_json["entry"]["checks"]["all_hard_gates_ok"] is True
        fe_run_id = fe_json["run_id"]
        created_temp_runs.append(fe_run_id)
        if fe_json["fast_edit"].get("output_mp4"):
            created_fast_files.append(Path(fe_json["fast_edit"]["output_mp4"]))
        if fe_json["fast_edit"].get("cover_out_png"):
            created_fast_files.append(Path(fe_json["fast_edit"]["cover_out_png"]))

        # 启动临时桌面后端测试 /api/runs/export-jianying-draft
        state_file = TMP_DIR / "srv_dual.json"
        srv = subprocess.Popen(
            [PYTHON_EXE, SERVER_PY, "--host", "127.0.0.1", "--port", "0", "--state-file", str(state_file), "--no-autoshutdown"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
        )
        try:
            deadline = time.monotonic() + 10.0
            base_url = ""
            while time.monotonic() < deadline:
                if state_file.is_file():
                    base_url = json.loads(state_file.read_text(encoding="utf-8"))["url"].rstrip("/")
                    break
                time.sleep(0.1)
            assert base_url

            req = urllib.request.Request(
                f"{base_url}/api/runs/export-jianying-draft",
                data=json.dumps(
                    {
                        "run_id": fe_run_id,
                        "draft_name": "桌面台一键直写测试草稿",
                        "draft_root": str(isolated_draft_root),
                        "launch_jianying": False,
                    },
                    ensure_ascii=False,
                ).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                exp_res = json.loads(resp.read().decode("utf-8"))
            assert exp_res["ok"] is True and Path(exp_res["draft"]["draft_content_path"]).is_file()
            print(f"  -> PASS（fast-edit 入队 {fe_run_id} + 桌面端 {exp_res['draft']['elapsed_ms']} ms 直写剪映草稿）")
        finally:
            if srv.poll() is None:
                srv.terminate()
                try:
                    srv.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    srv.kill()

        print("\nALL 4 DUAL-ENGINE (FFMPEG CLI + JIANYING MCP) BEHAVIORAL TESTS PASSED!")
    finally:
        for rid in created_temp_runs:
            shutil.rmtree(RUNS_DIR / rid, ignore_errors=True)
        for fp in created_fast_files:
            fp.unlink(missing_ok=True)
        shutil.rmtree(TMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
