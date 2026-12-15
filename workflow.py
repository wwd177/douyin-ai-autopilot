# -*- coding: utf-8 -*-
"""
抖音多智能体创作、智能配乐与全自动发布一条龙管线 v2.0（run_workflow 入口脚本）。

支持三种核心运行模式：
1. 从零全自动创作 + 配乐 + 发布：不传 video_path / resume_run_id，传入 topic（或留空自主选题）；
2. 已有作品接力配乐 + 发布：传入 video_path，跳过作品生成，策划文案并按需配乐发布；
3. 桌面工作台批次原样续发（resume_run_id）：100% 尊重用户在桌面工作台审片并编辑锁定的标题、
   简介、#话题、爆款花字双封面、可见性与定时发布时间，跳过重复策划/渲染，直接进入创作者中心直发。

并支持：
- stop_at="package" / require_approval=True：做好成片与双封面后停在 PENDING_APPROVAL，自动在桌面工作台聚焦待审；
- music_mode 支持 auto / builtin（零打扰内置 4 首免版权立体声曲库）/ jianying（剪映正版商业热歌）/ keep_original；
- cover_style 支持 none / cyber / gold / cinema / warm 爆款花字双封面自动压印；
- schedule_at 可选定时发布（为空即立即发布）。
"""

import datetime
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

# ======================== 本机已验证工具绝对路径 ========================
PROJECT_ROOT = Path(__file__).resolve().parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from director_craft import DIRECTOR_PROFILES, normalize_director_style  # noqa: E402
from humanizer_craft import audit_human_copy, craft_human_douyin_copy, sanitize_cover_text  # noqa: E402
from runtime_env import (  # noqa: E402
    CU_EXE,
    DEFAULT_ACCOUNT_NICKNAME,
    DOUYIN_CLI_EXE,
    FFMPEG_EXE,
    FFPROBE_EXE,
    JIANYING_EXE,
    JY_DRAFT_ENGINE,
    JY_MCP_PYTHON,
    PYTHON_EXE,
)

INSPECT_SCRIPT = str(PROJECT_ROOT / "scripts" / "inspect_media.py")
PACKAGE_SCRIPT = str(PROJECT_ROOT / "scripts" / "prepare_publish_package.py")
AUTOPILOT_CLI = str(PROJECT_ROOT / "scripts" / "autopilot_cli.py")
FAST_EDIT_CLI = str(PROJECT_ROOT / "scripts" / "fast_edit_cli.py")
RENDER_PS1 = str(PROJECT_ROOT / "scripts" / "render_html_canvas_video.ps1")
TEMPLATE_HTML = str(PROJECT_ROOT / "templates" / "render_protocol_example.html")

VISIBILITY_LABELS = {
    "public": "公开",
    "private": "仅自己可见",
    "friends": "好友可见",
}
VALID_COVER_STYLES = {"none", "cyber", "gold", "cinema", "warm"}
VALID_BGM_PRESETS = {"", "cyber_neon", "healing_piano", "upbeat_tech", "epic_cinematic"}


def _as_bool(raw: Any, default: bool = False) -> bool:
    if raw is None:
        return default
    if isinstance(raw, str):
        return raw.strip().lower() in ("true", "1", "yes", "on")
    return bool(raw)


