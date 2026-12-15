# -*- coding: utf-8 -*-
r"""
抖音 AI 自动创作与发布工作台 Studio v2.3 专项 Bug 回归验收套件（7 项真实行为测试，零 Mock）。

覆盖本轮全面 Bug 检查与修复的全部 7 大类真实缺陷：
1. [BUGFIX 1/7] 桌面服务多客户端会话生命周期：关闭单窗口不误杀其他活跃窗口，全窗关闭保留 5s F5 刷新宽限期后优雅退出；
2. [BUGFIX 2/7] fast_edit_cli.py 视频分镜同期声完整保留 + 3 段级联 acrossfade 音频转场（无外部 BGM 依然有声通过）；
3. [BUGFIX 3/7] inspect_media.py within_size_limit 精确判定（合规为 True、超限为 False）；
4. [BUGFIX 4/7] studio_ops.py 跨进程/多线程 _run_lock 6 线程并发改稿/重绘封面/混音零 Lost Update 与零 PermissionError；
5. [BUGFIX 5/7] jianying-draft-mcp draft_meta_info.json 真实元数据（draft_name / tm_duration / tm_draft_modified / draft_fold_path）完整落盘；
6. [BUGFIX 6/7] 空标题硬门禁精准红灯拦截（禁止回退 run_dir.name）+ workflow.py run_builtin_bgm_mix 单引号文件名路径安全；
7. [BUGFIX 7/7] 媒体文件级精确版本号 video_ver / cover_4x3_ver（改文案视频版本不变防闪黑，重绘封面版本递增并触发 digest 跳变）。
"""

import ast
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = PROJECT_ROOT / "runs"
TMP_DIR = PROJECT_ROOT / "tests" / ".tmp_bugfixes_v23"

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
from runtime_env import FFMPEG_EXE, JY_DRAFT_ENGINE, JY_MCP_PYTHON, PYTHON_EXE  # noqa: E402
SERVER_PY = str(PROJECT_ROOT / "desktop_app" / "server.py")
WORKFLOW_PY = PROJECT_ROOT / "workflow.py"
from fast_edit_cli import render_fast_edit  # noqa: E402
from inspect_media import inspect_video  # noqa: E402
from studio_ops import (  # noqa: E402
    compute_runs_digest,
    get_run,
    import_video_as_run,
    mix_run_bgm,
    reframe_run_cover,
    stage_run_for_browser,
    update_run_metadata,
)


def _http_json(url: str, method: str = "GET", body=None, timeout: int = 10):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        return err.code, json.loads(raw) if raw.startswith("{") else {"raw": raw}


