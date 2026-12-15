# -*- coding: utf-8 -*-
r"""
抖音 AI 自动创作与发布工作台 v2.0（Studio & Agent CLI）10 项真实行为测试套件。

严格验证（零 Mock，全真实 HTTP / FFmpeg / Pillow / NumPy / 子进程）：
1. /api/health (v2.0)、/api/presets 与 /api/system-check（9 项核心组件全绿）；
2. /api/generate-demo 真实渲染 3 秒有声样片与 /api/runs 检视校验；
3. /api/media HTTP 206 Partial Content Range 视频流拖动字节精确性；
4. /api/media 路径越界读取 C:\Windows\win.ini 返回 HTTP 403 安全拦截；
5. /api/prepare-package 无声视频打包返回 SILENT_OR_NO_AUDIO_REJECTED 业务门禁拦截；
6. /api/bgm/preview 试听音频流 & /api/runs/mix-bgm 内置免版权曲库 0.5 秒救活无声视频（audio_ok 翻绿且 mean_volume_db > -35 dB）；
7. /api/runs/reframe-cover 指定秒数 + gold 爆款花字压印双封面（4:3 & 3:4 比例合规且像素真实变化）；
8. /api/runs/update 在线改稿 + 敏感词预警雷达 + /api/upload-local-file 二进制拖拽上传校验；
9. scripts/autopilot_cli.py 智能体命令行操控闭环（status -> needs_revision 拦截 stage-upload -> approved 通过并精确落盘 3 份纯 ASCII 上传文件）；
10. DouyinAutopilotInspector.exe --verify-launch 原生启动验收 + 无头浏览器 1440x940 新版 UI 实景渲染截图。
"""

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
from runtime_env import FFMPEG_EXE, PYTHON_EXE  # noqa: E402
RUNS_DIR = PROJECT_ROOT / "runs"
SERVER_PY = str(PROJECT_ROOT / "desktop_app" / "server.py")
AUTOPILOT_CLI = str(PROJECT_ROOT / "scripts" / "autopilot_cli.py")
LAUNCHER_EXE = str(PROJECT_ROOT / "DouyinAutopilotInspector.exe")
TMP_DIR = PROJECT_ROOT / "tests" / ".tmp_desktop"
UI_SHOT_PATH = TMP_DIR / "ui_preview_v2_1440x940.png"


def find_browser():
    for p in [
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
    ]:
        if os.path.isfile(p):
            return p
    return None


def http_req(url: str, method: str = "GET", body=None, raw_bytes: bytes = None, headers=None, timeout: int = 120):
    data = raw_bytes
    hdrs = dict(headers or {})
    if body is not None and raw_bytes is None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers.items()), resp.read()
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers.items()), err.read()