def normalize_args(raw: Any) -> Dict[str, Any]:
    """严格校验并标准化工作流输入参数，填充默认值（向后兼容 v1 参数）。"""
    src = dict(raw) if isinstance(raw, dict) else {}

    resume_run_id = str(src.get("resume_run_id") or "").strip()
    topic = str(src.get("topic") or "").strip()
    video_path_raw = str(src.get("video_path") or "").strip()
    cover_path_raw = str(src.get("cover_path") or "").strip()

    video_path = ""
    if video_path_raw:
        vp = Path(video_path_raw).expanduser().resolve()
        if not vp.is_file():
            raise FileNotFoundError(f"传入的 video_path 不存在：{vp}")
        video_path = str(vp)

    cover_path = ""
    if cover_path_raw:
        cp = Path(cover_path_raw).expanduser().resolve()
        if not cp.is_file():
            raise FileNotFoundError(f"传入的 cover_path 不存在：{cp}")
        cover_path = str(cp)

    aspect_ratio = str(src.get("aspect_ratio") or "9:16").strip()
    if aspect_ratio not in ("9:16", "16:9"):
        raise ValueError(f"aspect_ratio 仅支持 '9:16' 或 '16:9'，实际收到：{aspect_ratio!r}")

    try:
        duration_sec = int(src.get("duration_sec") if src.get("duration_sec") is not None else 20)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"duration_sec 必须是整数：{exc}") from exc
    if not (5 <= duration_sec <= 300):
        raise ValueError(f"duration_sec 必须在 5..300 秒之间，实际收到：{duration_sec}")

    music_mode = str(src.get("music_mode") or "auto").strip().lower()
    if music_mode not in ("auto", "builtin", "jianying_draft", "jianying", "keep_original"):
        raise ValueError(
            f"music_mode 仅支持 auto/builtin/jianying_draft/jianying/keep_original，实际收到：{music_mode!r}"
        )

    bgm_preset = str(src.get("bgm_preset") or "").strip().lower()
    if bgm_preset not in VALID_BGM_PRESETS:
        raise ValueError(f"bgm_preset 仅支持 {sorted(VALID_BGM_PRESETS)}，实际收到：{bgm_preset!r}")

    music_query = str(src.get("music_query") or "").strip()

    try:
        music_start_sec = float(
            src.get("music_start_sec") if src.get("music_start_sec") is not None else 0.0
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(f"music_start_sec 必须是数值：{exc}") from exc
    if music_start_sec < 0.0:
        raise ValueError(f"music_start_sec 不能为负数：{music_start_sec}")

    cover_style = str(src.get("cover_style") or "none").strip().lower()
    if cover_style not in VALID_COVER_STYLES:
        raise ValueError(f"cover_style 仅支持 {sorted(VALID_COVER_STYLES)}，实际收到：{cover_style!r}")

    cover_title = str(src.get("cover_title") or "").strip()
    cover_subtitle = str(src.get("cover_subtitle") or "").strip()

    account_nickname = str(src.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME).strip() or DEFAULT_ACCOUNT_NICKNAME

    visibility_provided = "visibility" in src and str(src.get("visibility") or "").strip() != ""
    visibility = str(src.get("visibility") or "public").strip().lower()
    if visibility not in VISIBILITY_LABELS:
        raise ValueError(f"visibility 仅支持 public/private/friends，实际收到：{visibility!r}")

    schedule_at = str(src.get("schedule_at") or "").strip().replace("T", " ")[:16]

    stop_at = str(src.get("stop_at") or "full").strip().lower()
    if stop_at not in ("full", "package"):
        raise ValueError(f"stop_at 仅支持 'full' 或 'package'，实际收到：{stop_at!r}")

    require_approval = _as_bool(src.get("require_approval"), default=False)
    dry_run = _as_bool(src.get("dry_run"), default=False)

    director_style = normalize_director_style(src.get("director_style") or "auto") or "auto"
    valid_directors = set(DIRECTOR_PROFILES.keys()) | {"auto", "none"}
    if director_style not in valid_directors:
        raise ValueError(f"director_style 仅支持 {sorted(valid_directors)}，实际收到：{director_style!r}")
    artisan_restraint = _as_bool(src.get("artisan_restraint"), default=True)

    return {
        "resume_run_id": resume_run_id,
        "topic": topic,
        "video_path": video_path,
        "cover_path": cover_path,
        "aspect_ratio": aspect_ratio,
        "duration_sec": duration_sec,
        "music_mode": music_mode,
        "bgm_preset": bgm_preset,
        "music_query": music_query,
        "music_start_sec": music_start_sec,
        "cover_style": cover_style,
        "cover_title": cover_title,
        "cover_subtitle": cover_subtitle,
        "director_style": director_style,
        "artisan_restraint": artisan_restraint,
        "account_nickname": account_nickname,
        "visibility": visibility,
        "visibility_provided": visibility_provided,
        "schedule_at": schedule_at,
        "stop_at": stop_at,
        "require_approval": require_approval,
        "dry_run": dry_run,
    }


def run_cli_json(cli_args: List[str], allow_codes: tuple = (0,)) -> Dict[str, Any]:
    """统一调用同源 autopilot_cli.py 并解析 JSON。"""
    proc = subprocess.run(
        [PYTHON_EXE, AUTOPILOT_CLI] + cli_args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    raw = (proc.stdout or "").strip()
    try:
        data = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        data = {"ok": False, "error": f"autopilot_cli 输出非法 JSON：{raw[:300]}"}
    if proc.returncode not in allow_codes:
        raise RuntimeError(
            f"autopilot_cli {' '.join(cli_args[:2])} 失败（exit={proc.returncode}）：{data.get('error') or proc.stderr}"
        )
    data["_exit_code"] = proc.returncode
    return data


def run_inspect_media(video_path: str) -> Dict[str, Any]:
    """调用确定性媒体质检脚本，返回音画参数与真实音量判定。"""
    proc = subprocess.run(
        [PYTHON_EXE, INSPECT_SCRIPT, "--video", video_path],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    raw = (proc.stdout or "").strip()
    try:
        data = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        data = {"ok": False, "error": f"inspect_media 输出非法 JSON：{raw[:300]}"}
    if proc.returncode != 0 or not data.get("ok"):
        raise RuntimeError(f"媒体质检失败（exit={proc.returncode}）：{data.get('error') or proc.stderr}")
    return data


def run_builtin_bgm_mix(
    video_path: str,
    out_path: str,
    preset_id: str,
    bgm_volume: float = 0.85,
) -> Dict[str, Any]:
    """调用内置零版权立体声曲库秒级混音（通过 sys.argv 安全传参，杜绝单引号路径崩溃与注入）。"""
    code = (
        "import json, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from bgm_mixer import mix_video_bgm\n"
        "res = mix_video_bgm(\n"
        "    video_path=sys.argv[2],\n"
        "    out_video_path=sys.argv[3],\n"
        "    preset_id=sys.argv[4],\n"
        "    bgm_volume=float(sys.argv[5]),\n"
        ")\n"
        "print(json.dumps(res, ensure_ascii=False))\n"
    )
    proc = subprocess.run(
        [
            PYTHON_EXE,
            "-c",
            code,
            str(PROJECT_ROOT / "scripts"),
            str(video_path),
            str(out_path),
            str(preset_id),
            str(float(bgm_volume)),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    raw = (proc.stdout or "").strip()
    if proc.returncode != 0 or not raw:
        raise RuntimeError(f"内置曲库混音失败（exit={proc.returncode}）：{proc.stderr or raw}")
    return json.loads(raw)


def run_prepare_package(
    video_path: str,
    output_dir: str,
    cover_source: str = "",
    artifact_dir: str = "",
    overlay_style: str = "none",
    overlay_title: str = "",
    overlay_subtitle: str = "",
) -> Dict[str, Any]:
    """调用确定性沙箱打包脚本完成静音门禁检查、<=45MiB 压制与可选花字双封面裁切。"""
    cmd = [
        PYTHON_EXE,
        PACKAGE_SCRIPT,
        "--video",
        video_path,
        "--output-dir",
        output_dir,
        "--overlay-style",
        overlay_style or "none",
    ]
    if overlay_title:
        cmd.extend(["--overlay-title", overlay_title])
    if overlay_subtitle:
        cmd.extend(["--overlay-subtitle", overlay_subtitle])
    if cover_source:
        cmd.extend(["--cover-source", cover_source])
    if artifact_dir:
        cmd.extend(["--artifact-dir", artifact_dir])

    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    raw = (proc.stdout or "").strip()
    try:
        data = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        data = {"ok": False, "error": f"prepare_publish_package 输出非法 JSON：{raw[:300]}"}
    if proc.returncode != 0 or not data.get("ok"):
        err_code = data.get("error_code") or f"EXIT_{proc.returncode}"
        raise RuntimeError(f"发布打包被拦截 [{err_code}]：{data.get('error') or proc.stderr}")
    return data


def fetch_account_baseline(account_nickname: str) -> Dict[str, Any]:
    """轻量读取官方 douyin-open-cli 近期作品摘要（失败时优雅降级为内置账号基因基线）。"""
    fallback = {
        "open_cli_available": False,
        "account_nickname": account_nickname,
        "recent_videos_summary": [],
        "style_notes": (
            "历史高赞基因：高审美二次元/像素/赛博氛围感画面 + 画面字幕台词（补齐平台文本抓手）"
            " + 悬念/情绪向标题（≤30字，绝不与简介重复）+ 3~5 个精准受众话题标签。"
        ),
    }
    if not os.path.isfile(DOUYIN_CLI_EXE):
        return fallback

    try:
        proc = subprocess.run(
            [DOUYIN_CLI_EXE, "video", "list", "--count", "5"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
    except Exception:
        return fallback

    if proc.returncode != 0:
        return fallback

    try:
        resp = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return fallback

    if not resp.get("ok"):
        return fallback

    aweme_list = (((resp.get("data") or {}).get("data") or {}).get("AwemeList")) or []
    summaries: List[Dict[str, Any]] = []
    for item in aweme_list[:5]:
        base = (item.get("ItemInfo") or {}).get("BaseInfo") or {}
        stats = item.get("StatisticsInfo") or {}
        summaries.append(
            {
                "title": str(base.get("ItemTitle") or "")[:40],
                "desc": str(base.get("Desc") or "")[:120],
                "digg": int(stats.get("DiggCountI64") or 0),
                "comment": int(stats.get("CommentCountI64") or 0),
                "collect": int(stats.get("CollectCount") or 0),
                "share": int(stats.get("ShareCountI64") or 0),
            }
        )

    fallback["open_cli_available"] = True
    fallback["recent_videos_summary"] = summaries
    return fallback


def sanitize_plan(plan: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Any]:
    """对策划 Agent 返回的文案与配乐方案做确定性规范化校验，并过 human-creator-craft 真人度门禁。"""
    cleaned = dict(plan)
    topic_seed = (cfg.get("topic") or "深夜像素画").strip()

    title = str(cleaned.get("title") or "").strip().replace("\n", " ")
    caption = str(cleaned.get("caption_body") or "").strip().replace("\n", " ")
    raw_tags = cleaned.get("hashtags") or []
    clean_tags: List[str] = []
    for tag in raw_tags:
        t = str(tag).strip().lstrip("#").replace(" ", "")
        if t and t not in clean_tags:
            clean_tags.append(t)

    if not title or not caption or not clean_tags:
        crafted_fb = craft_human_douyin_copy(
            song_title=title or topic_seed,
            artist="",
            mood_hint=topic_seed,
            theme="snow_pavilion",
            persona="auto",
        )
        if not title:
            title = crafted_fb["title"]
        if not caption:
            caption = crafted_fb["caption_body"]
        if not clean_tags:
            clean_tags = list(crafted_fb["hashtags"])

    if len(title) > 30:
        title = title[:30].rstrip(" ，,。.;；:：-")
    if title and title in caption:
        caption = caption.replace(title, "").strip(" ，,。.;；:：-")
    if not caption:
        caption = "刚调完这一段画面，发出来存个档。"

    # 若开启留白/真人模式且文案触发严重机器味 (ROBOTIC)，自动洗去 AI 腔与工程黑话
    h_audit = audit_human_copy(title=title, caption_body=caption, hashtags=clean_tags[:5])
    if cfg.get("artisan_restraint", True) and h_audit.get("verdict") == "ROBOTIC":
        clean_seed, _ = sanitize_cover_text(topic_seed or title, "")
        rewritten = craft_human_douyin_copy(
            song_title=clean_seed or "随手记",
            artist="",
            mood_hint="",
            theme="snow_pavilion",
            persona="auto",
        )
        title = rewritten["title"]
        caption = rewritten["caption_body"]
        clean_tags = list(rewritten["hashtags"])
        h_audit = rewritten["audit"]

    cleaned["title"] = title
    cleaned["caption_body"] = caption
    cleaned["hashtags"] = clean_tags[:5]
    cleaned["human_copy_audit"] = h_audit
    cleaned["director_style"] = cfg.get("director_style") or "auto"
    cleaned["artisan_restraint"] = bool(cfg.get("artisan_restraint", True))

    if cfg["music_query"]:
        cleaned["bgm_search_query"] = cfg["music_query"]
        cleaned["bgm_start_sec"] = cfg["music_start_sec"]
        if cfg["music_mode"] not in ("keep_original", "builtin"):
            cleaned["need_commercial_bgm"] = True

    cleaned["bgm_search_query"] = str(cleaned.get("bgm_search_query") or "").strip()
    cleaned["bgm_start_sec"] = max(0.0, float(cleaned.get("bgm_start_sec") or 0.0))
    cleaned["fade_in_sec"] = max(0.0, float(cleaned.get("fade_in_sec") if cleaned.get("fade_in_sec") is not None else 0.4))
    cleaned["fade_out_sec"] = max(0.0, float(cleaned.get("fade_out_sec") if cleaned.get("fade_out_sec") is not None else 1.5))
    cleaned["is_ai_generated"] = bool(cleaned.get("is_ai_generated", True))
    cleaned["need_commercial_bgm"] = bool(cleaned.get("need_commercial_bgm", False))
    return cleaned


def build_publisher_prompt(
    run_id: str,
    account_nickname: str,
    visibility_cn: str,
    schedule_at: str,
    plan: Dict[str, Any],
) -> str:
    hashtags_str = " ".join([f"#{t}" for t in plan["hashtags"]])
    bgm_card_step = (
        f"找到「添加音乐」→「选择音乐」，搜索 `{plan['bgm_search_query']}`，点选对应官方原唱/热门曲目点击「使用」以挂载底部官方音乐卡片。"
        if plan.get("bgm_search_query")
        else "无需额外挂载音乐卡片（保留视频自有原声即可）。"
    )
    ai_decl_step = (
        "若页面存在「AI 生成内容 / 内容由 AI 生成」声明开关，请顺手勾选。"
        if plan.get("is_ai_generated", True)
        else "无需勾选 AI 生成声明。"
    )
    schedule_step = (
        f"将「发布时间」切换为 **「定时发布」** 并精确设定为 **`{schedule_at}`**（若页面提示时间不合法则停止并返回 `BLOCKED`）。"
        if schedule_at
        else "「发布时间」保持「立即发布」。"
    )
    return f"""
你是抖音创作者服务平台全自动发布与双重核验执行官（批次 `{run_id}`）。请严格按以下三步完成发布，绝不跳步：

### 第一步：使用同源中枢校验硬门禁并暂存至你自己的 Artifact Directory（跨 Agent 沙箱铁律！）
- 查看你系统上下文 `<user_information>` 中的 `Artifact Directory Path`（记为 `<MY_ARTIFACT_DIR>`）。
- 运行以下单条确定性命令，自动校验 6 项硬门禁并将三份纯 ASCII 产物原子暂存至 **你自己的** `<MY_ARTIFACT_DIR>\\browser_sandbox\\uploads\\`：
  ```powershell
  & "{PYTHON_EXE}" "{AUTOPILOT_CLI}" stage-upload --run-id "{run_id}" --artifact-dir "<MY_ARTIFACT_DIR>"
  ```
- 若该命令返回非 0（例如门禁未通过或被标记需修改），**立即停止**并通过 `finish` 返回 `status="blocked"` 及具体 `error` 原因。

### 第二步：调用内置 `browser` 子代理执行抖音创作者中心直发
调用 `invoke_subagent(TypeName="browser", Model="flash", Role="Douyin Creator Uploader", Prompt=...)`，在 Prompt 中必须逐条包含以下 7 条黄金铁律：
1. **防清空 uploads 铁律**：第一跳**必须直接打开** `https://creator.douyin.com/creator-micro/content/upload`，严禁先访问 `www.douyin.com` 或跳转任何其他域名，否则 `uploads/` 内文件会被系统自动清空！
2. **账号安全门禁**：核对页面右上角或左侧当前登录的创作者昵称是否精确为 **「{account_nickname}」**。若跳转到登录页需要扫码，或账号昵称不符，**立即停止并返回 `BLOCKED`**，严禁继续上传或发布！
3. **上传视频**：通过页面文件上传控件（`input[type="file"]`）传入裸文件名 `douyin_upload_final.mp4`，等待上传达 100%、转码完成且右侧预览正常加载。
4. **双封面配置**：打开封面设置，横封面（4:3）传入裸文件名 `cover_4x3.jpg`，竖封面（3:4）传入裸文件名 `cover_3x4.jpg` 并点击完成保存，确认双封面检测通过。
5. **底部音乐卡片**：{bgm_card_step}
6. **标题、简介与话题标签（严禁篡改用户已锁定文案、严禁标题简介重复）**：
   - 作品标题框（上限 30 字）：`{plan['title']}`
   - 作品简介框正文：`{plan['caption_body']} `（严禁重复标题！）
   - 紧接简介末尾依次输入并点选下拉联想确认为蓝色正式话题标签：`{hashtags_str}`
   - {ai_decl_step}
7. **可见性、定时发布与提交**：
   - 将「谁可以看」确认为 **`{visibility_cn}`**。
   - {schedule_step}
   - 点击红色「发布」按钮。若弹出抖音 App 扫码验证、短信验证码或滑块/人机验证，**立即停止并返回 `BLOCKED: SECURITY_VERIFICATION_REQUIRED`**（严禁绕过任何验证码！）。
   - 若成功跳转至 `https://creator.douyin.com/creator-micro/content/manage`，刷新作品管理列表确认新作品《{plan['title']}》已出现在首位，保存清晰截图并返回完整报告。

### 第三步：宿主事实核验、开放接口复核与台账回写
1. 核对系统消息 `BROWSER_HOST_FACTS`：确认 `visited_origins` 包含 `https://creator.douyin.com`，并用 `read_file` 查验最新截图路径；
2. 若发布成功，运行 `& "{DOUYIN_CLI_EXE}" video list --count 3` 核查开放接口入列情况（如实记录 `open_cli_verified`）；
3. 无论发布成功、暂停还是失败，均运行以下命令回写状态，让桌面工作台实时更新（若第 2 步开放接口核验通过，请追加 `--open-cli-verified` 标志）：
   ```powershell
   & "{PYTHON_EXE}" "{AUTOPILOT_CLI}" record-publish --run-id "{run_id}" --status "<published|blocked|failed>" --account "{account_nickname}" --screenshot "<截图路径>" --summary "<一句话摘要>" [--open-cli-verified]
   ```

完成后请**立即调用 `finish` 工具**返回严格符合 Schema 的发布结果对象。
"""


# ======================== 主工作流编排执行 ========================
cfg = normalize_args(args)

publisher_schema = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["published", "blocked", "failed"]},
        "account_verified": {"type": "string"},
        "manage_screenshot_path": {"type": "string"},
        "open_cli_verified": {"type": "boolean"},
        "published_title": {"type": "string"},
        "blocked_or_error_reason": {"type": "string"},
        "summary": {"type": "string"},
    },
    "required": [
        "status",
        "account_verified",
        "manage_screenshot_path",
        "open_cli_verified",
        "published_title",
        "blocked_or_error_reason",
        "summary",
    ],
}

# ==================== 模式 C：桌面工作台批次原样续发（resume_run_id） ====================
if cfg["resume_run_id"]:
    run_id = cfg["resume_run_id"]
    phase(f"续发已锁定批次 [{run_id}]")
    show_res = run_cli_json(["show", "--run-id", run_id])
    entry = show_res["entry"]

    if entry["review_status"] == "needs_revision":
        blocked_out = {
            "ok": False,
            "status": "NEEDS_REVISION",
            "run_id": run_id,
            "reason": f"该批次已被用户在桌面台标记为需修改：{entry['review_note'] or '请先完成返工'}",
        }
        log(blocked_out["reason"])
        print(json.dumps(blocked_out, ensure_ascii=False, indent=2))
        raise SystemExit(0)

    # 若调用方显式指定了可见性或定时时间覆盖（如私密实机测试），同步更新批次元数据
    upd_cmd = ["update", "--run-id", run_id]
    need_upd = False
    if cfg["visibility_provided"]:
        upd_cmd.extend(["--visibility", cfg["visibility"]])
        need_upd = True
    if cfg["schedule_at"]:
        upd_cmd.extend(["--schedule-at", cfg["schedule_at"]])
        need_upd = True
    if need_upd:
        entry = run_cli_json(upd_cmd)["entry"]

    log(
        f"加载批次成功 | 标题=《{entry['plan']['title']}》 | 账号={entry['account_nickname']} "
        f"| 可见性={entry['visibility']} | 定时={entry['schedule_at'] or '立即发布'} | dry_run={cfg['dry_run']}"
    )

    if cfg["dry_run"] or cfg["stop_at"] == "package":
        mock_art = str(PROJECT_ROOT / "runs" / run_id / "dry_run_artifact")
        stage_check = run_cli_json(
            ["stage-upload", "--run-id", run_id, "--artifact-dir", mock_art],
            allow_codes=(0, 2, 3),
        )
        out_payload = {
            "ok": bool(stage_check.get("ok")),
            "status": "DRY_RUN_READY" if stage_check.get("ok") else "BLOCKED",
            "run_id": run_id,
            "mode": "桌面工作台批次原样续发（演练）",
            "stage_check": stage_check,
        }
        print(json.dumps(out_payload, ensure_ascii=False, indent=2))
        raise SystemExit(0)

    pub_prompt = build_publisher_prompt(
        run_id=run_id,
        account_nickname=entry["account_nickname"],
        visibility_cn=entry["visibility"],
        schedule_at=entry["schedule_at"],
        plan=entry["plan"],
    )
    pub_result = await agent(
        prompt=pub_prompt,
        schema=publisher_schema,
        role="Douyin Auto Publisher",
        type_name="self",
    )
    rec_cmd = [
        "record-publish",
        "--run-id",
        run_id,
        "--status",
        pub_result["status"],
        "--account",
        pub_result["account_verified"] or entry["account_nickname"],
        "--screenshot",
        pub_result["manage_screenshot_path"] or "",
        "--reason",
        pub_result["blocked_or_error_reason"] or "",
        "--summary",
        pub_result["summary"] or "",
    ]
    if pub_result.get("open_cli_verified"):
        rec_cmd.append("--open-cli-verified")
    run_cli_json(rec_cmd)

    final_resume = {
        "ok": pub_result["status"] == "published",
        "status": pub_result["status"].upper(),
        "run_id": run_id,
        "mode": "桌面工作台批次原样续发",
        "account_nickname": entry["account_nickname"],
        "visibility": entry["visibility"],
        "schedule_at": entry["schedule_at"],
        "plan": entry["plan"],
        "publish": pub_result,
    }
    print(json.dumps(final_resume, ensure_ascii=False, indent=2))
    raise SystemExit(0)

# ==================== 模式 A / B：新创作或已有视频接力 ====================
run_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
run_dir = PROJECT_ROOT / "runs" / run_id
run_dir.mkdir(parents=True, exist_ok=True)

mode_label = "已有成片接力配乐+发布" if cfg["video_path"] else "从零全自动创作+发布"
log(
    f"启动抖音自动工作流 v2.0 [{run_id}] | 模式={mode_label} | 账号={cfg['account_nickname']} "
    f"| 配乐={cfg['music_mode']}({cfg['bgm_preset'] or 'auto'}) | 封面花字={cfg['cover_style']} "
    f"| stop_at={cfg['stop_at']} | require_approval={cfg['require_approval']} | dry_run={cfg['dry_run']}"
)

account_baseline = fetch_account_baseline(cfg["account_nickname"])
initial_media_info: Optional[Dict[str, Any]] = None
if cfg["video_path"]:
    initial_media_info = run_inspect_media(cfg["video_path"])
    log(
        f"前置成片质检通过：{initial_media_info['width']}x{initial_media_info['height']} | "
        f"{initial_media_info['duration_sec']}s | {initial_media_info['size_mib']} MiB | "
        f"有效音频={initial_media_info['has_valid_audio']} (mean={initial_media_info['mean_volume_db']} dB)"
    )

# ------------------------ Phase 1: 选题与爆款文案策划 ------------------------
phase("1. 选题与爆款文案策划")

planner_schema = {
    "type": "object",
    "properties": {
        "project_slug": {"type": "string"},
        "creative_concept": {"type": "string"},
        "subtitles": {"type": "array", "items": {"type": "string"}},
        "need_commercial_bgm": {"type": "boolean"},
        "bgm_search_query": {"type": "string"},
        "bgm_start_sec": {"type": "number"},
        "fade_in_sec": {"type": "number"},
        "fade_out_sec": {"type": "number"},
        "title": {"type": "string"},
        "caption_body": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
        "is_ai_generated": {"type": "boolean"},
    },
    "required": [
        "project_slug",
        "creative_concept",
        "subtitles",
        "need_commercial_bgm",
        "bgm_search_query",
        "bgm_start_sec",
        "fade_in_sec",
        "fade_out_sec",
        "title",
        "caption_body",
        "hashtags",
        "is_ai_generated",
    ],
}

existing_video_guidance = ""
if cfg["video_path"]:
    existing_video_guidance = f"""
【当前为“已有成片接力”模式】
- 已有成片路径：`{cfg['video_path']}`
- 实测参数：{json.dumps(initial_media_info, ensure_ascii=False)}
- 建议你先使用 `{FFMPEG_EXE}` 从视频约 25% 和 65% 处各抽 1 张关键帧到 `{run_dir / 'plan_frames'}` 并用 `read_file` 快速查看真实画面内容，使标题、简介与标签贴合画面本身。
"""
else:
    existing_video_guidance = f"""
【当前为“从零创作”模式】
- 目标画幅：`{cfg['aspect_ratio']}`，目标时长：`{cfg['duration_sec']}` 秒。
- 请设计有清晰情绪递进的分镜视觉方案，并在 `subtitles` 中给出 2~4 句适合压在画面底部的精炼台词/内心独白（补齐算法文本信息）。
"""

planner_prompt = f"""
你是抖音内容与爆款文案策划专家，服务创作者账号「{cfg['account_nickname']}」。

【输入需求】
- 用户主题/灵感：`{cfg['topic'] or '（未指定，请结合账号近期高赞方向自主策划爆款选题）'}`
- 配乐策略：`{cfg['music_mode']}`；内置曲风：`{cfg['bgm_preset'] or '（未指定）'}`；指定商业曲目：`{cfg['music_query'] or '（未指定）'}`
- 账号数据与调性基线：{json.dumps(account_baseline, ensure_ascii=False)}
{existing_video_guidance}

【强制规则（含 human-creator-craft 真人去 AI 味铁律）】
1. `title`（作品标题）：严格控制在 **1~30 个汉字/字符以内**，像真实独立动画/视觉作者随手写下的句子，严禁版本号（v6.x）、技术参数（1080p/BPM/WebGL2）、自夸词（大师版/史诗级/天花板）及广告极限词。
2. `caption_body`（作品简介正文）：**绝对不能重复 `title` 中的完整文案**，克制留白、不说教、不剧透关键彩蛋、不用“戴上耳机”“你最喜欢哪一秒？”等 AI 模板反问（末尾不要自带 `#标签`，标签放在 `hashtags`）。
3. `hashtags`：提供 **3~4 个**精准自然话题词，**不带 `#` 前缀**、不含空格。
4. 配乐判定：
   - 若 `music_mode` 为 `keep_original` 或 `builtin`，`need_commercial_bgm` 必须为 `false`；
   - 若 `music_mode` 为 `jianying` 或已指定 `music_query`，`need_commercial_bgm` 为 `true`；
   - 若 `music_mode` 为 `auto` 且已有成片已含饱满音频且无需换商业热歌，`need_commercial_bgm` 设为 `false`。

完成后请**立即调用 `finish` 工具**，返回严格符合 JSON Schema 的结构化对象。
"""

raw_plan = await agent(
    prompt=planner_prompt,
    schema=planner_schema,
    role="Douyin Creative Director",
    type_name="self",
)
plan = sanitize_plan(raw_plan, cfg)
log(
    f"策划完成 | 标题({len(plan['title'])}字)=《{plan['title']}》 | "
    f"标签={plan['hashtags']} | need_commercial_bgm={plan['need_commercial_bgm']}"
)

# ------------------------ Phase 2: 作品生成与母带渲染 ------------------------
current_video_path = cfg["video_path"]
cover_source_path = cfg["cover_path"]
studio_result: Optional[Dict[str, Any]] = None

if not current_video_path:
    phase("2. 作品生成与母带渲染")
    studio_dir = run_dir / "studio"
    studio_dir.mkdir(parents=True, exist_ok=True)
    target_w, target_h = (1080, 1920) if cfg["aspect_ratio"] == "9:16" else (1920, 1080)
    total_frames = cfg["duration_sec"] * 30
    target_master_mp4 = str(studio_dir / f"{plan['project_slug']}_master.mp4")
    target_cover_png = str(studio_dir / "cover_source.png")

    creator_schema = {
        "type": "object",
        "properties": {
            "master_video_path": {"type": "string"},
            "cover_source_path": {"type": "string"},
            "render_method": {"type": "string"},
            "summary": {"type": "string"},
        },
        "required": ["master_video_path", "cover_source_path", "render_method", "summary"],
    }

    creator_prompt = f"""
你是 AI 视觉作品制作与高清渲染工程师，请依据策划方案制作一条可直接发布抖音的 1080p 成片。

【策划方案】
{json.dumps(plan, ensure_ascii=False, indent=2)}

【交付要求】
- 工作目录：`{studio_dir}`
- 必须输出 MP4：`{target_master_mp4}`（分辨率 `{target_w}x{target_h}`、`30fps`、时长约 `{cfg['duration_sec']}` 秒、`H.264 / yuv420p`）
- 必须输出高光封面源图：`{target_cover_png}`
- 音频要求：
  - 若 `need_commercial_bgm` 为 `false` 且 `music_mode` 非 `jianying`/`builtin`，**必须内置饱满立体声配乐/环境音轨（平均响度 > -35 dB）**；
  - 若后续将由内置曲库或剪映配乐，可输出纯净无声母带。

【推荐确定性零 GUI 极速渲染路线（1~3 秒出片，彻底告别慢速鼠标点击；已全栈融合大师导演与留白美学）】
- **路线 0（AI 分镜原画/片段 + `fast_edit_cli.py` 1~3 秒零 GUI 大师混剪，强烈推荐用于图文/二次元/剧情/实拍混剪）**：
  1. 若无现成素材，用 `image-generator` 生成 3~4 张连贯分镜图，编写 `{studio_dir}\\storyboard.json`（务必写入 `"director_style": "{cfg['director_style']}"` 与 `"artisan_restraint": {str(cfg['artisan_restraint']).lower()}`，自动启用 12 种非线性运镜、14 种异构转场、电影 LUT 与极简无框留白字幕）；
  2. 运行单条确定性命令直出 1080p 有声成片与封面源图：
     `& "{PYTHON_EXE}" "{FAST_EDIT_CLI}" --spec "{studio_dir}\\storyboard.json" --output "{target_master_mp4}" --cover-out "{target_cover_png}"`
- **路线 1（Vibe Coding / 音乐像素微电影首选 `vibe_cinema_studio.py` 或 HTML5 Canvas 零掉帧程序化渲染）**：
  - 像素小人互动微电影或 3D 音乐视觉优先通过 `autopilot_cli.py vibe-cinema-mv --director-style {cfg['director_style']}` 渲染（内置 6 大电影大师着色器与默认留白美学）；
  - 或参考 `{TEMPLATE_HTML}` 编写 `{studio_dir}\\render.html`，运行：
    `powershell -NoProfile -ExecutionPolicy Bypass -File "{RENDER_PS1}" -ProjectDir "{studio_dir}" -EntryHtml "render.html" -OutputMp4 "{target_master_mp4}" -CoverOutPath "{target_cover_png}" -TotalFrames {total_frames} -Fps 30 -Width {target_w} -Height {target_h}`

完成后运行 `& "{PYTHON_EXE}" "{INSPECT_SCRIPT}" --video "{target_master_mp4}"` 并用 `read_file` 肉眼抽检画面帧，再调用 `finish` 返回结构化结果。
"""

    studio_result = await agent(
        prompt=creator_prompt,
        schema=creator_schema,
        role="AI Studio Creator",
        type_name="self",
    )
    current_video_path = str(Path(studio_result["master_video_path"]).resolve())
    if not cover_source_path and studio_result.get("cover_source_path"):
        cand_cover = Path(studio_result["cover_source_path"]).resolve()
        if cand_cover.is_file():
            cover_source_path = str(cand_cover)
    log(f"作品生成完成：{current_video_path} | 封面源图={cover_source_path}")

# ------------------------ Phase 3: 智能极速音频质检与双擎配乐 ------------------------
phase("3. 智能极速音频质检与双擎配乐")

media_info = run_inspect_media(current_video_path)
voiced_video_path = current_video_path
jianying_result: Optional[Dict[str, Any]] = None
bgm_mix_meta: Dict[str, Any] = {}

if cfg["music_mode"] == "jianying_draft":
    # 0.1 秒 pyJianYingDraft 直写剪映草稿模式：零 GUI 点击，直接生成多轨草稿后交用户精修或 Ctrl+E 导出
    log("触发剪映草稿 0.1s 直写模式（jianying_draft），免 GUI 点击直接写入本机剪映草稿箱…")
    jy_proc = subprocess.run(
        [
            JY_MCP_PYTHON,
            JY_DRAFT_ENGINE,
            "quick-video",
            "--video",
            current_video_path,
            "--draft-name",
            f"{plan['title'][:18]}_{run_id[-6:]}",
            "--subtitles-json",
            json.dumps(plan.get("subtitles") or [], ensure_ascii=False),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    jy_out = json.loads((jy_proc.stdout or "{}").strip() or "{}")
    if jy_proc.returncode != 0 or not jy_out.get("ok"):
        raise RuntimeError(f"剪映草稿直写失败：{jy_out.get('error') or jy_proc.stderr}")
    draft_report = {
        "ok": True,
        "status": "JIANYING_DRAFT_READY",
        "review_status": "pending_review",
        "run_id": run_id,
        "mode": "0.1s 剪映草稿直写",
        "account_nickname": cfg["account_nickname"],
        "visibility": VISIBILITY_LABELS[cfg["visibility"]],
        "source_video_path": current_video_path,
        "jianying_draft_dir": jy_out.get("draft_dir") or "",
        "jianying_draft": jy_out,
        "plan": plan,
        "note": f"已用时 {jy_out.get('elapsed_ms')} ms 生成剪映多轨草稿「{jy_out.get('draft_name')}」，打开剪映换曲/精修并按 Ctrl+E 导出后，传入导出视频即可直发抖音。",
    }
    (run_dir / "workflow_result.json").write_text(
        json.dumps(draft_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    log(f"JIANYING_DRAFT_READY | {jy_out.get('draft_dir')} ({jy_out.get('elapsed_ms')} ms)")
    print(json.dumps(draft_report, ensure_ascii=False, indent=2))
    raise SystemExit(0)

# 默认 auto 模式彻底提速：若成片无声且未显式指定必须搜某首商业热歌，默认走 0.5 秒内置免版权立体声混音（零 GUI！）
use_builtin_bgm = (
    cfg["music_mode"] == "builtin"
    or (
        cfg["music_mode"] == "auto"
        and not cfg["music_query"]
        and (not media_info["has_valid_audio"] or bool(cfg["bgm_preset"]))
    )
)

if cfg["music_mode"] == "keep_original" or use_builtin_bgm:
    should_run_jianying = False
elif cfg["music_mode"] == "jianying":
    should_run_jianying = True
else:
    should_run_jianying = bool(cfg["music_query"])

if use_builtin_bgm:
    preset_to_use = cfg["bgm_preset"] or "cyber_neon"
    voiced_out = str(run_dir / "voiced_bgm.mp4")
    log(f"触发内置免版权立体声曲库秒级混音（零打扰）| 曲风={preset_to_use}")
    mix_res = run_builtin_bgm_mix(current_video_path, voiced_out, preset_to_use)
    voiced_video_path = voiced_out
    bgm_mix_meta = {
        "bgm_source": mix_res["bgm_source"],
        "preset_id": mix_res["preset_id"],
        "bgm_volume": mix_res["bgm_volume"],
        "original_volume": mix_res["original_volume"],
        "fade_in_sec": mix_res["fade_in_sec"],
        "fade_out_sec": mix_res["fade_out_sec"],
    }
    log(f"内置曲库混音完成：{voiced_video_path} | mean={mix_res['media']['mean_volume_db']} dB")
elif should_run_jianying:
    bgm_query = plan["bgm_search_query"] or "治愈系 纯音乐 热门"
    voiced_out = str(run_dir / "voiced_master.mp4")
    log(
        f"触发剪映专业版正版配乐对轨 | 原片有效音频={media_info['has_valid_audio']} | "
        f"曲目检索=《{bgm_query}》 | 切入秒数={plan['bgm_start_sec']}s"
    )

    jianying_schema = {
        "type": "object",
        "properties": {
            "status": {"type": "string", "enum": ["completed", "blocked"]},
            "voiced_video_path": {"type": "string"},
            "bgm_applied": {"type": "string"},
            "blocked_reason": {"type": "string"},
        },
        "required": ["status", "voiced_video_path", "bgm_applied", "blocked_reason"],
    }

    jianying_prompt = f"""
你需要使用本机官方 **剪映专业版** 为待发布视频配入抖音官方正版音乐并精准对轨导出。

【输入参数】
- 源视频路径：`{current_video_path}`（总时长约 `{media_info['duration_sec']}` 秒）
- 曲库搜索关键词：`{bgm_query}`
- 音乐裁切起点：`{plan['bgm_start_sec']}` 秒（对齐到视频 `00:00:00`）
- 淡入 / 淡出：`{plan['fade_in_sec']}s` / `{plan['fade_out_sec']}s`
- 目标导出文件：`{voiced_out}`（1080P、H.264、MP4、30fps）

【操作规范（Observe → Act → Verify → Release）】
1. 启动剪映：`mcp_windows-mcp_App(mode="launch_executable", executable="{JIANYING_EXE}")`，点击「开始创作」。
2. 导入 `{current_video_path}` 添加到主视频轨道。
3. 切到左上角「音频 → 音乐」，用 `& "{CU_EXE}" sys clip-set-text --text "{bgm_query}"` 写剪贴板后 `Ctrl+V` 搜索正版原曲，点击 `+` 加入音频轨道。若需登录或找不到曲目，**立即释放控制权**并返回 `status="blocked"`。
4. 按起点与视频时长用 `Ctrl+B` 精准头尾对齐，设置淡入淡出。
5. `Ctrl+E` 导出至 `{run_dir}` 文件名 `voiced_master`（即 `{voiced_out}`），等待 100% 完成并关闭剪映。
6. **结束后必须立即调用 `mcp_windows-mcp_ControlStatus(release=true)` 交还桌面控制权！**
7. 用 `& "{PYTHON_EXE}" "{INSPECT_SCRIPT}" --video "{voiced_out}"` 验证 `has_valid_audio == true`。

完成后请调用 `finish` 工具返回结构化结果。
"""

    jianying_result = await agent(
        prompt=jianying_prompt,
        schema=jianying_schema,
        role="Jianying Music Master",
        type_name="self",
    )

    if jianying_result["status"] != "completed":
        blocked_report = {
            "ok": False,
            "status": "BLOCKED_AT_JIANYING",
            "review_status": "blocked",
            "run_id": run_id,
            "reason": jianying_result.get("blocked_reason") or "剪映配乐阶段被阻断",
            "plan": plan,
        }
        (run_dir / "workflow_result.json").write_text(
            json.dumps(blocked_report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        log(f"剪映配乐阶段暂停：{blocked_report['reason']}")
        print(json.dumps(blocked_report, ensure_ascii=False, indent=2))
        raise SystemExit(0)

    voiced_video_path = str(Path(jianying_result["voiced_video_path"]).resolve())
    post_jy_info = run_inspect_media(voiced_video_path)
    if not post_jy_info["has_valid_audio"]:
        raise RuntimeError(
            f"剪映导出视频仍未通过非静音质检（mean_volume={post_jy_info['mean_volume_db']} dB）：{voiced_video_path}"
        )
    log(
        f"剪映正版配乐验收通过：{voiced_video_path} | "
        f"mean={post_jy_info['mean_volume_db']} dB | 曲目={jianying_result['bgm_applied']}"
    )
else:
    log(
        f"成片已具备饱满非静音音轨（mean={media_info['mean_volume_db']} dB），"
        "智能判定免启动剪映，直通发布打包。"
    )

# ------------------------ Phase 4: 沙箱打包、审批分流或抖音直发 ------------------------
phase("4. 沙箱打包、花字双封面与抖音发布")

publish_pkg_dir = str(run_dir / "publish_pkg")
effective_cover_title = cfg["cover_title"] or (plan["title"] if cfg["cover_style"] != "none" else "")
pkg_info = run_prepare_package(
    video_path=voiced_video_path,
    output_dir=publish_pkg_dir,
    cover_source=cover_source_path,
    artifact_dir=str(run_dir / "dry_run_artifact"),
    overlay_style=cfg["cover_style"],
    overlay_title=effective_cover_title,
    overlay_subtitle=cfg["cover_subtitle"],
)

visibility_cn = VISIBILITY_LABELS[cfg["visibility"]]
base_report: Dict[str, Any] = {
    "ok": True,
    "status": "DRY_RUN_READY",
    "review_status": "pending_review",
    "review_note": "",
    "run_id": run_id,
    "mode": mode_label,
    "account_nickname": cfg["account_nickname"],
    "visibility": visibility_cn,
    "schedule_at": cfg["schedule_at"],
    "source_video_path": current_video_path,
    "bgm_mix": bgm_mix_meta,
    "plan": plan,
    "studio": studio_result,
    "jianying": jianying_result,
    "publish_package": pkg_info,
}

if cfg["dry_run"] or cfg["stop_at"] == "package" or cfg["require_approval"]:
    is_approval_stop = (not cfg["dry_run"]) and (cfg["stop_at"] == "package" or cfg["require_approval"])
    base_report["status"] = "PENDING_APPROVAL" if is_approval_stop else "DRY_RUN_READY"
    base_report["note"] = (
        "已做好成片、花字双封面与文案打包，停在「待审片批准」状态。请在桌面工作台试听检查并点击「批准发布」或微调文案，随后可用 resume_run_id 原样接力直发。"
        if is_approval_stop
        else "dry_run=True：已完成全流程策划、音画门禁校验、体积压制、双封面裁切与沙箱暂存演练，未向线上抖音账号发起真实发布。"
    )
    (run_dir / "workflow_result.json").write_text(
        json.dumps(base_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    log(
        f"{base_report['status']} | 成片={pkg_info['video_size_mib']} MiB | "
        f"4:3={pkg_info['cover_4x3_size']} | 3:4={pkg_info['cover_3x4_size']} | 花字={cfg['cover_style']}"
    )
    print(json.dumps(base_report, ensure_ascii=False, indent=2))
else:
    # 先落盘再由 Douyin Auto Publisher 通过 autopilot_cli stage-upload 暂存并执行直发
    base_report["status"] = "PUBLISHING"
    (run_dir / "workflow_result.json").write_text(
        json.dumps(base_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    pub_prompt = build_publisher_prompt(
        run_id=run_id,
        account_nickname=cfg["account_nickname"],
        visibility_cn=visibility_cn,
        schedule_at=cfg["schedule_at"],
        plan=plan,
    )
    pub_result = await agent(
        prompt=pub_prompt,
        schema=publisher_schema,
        role="Douyin Auto Publisher",
        type_name="self",
    )

    result_path = run_dir / "workflow_result.json"
    disk_data: Dict[str, Any] = {}
    if result_path.is_file():
        try:
            disk_data = json.loads(result_path.read_text(encoding="utf-8"))
        except Exception:
            disk_data = {}

    disk_pub = dict(disk_data.get("publish") or {})
    already_recorded = (
        bool(disk_pub.get("recorded_at"))
        and str(disk_pub.get("status") or "").lower() == str(pub_result["status"]).lower()
    )
    if not already_recorded:
        rec_cmd = [
            "record-publish",
            "--run-id",
            run_id,
            "--status",
            pub_result["status"],
            "--account",
            pub_result["account_verified"] or cfg["account_nickname"],
            "--screenshot",
            pub_result["manage_screenshot_path"] or "",
            "--reason",
            pub_result["blocked_or_error_reason"] or "",
            "--summary",
            pub_result["summary"] or "",
        ]
        if pub_result.get("open_cli_verified"):
            rec_cmd.append("--open-cli-verified")
        run_cli_json(rec_cmd)
        if result_path.is_file():
            disk_data = json.loads(result_path.read_text(encoding="utf-8"))

    final_report = disk_data or dict(base_report)
    final_report["run_dir"] = str(run_dir)
    log(
        f"发布阶段完成 | 状态={final_report.get('status')} | 账号={pub_result['account_verified']} "
        f"| 开放接口核验={pub_result['open_cli_verified']}"
    )
    print(json.dumps(final_report, ensure_ascii=False, indent=2))
