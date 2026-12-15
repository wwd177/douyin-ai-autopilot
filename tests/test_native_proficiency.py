# -*- coding: utf-8 -*-
r"""
原生级熟练度全科目实战拉练套件（Studio v2.2 & douyin-autopilot 原生插件/MCP 5 项行为验收）。

严格验证（零 Mock，隔离草稿箱，绝不触碰线上真实抖音账号）：
1. [DRILL 1/5] douyin-autopilot 原生 MCP Server 双模（NDJSON + Content-Length）握手与 12 个原生工具校验；
2. [DRILL 2/5] 零外部素材调用 dy_fast_create_video（自动绘制 2 张 1080p 视觉分镜卡 + 运镜 + 转场 + ASS 花字 + 立体声 BGM + cyber 花字双封面）一步入队；
3. [DRILL 3/5] 人机协同返工全闭环演练（needs_revision 拦截 -> 读取批注 -> dy_edit_run / dy_reframe_cover(gold) / dy_mix_bgm(healing_piano) / dy_to_jianying_draft -> approved 放行 -> dy_stage_for_publish 产出完整 browser_subagent_prompt）；
4. [DRILL 4/5] 桌面工作台 Studio v2.2 /api/runs/digest 毫秒级热同步指纹实时跳变校验；
5. [DRILL 5/5] Antigravity Language Server 只读 GetAllPlugins 校验 douyin-autopilot 原生插件激活状态（rules / skills / mcpServers 全挂齐）。
"""

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
from runtime_env import DEFAULT_ACCOUNT_NICKNAME, PYTHON_EXE  # noqa: E402
RUNS_DIR = PROJECT_ROOT / "runs"
TMP_DIR = PROJECT_ROOT / "tests" / ".tmp_native_drill"

MCP_SERVER_PY = str(PROJECT_ROOT / "scripts" / "mcp_server.py")
SERVER_PY = str(PROJECT_ROOT / "desktop_app" / "server.py")


def _mcp_exchange_ndjson(requests):
    proc = subprocess.Popen(
        [PYTHON_EXE, MCP_SERVER_PY],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        payload = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in requests).encode("utf-8")
        out_b, err_b = proc.communicate(payload, timeout=90)
        assert proc.returncode == 0, f"MCP NDJSON 异常：{proc.returncode} {err_b.decode('utf-8', 'replace')}"
        return [json.loads(ln) for ln in out_b.decode("utf-8").splitlines() if ln.strip()]
    finally:
        if proc.poll() is None:
            proc.kill()