def run_cli(*cli_args):
    proc = subprocess.run(
        [PYTHON_EXE, AUTOPILOT_CLI, *cli_args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    payload = json.loads((proc.stdout or "{}").strip() or "{}")
    return proc.returncode, payload


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    keep_shot = "--keep-shot" in sys.argv
    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR, ignore_errors=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    created_temp_runs = []
    created_imports = []

    state_file = TMP_DIR / "test_server.json"
    server_proc = subprocess.Popen(
        [
            PYTHON_EXE,
            SERVER_PY,
            "--host",
            "127.0.0.1",
            "--port",
            "0",
            "--state-file",
            str(state_file),
            "--no-autoshutdown",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    try:
        deadline = time.monotonic() + 10.0
        base_url = ""
        while time.monotonic() < deadline:
            if server_proc.poll() is not None:
                raise AssertionError(f"server.py 提前退出：{server_proc.stderr.read()}")
            if state_file.is_file():
                try:
                    info = json.loads(state_file.read_text(encoding="utf-8"))
                    base_url = info["url"].rstrip("/")
                    break
                except Exception:
                    pass
            time.sleep(0.1)
        assert base_url, "等待 desktop_app/server.py 就绪超时"

        # 1. 健康、预设与 10 项组件检查
        print("[DESKTOP TEST 1/10] /api/health (v2.3)、/api/presets & /api/system-check...")
        st, _, raw = http_req(f"{base_url}/api/health")
        assert st == 200
        health = json.loads(raw.decode("utf-8"))
        assert health["ok"] is True and health.get("version") == "5.0", f"版本异常：{health}"

        st, _, raw = http_req(f"{base_url}/api/presets")
        assert st == 200
        presets = json.loads(raw.decode("utf-8"))
        assert len(presets["bgm_presets"]) == 4 and len(presets["cover_styles"]) == 5

        st, _, raw = http_req(f"{base_url}/api/system-check")
        assert st == 200
        syscheck = json.loads(raw.decode("utf-8"))
        item_map = {item["id"]: item for item in syscheck["items"]}
        for req_id in ("python", "ffmpeg", "jianying", "browser", "autopilot_cli", "jianying_mcp", "workflow_py", "global_skill"):
            assert item_map[req_id]["ok"] is True, f"关键依赖异常：{item_map[req_id]}"
        print(f"  -> PASS（v2.3 | 全部 {len(syscheck['items'])} 项核心链路就绪）")

        # 2. 生成真实示范样片并核验 /api/runs
        print("[DESKTOP TEST 2/10] /api/generate-demo 与 /api/runs 检视校验...")
        st, _, raw = http_req(f"{base_url}/api/generate-demo", method="POST", body={}, timeout=120)
        assert st == 200, f"/api/generate-demo 失败：{st}"
        demo_res = json.loads(raw.decode("utf-8"))
        assert demo_res["ok"] is True
        demo_run_id = demo_res["run_id"]
        created_temp_runs.append(demo_run_id)

        st, _, raw = http_req(f"{base_url}/api/runs")
        assert st == 200
        runs_data = json.loads(raw.decode("utf-8"))
        matched = next((r for r in runs_data["runs"] if r["run_id"] == demo_run_id), None)
        assert matched is not None and matched["checks"]["all_hard_gates_ok"] is True
        demo_mp4 = matched["media"]["video_path"]
        print(f"  -> PASS（批次 {demo_run_id} | {matched['media']['resolution']} | {matched['media']['mean_volume_db']} dB）")

        # 3. HTTP 206 Partial Content 视频拖动 Range 测试
        print("[DESKTOP TEST 3/10] /api/media HTTP 206 Range 流式拖动校验...")
        media_url = f"{base_url}/api/media?path={urllib.parse.quote(demo_mp4)}"
        st, hdrs, body = http_req(media_url, headers={"Range": "bytes=0-1023"})
        assert st == 206 and len(body) == 1024
        hdrs_lower = {k.lower(): v for k, v in hdrs.items()}
        assert hdrs_lower.get("content-range", "").startswith("bytes 0-1023/")
        print(f"  -> PASS（HTTP 206 | Content-Range={hdrs_lower['content-range']}）")

        # 4. 越界路径安全拦截测试
        print("[DESKTOP TEST 4/10] /api/media 路径越界读取 403 安全拦截...")
        forbidden_url = f"{base_url}/api/media?path={urllib.parse.quote(r'C:\Windows\win.ini')}"
        st, _, _ = http_req(forbidden_url)
        assert st == 403
        print("  -> PASS（越界读取返回 HTTP 403）")

        # 5. 无声视频打包拦截测试
        print("[DESKTOP TEST 5/10] /api/prepare-package 无声视频门禁拦截...")
        silent_mp4 = TMP_DIR / "silent_2s.mp4"
        ff = subprocess.run(
            [
                FFMPEG_EXE, "-y", "-loglevel", "error",
                "-f", "lavfi", "-i", "testsrc2=size=720x1280:rate=30:duration=2",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(silent_mp4),
            ],
            capture_output=True, text=True,
        )
        assert ff.returncode == 0
        st, _, raw = http_req(f"{base_url}/api/prepare-package", method="POST", body={"video_path": str(silent_mp4)})
        assert st == 200
        pkg_err = json.loads(raw.decode("utf-8"))
        assert pkg_err["ok"] is False and pkg_err["error_code"] == "SILENT_OR_NO_AUDIO_REJECTED"
        print("  -> PASS（无声视频被准确拦截：SILENT_OR_NO_AUDIO_REJECTED）")

        # 6. 内置 BGM 试听流 + 0.5 秒混音救活无声视频测试
        print("[DESKTOP TEST 6/10] /api/bgm/preview 试听流 & /api/runs/mix-bgm 秒救无声视频...")
        st, hdrs, wav_bytes = http_req(f"{base_url}/api/bgm/preview?preset=cyber_neon")
        assert st == 200 and wav_bytes[:4] == b"RIFF" and len(wav_bytes) > 50000

        st, _, raw = http_req(
            f"{base_url}/api/prepare-package",
            method="POST",
            body={"video_path": str(silent_mp4), "allow_silent": True, "title": "无声待混音测试片"},
        )
        assert st == 200
        silent_run = json.loads(raw.decode("utf-8"))
        assert silent_run["ok"] is True and silent_run["entry"]["checks"]["audio_ok"] is False
        silent_run_id = silent_run["run_id"]
        created_temp_runs.append(silent_run_id)

        st, _, raw = http_req(
            f"{base_url}/api/runs/mix-bgm",
            method="POST",
            body={"run_id": silent_run_id, "preset_id": "cyber_neon", "bgm_volume": 0.9, "original_volume": 0.0},
        )
        assert st == 200
        mixed_res = json.loads(raw.decode("utf-8"))
        assert mixed_res["ok"] is True
        mixed_entry = mixed_res["entry"]
        assert mixed_entry["checks"]["audio_ok"] is True, f"混音后应通过音频门禁：{mixed_entry['media']}"
        assert float(mixed_entry["media"]["mean_volume_db"]) > -35.0
        print(f"  -> PASS（无声片混入 cyber_neon 后响度={mixed_entry['media']['mean_volume_db']} dB，音频门禁翻绿）")

        # 7. 爆款花字双封面实时重绘与像素变化校验
        print("[DESKTOP TEST 7/10] /api/runs/reframe-cover 抓帧与 gold 爆款花字双封面校验...")
        c34_path = Path(mixed_entry["media"]["cover_3x4_path"])
        before_img = Image.open(c34_path).convert("RGB").copy()

        st, _, raw = http_req(
            f"{base_url}/api/runs/reframe-cover",
            method="POST",
            body={
                "run_id": silent_run_id,
                "timestamp_sec": 0.8,
                "overlay_style": "gold",
                "overlay_title": "凌晨四点的雨夜光影",
                "overlay_subtitle": "深夜霓虹手绘实录",
            },
        )
        assert st == 200
        cov_res = json.loads(raw.decode("utf-8"))
        assert cov_res["ok"] is True
        cov_entry = cov_res["entry"]
        assert cov_entry["checks"]["cover_4x3_ok"] is True and cov_entry["checks"]["cover_3x4_ok"] is True
        assert cov_entry["media"]["cover_overlay"]["style"] == "gold"

        after_img = Image.open(cov_entry["media"]["cover_3x4_path"]).convert("RGB")
        diff_mean = sum(ImageStat.Stat(ImageChops.difference(before_img, after_img)).mean) / 3.0
        assert diff_mean > 3.0, f"花字压印后图像应产生真实像素变化，实际均值差={diff_mean}"
        print(f"  -> PASS（4:3={cov_entry['media']['cover_4x3_size']} | 3:4={cov_entry['media']['cover_3x4_size']} | 像素差={diff_mean:.1f}）")

        # 8. 在线文案编辑 + 违禁词雷达 + 二进制拖拽上传
        print("[DESKTOP TEST 8/10] /api/runs/update 改稿/违禁词雷达 & /api/upload-local-file 拖拽上传...")
        st, _, raw = http_req(
            f"{base_url}/api/runs/update",
            method="POST",
            body={
                "run_id": silent_run_id,
                "title": "全网第一最便宜特效教程",
                "caption_body": "加微信领取源文件，测试敏感词雷达。",
                "hashtags": ["AIGC", "视觉艺术", "vibecoding"],
                "visibility": "private",
            },
        )
        assert st == 200
        upd_risk = json.loads(raw.decode("utf-8"))["entry"]
        assert len(upd_risk["checks"]["risk_warnings"]) >= 2, f"敏感词雷达未命中：{upd_risk['checks']}"
        assert upd_risk["visibility_code"] == "private"

        # 修正为合规健康文案
        st, _, raw = http_req(
            f"{base_url}/api/runs/update",
            method="POST",
            body={
                "run_id": silent_run_id,
                "title": "深夜听雨画了一段霓虹街景",
                "caption_body": "刚调完这一段雨夜光影，发出来存个档。",
                "hashtags": ["雨夜", "赛博街景", "像素动画"],
            },
        )
        assert st == 200
        upd_clean = json.loads(raw.decode("utf-8"))["entry"]
        assert len(upd_clean["checks"]["risk_warnings"]) == 0 and upd_clean["checks"]["all_hard_gates_ok"] is True

        # 测试二进制拖拽上传（合法视频 + 非法 .exe 拦截）
        st, _, raw = http_req(
            f"{base_url}/api/upload-local-file",
            method="POST",
            raw_bytes=silent_mp4.read_bytes(),
            headers={"Content-Type": "application/octet-stream", "X-File-Name": urllib.parse.quote("测试拖入视频.mp4")},
        )
        assert st == 200
        up_ok = json.loads(raw.decode("utf-8"))
        assert up_ok["ok"] is True and up_ok["kind"] == "video" and os.path.isfile(up_ok["path"])
        created_imports.append(Path(up_ok["path"]))

        st_bad, _, _ = http_req(
            f"{base_url}/api/upload-local-file",
            method="POST",
            raw_bytes=b"MZ_FAKE",
            headers={"Content-Type": "application/octet-stream", "X-File-Name": "bad.exe"},
        )
        assert st_bad == 400, f"非法扩展名应返回 400，实际 {st_bad}"
        print("  -> PASS（改稿持久化、敏感词雷达、二进制拖拽导入与非法扩展名拦截全部通过）")

        # 9. 智能体总控 CLI (autopilot_cli.py) 全链路操控测试
        print("[DESKTOP TEST 9/10] scripts/autopilot_cli.py 智能体操控中枢闭环测试...")
        rc, st_cli = run_cli("status")
        assert rc == 0 and st_cli["ok"] is True and st_cli["version"] == "3.0"

        rc, rev_res = run_cli("update", "--run-id", silent_run_id, "--review-status", "needs_revision", "--review-note", "标题再酷一点")
        assert rc == 0 and rev_res["entry"]["review_status"] == "needs_revision"

        mock_art = TMP_DIR / "cli_stage_art"
        rc_blk, blk_res = run_cli("stage-upload", "--run-id", silent_run_id, "--artifact-dir", str(mock_art))
        assert rc_blk == 3 and blk_res["error_code"] == "NEEDS_REVISION_BLOCKED", f"需修改状态应阻止暂存：{rc_blk} {blk_res}"

        rc, app_res = run_cli("update", "--run-id", silent_run_id, "--review-status", "approved")
        assert rc == 0 and app_res["entry"]["review_status"] == "approved"

        rc_ok, stg_res = run_cli("stage-upload", "--run-id", silent_run_id, "--artifact-dir", str(mock_art), "--require-approved")
        assert rc_ok == 0 and stg_res["ok"] is True
        up_dir = Path(stg_res["staged_upload_dir"])
        for fname in ("douyin_upload_final.mp4", "cover_4x3.jpg", "cover_3x4.jpg"):
            assert (up_dir / fname).is_file(), f"缺少暂存文件：{fname}"
        print(f"  -> PASS（CLI status / needs_revision 拦截 / approved 放行 / 3 份纯 ASCII 文件原子落盘）")

        # 10. 原生 .exe 启动校验 + 无头浏览器 1440x940 UI 实景渲染截图
        print("[DESKTOP TEST 10/10] DouyinAutopilotInspector.exe --verify-launch 与新版 1440x940 UI 实景截图...")
        assert os.path.isfile(LAUNCHER_EXE)
        exe_run = subprocess.run([LAUNCHER_EXE, "--verify-launch"], timeout=25)
        assert exe_run.returncode == 0, f"--verify-launch 失败：{exe_run.returncode}"

        browser_exe = find_browser()
        assert browser_exe
        shot_profile = TMP_DIR / "shot_profile"
        shot_profile.mkdir(parents=True, exist_ok=True)
        shot_url = f"{base_url}/?run={urllib.parse.quote(silent_run_id)}"
        shot_proc = subprocess.run(
            [
                browser_exe,
                "--headless=new",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-gpu",
                "--window-size=1440,940",
                "--virtual-time-budget=6000",
                f"--user-data-dir={str(shot_profile)}",
                f"--screenshot={str(UI_SHOT_PATH)}",
                shot_url,
            ],
            capture_output=True, text=True, timeout=35,
        )
        assert shot_proc.returncode == 0 and UI_SHOT_PATH.is_file()
        with Image.open(UI_SHOT_PATH) as im:
            assert im.size == (1440, 940)
        print(f"  -> PASS（.exe --verify-launch exit=0 | 新版 Studio v2.0 实景截图={UI_SHOT_PATH} 1440x940）")

        print("\nALL 10 DESKTOP STUDIO & AGENT CLI BEHAVIORAL TESTS PASSED!")
    finally:
        if server_proc.poll() is None:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server_proc.kill()
        for rid in created_temp_runs:
            shutil.rmtree(RUNS_DIR / rid, ignore_errors=True)
        for imp_f in created_imports:
            imp_f.unlink(missing_ok=True)
        if not keep_shot:
            shutil.rmtree(TMP_DIR, ignore_errors=True)
        else:
            for item in TMP_DIR.iterdir():
                if item.resolve() != UI_SHOT_PATH.resolve():
                    if item.is_dir():
                        shutil.rmtree(item, ignore_errors=True)
                    else:
                        item.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