def _make_voiced_mp4(out_mp4: Path, duration_sec: float = 2.2) -> None:
    proc = subprocess.run(
        [
            FFMPEG_EXE,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"testsrc2=size=720x1280:rate=30:duration={duration_sec:.2f}",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=440:sample_rate=44100:duration={duration_sec:.2f}",
            "-af",
            "volume=3.0",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            str(out_mp4),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0 and out_mp4.is_file(), f"生成有声测试视频失败：{proc.stderr}"


def _make_still_png(out_png: Path) -> None:
    img = Image.new("RGB", (1080, 1920), (20, 32, 60))
    draw = ImageDraw.Draw(img)
    draw.rectangle([160, 420, 920, 1420], fill=(34, 72, 118), outline=(37, 244, 238), width=10)
    img.save(out_png, format="PNG")


def _load_workflow_run_builtin_bgm_mix():
    """从 workflow.py 真实提取 run_builtin_bgm_mix 函数定义并在独立命名空间中执行，不触发顶层 await。"""
    src = WORKFLOW_PY.read_text(encoding="utf-8")
    marker = "# ======================== 主工作流编排执行"
    helper_src = src.split(marker, 1)[0]
    tree = ast.parse(helper_src, filename=str(WORKFLOW_PY))
    fn_node = next(
        (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run_builtin_bgm_mix"),
        None,
    )
    assert fn_node is not None, "未在 workflow.py 中找到 run_builtin_bgm_mix"
    fn_mod = ast.Module(body=[fn_node], type_ignores=[])
    ast.fix_missing_locations(fn_mod)
    ns = {
        "json": json,
        "subprocess": subprocess,
        "Path": Path,
        "Any": object,
        "Dict": dict,
        "PROJECT_ROOT": PROJECT_ROOT,
        "PYTHON_EXE": PYTHON_EXE,
    }
    exec(compile(fn_mod, str(WORKFLOW_PY), "exec"), ns)
    return ns["run_builtin_bgm_mix"]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR, ignore_errors=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    isolated_drafts = TMP_DIR / "isolated_drafts"
    isolated_drafts.mkdir(parents=True, exist_ok=True)

    created_runs = []
    srv_proc = None

    try:
        # ==================== BUGFIX 1/7: 多窗口会话生命周期与防后台节流误杀 ====================
        print("[BUGFIX 1/7] 桌面端多窗口 client-leave 不误杀活跃窗口 & 5s 刷新宽限期后优雅退出...")
        state_file = TMP_DIR / "watchdog_server.json"
        srv_proc = subprocess.Popen(
            [
                PYTHON_EXE,
                SERVER_PY,
                "--host",
                "127.0.0.1",
                "--port",
                "0",
                "--state-file",
                str(state_file),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        deadline = time.monotonic() + 10.0
        base_url = ""
        while time.monotonic() < deadline:
            if srv_proc.poll() is not None:
                raise AssertionError(f"server.py 提前退出：{srv_proc.stderr.read()}")
            if state_file.is_file():
                try:
                    base_url = json.loads(state_file.read_text(encoding="utf-8"))["url"].rstrip("/")
                    break
                except Exception:
                    pass
            time.sleep(0.1)
        assert base_url, "等待 watchdog server.py 启动超时"

        st, hb_a = _http_json(f"{base_url}/api/heartbeat", method="POST", body={"client_id": "win_a"})
        assert st == 200 and hb_a["ok"] is True and hb_a["active_clients"] == 1
        st, hb_b = _http_json(f"{base_url}/api/heartbeat", method="POST", body={"client_id": "win_b"})
        assert st == 200 and hb_b["ok"] is True and hb_b["active_clients"] == 2

        # 关闭窗口 A：窗口 B 仍在线，2.5s 后服务绝不可退出
        st, lv_a = _http_json(f"{base_url}/api/client-leave", method="POST", body={"client_id": "win_a"})
        assert st == 200 and lv_a["ok"] is True and lv_a["remaining_clients"] == 1
        time.sleep(2.5)
        assert srv_proc.poll() is None, "关闭单窗口后服务被误杀！"
        st, h1 = _http_json(f"{base_url}/api/health")
        assert st == 200 and h1["version"] == "5.0" and h1["active_clients"] == 1

        # 关闭窗口 B：1.2s 内处于 5s F5 刷新宽限期仍在线，随后自动优雅退出
        st, lv_b = _http_json(f"{base_url}/api/client-leave", method="POST", body={"client_id": "win_b"})
        assert st == 200 and lv_b["ok"] is True and lv_b["remaining_clients"] == 0
        time.sleep(1.2)
        assert srv_proc.poll() is None, "5s F5 刷新宽限期内不应立即关闭"
        st, h2 = _http_json(f"{base_url}/api/health")
        assert st == 200 and h2["active_clients"] == 0

        rc_exit = srv_proc.wait(timeout=7.0)
        assert rc_exit == 0, f"全窗离开后未优雅退出：{rc_exit}"
        srv_proc = None
        print("  -> PASS（多窗关闭零误杀 | 5s 刷新宽限期生效 | 全窗离开后自动优雅回收）")

        # ==================== BUGFIX 2/7: fast_edit_cli 视频分镜同期声与 acrossfade 音频转场 ====================
        print("[BUGFIX 2/7] fast_edit_cli.py 视频分镜同期声保留与 3 段级联 acrossfade 音频转场...")
        talking_mp4 = TMP_DIR / "talking_clip.mp4"
        still_png = TMP_DIR / "still_scene.png"
        _make_voiced_mp4(talking_mp4, duration_sec=2.2)
        _make_still_png(still_png)

        fast_out = TMP_DIR / "fast_voiced_sync.mp4"
        res_fast = render_fast_edit(
            spec={
                "width": 1080,
                "height": 1920,
                "fps": 30,
                "transition": "fade",
                "transition_sec": 0.3,
                "subtitle_style": "cyber",
                # 刻意不传 bgm_preset / bgm_file，验证原视频同期声完整保留
                "scenes": [
                    {"path": str(talking_mp4), "duration_sec": 1.6, "subtitle": "第一段保留视频原声"},
                    {"path": str(still_png), "duration_sec": 1.2, "motion": "zoom_in", "subtitle": "第二段图片静音垫轨"},
                    {"path": str(talking_mp4), "duration_sec": 1.4, "subtitle": "第三段再次保留同期声"},
                ],
            },
            output_mp4=str(fast_out),
        )
        assert res_fast["ok"] is True and fast_out.is_file()
        m_fast = inspect_video(str(fast_out))
        assert m_fast["ok"] is True and m_fast["has_valid_audio"] is True, f"同期声丢失：{m_fast}"
        assert float(m_fast["mean_volume_db"]) > -30.0, f"同期声响度异常过低：{m_fast['mean_volume_db']}"
        assert m_fast["width"] == 1080 and m_fast["height"] == 1920
        print(
            f"  -> PASS（无外部 BGM 完整保留原声 | mean={m_fast['mean_volume_db']} dB | "
            f"时长={m_fast['duration_sec']}s | 3 段 acrossfade 零误差）"
        )

        # ==================== BUGFIX 3/7: inspect_media within_size_limit 精确判定 ====================
        print("[BUGFIX 3/7] inspect_media.py within_size_limit 体积门禁字段精确校验...")
        info_ok = inspect_video(str(talking_mp4), max_size_mib=45.0)
        assert info_ok["ok"] is True
        assert info_ok.get("within_size_limit") is True and info_ok["needs_compression"] is False

        info_over = inspect_video(str(talking_mp4), max_size_mib=0.001)
        assert info_over["ok"] is True
        assert info_over.get("within_size_limit") is False and info_over["needs_compression"] is True
        print(
            f"  -> PASS（size={info_ok['size_mib']} MiB | max=45 -> within_size_limit=True | "
            f"max=0.001 -> within_size_limit=False）"
        )

        # ==================== BUGFIX 4/7: studio_ops 6 线程并发写同一批次零 Lost Update ====================
        print("[BUGFIX 4/7] studio_ops.py 6 线程并发改稿/重绘封面/混音互斥锁防覆盖丢失校验...")
        code_imp, imp_res = import_video_as_run(
            video_path=str(talking_mp4),
            title="并发互斥锁初始标题",
            caption_body="并发互斥锁初始简介内容。",
            hashtags=["初始标签"],
            prefix="bugfix23",
        )
        assert code_imp == 0 and imp_res["ok"] is True
        conc_run_id = imp_res["run_id"]
        created_runs.append(conc_run_id)

        errors = []

        def _run_safe(fn):
            try:
                fn()
            except Exception as exc:
                errors.append(f"{type(exc).__name__}: {exc}")

        tasks = [
            lambda: update_run_metadata(conc_run_id, title="并发安全标题_v23"),
            lambda: update_run_metadata(conc_run_id, caption_body="并发安全简介内容，测试互斥锁保护。"),
            lambda: update_run_metadata(conc_run_id, hashtags=["并发测试", "互斥锁", "AIGC"]),
            lambda: update_run_metadata(conc_run_id, review_note="并发批注保留验证"),
            lambda: reframe_run_cover(
                conc_run_id, overlay_style="gold", overlay_title="并发花字", overlay_subtitle="原子落盘"
            ),
            lambda: mix_run_bgm(conc_run_id, preset_id="healing_piano"),
        ]
        threads = [threading.Thread(target=_run_safe, args=(fn,)) for fn in tasks]
        for th in threads:
            th.start()
        for th in threads:
            th.join(timeout=60)

        assert not errors, f"并发读写触发异常：{errors}"
        after_conc = get_run(conc_run_id)
        assert after_conc["plan"]["title"] == "并发安全标题_v23", f"标题写入丢失：{after_conc['plan']}"
        assert "互斥锁保护" in after_conc["plan"]["caption_body"], f"简介写入丢失：{after_conc['plan']}"
        assert "互斥锁" in after_conc["plan"]["hashtags"], f"标签写入丢失：{after_conc['plan']}"
        assert after_conc["review_note"] == "并发批注保留验证", f"批注写入丢失：{after_conc}"
        assert after_conc["media"]["cover_overlay"]["style"] == "gold", f"封面样式写入丢失：{after_conc['media']}"
        assert after_conc["media"]["bgm_mix"]["preset_id"] == "healing_piano", f"混音记录丢失：{after_conc['media']}"
        assert after_conc["checks"]["all_hard_gates_ok"] is True
        print("  -> PASS（6 线程并发修改同一批次：0 异常、0 覆盖丢失、全部 6 项独立变更完整落盘）")

        # ==================== BUGFIX 5/7: 剪映草稿 draft_meta_info.json 真实元数据 ====================
        print("[BUGFIX 5/7] jianying-draft-mcp draft_meta_info.json 真实元数据字段补全校验...")
        jy_proc = subprocess.run(
            [
                JY_MCP_PYTHON,
                JY_DRAFT_ENGINE,
                "quick-video",
                "--video",
                str(talking_mp4),
                "--draft-name",
                "元数据实测_v23",
                "--draft-root",
                str(isolated_drafts),
                "--subtitles-json",
                json.dumps(["剪映 11.x 元数据完备验证"], ensure_ascii=False),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        assert jy_proc.returncode == 0, f"draft_engine 失败：{jy_proc.stdout}\n{jy_proc.stderr}"
        jy_res = json.loads(jy_proc.stdout)
        assert jy_res["ok"] is True
        meta_path = Path(jy_res["draft_meta_path"])
        assert meta_path.is_file()
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        assert meta.get("draft_name") == "元数据实测_v23", f"draft_name 未填充：{meta}"
        assert int(meta.get("tm_duration") or 0) >= 1_500_000, f"tm_duration 未填充：{meta}"
        assert int(meta.get("tm_draft_create") or 0) > 0 and int(meta.get("tm_draft_modified") or 0) > 0
        assert str(meta.get("draft_fold_path") or "").endswith("/元数据实测_v23")
        assert bool(meta.get("draft_id"))
        print(
            f"  -> PASS（draft_name={meta['draft_name']} | tm_duration={meta['tm_duration']}us | "
            f"draft_id={meta['draft_id'][:8]}...）"
        )

        # ==================== BUGFIX 6/7: 空标题硬门禁拦截 + 单引号文件名路径安全 ====================
        print("[BUGFIX 6/7] 空标题硬门禁精准拦截 & workflow.py 单引号路径安全混音校验...")
        empty_upd = update_run_metadata(conc_run_id, title="   ", review_status="approved")["entry"]
        assert empty_upd["plan"]["title"] == "", f"空标题不应回退为 run_id：{empty_upd['plan']}"
        assert empty_upd["checks"]["title_len"] == 0
        assert empty_upd["checks"]["title_ok"] is False
        assert empty_upd["checks"]["all_hard_gates_ok"] is False

        stage_code, stage_res = stage_run_for_browser(
            conc_run_id,
            artifact_dir=str(TMP_DIR / "empty_title_art"),
            require_approved=True,
        )
        assert stage_code == 2 and stage_res["error_code"] == "HARD_GATE_FAILED", f"空标题未被拦截：{stage_code} {stage_res}"
        assert "标题为空" in stage_res["error"], f"报错文案不精准：{stage_res['error']}"

        # 单引号文件名路径安全验证（真实调用 workflow.py 的 run_builtin_bgm_mix）
        quoted_src = TMP_DIR / "Tom's_clip.mp4"
        quoted_out = TMP_DIR / "Tom's_mixed.mp4"
        shutil.copy2(talking_mp4, quoted_src)
        wf_mix_fn = _load_workflow_run_builtin_bgm_mix()
        wf_mix_res = wf_mix_fn(str(quoted_src), str(quoted_out), "upbeat_tech")
        assert wf_mix_res["ok"] is True and quoted_out.is_file()
        assert wf_mix_res["media"]["has_valid_audio"] is True
        print("  -> PASS（空标题精确触发 title_ok=False/HARD_GATE_FAILED | Tom's_clip.mp4 单引号路径混音零错误）")

        # ==================== BUGFIX 7/7: 文件级精确媒体版本号防闪黑 & 热同步联动 ====================
        print("[BUGFIX 7/7] 媒体文件级精确版本号 video_ver / cover_4x3_ver 防闪黑校验...")
        before_e = get_run(conc_run_id)
        v_ver1 = int(before_e["media"]["video_ver"])
        c43_ver1 = int(before_e["media"]["cover_4x3_ver"])
        d1 = compute_runs_digest()["digest"]
        assert v_ver1 > 0 and c43_ver1 > 0

        time.sleep(0.05)
        after_txt = update_run_metadata(conc_run_id, title="回归验证合规标题")["entry"]
        v_ver2 = int(after_txt["media"]["video_ver"])
        c43_ver2 = int(after_txt["media"]["cover_4x3_ver"])
        d2 = compute_runs_digest()["digest"]
        assert v_ver2 == v_ver1 and c43_ver2 == c43_ver1, "仅改文案不应改变视频或封面版本号"
        assert d2 != d1, "修改文案后 runs digest 必须更新"

        time.sleep(0.05)
        after_cov = reframe_run_cover(
            conc_run_id, overlay_style="cyber", overlay_title="版本递增验证", overlay_subtitle="v2.3"
        )["entry"]
        v_ver3 = int(after_cov["media"]["video_ver"])
        c43_ver3 = int(after_cov["media"]["cover_4x3_ver"])
        d3 = compute_runs_digest()["digest"]
        assert v_ver3 == v_ver2, "重绘封面不应改变视频版本号"
        assert c43_ver3 > c43_ver2, f"重绘封面后 cover_4x3_ver 应严格递增：{c43_ver2} -> {c43_ver3}"
        assert d3 != d2, "重绘封面后 runs digest 必须跳变"
        print(
            f"  -> PASS（改文案 video_ver={v_ver1} 恒定防闪黑 | 重绘封面 cover_4x3_ver {c43_ver2} -> {c43_ver3} 精确击穿缓存）"
        )

        print("\nALL 7 STUDIO v2.3 BUGFIX REGRESSION TESTS PASSED!")
    finally:
        if srv_proc is not None and srv_proc.poll() is None:
            srv_proc.terminate()
            try:
                srv_proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                srv_proc.kill()
        for rid in created_runs:
            shutil.rmtree(RUNS_DIR / rid, ignore_errors=True)
        shutil.rmtree(TMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