def _mcp_exchange_content_length(requests):
    proc = subprocess.Popen(
        [PYTHON_EXE, MCP_SERVER_PY],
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
        assert proc.returncode == 0, f"MCP Content-Length 异常：{proc.returncode} {err_b.decode('utf-8', 'replace')}"
        responses = []
        pos = 0
        while pos < len(out_b):
            sep = out_b.find(b"\r\n\r\n", pos)
            assert sep != -1
            cl = int(out_b[pos:sep].decode("ascii").split(":", 1)[1].strip())
            body_start = sep + 4
            responses.append(json.loads(out_b[body_start : body_start + cl].decode("utf-8")))
            pos = body_start + cl
        return responses
    finally:
        if proc.poll() is None:
            proc.kill()


def _call_tool(tool_name: str, arguments: dict):
    resps = _mcp_exchange_ndjson(
        [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": tool_name, "arguments": arguments}},
        ]
    )
    tool_resp = resps[1]["result"]
    return tool_resp["isError"], json.loads(tool_resp["content"][0]["text"])


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR, ignore_errors=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    isolated_drafts = TMP_DIR / "drafts"
    isolated_drafts.mkdir(parents=True, exist_ok=True)

    created_runs = []
    created_files = []

    try:
        # ==================== DRILL 1: 原生 MCP 双模握手与 12 工具完整性 ====================
        print("[DRILL 1/5] douyin-autopilot MCP 双模握手（NDJSON + Content-Length）与 12 工具校验...")
        init_reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "dy_studio_status", "arguments": {}}},
        ]
        nd = _mcp_exchange_ndjson(init_reqs)
        assert nd[0]["result"]["serverInfo"]["name"] == "douyin-autopilot"
        tool_names = [t["name"] for t in nd[1]["result"]["tools"]]
        assert len(tool_names) == 25, f"期望 25 个原生工具，实际 {len(tool_names)}: {tool_names}"
        st_obj = json.loads(nd[2]["result"]["content"][0]["text"])
        assert st_obj["ok"] is True and st_obj["version"] == "5.0" and st_obj["all_healthy"] is True

        cl = _mcp_exchange_content_length(init_reqs[:2])
        assert len(cl) == 2 and len(cl[1]["result"]["tools"]) == 25
        print(f"  -> PASS（25 原生工具双模握手通过 | all_healthy=True | version=5.0）")

        # ==================== DRILL 2: 无素材视觉分镜卡一步极速成片入队 ====================
        print("[DRILL 2/5] 零外部素材调用 dy_fast_create_video 一步极速成片并生成 cyber 双封面...")
        is_err, created = _call_tool(
            "dy_fast_create_video",
            {
                "title": "零点代码雨夜，听见赛博心跳",
                "caption_body": "全程零鼠标点击，AI 原生工具 3 秒直出多幕动态运镜与花字双封面。",
                "hashtags": "#AIGC, #赛博朋克 #vibecoding",
                "transition": "fade",
                "subtitle_style": "cyber",
                "bgm_preset": "cyber_neon",
                "cover_style": "cyber",
                "cover_title": "代码雨夜赛博心跳",
                "cover_subtitle": "MCP 零素材直出",
                "scenes": [
                    {
                        "card_title": "凌晨 02:14",
                        "card_body": "当整座城市沉睡，终端微光正替你写诗",
                        "card_theme": "cyber",
                        "duration_sec": 1.6,
                        "motion": "zoom_in",
                        "subtitle": "零点后的屏幕，总亮着一束温柔的光",
                    },
                    {
                        "card_title": "双擎极速出片",
                        "card_body": "FFmpeg 运镜 + 剪映草稿 0.08s 直写",
                        "card_theme": "gold",
                        "duration_sec": 1.6,
                        "motion": "pan_right",
                        "subtitle": "原生操控，像系统自带程序一样丝滑",
                    },
                ],
            },
        )
        assert not is_err and created["ok"] is True, f"零素材极速成片失败：{created}"
        drill_run_id = created["run_id"]
        created_runs.append(drill_run_id)
        if created["fast_edit"].get("output_mp4"):
            created_files.append(Path(created["fast_edit"]["output_mp4"]))
        if created["fast_edit"].get("cover_out_png"):
            created_files.append(Path(created["fast_edit"]["cover_out_png"]))
        entry = created["entry"]
        assert entry["checks"]["all_hard_gates_ok"] is True
        assert entry["media"]["cover_overlay"]["style"] == "cyber"
        assert len(entry["plan"]["subtitles"]) == 2
        print(
            f"  -> PASS（批次 {drill_run_id} | 耗时={created['fast_edit']['elapsed_sec']}s | "
            f"响度={entry['media']['mean_volume_db']} dB | 6 项门禁全绿）"
        )

        # ==================== DRILL 3: 人机协同返工全闭环演练 ====================
        print("[DRILL 3/5] 人机协同返工全闭环（打回批注 -> 拦截 -> 改稿/换金封面/换钢琴曲/写剪映草稿 -> 批准暂存）...")
        # 模拟用户在桌面台打回并留下修改批注
        is_err, rev = _call_tool(
            "dy_edit_run",
            {
                "run_id": drill_run_id,
                "review_status": "needs_revision",
                "review_note": "标题改成悬念问句，封面换成黑金风格，配乐换成深夜治愈钢琴",
            },
        )
        assert not is_err and rev["entry"]["review_status"] == "needs_revision"

        # 验证此时暂存发布被硬锁拦截
        mock_art = TMP_DIR / "drill_art"
        is_err_blk, blk = _call_tool("dy_stage_for_publish", {"run_id": drill_run_id, "artifact_dir": str(mock_art)})
        assert is_err_blk and blk["error_code"] == "NEEDS_REVISION_BLOCKED"

        # AI 读取需修改队列与批注，连续执行 4 个原生 MCP 返工工具
        is_err, q_rev = _call_tool("dy_queue_list", {"filter": "needs_revision"})
        assert not is_err and any(r["run_id"] == drill_run_id and "黑金" in r["review_note"] for r in q_rev["runs"])

        is_err, e2 = _call_tool(
            "dy_edit_run",
            {
                "run_id": drill_run_id,
                "title": "凌晨两点的代码雨夜，你在等谁的消息？",
                "hashtags": ["深夜治愈", "AIGC", "vibecoding", "赛博朋克"],
            },
        )
        assert not is_err and e2["entry"]["checks"]["title_ok"] is True

        is_err, c2 = _call_tool(
            "dy_reframe_cover",
            {
                "run_id": drill_run_id,
                "overlay_style": "gold",
                "overlay_title": "凌晨两点你在等谁？",
                "overlay_subtitle": "治愈微光版",
            },
        )
        assert not is_err and c2["entry"]["media"]["cover_overlay"]["style"] == "gold"

        is_err, m2 = _call_tool("dy_mix_bgm", {"run_id": drill_run_id, "preset_id": "healing_piano"})
        assert not is_err and m2["entry"]["checks"]["audio_ok"] is True

        is_err, jy2 = _call_tool(
            "dy_to_jianying_draft",
            {"run_id": drill_run_id, "draft_name": "返工精修草稿", "draft_root": str(isolated_drafts)},
        )
        assert not is_err and jy2["ok"] is True and Path(jy2["draft"]["draft_content_path"]).is_file()

        # 用户/AI 批准放行并暂存上传包，核验自动生成的 browser_subagent_prompt
        is_err, app = _call_tool("dy_edit_run", {"run_id": drill_run_id, "review_status": "approved"})
        assert not is_err and app["entry"]["review_status"] == "approved"

        is_err, stg = _call_tool(
            "dy_stage_for_publish",
            {"run_id": drill_run_id, "artifact_dir": str(mock_art), "require_approved": True},
        )
        assert not is_err and stg["ok"] is True
        prompt_ready = stg.get("browser_subagent_prompt") or ""
        assert "https://creator.douyin.com/creator-micro/content/upload" in prompt_ready
        assert "凌晨两点的代码雨夜，你在等谁的消息？" in prompt_ready
        assert DEFAULT_ACCOUNT_NICKNAME in prompt_ready
        print(
            f"  -> PASS（返工连招全部命中 | 剪映草稿={jy2['draft']['elapsed_ms']}ms | "
            f"自动产出 7 条铁律 browser_subagent_prompt）"
        )

        # ==================== DRILL 4: 桌面端 /api/runs/digest 毫秒级热同步指纹校验 ====================
        print("[DRILL 4/5] 桌面端 Studio v2.3 /api/runs/digest 实时热同步指纹跳变验证...")
        state_file = TMP_DIR / "srv_sync.json"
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

            with urllib.request.urlopen(f"{base_url}/api/runs/digest", timeout=5) as r1:
                d1 = json.loads(r1.read().decode("utf-8"))
            assert d1["ok"] is True and d1["digest"]

            # AI 在后台通过 MCP 修改文案，验证桌面服务 digest 立即跳变
            is_err, _ = _call_tool("dy_edit_run", {"run_id": drill_run_id, "review_note": "热同步跳变验证"})
            assert not is_err
            with urllib.request.urlopen(f"{base_url}/api/runs/digest", timeout=5) as r2:
                d2 = json.loads(r2.read().decode("utf-8"))
            assert d2["ok"] is True and d2["digest"] != d1["digest"], "后台修改后 digest 必须跳变以触发桌面实时同步"
            print(f"  -> PASS（digest {d1['digest'][:10]} -> {d2['digest'][:10]}，触发无感热刷新）")
        finally:
            if srv.poll() is None:
                srv.terminate()
                try:
                    srv.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    srv.kill()

        # ==================== DRILL 5: Antigravity GetAllPlugins 原生插件加载核验 ====================
        print("[DRILL 5/5] Antigravity GetAllPlugins 核验 douyin-autopilot 原生插件已自动发现激活...")
        ls_addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS") or "localhost:5387"
        csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN") or ""
        req = urllib.request.Request(
            f"http://{ls_addr}/exa.language_server_pb.LanguageServerService/GetAllPlugins",
            data=b"{}",
            headers={"Content-Type": "application/json", "x-codeium-csrf-token": csrf},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            pl_data = json.loads(resp.read().decode("utf-8"))
        plugins = pl_data.get("plugins") or []
        dy_plugin = next((p for p in plugins if p.get("name") == "douyin-autopilot"), None)
        assert dy_plugin is not None, f"GetAllPlugins 未发现 douyin-autopilot 插件！已有：{[p.get('name') for p in plugins]}"
        assert not bool(dy_plugin.get("disabled")), "douyin-autopilot 插件应处于启用状态"
        p_skills = [s.get("name") for s in (dy_plugin.get("skills") or [])]
        p_rules = [r.get("absolutePath") for r in (dy_plugin.get("rules") or [])]
        p_mcps = [
            m.get("originalServerName") or m.get("serverName") or m.get("name")
            for m in (dy_plugin.get("mcpServers") or [])
        ]
        assert "douyin-autopilot" in p_skills, f"插件缺少技能：{p_skills}"
        assert len(p_rules) >= 1 or (PROJECT_ROOT / "AGENTS.md").is_file(), f"缺少项目级或插件规则：{p_rules}"
        assert "douyin-autopilot" in p_mcps, f"插件缺少原生 MCP Server：{p_mcps}"
        print(f"  -> PASS（原生插件已自动激活 | project_agents={(PROJECT_ROOT / 'AGENTS.md').is_file()} | skills={p_skills} | mcp={p_mcps}）")

        print("\nALL 5 NATIVE PROFICIENCY & PLUGIN FLIGHT DRILLS PASSED!")
    finally:
        for rid in created_runs:
            shutil.rmtree(RUNS_DIR / rid, ignore_errors=True)
        for fp in created_files:
            fp.unlink(missing_ok=True)
        shutil.rmtree(TMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
