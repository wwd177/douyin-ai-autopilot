# -*- coding: utf-8 -*-
"""
抖音 AI 自动创作与发布工作台（Studio v2.0）同源业务内核。

桌面检查台 HTTP 服务（desktop_app/server.py）、AI 智能体命令行（scripts/autopilot_cli.py）
与多智能体工作流（workflow.py）全部共享本模块，确保队列状态、审批流、封面工坊、
秒级混音、违禁词雷达与沙箱暂存 100% 同源一致。
"""

import contextlib
import copy
import datetime
import hashlib
import json
import msvcrt
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
RUNS_DIR = PROJECT_ROOT / "runs"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from bgm_mixer import BGM_PRESETS, mix_video_bgm  # noqa: E402
from cover_designer import COVER_STYLES, COVER_STYLE_IDS  # noqa: E402
from director_craft import (  # noqa: E402
    DIRECTOR_ORDER,
    SKILL_DIRECTOR_MD,
    build_director_shotlist,
    get_director_presets_payload,
)
from humanizer_craft import (  # noqa: E402
    HUMAN_PERSONAS,
    SKILL_HUMAN_CREATOR_MD,
    audit_human_copy,
    craft_human_douyin_copy,
    sanitize_cover_text,
)
from fast_edit_cli import render_fast_edit  # noqa: E402
from inspect_media import FFMPEG_EXE, FFPROBE_EXE, detect_best_h264_encoder, inspect_video, resolve_max_size_mib  # noqa: E402
from smart_bgm import analyze_song_beats_and_structure, resolve_and_cut_smart_bgm  # noqa: E402
from vibe_cinema_studio import (  # noqa: E402
    VIBE_ENGINES,
    VENDOR_THREE_DIR,
    VENDOR_WEBGL_DIR,
    render_preview_contact_grid,
    render_vibe_cinema_mv,
    select_vibe_engine,
)
from song_director_bible import (  # noqa: E402
    BESPOKE_WORLDS,
    NARRATIVE_ARCS,
    WORLD_ORDER,
    build_song_creative_bible,
)
from director_score_engine import (  # noqa: E402
    LYRIC_CLOSEUP_CATALOG,
    build_director_score,
    list_song_portfolios,
    save_song_portfolio,
)
from music_structure_analyzer import (  # noqa: E402
    align_lyrics_to_structure,
    analyze_music_structure,
)
from analytics_feedback import (  # noqa: E402
    DEFAULT_METRICS_PATH,
    get_feedback_report,
    ingest_creator_works,
)
from multi_platform_export import (  # noqa: E402
    SUPPORTED_PLATFORMS,
    export_multi_platform_bundle,
)
from prepare_publish_package import (  # noqa: E402
    COVER_3X4_NAME,
    COVER_4X3_NAME,
    UPLOAD_VIDEO_NAME,
    generate_dual_covers,
    prepare_package,
    select_cover_source,
    stage_to_browser_uploads,
)

from runtime_env import (  # noqa: E402
    CU_EXE,
    DEFAULT_ACCOUNT_NICKNAME,
    DOUYIN_CLI_EXE,
    JIANYING_EXE,
    JY_DRAFT_ENGINE,
    JY_MCP_PYTHON,
    JY_MCP_SERVER,
    LEGACY_SKILL_MD,
    NATIVE_PLUGIN_DIR,
    PYTHON_EXE,
)

NATIVE_PLUGIN_JSON = NATIVE_PLUGIN_DIR / "plugin.json"
GLOBAL_SKILL_MD = NATIVE_PLUGIN_DIR / "skills" / "douyin-autopilot" / "SKILL.md"
RENDER_PS1 = str(SCRIPT_DIR / "render_html_canvas_video.ps1")
TEMPLATE_DIR = str(PROJECT_ROOT / "templates")
TEST_PIPELINE_PY = str(PROJECT_ROOT / "tests" / "test_pipeline.py")
AUTOPILOT_CLI_PY = str(SCRIPT_DIR / "autopilot_cli.py")
DOUYIN_MCP_SERVER_PY = str(SCRIPT_DIR / "mcp_server.py")
FAST_EDIT_CLI_PY = str(SCRIPT_DIR / "fast_edit_cli.py")
LAUNCHER_EXE = PROJECT_ROOT / "DouyinAutopilotInspector.exe"
SERVER_STATE_FILE = PROJECT_ROOT / "desktop_app" / ".server.json"

VISIBILITY_TO_CN = {
    "public": "公开",
    "private": "仅自己可见",
    "friends": "好友可见",
    "公开": "公开",
    "仅自己可见": "仅自己可见",
    "好友可见": "好友可见",
}

VISIBILITY_TO_CODE = {
    "公开": "public",
    "仅自己可见": "private",
    "好友可见": "friends",
    "public": "public",
    "private": "private",
    "friends": "friends",
}

RECOMMENDED_HASHTAGS: List[str] = [
    "AIGC",
    "vibecoding",
    "赛博朋克",
    "视觉艺术",
    "霓虹雨夜",
    "深夜治愈",
    "AI动画",
    "二次元氛围感",
    "创意编程",
    "数字艺术",
]

# 常见抖音广告极限词与站外引流高危提示词（软提醒，不强制阻断）
_RISK_RULES: List[Tuple[str, str]] = [
    (r"(国家级|世界级|全网第一|绝对第一|销量第一|史上最强|顶级绝无仅有)", "包含广告法高危极限词，容易触发平台限流审核"),
    (r"(最便宜|全网最低|包治百病|绝对有效|100%有效|稳赚不赔|暴富)", "包含夸大/绝对化承诺词汇，建议改为客观体验表达"),
    (r"(加微信|加我微信|微信号|加V\b|加VX|VX[:：]?\s*\w|私信领|点我头像进群|站外购买)", "包含站外引流/联系方式敏感词，极易触发限流或违规警告"),
]

VALID_REVIEW_STATUSES = {
    "pending_review",
    "approved",
    "needs_revision",
    "published",
    "blocked",
}


def find_browser_exe() -> Optional[str]:
    candidates = [
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def _read_image_size(path_str: Optional[str]) -> Optional[List[int]]:
    if not path_str or not os.path.isfile(path_str):
        return None
    try:
        with Image.open(path_str) as im:
            return [int(im.size[0]), int(im.size[1])]
    except Exception:
        return None


def _check_ratio_ok(size: Optional[List[int]], ratio_w: float, ratio_h: float) -> bool:
    if not size or size[0] <= 0 or size[1] <= 0:
        return False
    actual = size[0] / float(size[1])
    target = ratio_w / float(ratio_h)
    return abs(actual - target) < 0.015 and min(size[0], size[1]) >= 720


def normalize_hashtags(raw_tags: Any) -> List[str]:
    if isinstance(raw_tags, str):
        items = [t.strip().lstrip("#") for t in re.split(r"[\s,，#]+", raw_tags) if t.strip()]
    elif isinstance(raw_tags, (list, tuple)):
        items = [str(t).strip().lstrip("#").replace(" ", "") for t in raw_tags if str(t).strip()]
    else:
        items = []
    dedup: List[str] = []
    for t in items:
        if t and t not in dedup:
            dedup.append(t)
    return dedup[:5]


def scan_copy_risks(title: str, caption: str, hashtags: List[str]) -> List[str]:
    """扫描标题、简介与话题中的常见抖音限流极限词与导流词，返回可读预警列表。"""
    combined = " ".join([title or "", caption or "", " ".join(hashtags or [])])
    warnings: List[str] = []
    for pattern, reason in _RISK_RULES:
        hits = re.findall(pattern, combined, flags=re.IGNORECASE)
        if hits:
            sample = "、".join(sorted({h if isinstance(h, str) else h[0] for h in hits})[:3])
            warnings.append(f"命中「{sample}」：{reason}")
    return warnings


def validate_schedule_time(schedule_at: str) -> Tuple[bool, str, str]:
    """
    校验抖音定时发布时间。
    空字符串代表立即发布；非空需符合 YYYY-MM-DD HH:MM 且在未来 2 小时 ~ 14 天内。
    """
    raw = str(schedule_at or "").strip()
    if not raw:
        return True, "", "立即发布"

    normalized = raw.replace("T", " ")[:16]
    try:
        dt = datetime.datetime.strptime(normalized, "%Y-%m-%d %H:%M")
    except ValueError:
        return False, normalized, "时间格式无效，请使用 YYYY-MM-DD HH:MM"

    now = datetime.datetime.now()
    delta_hours = (dt - now).total_seconds() / 3600.0
    if delta_hours < 2.0:
        return False, normalized, "抖音定时发布要求至少晚于当前时间 2 小时"
    if delta_hours > 14.0 * 24.0:
        return False, normalized, "抖音定时发布仅支持未来 14 天以内"
    return True, normalized, f"定时发布：{normalized}"


def infer_review_status(data: Dict[str, Any]) -> str:
    explicit = str(data.get("review_status") or "").strip().lower()
    if explicit in VALID_REVIEW_STATUSES:
        return explicit
    top_status = str(data.get("status") or "").upper()
    if top_status == "PUBLISHED":
        return "published"
    if top_status == "APPROVED_TO_PUBLISH":
        return "approved"
    if top_status == "NEEDS_REVISION":
        return "needs_revision"
    if "BLOCKED" in top_status:
        return "blocked"
    return "pending_review"


_RUN_LOCKS_GUARD = threading.Lock()
_RUN_THREAD_LOCKS: Dict[str, threading.RLock] = {}
_RUN_LOCK_DEPTH: Dict[str, int] = {}


def _get_thread_lock(run_id: str) -> threading.RLock:
    with _RUN_LOCKS_GUARD:
        lock = _RUN_THREAD_LOCKS.get(run_id)
        if lock is None:
            lock = threading.RLock()
            _RUN_THREAD_LOCKS[run_id] = lock
        return lock


@contextlib.contextmanager
def _run_lock(run_id: str, timeout_sec: float = 15.0) -> Iterator[None]:
    """跨进程 + 进程内多线程可重入批次互斥锁，杜绝并发读-改-写造成的 Lost Update。"""
    rid = str(run_id or "").strip()
    tlock = _get_thread_lock(rid)
    tlock.acquire()
    fh = None
    locked_file = False
    is_outermost = False
    try:
        depth = _RUN_LOCK_DEPTH.get(rid, 0)
        if depth == 0:
            is_outermost = True
            run_dir = RUNS_DIR / rid
            if run_dir.is_dir():
                lock_file = run_dir / ".run.lock"
                fh = open(lock_file, "a+b")
                fh.seek(0, os.SEEK_END)
                if fh.tell() == 0:
                    fh.write(b"\x00")
                    fh.flush()
                deadline = time.monotonic() + max(1.0, float(timeout_sec))
                while True:
                    try:
                        fh.seek(0)
                        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                        locked_file = True
                        break
                    except OSError:
                        if time.monotonic() >= deadline:
                            raise TimeoutError(f"等待批次 {rid} 互斥锁超时（>{timeout_sec}s）")
                        time.sleep(0.04)
        _RUN_LOCK_DEPTH[rid] = depth + 1
        try:
            yield
        finally:
            cur_d = _RUN_LOCK_DEPTH.get(rid, 1) - 1
            if cur_d <= 0:
                _RUN_LOCK_DEPTH.pop(rid, None)
            else:
                _RUN_LOCK_DEPTH[rid] = cur_d
    finally:
        if is_outermost and fh is not None:
            if locked_file:
                try:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
            try:
                fh.close()
            except Exception:
                pass
        tlock.release()


def _file_ver(path_str: Optional[str]) -> int:
    """返回文件毫秒级 mtime 版本号，用于前端精确缓存击穿且避免无关文件重载闪黑。"""
    if not path_str or not os.path.isfile(path_str):
        return 0
    try:
        return int(os.stat(path_str).st_mtime_ns // 1_000_000)
    except OSError:
        return 0


def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        last_exc: Optional[BaseException] = None
        for attempt in range(5):
            try:
                os.replace(str(tmp), str(path))
                last_exc = None
                break
            except (PermissionError, OSError) as exc:
                last_exc = exc
                if attempt < 4:
                    time.sleep(0.05)
        if last_exc is not None:
            raise last_exc
    finally:
        tmp.unlink(missing_ok=True)


def _resolve_run_dir(run_id: str) -> Path:
    rid = str(run_id or "").strip()
    if not rid or "/" in rid or "\\" in rid or ".." in rid or rid.startswith("_"):
        raise ValueError(f"非法的 run_id：{run_id!r}")
    target = (RUNS_DIR / rid).resolve()
    try:
        target.relative_to(RUNS_DIR.resolve())
    except ValueError as exc:
        raise ValueError(f"run_id 越界：{run_id!r}") from exc
    if not target.is_dir():
        raise FileNotFoundError(f"未找到指定运行批次：{rid}")
    return target


def _load_run_raw(run_dir: Path) -> Dict[str, Any]:
    result_json = run_dir / "workflow_result.json"
    if result_json.is_file():
        try:
            return json.loads(result_json.read_text(encoding="utf-8-sig"))
        except Exception:
            return {}
    return {}


_RUN_ENTRY_CACHE_LOCK = threading.Lock()
_RUN_ENTRY_CACHE: Dict[str, Tuple[Tuple[Any, ...], Dict[str, Any]]] = {}


def evict_run_cache(run_dir: Path) -> None:
    """当删除指定批次目录时同步驱逐内存缓存条目。"""
    key = str(Path(run_dir).resolve())
    with _RUN_ENTRY_CACHE_LOCK:
        _RUN_ENTRY_CACHE.pop(key, None)


def _stat_sig(fp: Path) -> Tuple[int, int]:
    try:
        st = fp.stat()
        return int(st.st_mtime_ns), int(st.st_size)
    except OSError:
        return (0, 0)


def build_run_entry(run_dir: Path) -> Optional[Dict[str, Any]]:
    """读取单个 runs/<run_id> 目录，标准化为桌面端与 CLI 共用的结构（带文件指纹 mtime 内存缓存，提速 50×+）。"""
    if not run_dir.is_dir() or run_dir.name.startswith("_") or run_dir.name.startswith("."):
        return None

    result_json = run_dir / "workflow_result.json"
    pkg_dir = run_dir / "publish_pkg"
    default_mp4 = pkg_dir / UPLOAD_VIDEO_NAME
    default_c43 = pkg_dir / COVER_4X3_NAME
    default_c34 = pkg_dir / COVER_3X4_NAME
    # 将当前分钟计入指纹以保证定时发布 schedule_at 的时间校验永不陈旧
    now_min = int(time.time() // 60)
    cache_sig = (
        _stat_sig(result_json),
        _stat_sig(default_mp4),
        _stat_sig(default_c43),
        _stat_sig(default_c34),
        now_min,
    )
    cache_key = str(run_dir.resolve())
    with _RUN_ENTRY_CACHE_LOCK:
        hit = _RUN_ENTRY_CACHE.get(cache_key)
        if hit is not None and hit[0] == cache_sig:
            return copy.deepcopy(hit[1])

    data = _load_run_raw(run_dir)
    pkg: Dict[str, Any] = dict(data.get("publish_package") or {})

    video_path = pkg.get("video_path") or (str(default_mp4) if default_mp4.is_file() else "")
    cover_4x3_path = pkg.get("cover_4x3_path") or (str(default_c43) if default_c43.is_file() else "")
    cover_3x4_path = pkg.get("cover_3x4_path") or (str(default_c34) if default_c34.is_file() else "")

    if not result_json.is_file() and not video_path and not cover_4x3_path:
        return None

    source_video_path = str(data.get("source_video_path") or "")
    if not source_video_path:
        studio = data.get("studio") or {}
        if studio.get("master_video_path"):
            source_video_path = str(studio["master_video_path"])

    pub_info = data.get("publish") or {}
    screenshot_path = str(pub_info.get("manage_screenshot_path") or "")
    if not (screenshot_path and os.path.isfile(screenshot_path)):
        screenshot_path = ""

    if video_path and os.path.isfile(video_path) and ("mean_volume_db" not in pkg or "is_noise_only" not in pkg):
        inspected = inspect_video(video_path)
        if inspected.get("ok"):
            pkg.setdefault("video_size_bytes", inspected["size_bytes"])
            pkg.setdefault("video_size_mib", inspected["size_mib"])
            pkg.setdefault("duration_sec", inspected["duration_sec"])
            pkg.setdefault("resolution", f"{inspected['width']}x{inspected['height']}")
            pkg.setdefault("has_valid_audio", inspected["has_valid_audio"])
            pkg.setdefault("mean_volume_db", inspected["mean_volume_db"])
            pkg.setdefault("max_volume_db", inspected["max_volume_db"])
            pkg.setdefault("spectral_flatness", inspected.get("spectral_flatness"))
            pkg.setdefault("tonal_score", inspected.get("tonal_score"))
            pkg.setdefault("is_noise_only", bool(inspected.get("is_noise_only", False)))

    c43_size = _read_image_size(cover_4x3_path) or pkg.get("cover_4x3_size")
    c34_size = _read_image_size(cover_3x4_path) or pkg.get("cover_3x4_size")

    plan = dict(data.get("plan") or {})
    if "title" in plan and plan.get("title") is not None:
        title = str(plan.get("title")).strip()
    else:
        title = str(pub_info.get("published_title") or run_dir.name).strip()
    caption_body = str(plan.get("caption_body") or "")
    hashtags = normalize_hashtags(plan.get("hashtags") or [])
    subtitles = list(plan.get("subtitles") or [])

    title_len = len(title)
    title_ok = 1 <= title_len <= 30
    no_duplicate_title = bool(title) and (title not in caption_body)
    has_valid_audio = bool(pkg.get("has_valid_audio", False))
    size_mib = float(pkg.get("video_size_mib") or 0.0)
    dur_for_size = float(pkg.get("duration_sec") or 0.0)
    max_allowed_mib = resolve_max_size_mib(dur_for_size)
    size_ok = 0.0 < size_mib <= max_allowed_mib
    c43_ok = _check_ratio_ok(c43_size, 4, 3)
    c34_ok = _check_ratio_ok(c34_size, 3, 4)

    upload_names = pkg.get("browser_upload_filenames") or {
        "video": Path(video_path).name if video_path else "",
        "cover_4x3": Path(cover_4x3_path).name if cover_4x3_path else "",
        "cover_3x4": Path(cover_3x4_path).name if cover_3x4_path else "",
    }
    ascii_ok = all(
        bool(v) and all(ord(ch) < 128 and ch not in "/\\ " for ch in str(v))
        for v in upload_names.values()
    )

    schedule_raw = str(data.get("schedule_at") or "")
    schedule_ok, schedule_norm, schedule_hint = validate_schedule_time(schedule_raw)
    risk_warnings = scan_copy_risks(title, caption_body, hashtags)

    cover_overlay_tmp = dict(pkg.get("cover_overlay") or {"style": "none", "title": "", "subtitle": ""})
    human_audit = audit_human_copy(
        title=title,
        caption_body=caption_body,
        hashtags=hashtags,
        cover_title=str(cover_overlay_tmp.get("title") or ""),
        cover_subtitle=str(cover_overlay_tmp.get("subtitle") or ""),
    )
    if not human_audit["is_human_like"]:
        risk_warnings.append(f"ANTI_AI_COPY_WARN：{human_audit['summary']}")

    is_noise_only = bool(pkg.get("is_noise_only", False))
    wants_bgm = bool(plan.get("need_commercial_bgm", False) or str(plan.get("bgm_search_query") or "").strip())
    bgm_musical_ok = not (wants_bgm and is_noise_only)
    if not bgm_musical_ok:
        risk_warnings.append("BGM_NOISE_ONLY_GATE：检测到当前音轨仅为雨声/白噪底噪，尚未混入真正音乐旋律，已阻断裸发！")

    all_hard_gates_ok = (
        has_valid_audio
        and bgm_musical_ok
        and size_ok
        and title_ok
        and no_duplicate_title
        and c43_ok
        and c34_ok
        and ascii_ok
        and schedule_ok
    )

    review_status = infer_review_status(data)
    review_note = str(data.get("review_note") or "")
    status = str(data.get("status") or ("MANUAL_CHECK_READY" if video_path else "UNKNOWN")).upper()
    visibility_cn = VISIBILITY_TO_CN.get(str(data.get("visibility") or "公开"), "公开")
    visibility_code = VISIBILITY_TO_CODE.get(visibility_cn, "public")

    mtime = result_json.stat().st_mtime if result_json.is_file() else run_dir.stat().st_mtime
    updated_str = datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")

    cover_overlay = dict(pkg.get("cover_overlay") or {"style": "none", "title": "", "subtitle": ""})
    bgm_mix_info = dict(data.get("bgm_mix") or {})

    entry_obj = {
        "run_id": run_dir.name,
        "run_dir": str(run_dir),
        "updated_at": updated_str,
        "mtime": mtime,
        "status": status,
        "review_status": review_status,
        "review_note": review_note,
        "ok": bool(data.get("ok", True)),
        "mode": str(data.get("mode") or "本地检查包"),
        "account_nickname": str(data.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME),
        "visibility": visibility_cn,
        "visibility_code": visibility_code,
        "schedule_at": schedule_norm,
        "director_style": str(data.get("director_style") or (data.get("vibe_cinema") or {}).get("director_style") or ""),
        "world": str((data.get("vibe_cinema") or {}).get("world") or (data.get("vibe_cinema") or {}).get("palette") or ""),
        "world_name": str((data.get("vibe_cinema") or {}).get("world_name") or ""),
        "narrative_arc": str((data.get("vibe_cinema") or {}).get("narrative_arc") or ""),
        "shot_count": int((data.get("vibe_cinema") or {}).get("shot_count") or 0),
        "selected_closeups": (data.get("vibe_cinema") or {}).get("selected_closeups") or {},
        "bayer_dither": (data.get("vibe_cinema") or {}).get("bayer_dither"),
        "note": str(data.get("note") or data.get("reason") or pub_info.get("summary") or ""),
        "plan": {
            "title": title,
            "caption_body": caption_body,
            "hashtags": hashtags,
            "subtitles": subtitles,
            "creative_concept": str(plan.get("creative_concept") or ""),
            "need_commercial_bgm": bool(plan.get("need_commercial_bgm", False)),
            "bgm_search_query": str(plan.get("bgm_search_query") or ""),
            "bgm_start_sec": float(plan.get("bgm_start_sec") or 0.0),
            "fade_in_sec": float(plan.get("fade_in_sec") or 0.4),
            "fade_out_sec": float(plan.get("fade_out_sec") or 1.2),
            "is_ai_generated": bool(plan.get("is_ai_generated", True)),
        },
        "media": {
            "video_path": video_path if (video_path and os.path.isfile(video_path)) else "",
            "video_ver": _file_ver(video_path),
            "source_video_path": source_video_path if (source_video_path and os.path.isfile(source_video_path)) else "",
            "source_video_ver": _file_ver(source_video_path),
            "cover_4x3_path": cover_4x3_path if (cover_4x3_path and os.path.isfile(cover_4x3_path)) else "",
            "cover_4x3_ver": _file_ver(cover_4x3_path),
            "cover_3x4_path": cover_3x4_path if (cover_3x4_path and os.path.isfile(cover_3x4_path)) else "",
            "cover_3x4_ver": _file_ver(cover_3x4_path),
            "cover_source_used": str(pkg.get("cover_source_used") or ""),
            "cover_4x3_size": c43_size,
            "cover_3x4_size": c34_size,
            "cover_auto_timestamp_sec": pkg.get("cover_auto_timestamp_sec"),
            "cover_overlay": cover_overlay,
            "bgm_mix": bgm_mix_info,
            "jianying_draft_dir": str(data.get("jianying_draft_dir") or ""),
            "manage_screenshot_path": screenshot_path,
            "screenshot_ver": _file_ver(screenshot_path),
            "video_size_bytes": int(pkg.get("video_size_bytes") or 0),
            "video_size_mib": round(size_mib, 4),
            "duration_sec": float(pkg.get("duration_sec") or 0.0),
            "resolution": str(pkg.get("resolution") or ""),
            "transcode_mode": str(pkg.get("transcode_mode") or ""),
            "has_valid_audio": has_valid_audio,
            "mean_volume_db": pkg.get("mean_volume_db"),
            "max_volume_db": pkg.get("max_volume_db"),
            "tonal_score": pkg.get("tonal_score"),
            "is_noise_only": is_noise_only,
            "browser_upload_filenames": upload_names,
        },
        "publish": {
            "status": str(pub_info.get("status") or ""),
            "account_verified": str(pub_info.get("account_verified") or ""),
            "open_cli_verified": bool(pub_info.get("open_cli_verified", False)),
            "blocked_or_error_reason": str(pub_info.get("blocked_or_error_reason") or ""),
            "summary": str(pub_info.get("summary") or ""),
        },
        "checks": {
            "title_len": title_len,
            "title_ok": title_ok,
            "no_duplicate_title": no_duplicate_title,
            "hashtags_count": len(hashtags),
            "hashtags_ok": 1 <= len(hashtags) <= 5,
            "audio_ok": has_valid_audio,
            "bgm_musical_ok": bgm_musical_ok,
            "size_ok": size_ok,
            "cover_4x3_ok": c43_ok,
            "cover_3x4_ok": c34_ok,
            "ascii_names_ok": ascii_ok,
            "schedule_ok": schedule_ok,
            "schedule_hint": schedule_hint,
            "human_copy_score": human_audit["human_score"],
            "human_copy_verdict": human_audit["verdict"],
            "human_copy_ok": human_audit["is_human_like"],
            "human_copy_summary": human_audit["summary"],
            "risk_warnings": risk_warnings,
            "all_hard_gates_ok": all_hard_gates_ok,
            "ready_to_publish": all_hard_gates_ok and review_status != "needs_revision",
        },
    }
    with _RUN_ENTRY_CACHE_LOCK:
        if len(_RUN_ENTRY_CACHE) > 256:
            _RUN_ENTRY_CACHE.clear()
        _RUN_ENTRY_CACHE[cache_key] = (cache_sig, copy.deepcopy(entry_obj))
    return entry_obj


def compute_runs_digest() -> Dict[str, Any]:
    """毫秒级计算 runs/ 目录状态指纹，供桌面工作台无感实时热同步 AI 后台修改。"""
    h = hashlib.sha1()
    count = 0
    latest_run_id = ""
    latest_mtime_ns = 0
    if RUNS_DIR.is_dir():
        entries: List[Tuple[str, int, int]] = []
        for child in RUNS_DIR.iterdir():
            if not child.is_dir() or child.name.startswith("_") or child.name.startswith("."):
                continue
            rj = child / "workflow_result.json"
            c43 = child / "publish_pkg" / COVER_4X3_NAME
            c34 = child / "publish_pkg" / COVER_3X4_NAME
            vmp4 = child / "publish_pkg" / UPLOAD_VIDEO_NAME
            if not (rj.is_file() or vmp4.is_file() or c43.is_file()):
                continue
            count += 1
            parts = [child.name]
            max_ns = 0
            for fp in (rj, c43, c34, vmp4):
                if fp.is_file():
                    st = fp.stat()
                    parts.append(f"{fp.name}:{st.st_mtime_ns}:{st.st_size}")
                    if st.st_mtime_ns > max_ns:
                        max_ns = st.st_mtime_ns
            entries.append(("|".join(parts), max_ns, count))
            if max_ns > latest_mtime_ns:
                latest_mtime_ns = max_ns
                latest_run_id = child.name
        entries.sort(key=lambda x: x[0])
        for sig, _, _ in entries:
            h.update(sig.encode("utf-8"))
            h.update(b"\n")
    return {
        "ok": True,
        "digest": h.hexdigest(),
        "count": count,
        "latest_run_id": latest_run_id,
    }


def list_runs(filter_status: str = "all") -> List[Dict[str, Any]]:
    if not RUNS_DIR.is_dir():
        return []
    flt = (filter_status or "all").strip().lower()
    entries: List[Dict[str, Any]] = []
    for child in RUNS_DIR.iterdir():
        entry = build_run_entry(child)
        if not entry:
            continue
        if flt != "all":
            if flt == "pending" and entry["review_status"] != "pending_review":
                continue
            elif flt in VALID_REVIEW_STATUSES and entry["review_status"] != flt:
                continue
        entries.append(entry)
    entries.sort(key=lambda item: item["mtime"], reverse=True)
    return entries


def get_run(run_id: str) -> Dict[str, Any]:
    run_dir = _resolve_run_dir(run_id)
    entry = build_run_entry(run_dir)
    if not entry:
        raise FileNotFoundError(f"批次 {run_id} 缺少有效的媒体或配置记录。")
    return entry


def import_video_as_run(
    video_path: str,
    title: str = "",
    caption_body: str = "",
    hashtags: Any = None,
    cover_source: Optional[str] = None,
    cover_timestamp_sec: Optional[float] = None,
    overlay_style: str = "none",
    overlay_title: str = "",
    overlay_subtitle: str = "",
    bgm_preset: str = "",
    bgm_file: str = "",
    bgm_volume: float = 0.85,
    original_volume: float = 0.0,
    account_nickname: str = DEFAULT_ACCOUNT_NICKNAME,
    visibility: str = "public",
    schedule_at: str = "",
    music_query: str = "",
    music_start_sec: float = 0.0,
    max_size_mib: Optional[float] = None,
    silence_threshold_db: float = -45.0,
    allow_silent: bool = False,
    approve: bool = False,
    mode_label: str = "桌面台 · 本地预检打包",
    prefix: str = "manual",
) -> Tuple[int, Dict[str, Any]]:
    """导入本地视频（可选秒级内置混音 + 花字双封面）并创建标准检查批次。"""
    src_video = Path(video_path).expanduser().resolve()
    if not src_video.is_file():
        return 1, {"ok": False, "error_code": "VIDEO_NOT_FOUND", "error": f"视频文件不存在：{src_video}"}

    run_id = f"{prefix}_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4]
    run_dir = RUNS_DIR / run_id
    pkg_dir = run_dir / "publish_pkg"
    run_dir.mkdir(parents=True, exist_ok=True)

    work_video = str(src_video)
    bgm_mix_meta: Dict[str, Any] = {}
    if (bgm_preset and bgm_preset.strip()) or (bgm_file and bgm_file.strip()):
        mixed_mp4 = run_dir / "voiced_bgm.mp4"
        mix_res = mix_video_bgm(
            video_path=str(src_video),
            out_video_path=str(mixed_mp4),
            preset_id=bgm_preset.strip(),
            bgm_file=bgm_file.strip(),
            bgm_volume=bgm_volume,
            original_volume=original_volume,
        )
        work_video = str(mixed_mp4)
        bgm_mix_meta = {
            "bgm_source": mix_res["bgm_source"],
            "preset_id": mix_res["preset_id"],
            "bgm_file": mix_res["bgm_file"],
            "bgm_volume": mix_res["bgm_volume"],
            "original_volume": mix_res["original_volume"],
            "fade_in_sec": mix_res["fade_in_sec"],
            "fade_out_sec": mix_res["fade_out_sec"],
        }

    code, pkg_res = prepare_package(
        video_path=work_video,
        output_dir=str(pkg_dir),
        cover_source=cover_source or None,
        cover_timestamp_sec=cover_timestamp_sec,
        artifact_dir=str(run_dir / "dry_run_artifact"),
        max_size_mib=max_size_mib,
        silence_threshold_db=silence_threshold_db,
        allow_silent=allow_silent,
        overlay_style=overlay_style,
        overlay_title=overlay_title,
        overlay_subtitle=overlay_subtitle,
    )
    if code != 0 or not pkg_res.get("ok"):
        shutil.rmtree(run_dir, ignore_errors=True)
        return code, pkg_res

    clean_title = (str(title or "").strip() or src_video.stem)[:30]
    clean_caption = str(caption_body or "").strip() or "本地预检打包完成，请先在桌面播放器试听声音并核验双封面构图。"
    if clean_title and clean_title in clean_caption:
        clean_caption = clean_caption.replace(clean_title, "").strip(" ，,。.;；:：-") or "点击试听成片并核验双封面细节。"
    clean_tags = normalize_hashtags(hashtags) or ["AIGC", "视觉艺术", "vibecoding"]
    vis_cn = VISIBILITY_TO_CN.get(str(visibility or "public").strip(), "公开")
    _, sched_norm, _ = validate_schedule_time(schedule_at)

    review_status = "approved" if approve else "pending_review"
    top_status = "APPROVED_TO_PUBLISH" if approve else "MANUAL_CHECK_READY"

    report = {
        "ok": True,
        "status": top_status,
        "review_status": review_status,
        "review_note": "",
        "run_id": run_id,
        "mode": mode_label,
        "account_nickname": str(account_nickname or DEFAULT_ACCOUNT_NICKNAME).strip() or DEFAULT_ACCOUNT_NICKNAME,
        "visibility": vis_cn,
        "schedule_at": sched_norm,
        "source_video_path": str(src_video),
        "bgm_mix": bgm_mix_meta,
        "plan": {
            "title": clean_title,
            "caption_body": clean_caption,
            "hashtags": clean_tags,
            "subtitles": [],
            "creative_concept": f"来源文件：{src_video}",
            "need_commercial_bgm": bool(music_query),
            "bgm_search_query": str(music_query or "").strip(),
            "bgm_start_sec": float(music_start_sec or 0.0),
            "fade_in_sec": 0.4,
            "fade_out_sec": 1.2,
            "is_ai_generated": True,
        },
        "publish_package": pkg_res,
        "note": "已完成音画门禁、体积压制与 4:3/3:4 双封面生成，可在桌面工作台继续微调文案、花字或直接批准发布。",
    }
    _atomic_write_json(run_dir / "workflow_result.json", report)
    return 0, {"ok": True, "run_id": run_id, "entry": build_run_entry(run_dir)}


def update_run_metadata(
    run_id: str,
    title: Optional[str] = None,
    caption_body: Optional[str] = None,
    hashtags: Any = None,
    visibility: Optional[str] = None,
    account_nickname: Optional[str] = None,
    schedule_at: Optional[str] = None,
    is_ai_generated: Optional[bool] = None,
    bgm_search_query: Optional[str] = None,
    bgm_start_sec: Optional[float] = None,
    review_status: Optional[str] = None,
    review_note: Optional[str] = None,
) -> Dict[str, Any]:
    """在线编辑批次的文案、标签、可见性、定时时间、审批状态与返工批注。"""
    run_dir = _resolve_run_dir(run_id)
    with _run_lock(run_dir.name):
        data = _load_run_raw(run_dir)
        plan = dict(data.get("plan") or {})

        if title is not None:
            plan["title"] = str(title).strip().replace("\n", " ")
        if caption_body is not None:
            plan["caption_body"] = str(caption_body).strip().replace("\n", " ")
        if hashtags is not None:
            plan["hashtags"] = normalize_hashtags(hashtags)
        if is_ai_generated is not None:
            plan["is_ai_generated"] = bool(is_ai_generated)
        if bgm_search_query is not None:
            plan["bgm_search_query"] = str(bgm_search_query).strip()
            if plan["bgm_search_query"]:
                plan["need_commercial_bgm"] = True
        if bgm_start_sec is not None:
            plan["bgm_start_sec"] = max(0.0, float(bgm_start_sec))

        data["plan"] = plan

        if visibility is not None:
            data["visibility"] = VISIBILITY_TO_CN.get(str(visibility).strip(), "公开")
        if account_nickname is not None and str(account_nickname).strip():
            data["account_nickname"] = str(account_nickname).strip()
        if schedule_at is not None:
            raw_s = str(schedule_at).strip()
            data["schedule_at"] = raw_s.replace("T", " ")[:16] if raw_s else ""
        if review_note is not None:
            data["review_note"] = str(review_note).strip()

        if review_status is not None:
            rs = str(review_status).strip().lower()
            if rs not in VALID_REVIEW_STATUSES:
                raise ValueError(f"非法的 review_status：{review_status!r}")
            data["review_status"] = rs
            if rs == "approved":
                data["status"] = "APPROVED_TO_PUBLISH"
                data["note"] = "已在工作台批准发布，AI 智能体可按此批次锁定的成片、花字双封面与文案直接接力直发。"
            elif rs == "needs_revision":
                data["status"] = "NEEDS_REVISION"
                data["note"] = f"已标记需返工修改：{data.get('review_note') or '请按用户批注调整后重新提交审片。'}"
            elif rs == "pending_review":
                if str(data.get("status") or "").upper() in ("APPROVED_TO_PUBLISH", "NEEDS_REVISION", ""):
                    data["status"] = "PENDING_APPROVAL"
                data["note"] = "待人工审片确认。"
            elif rs == "published":
                data["status"] = "PUBLISHED"
            elif rs == "blocked":
                data["status"] = "BLOCKED"

        _atomic_write_json(run_dir / "workflow_result.json", data)
        return {"ok": True, "run_id": run_id, "entry": build_run_entry(run_dir)}


def reframe_run_cover(
    run_id: str,
    timestamp_sec: Optional[float] = None,
    cover_source: Optional[str] = None,
    overlay_style: Optional[str] = None,
    overlay_title: Optional[str] = None,
    overlay_subtitle: Optional[str] = None,
) -> Dict[str, Any]:
    """按指定视频播放秒数或新底图重截并压印爆款花字双封面（4:3 & 3:4）。"""
    run_dir = _resolve_run_dir(run_id)
    with _run_lock(run_dir.name):
        data = _load_run_raw(run_dir)
        pkg = dict(data.get("publish_package") or {})
        pkg_dir = run_dir / "publish_pkg"
        pkg_dir.mkdir(parents=True, exist_ok=True)

        video_cand = pkg.get("video_path") or str(pkg_dir / UPLOAD_VIDEO_NAME)
        if not os.path.isfile(video_cand):
            video_cand = str(data.get("source_video_path") or "")
        if not cover_source and not os.path.isfile(video_cand):
            raise FileNotFoundError("当前批次无可用视频或封面源图，无法重制双封面。")

        prev_overlay = dict(pkg.get("cover_overlay") or {"style": "none", "title": "", "subtitle": ""})
        style_final = (
            str(overlay_style).strip().lower()
            if overlay_style is not None
            else str(prev_overlay.get("style") or "none").lower()
        )
        if style_final not in COVER_STYLE_IDS:
            raise ValueError(f"未知的封面花字样式：{style_final!r}")

        title_final = str(overlay_title).strip() if overlay_title is not None else str(prev_overlay.get("title") or "")
        sub_final = str(overlay_subtitle).strip() if overlay_subtitle is not None else str(prev_overlay.get("subtitle") or "")

        # 决定封面源图
        auto_ts = pkg.get("cover_auto_timestamp_sec")
        if cover_source and str(cover_source).strip():
            src_img = Path(cover_source).expanduser().resolve()
            if not src_img.is_file():
                raise FileNotFoundError(f"封面源图不存在：{src_img}")
            # 复制一份纯净原图到 publish_pkg，便于下次反复更换花字不叠加残影
            raw_saved = pkg_dir / "cover_source_custom.png"
            with Image.open(src_img) as im:
                im.convert("RGB").save(raw_saved, format="PNG")
            cover_src_path = raw_saved
            auto_ts = None
        elif timestamp_sec is not None:
            dur = float(pkg.get("duration_sec") or 0.0)
            if dur <= 0.0:
                vinfo = inspect_video(video_cand)
                dur = float(vinfo.get("duration_sec") or 1.0)
            cover_src_path, auto_ts = select_cover_source(
                video_path=Path(video_cand),
                duration_sec=dur,
                work_dir=pkg_dir,
                cover_source=None,
                cover_timestamp_sec=float(timestamp_sec),
            )
        else:
            existing_raw = str(pkg.get("cover_source_used") or "")
            if existing_raw and os.path.isfile(existing_raw):
                cover_src_path = Path(existing_raw)
            else:
                dur = float(pkg.get("duration_sec") or 1.0)
                cover_src_path, auto_ts = select_cover_source(
                    video_path=Path(video_cand),
                    duration_sec=dur,
                    work_dir=pkg_dir,
                    cover_source=None,
                    cover_timestamp_sec=None,
                )

        c43_path, s43, c34_path, s34 = generate_dual_covers(
            cover_source_path=cover_src_path,
            output_dir=pkg_dir,
            overlay_style=style_final,
            overlay_title=title_final,
            overlay_subtitle=sub_final,
        )

        pkg["cover_source_used"] = str(cover_src_path)
        pkg["cover_auto_timestamp_sec"] = auto_ts
        pkg["cover_4x3_path"] = str(c43_path)
        pkg["cover_4x3_size"] = list(s43)
        pkg["cover_3x4_path"] = str(c34_path)
        pkg["cover_3x4_size"] = list(s34)
        pkg["cover_overlay"] = {
            "style": style_final,
            "title": title_final,
            "subtitle": sub_final,
        }
        data["publish_package"] = pkg
        data["note"] = (
            f"已重新生成 4:3 ({s43[0]}×{s43[1]}) & 3:4 ({s34[0]}×{s34[1]}) 双封面"
            + (f"（抽帧第 {auto_ts}s）" if auto_ts is not None else "")
            + (f" · 花字模板：{style_final}" if style_final != "none" else " · 纯享原画")
        )
        _atomic_write_json(run_dir / "workflow_result.json", data)
        return {"ok": True, "run_id": run_id, "entry": build_run_entry(run_dir)}


def mix_run_bgm(
    run_id: str,
    preset_id: str = "",
    bgm_file: str = "",
    bgm_query: str = "",
    bgm_volume: float = 0.85,
    original_volume: float = 0.0,
    fade_in_sec: float = 0.4,
    fade_out_sec: float = 1.2,
) -> Dict[str, Any]:
    """为指定批次混入内置免版权曲风、本地音乐文件，或通过 smart_bgm 智能搜热歌裁高潮混入。"""
    if (bgm_query or "").strip() and not (bgm_file or "").strip() and not (preset_id or "").strip():
        return apply_smart_bgm_to_run(
            run_id=run_id,
            query=str(bgm_query).strip(),
            bgm_volume=bgm_volume,
            original_volume=original_volume,
            fade_in_sec=fade_in_sec,
            fade_out_sec=fade_out_sec,
        )
    run_dir = _resolve_run_dir(run_id)
    with _run_lock(run_dir.name):
        data = _load_run_raw(run_dir)
        pkg = dict(data.get("publish_package") or {})
        pkg_dir = run_dir / "publish_pkg"

        src_video = str(data.get("source_video_path") or "")
        if not (src_video and os.path.isfile(src_video)):
            src_video = str(pkg.get("video_path") or str(pkg_dir / UPLOAD_VIDEO_NAME))
        if not (src_video and os.path.isfile(src_video)):
            raise FileNotFoundError("当前批次没有可供混音的视频文件。")

        voiced_out = run_dir / "voiced_bgm.mp4"
        mix_res = mix_video_bgm(
            video_path=src_video,
            out_video_path=str(voiced_out),
            preset_id=preset_id,
            bgm_file=bgm_file,
            bgm_volume=bgm_volume,
            original_volume=original_volume,
            fade_in_sec=fade_in_sec,
            fade_out_sec=fade_out_sec,
        )

        prev_overlay = dict(pkg.get("cover_overlay") or {"style": "none", "title": "", "subtitle": ""})
        prev_cover_src = str(pkg.get("cover_source_used") or "")
        use_cover_src = prev_cover_src if (prev_cover_src and os.path.isfile(prev_cover_src)) else None
        prev_ts = pkg.get("cover_auto_timestamp_sec")

        code, new_pkg = prepare_package(
            video_path=str(voiced_out),
            output_dir=str(pkg_dir),
            cover_source=use_cover_src,
            cover_timestamp_sec=float(prev_ts) if (use_cover_src is None and prev_ts is not None) else None,
            artifact_dir=str(run_dir / "dry_run_artifact"),
            overlay_style=str(prev_overlay.get("style") or "none"),
            overlay_title=str(prev_overlay.get("title") or ""),
            overlay_subtitle=str(prev_overlay.get("subtitle") or ""),
        )
        if code != 0 or not new_pkg.get("ok"):
            raise RuntimeError(f"混音后重新打包失败：{new_pkg.get('error')}")

        data["publish_package"] = new_pkg
        data["bgm_mix"] = {
            "bgm_source": mix_res["bgm_source"],
            "preset_id": mix_res["preset_id"],
            "bgm_file": mix_res["bgm_file"],
            "bgm_volume": mix_res["bgm_volume"],
            "original_volume": mix_res["original_volume"],
            "fade_in_sec": mix_res["fade_in_sec"],
            "fade_out_sec": mix_res["fade_out_sec"],
        }
        data["note"] = (
            f"已秒级混入配乐【{mix_res['bgm_source']}】并刷新上传包，"
            f"最新平均响度 {new_pkg.get('mean_volume_db')} dB（静音门禁已通过）。"
        )
        _atomic_write_json(run_dir / "workflow_result.json", data)
        return {"ok": True, "run_id": run_id, "bgm_mix": data["bgm_mix"], "entry": build_run_entry(run_dir)}


def apply_smart_bgm_to_run(
    run_id: str,
    query: str,
    start_sec: Optional[float] = None,
    bgm_volume: float = 1.0,
    original_volume: float = 0.0,
    fade_in_sec: float = 0.30,
    fade_out_sec: float = 1.50,
    allow_online_fetch: bool = True,
    headless: bool = True,
) -> Dict[str, Any]:
    """
    v3.0 全自动热歌配乐闭环：
    检索本地曲库缓存 / 抖音创作者同源曲库 -> DSP 自动定位副歌高潮 -> -14 LUFS 母带裁切 ->
    无损混入批次成片（保留原有双封面花字）并同步填写底部同名官方音乐卡关键词。
    """
    from smart_bgm import resolve_and_cut_smart_bgm

    q = str(query or "").strip()
    if not q:
        raise ValueError("请提供歌曲名或关键词 query（例如：浪人琵琶 胡66）。")

    run_dir = _resolve_run_dir(run_id)
    with _run_lock(run_dir.name):
        data = _load_run_raw(run_dir)
        pkg = dict(data.get("publish_package") or {})
        pkg_dir = run_dir / "publish_pkg"

        src_video = str(data.get("source_video_path") or "")
        if not (src_video and os.path.isfile(src_video)):
            src_video = str(pkg.get("video_path") or str(pkg_dir / UPLOAD_VIDEO_NAME))
        if not (src_video and os.path.isfile(src_video)):
            raise FileNotFoundError("当前批次没有可供配乐的视频文件。")

        v_info = inspect_video(src_video)
        target_dur = float(v_info.get("duration_sec") or pkg.get("duration_sec") or 24.0)
        master_wav = run_dir / "smart_bgm_master.wav"

        bgm_res = resolve_and_cut_smart_bgm(
            query=q,
            target_duration_sec=target_dur,
            out_wav_path=str(master_wav),
            start_sec=start_sec,
            fade_in_sec=fade_in_sec,
            fade_out_sec=fade_out_sec,
            allow_online_fetch=allow_online_fetch,
            headless=headless,
        )

        voiced_out = run_dir / "voiced_smart_bgm.mp4"
        mix_res = mix_video_bgm(
            video_path=src_video,
            out_video_path=str(voiced_out),
            preset_id="",
            bgm_file=str(master_wav),
            bgm_volume=bgm_volume,
            original_volume=original_volume,
            fade_in_sec=0.05,
            fade_out_sec=0.10,
        )

        prev_overlay = dict(pkg.get("cover_overlay") or {"style": "none", "title": "", "subtitle": ""})
        prev_cover_src = str(pkg.get("cover_source_used") or "")
        use_cover_src = prev_cover_src if (prev_cover_src and os.path.isfile(prev_cover_src)) else None
        prev_ts = pkg.get("cover_auto_timestamp_sec")

        code, new_pkg = prepare_package(
            video_path=str(voiced_out),
            output_dir=str(pkg_dir),
            cover_source=use_cover_src,
            cover_timestamp_sec=float(prev_ts) if (use_cover_src is None and prev_ts is not None) else None,
            artifact_dir=str(run_dir / "dry_run_artifact"),
            overlay_style=str(prev_overlay.get("style") or "none"),
            overlay_title=str(prev_overlay.get("title") or ""),
            overlay_subtitle=str(prev_overlay.get("subtitle") or ""),
        )
        if code != 0 or not new_pkg.get("ok"):
            raise RuntimeError(f"智能热歌混音后重新打包失败：{new_pkg.get('error')}")

        matched_title = str(bgm_res.get("matched_title") or q)
        matched_author = str(bgm_res.get("matched_author") or "")
        card_query = f"{matched_title} {matched_author}".strip() if matched_author else q

        plan = dict(data.get("plan") or {})
        plan["need_commercial_bgm"] = True
        plan["bgm_search_query"] = card_query
        plan["bgm_start_sec"] = float((bgm_res.get("chorus") or {}).get("start_sec") or 0.0)
        data["plan"] = plan
        data["publish_package"] = new_pkg
        data["bgm_mix"] = {
            "bgm_source": f"智能热歌：{matched_title}" + (f" - {matched_author}" if matched_author else ""),
            "smart_bgm_query": q,
            "matched_title": matched_title,
            "matched_author": matched_author,
            "track_source": bgm_res.get("source"),
            "source_audio_path": bgm_res.get("source_audio_path"),
            "bgm_file": str(master_wav),
            "chorus_start_sec": plan["bgm_start_sec"],
            "chorus_mode": (bgm_res.get("chorus") or {}).get("mode"),
            "estimated_bpm": (bgm_res.get("chorus") or {}).get("estimated_bpm"),
            "bgm_volume": mix_res["bgm_volume"],
            "original_volume": mix_res["original_volume"],
            "fade_in_sec": fade_in_sec,
            "fade_out_sec": fade_out_sec,
        }
        data["note"] = (
            f"已完成 v3.0 智能热歌配乐【{matched_title}】"
            f"（起点 {plan['bgm_start_sec']:.1f}s · 响度 {new_pkg.get('mean_volume_db')} dB · 真音乐门禁通过）。"
        )
        _atomic_write_json(run_dir / "workflow_result.json", data)
        return {
            "ok": True,
            "run_id": run_id,
            "smart_bgm": bgm_res,
            "bgm_mix": data["bgm_mix"],
            "entry": build_run_entry(run_dir),
        }


def get_creator_auth_status(expected_nickname: str = DEFAULT_ACCOUNT_NICKNAME) -> Dict[str, Any]:
    from douyin_publisher import check_creator_auth
    return check_creator_auth(expected_nickname=expected_nickname)


def trigger_creator_login(expected_nickname: str = DEFAULT_ACCOUNT_NICKNAME, timeout_sec: int = 180) -> Dict[str, Any]:
    from douyin_publisher import login_creator_interactive
    return login_creator_interactive(expected_nickname=expected_nickname, timeout_sec=timeout_sec)


def _file_sha256(path: str) -> str:
    """计算待发视频文件 SHA-256 摘要，用于内容级幂等防重发校验。"""
    if not path or not os.path.isfile(path):
        return ""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _save_published_fingerprint(run_id: str, video_sha256: str) -> None:
    if not video_sha256:
        return
    run_dir = _resolve_run_dir(run_id)
    with _run_lock(run_dir.name):
        data = _load_run_raw(run_dir)
        pub = dict(data.get("publish") or {})
        pub["published_video_sha256"] = video_sha256
        pub["published_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        data["publish"] = pub
        _atomic_write_json(run_dir / "workflow_result.json", data)


def auto_publish_run(
    run_id: str,
    visibility: Optional[str] = None,
    bgm_query: Optional[str] = None,
    headless: bool = False,
    wait_captcha_sec: int = 120,
    cleanup_previous_private_same_title: bool = False,
    require_approved: bool = False,
    cdp_url: Optional[str] = None,
    force_republish: bool = False,
    run_quality_audit: bool = False,
) -> Dict[str, Any]:
    """
    v4.0 端到端无人值守一键直发总控（含 SHA-256 幂等防重发护栏与可选全维质检）：
    1. 按需同步可见性；
    2. 若指定了 bgm_query 或批次含热歌需求却尚未混入对应真音乐，自动先执行 apply_smart_bgm_to_run；
    3. 内容级 SHA-256 幂等防重发校验（同指纹已发布默认拦截，除非换了新版音画或传 force_republish=True）；
    4. 可选全维成片质检门禁（黑屏/冻帧/音乐性 FAIL 拦截）；
    5. 核验全部 7 项硬门禁并零文件上传确认弹窗直发抖音、自愈等待验收截图并回写台账。
    """
    from douyin_publisher import publish_run_unattended

    if visibility and str(visibility).strip():
        update_run_metadata(run_id=run_id, visibility=str(visibility).strip())

    entry = get_run(run_id)
    if entry["review_status"] == "needs_revision":
        return {
            "ok": False,
            "error_code": "NEEDS_REVISION_BLOCKED",
            "error": f"批次 {run_id} 已被标记为「需修改」，禁止直发。批注：{entry['review_note']}",
        }
    if require_approved and entry["review_status"] != "approved":
        return {
            "ok": False,
            "error_code": "APPROVAL_REQUIRED",
            "error": f"批次 {run_id} 尚未批准（当前 {entry['review_status']}）。",
        }

    # 智能自动补齐热歌真音频（防止有音乐标签却无真 BGM；但若成片本身已自带真音乐谐波且未显式要求换歌，严禁覆写精确对轨的母带）
    desired_q = str(bgm_query or "").strip() or str(entry["plan"].get("bgm_search_query") or "").strip()
    existing_mix = entry["media"].get("bgm_mix") or {}
    already_smart_mixed = bool(existing_mix.get("smart_bgm_query")) and (
        not bgm_query or str(existing_mix.get("smart_bgm_query")).strip().lower() == desired_q.lower()
    )
    already_has_real_music = (
        bool(entry["media"].get("has_valid_audio"))
        and not bool(entry["media"].get("is_noise_only"))
        and float(entry["media"].get("tonal_score") or 0.0) >= 0.72
    )
    need_auto_bgm = bool(bgm_query and bgm_query.strip()) or (
        bool(desired_q) and (not already_smart_mixed) and (not already_has_real_music)
    )
    if need_auto_bgm and desired_q:
        apply_smart_bgm_to_run(run_id=run_id, query=desired_q, headless=True)
        entry = get_run(run_id)

    m = entry["media"]
    p = entry["plan"]
    run_dir = _resolve_run_dir(run_id)
    raw_data = _load_run_raw(run_dir)
    current_sha = _file_sha256(m.get("video_path") or "")
    prev_sha = str((raw_data.get("publish") or {}).get("published_video_sha256") or "")
    if (
        not force_republish
        and entry["review_status"] == "published"
        and current_sha
        and prev_sha
        and current_sha == prev_sha
    ):
        return {
            "ok": False,
            "error_code": "ALREADY_PUBLISHED_IDEMPOTENCY_GUARD",
            "error": f"幂等防重发拦截：批次 {run_id} 的当前成片（SHA256={current_sha[:12]}）已成功发布过，如需重发请传入 force_republish=True。",
            "entry": entry,
        }

    audit_res: Optional[Dict[str, Any]] = None
    if run_quality_audit:
        audit_res = audit_run_quality(run_id=run_id, generate_artifacts=True)
        if audit_res.get("verdict") == "FAIL":
            return {
                "ok": False,
                "error_code": "QUALITY_AUDIT_FAILED",
                "error": f"全维成片质检未通过（{audit_res.get('score')}/100）：" + "；".join(
                    [it.get("message", "") for it in (audit_res.get("issues") or []) if it.get("severity") == "FAIL"]
                ),
                "quality_audit": audit_res,
                "entry": get_run(run_id),
            }

    checks = entry["checks"]
    if not checks.get("all_hard_gates_ok"):
        return {
            "ok": False,
            "error_code": "HARD_GATE_FAILED",
            "error": "发布前 7 项硬门禁未全部通过，已阻断提交。",
            "checks": checks,
            "entry": entry,
        }

    shot_out = str(run_dir / "publish_pkg" / "manage_verified.png")

    pub_res = publish_run_unattended(
        video_path=m["video_path"],
        title=p["title"],
        caption_body=p["caption_body"],
        hashtags=p["hashtags"],
        cover_4x3_path=m.get("cover_4x3_path") or "",
        cover_3x4_path=m.get("cover_3x4_path") or "",
        account_nickname=entry["account_nickname"],
        visibility=entry["visibility_code"],
        schedule_at=entry.get("schedule_at") or "",
        bgm_search_query=p.get("bgm_search_query") or "",
        is_ai_generated=bool(p.get("is_ai_generated", True)),
        screenshot_out_path=shot_out,
        headless=bool(headless),
        wait_captcha_sec=int(wait_captcha_sec),
        cleanup_previous_private_same_title=bool(cleanup_previous_private_same_title),
        cdp_url=cdp_url,
    )

    rec = record_publish_outcome(
        run_id=run_id,
        outcome_status=str(pub_res.get("status") or ("published" if pub_res.get("ok") else "blocked")),
        account_verified=str(pub_res.get("account_verified") or entry["account_nickname"]),
        manage_screenshot_path=str(pub_res.get("manage_screenshot_path") or ""),
        open_cli_verified=False,
        reason=str(pub_res.get("reason") or ""),
        summary=str(pub_res.get("summary") or pub_res.get("reason") or ""),
    )
    if pub_res.get("ok") and current_sha:
        _save_published_fingerprint(run_id, current_sha)
    out: Dict[str, Any] = {
        "ok": bool(pub_res.get("ok")),
        "run_id": run_id,
        "publish_result": pub_res,
        "entry": get_run(run_id),
    }
    if audit_res is not None:
        out["quality_audit"] = audit_res
    return out


def verify_published_run(
    run_id: str,
    cleanup_previous_private_same_title: bool = False,
    cdp_url: Optional[str] = None,
) -> Dict[str, Any]:
    """在用户亲自通过抖音短信/扫码安全验证后，秒级核验内容管理页、清理旧私密测试稿并回写台账。"""
    from douyin_publisher import finalize_published_on_manage

    entry = get_run(run_id)
    run_dir = _resolve_run_dir(run_id)
    shot_out = str(run_dir / "publish_pkg" / "manage_verified.png")
    res = finalize_published_on_manage(
        title=entry["plan"]["title"],
        account_nickname=entry["account_nickname"],
        visibility=entry["visibility_code"],
        screenshot_out_path=shot_out,
        cleanup_previous_private_same_title=bool(cleanup_previous_private_same_title),
        cdp_url=cdp_url,
    )
    rec = record_publish_outcome(
        run_id=run_id,
        outcome_status=str(res.get("status") or ("published" if res.get("ok") else "blocked")),
        account_verified=str(res.get("account_verified") or entry["account_nickname"]),
        manage_screenshot_path=str(res.get("manage_screenshot_path") or ""),
        open_cli_verified=False,
        reason=str(res.get("reason") or ""),
        summary=str(res.get("summary") or res.get("reason") or ""),
    )
    if res.get("ok"):
        cur_sha = _file_sha256(entry["media"].get("video_path") or "")
        if cur_sha:
            _save_published_fingerprint(run_id, cur_sha)
    return {
        "ok": bool(res.get("ok")),
        "run_id": run_id,
        "verify_result": res,
        "entry": get_run(run_id),
    }


def audit_run_quality(
    run_id: str,
    generate_artifacts: bool = True,
) -> Dict[str, Any]:
    """v4.0 对指定批次成片与双封面执行全维自主质检，生成 5 幕+双封面一图流接触表与轻量试听音频。"""
    from quality_audit import audit_video_package

    entry = get_run(run_id)
    run_dir = _resolve_run_dir(run_id)
    m = entry["media"]
    p = entry["plan"]
    vpath = m.get("video_path") or ""
    if not vpath or not os.path.isfile(vpath):
        raise FileNotFoundError(f"批次 {run_id} 缺少成片视频文件：{vpath}")

    cov_ov = m.get("cover_overlay") or {}
    raw_meta = _load_run_raw(run_dir)
    res = audit_video_package(
        video_path=vpath,
        out_dir=str(run_dir / "publish_pkg"),
        cover_4x3_path=m.get("cover_4x3_path") or "",
        cover_3x4_path=m.get("cover_3x4_path") or "",
        need_commercial_bgm=bool(p.get("need_commercial_bgm", False)),
        generate_artifacts=bool(generate_artifacts),
        title=str(p.get("title") or ""),
        caption_body=str(p.get("caption_body") or ""),
        hashtags=list(p.get("hashtags") or []),
        cover_title=str(cov_ov.get("title") or ""),
        cover_subtitle=str(cov_ov.get("subtitle") or ""),
        director_plan=raw_meta.get("director_plan") if isinstance(raw_meta.get("director_plan"), dict) else None,
    )
    with _run_lock(run_dir.name):
        data = _load_run_raw(run_dir)
        data["quality_audit"] = {
            **res,
            "audited_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        _atomic_write_json(run_dir / "workflow_result.json", data)
    return {
        "ok": True,
        "run_id": run_id,
        **res,
    }


def get_creator_works_radar(
    limit: int = 20,
    account_nickname: str = DEFAULT_ACCOUNT_NICKNAME,
    cdp_url: Optional[str] = None,
) -> Dict[str, Any]:
    """无头/CDP 采集抖音内容管理页全量线上作品，并自动回灌真实播放数据至复盘实验闭环台账。"""
    from douyin_publisher import list_creator_works

    res = list_creator_works(limit=int(limit), account_nickname=account_nickname, cdp_url=cdp_url)
    if isinstance(res, dict) and res.get("ok") and isinstance(res.get("works"), list):
        try:
            ing = ingest_creator_works(res["works"], history_path=DEFAULT_METRICS_PATH)
            res["analytics_feedback"] = ing["report"]
            res["metrics_history_path"] = ing["history_path"]
        except Exception:
            pass
    return res


def get_analytics_feedback_report(recent_limit: int = 7) -> Dict[str, Any]:
    """读取真实播放指标历史台账并输出诊断与下期可执行实验参数。"""
    return get_feedback_report(history_path=DEFAULT_METRICS_PATH, recent_limit=int(recent_limit))


def export_run_multi_platform(
    run_id: str,
    platforms: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """将工作台指定批次导出为平台无关的 16:9 多平台标准投稿包（bilibili / douyin / xiaohongshu）。"""
    run_dir = _resolve_run_dir(run_id)
    with _run_lock(run_dir.name):
        data = _load_run_raw(run_dir)
        entry = build_run_entry(run_dir)
        if not entry:
            raise FileNotFoundError(f"批次 {run_id} 数据不完整。")
        m = entry["media"]
        plan = entry["plan"]
        vc = data.get("vibe_cinema") or {}
        video_path = m.get("video_path") or m.get("source_video_path") or ""
        cover_source = m.get("cover_source_used") or m.get("cover_4x3_path") or m.get("cover_3x4_path") or ""
        if not video_path or not os.path.isfile(video_path):
            raise FileNotFoundError(f"批次 {run_id} 缺少可导出的成片文件。")
        if not cover_source or not os.path.isfile(cover_source):
            raise FileNotFoundError(f"批次 {run_id} 缺少封面源图。")

        manifest = export_multi_platform_bundle(
            video_path=Path(video_path),
            cover_source=Path(cover_source),
            export_root=run_dir / "exports",
            title=str(plan.get("title") or ""),
            caption_body=str(plan.get("caption_body") or ""),
            hashtags=plan.get("hashtags") or [],
            song_title=str(plan.get("bgm_search_query") or vc.get("world_name") or ""),
            music_query=str(plan.get("bgm_search_query") or ""),
            existing_cover_4x3=Path(m["cover_4x3_path"]) if m.get("cover_4x3_path") else None,
            existing_cover_3x4=Path(m["cover_3x4_path"]) if m.get("cover_3x4_path") else None,
            platforms=platforms or list(SUPPORTED_PLATFORMS),
        )
        data["multi_platform_exports"] = {
            "exported_at": manifest["exported_at"],
            "export_root": manifest["export_root"],
            "manifest_path": manifest["manifest_path"],
            "platforms": list(manifest["platforms"].keys()),
        }
        _atomic_write_json(run_dir / "workflow_result.json", data)
        return {"ok": True, "run_id": run_id, "bundle": manifest, "entry": build_run_entry(run_dir)}


def execute_creator_work_action(
    action: str,
    title_keyword: str,
    target_visibility: str = "public",
    time_hint: str = "",
    keep_newest: int = 1,
    allow_delete_public: bool = False,
    account_nickname: str = DEFAULT_ACCOUNT_NICKNAME,
    cdp_url: Optional[str] = None,
) -> Dict[str, Any]:
    """v4.0 线上作品确定性闭环管家（私密转公开 / 公开转私密 / 带防误删硬锁的安全删旧私密稿）。"""
    from douyin_publisher import manage_creator_work

    return manage_creator_work(
        action=action,
        title_keyword=title_keyword,
        target_visibility=target_visibility,
        time_hint=time_hint,
        keep_newest=int(keep_newest),
        allow_delete_public=bool(allow_delete_public),
        account_nickname=account_nickname,
        cdp_url=cdp_url,
    )


def run_autopilot_doctor(
    auto_fix: bool = True,
    check_auth: bool = False,
    account_nickname: str = DEFAULT_ACCOUNT_NICKNAME,
) -> Dict[str, Any]:
    """v4.0 全栈环境与无人值守健康体检（支持一键自愈清理僵尸无头进程与损坏空锁）。"""
    from douyin_publisher import (
        CREATOR_PROFILE_DIR,
        DATA_DIR,
        _probe_cdp_endpoint,
        check_creator_auth,
        cleanup_stale_creator_browsers,
    )

    sys_check = collect_system_check()
    desktop = check_desktop_server_online()
    cdp_active = _probe_cdp_endpoint("http://127.0.0.1:9333")

    auto_fixed: List[str] = []
    cleanup_res = {"killed_count": 0, "protected_cdp_procs": 0}
    if auto_fix:
        cleanup_res = cleanup_stale_creator_browsers(force_kill_cdp=False)
        if cleanup_res.get("killed_count", 0) > 0:
            auto_fixed.append(f"已自动清理 {cleanup_res['killed_count']} 个僵尸 creator_profile 无头进程")

    bgm_cache_dir = DATA_DIR / "bgm_cache"
    cached_tracks = len(list(bgm_cache_dir.glob("*.mp3"))) + len(list(bgm_cache_dir.glob("*.m4a"))) if bgm_cache_dir.is_dir() else 0
    audit_log_path = DATA_DIR / "audit_log.jsonl"
    audit_events = len(audit_log_path.read_text(encoding="utf-8").splitlines()) if audit_log_path.is_file() else 0

    disk_free_gb = 0.0
    try:
        usage = shutil.disk_usage(str(PROJECT_ROOT))
        disk_free_gb = round(usage.free / (1024 ** 3), 2)
    except Exception:
        pass

    auth_info: Optional[Dict[str, Any]] = None
    if check_auth:
        auth_info = check_creator_auth(expected_nickname=account_nickname)

    issues: List[str] = []
    score = 100
    for it in sys_check["items"]:
        if not it["ok"]:
            score -= 12
            issues.append(f"依赖异常：{it['name']}（{it['detail']}）")
    if not (CREATOR_PROFILE_DIR.is_dir() and any(CREATOR_PROFILE_DIR.iterdir())):
        score -= 15
        issues.append("尚未完成专属创作者浏览器一次性扫码绑定（data/creator_profile 为空）。")
    if disk_free_gb and disk_free_gb < 2.0:
        score -= 15
        issues.append(f"项目所在磁盘剩余空间不足（仅 {disk_free_gb} GB）。")
    if auth_info is not None and not auth_info.get("logged_in"):
        score -= 20
        issues.append("创作者登录态已失效，请重新扫码绑定。")

    return {
        "ok": True,
        "version": "5.0",
        "health_score": max(0, min(100, score)),
        "all_healthy": len(issues) == 0,
        "issues": issues,
        "auto_fixed": auto_fixed,
        "desktop_server": desktop,
        "cdp_visible_chrome_online": bool(cdp_active),
        "cdp_url": cdp_active,
        "stale_cleanup": cleanup_res,
        "bgm_cache_count": cached_tracks,
        "audit_log_events": audit_events,
        "disk_free_gb": disk_free_gb,
        "auth_check": auth_info,
        "dependencies": sys_check["items"],
        "checked_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def run_unattended_queue(
    max_items: int = 5,
    dry_run: bool = False,
    visibility: Optional[str] = None,
    cleanup_old_private: bool = False,
    require_approved: bool = True,
    run_audit: bool = True,
    cdp_url: Optional[str] = None,
    headless: bool = False,
) -> Dict[str, Any]:
    """
    v4.0 无人值守批量队列调度与自愈执行器：
    - 扫描待发布批次（默认仅取已批准 approved）；
    - 逐条执行：自动补齐热歌 -> 多维质检门禁（FAIL 自动标 needs_revision 写批注） -> SHA-256 幂等防重发 ->
      无人直发（网络抖动指数退避重试 1 次；一旦触发安全验证立即优雅暂停整条队列绝不死等也不连环触风控）。
    """
    from douyin_publisher import _append_audit_event

    started = time.monotonic()
    target_filter = "approved" if require_approved else "pending"
    candidates = list_runs(target_filter)
    # 按修改时间从早到晚 FIFO 推进
    candidates.sort(key=lambda x: float(x.get("mtime") or 0.0))
    selected = candidates[: max(1, int(max_items))]

    results: List[Dict[str, Any]] = []
    halted_reason = ""
    published_count = 0
    failed_count = 0
    skipped_count = 0

    for item in selected:
        rid = item["run_id"]
        if dry_run:
            audit_preview = audit_run_quality(rid, generate_artifacts=False) if run_audit else None
            results.append(
                {
                    "run_id": rid,
                    "title": item["plan"]["title"],
                    "action": "dry_run",
                    "ready_to_publish": item["checks"].get("ready_to_publish"),
                    "audit_verdict": audit_preview.get("verdict") if audit_preview else "SKIPPED",
                    "audit_score": audit_preview.get("score") if audit_preview else None,
                }
            )
            skipped_count += 1
            continue

        attempt_res: Dict[str, Any] = {}
        for attempt in range(2):
            attempt_res = auto_publish_run(
                run_id=rid,
                visibility=visibility,
                headless=bool(headless),
                cleanup_previous_private_same_title=bool(cleanup_old_private),
                require_approved=bool(require_approved),
                cdp_url=cdp_url,
                run_quality_audit=bool(run_audit and attempt == 0),
            )
            if attempt_res.get("ok"):
                break
            err_code = str(
                attempt_res.get("error_code")
                or (attempt_res.get("publish_result") or {}).get("error_code")
                or ""
            )
            if err_code in (
                "SECURITY_VERIFICATION_REQUIRED",
                "NOT_LOGGED_IN",
                "ACCOUNT_MISMATCH",
                "QUALITY_AUDIT_FAILED",
                "ALREADY_PUBLISHED_IDEMPOTENCY_GUARD",
                "HARD_GATE_FAILED",
                "NEEDS_REVISION_BLOCKED",
            ):
                break
            if attempt == 0:
                time.sleep(2.5)

        err_code = str(
            attempt_res.get("error_code")
            or (attempt_res.get("publish_result") or {}).get("error_code")
            or ""
        )
        if attempt_res.get("ok"):
            published_count += 1
            results.append({"run_id": rid, "ok": True, "status": "published", "summary": (attempt_res.get("publish_result") or {}).get("summary", "")})
        else:
            if err_code == "QUALITY_AUDIT_FAILED":
                update_run_metadata(
                    run_id=rid,
                    review_status="needs_revision",
                    review_note=f"无人队列自动质检拦截：{attempt_res.get('error', '')}",
                )
            failed_count += 1
            results.append(
                {
                    "run_id": rid,
                    "ok": False,
                    "error_code": err_code or "PUBLISH_ERROR",
                    "error": attempt_res.get("error") or (attempt_res.get("publish_result") or {}).get("reason", ""),
                }
            )
            if err_code in ("SECURITY_VERIFICATION_REQUIRED", "NOT_LOGGED_IN", "ACCOUNT_MISMATCH"):
                halted_reason = f"遇到 {err_code}，已优雅暂停队列后续任务（防止连环风控）。"
                break

    _append_audit_event(
        "unattended_queue_run",
        {
            "dry_run": bool(dry_run),
            "selected_count": len(selected),
            "published_count": published_count,
            "failed_count": failed_count,
            "halted_reason": halted_reason,
        },
    )
    return {
        "ok": failed_count == 0,
        "dry_run": bool(dry_run),
        "selected_count": len(selected),
        "published_count": published_count,
        "failed_count": failed_count,
        "skipped_count": skipped_count,
        "halted_reason": halted_reason,
        "results": results,
        "elapsed_sec": round(time.monotonic() - started, 2),
    }


def stage_run_for_browser(
    run_id: str,
    artifact_dir: str,
    require_approved: bool = False,
) -> Tuple[int, Dict[str, Any]]:
    """
    AI 智能体发抖音前的黄金门禁与暂存操作：
    校验 6 项硬门禁与审批状态，通过后将三份纯 ASCII 产物原子暂存至 <artifact_dir>/browser_sandbox/uploads/。
    """
    entry = get_run(run_id)
    rs = entry["review_status"]
    checks = entry["checks"]

    if rs == "needs_revision":
        return 3, {
            "ok": False,
            "error_code": "NEEDS_REVISION_BLOCKED",
            "error": f"批次 {run_id} 已被用户在桌面台标记为「需修改」，禁止发布。用户批注：{entry['review_note'] or '（无文字批注）'}",
            "review_note": entry["review_note"],
        }

    if require_approved and rs != "approved":
        return 3, {
            "ok": False,
            "error_code": "APPROVAL_REQUIRED",
            "error": f"批次 {run_id} 当前状态为 {rs}，尚未在桌面检查台点击「批准发布」。",
        }

    failed_gates: List[str] = []
    if not checks["audio_ok"]:
        failed_gates.append("静音硬门禁未通过（无音轨或响度过低）")
    if not checks.get("bgm_musical_ok", True):
        failed_gates.append("BGM_NOISE_ONLY_GATE：当前音轨仅为雨声/底噪，未混入真正音乐旋律")
    if not checks["size_ok"]:
        failed_gates.append("视频体积超当前时长上限或文件缺失")
    if not checks["title_ok"]:
        failed_gates.append(
            "作品标题为空，请填写 1~30 字标题"
            if checks["title_len"] == 0
            else f"作品标题字数超限（当前 {checks['title_len']}/30 字）"
        )
    if not checks["no_duplicate_title"]:
        failed_gates.append("作品简介重复了完整标题")
    if not checks["cover_4x3_ok"]:
        failed_gates.append("4:3 横封面缺失或比例不合规")
    if not checks["cover_3x4_ok"]:
        failed_gates.append("3:4 竖封面缺失或比例不合规")
    if not checks["schedule_ok"]:
        failed_gates.append(f"定时发布时间不合规（{checks['schedule_hint']}）")

    if failed_gates:
        return 2, {
            "ok": False,
            "error_code": "HARD_GATE_FAILED",
            "error": "发布前硬门禁未全部通过：" + "；".join(failed_gates),
            "failed_gates": failed_gates,
        }

    m = entry["media"]
    files = [Path(m["video_path"]), Path(m["cover_4x3_path"]), Path(m["cover_3x4_path"])]
    for fp in files:
        if not fp.is_file():
            return 2, {"ok": False, "error_code": "ARTIFACT_MISSING", "error": f"待暂存文件不存在：{fp}"}

    staged_dir = stage_to_browser_uploads(artifact_dir=artifact_dir, files=files)
    p = entry["plan"]
    hashtags_str = " ".join([f"#{t}" for t in p["hashtags"]])
    bgm_step = (
        f"找到「添加音乐」→「选择音乐」，搜索 `{p['bgm_search_query']}` 并点选官方原曲挂载底部音乐卡片。"
        if p.get("bgm_search_query")
        else "无需额外挂载底部音乐卡片（保留视频自有音频）。"
    )
    ai_step = (
        "若页面存在「内容由 AI 生成 / AI 生成内容」声明开关，请勾选。"
        if p.get("is_ai_generated", True)
        else "无需勾选 AI 生成声明。"
    )
    sched_step = (
        f"将「发布时间」切换为「定时发布」并精确设定为 `{entry['schedule_at']}`。"
        if entry["schedule_at"]
        else "「发布时间」保持「立即发布」。"
    )
    browser_subagent_prompt = (
        f"你是抖音创作者服务平台全自动发布执行官（批次 {run_id}）。请严格按以下 7 条黄金铁律执行：\n"
        f"1. 【防清空 uploads 铁律】第一跳必须直接打开 `https://creator.douyin.com/creator-micro/content/upload`，严禁先访问任何其他域名。\n"
        f"2. 【账号安全门禁】核对页面当前登录昵称是否精确为「{entry['account_nickname']}」；若跳登录页或昵称不符立即停止返回 BLOCKED。\n"
        f"3. 【上传视频】在文件上传控件传入裸文件名 `{files[0].name}`，等待上传 100% 且预览正常加载。\n"
        f"4. 【双封面设置】打开封面设置，4:3 横封面传入 `{files[1].name}`，3:4 竖封面传入 `{files[2].name}` 并点击完成保存。\n"
        f"5. 【底部音乐卡片】{bgm_step}\n"
        f"6. 【标题、简介与话题（严禁篡改用户已锁定文案）】标题框填：`{p['title']}`；简介框填：`{p['caption_body']} `；紧接简介末尾逐个输入并点选下拉联想确认为蓝色官方标签：`{hashtags_str}`。{ai_step}\n"
        f"7. 【可见性、发布与验收】将「谁可以看」设为「{entry['visibility']}」；{sched_step} 点击红色「发布」按钮。若弹出扫码/短信/滑块等安全验证，立即停止返回 `BLOCKED: SECURITY_VERIFICATION_REQUIRED`（严禁绕过验证码）。发布成功后跳转至 `https://creator.douyin.com/creator-micro/content/manage` 确认《{p['title']}》出现在列表首位并截清晰图返回。"
    )

    return 0, {
        "ok": True,
        "run_id": run_id,
        "staged_upload_dir": staged_dir,
        "upload_filenames": {
            "video": files[0].name,
            "cover_4x3": files[1].name,
            "cover_3x4": files[2].name,
        },
        "publish_spec": {
            "upload_url": "https://creator.douyin.com/creator-micro/content/upload",
            "account_nickname": entry["account_nickname"],
            "title": p["title"],
            "caption_body": p["caption_body"],
            "hashtags": p["hashtags"],
            "hashtags_str": hashtags_str,
            "visibility": entry["visibility"],
            "visibility_code": entry["visibility_code"],
            "schedule_at": entry["schedule_at"],
            "is_ai_generated": p["is_ai_generated"],
            "bgm_search_query": p["bgm_search_query"],
            "risk_warnings": checks["risk_warnings"],
        },
        "browser_subagent_prompt": browser_subagent_prompt,
    }


def record_publish_outcome(
    run_id: str,
    outcome_status: str,
    account_verified: str = "",
    manage_screenshot_path: str = "",
    open_cli_verified: bool = False,
    reason: str = "",
    summary: str = "",
) -> Dict[str, Any]:
    """回写抖音线上发布结果到指定批次，桌面工作台实时可见。"""
    run_dir = _resolve_run_dir(run_id)
    with _run_lock(run_dir.name):
        data = _load_run_raw(run_dir)
        st = str(outcome_status or "failed").strip().lower()
        if st not in ("published", "blocked", "failed"):
            raise ValueError(f"outcome_status 仅支持 published / blocked / failed，实际：{outcome_status!r}")

        data["ok"] = st == "published"
        data["status"] = st.upper()
        if st == "published":
            data["review_status"] = "published"
        elif st == "blocked":
            data["review_status"] = "blocked"

        data["publish"] = {
            "status": st,
            "account_verified": str(account_verified or data.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME),
            "manage_screenshot_path": str(manage_screenshot_path or ""),
            "open_cli_verified": bool(open_cli_verified),
            "published_title": str((data.get("plan") or {}).get("title") or ""),
            "blocked_or_error_reason": str(reason or ""),
            "summary": str(summary or reason or f"发布结果已回写：{st.upper()}"),
            "recorded_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        data["note"] = data["publish"]["summary"]
        _atomic_write_json(run_dir / "workflow_result.json", data)
        return {"ok": True, "run_id": run_id, "entry": build_run_entry(run_dir)}


def _normalize_subtitles_for_jianying(
    subtitles: Any,
    total_duration_sec: float = 0.0,
) -> List[Any]:
    """
    将工作流内部字幕格式（支持纯字符串列表、{start, end, line1/text} 或 {start_sec, end_sec, text}）
    统一标准化为剪映 draft_engine.py 严格兼容的无重叠时间轴列表，彻底根治单轨字幕撞轨报错。
    """
    if not isinstance(subtitles, list) or not subtitles:
        return []
    if all(isinstance(x, str) for x in subtitles):
        return [s.strip() for s in subtitles if s and s.strip()]

    max_dur = float(total_duration_sec) if (total_duration_sec and total_duration_sec > 0.5) else 0.0
    parsed: List[Dict[str, Any]] = []
    for item in subtitles:
        if isinstance(item, str):
            txt = item.strip()
            if txt:
                parsed.append({"text": txt, "start_sec": None, "end_sec": None})
            continue
        if not isinstance(item, dict):
            continue
        txt = str(item.get("text") or item.get("line1") or "").strip()
        if not txt:
            continue
        raw_st = item.get("start_sec") if item.get("start_sec") is not None else item.get("start")
        raw_en = item.get("end_sec") if item.get("end_sec") is not None else item.get("end")
        raw_du = item.get("duration_sec") if item.get("duration_sec") is not None else item.get("duration")
        try:
            st = max(0.0, float(raw_st)) if raw_st is not None else 0.0
        except (TypeError, ValueError):
            st = 0.0
        en: Optional[float] = None
        if raw_en is not None:
            try:
                en = float(raw_en)
            except (TypeError, ValueError):
                en = None
        if en is None and raw_du is not None:
            try:
                en = st + max(0.3, float(raw_du))
            except (TypeError, ValueError):
                en = None
        if en is None or en <= st + 0.15:
            en = st + 2.2
        parsed.append({"text": txt, "start_sec": st, "end_sec": en})

    if not parsed:
        return []

    # 若全部缺少时间信息（例如仅文本字典），按纯字符串透传交由剪映均分
    if all(p["start_sec"] is None for p in parsed):
        return [p["text"] for p in parsed]

    # 补全偶发缺失起点的项并按起始时间排序
    cursor = 0.0
    for p in parsed:
        if p["start_sec"] is None:
            p["start_sec"] = cursor
            p["end_sec"] = cursor + 2.2
        cursor = max(cursor, float(p["end_sec"]) + 0.05)

    parsed.sort(key=lambda x: (float(x["start_sec"]), float(x["end_sec"])))

    # 严格消除相邻字幕时间重叠，保障每条字幕独立占用合法时间段（>= 0.25s 且与下一段保留 >= 0.02s 缝隙）
    non_overlap: List[Dict[str, Any]] = []
    min_gap = 0.02
    min_seg = 0.25
    for idx, cur in enumerate(parsed):
        st = float(cur["start_sec"])
        en = float(cur["end_sec"])
        if non_overlap:
            prev = non_overlap[-1]
            if st < prev["end_sec"] + min_gap:
                # 优先略微收窄前一段结束时间；若依然冲突则顺延当前起点
                trimmed_prev_end = max(prev["start_sec"] + min_seg, st - min_gap)
                if trimmed_prev_end <= st - min_gap:
                    prev["end_sec"] = round(trimmed_prev_end, 3)
                else:
                    st = round(prev["end_sec"] + min_gap, 3)
        if idx + 1 < len(parsed):
            next_st = float(parsed[idx + 1]["start_sec"])
            if next_st > st + min_seg + min_gap:
                en = min(en, next_st - min_gap)
        if max_dur > 0.0:
            if st >= max_dur - 0.15:
                continue
            en = min(en, max_dur - 0.02)
        if en - st < min_seg:
            continue
        non_overlap.append(
            {
                "text": cur["text"],
                "start_sec": round(st, 3),
                "end_sec": round(en, 3),
            }
        )
    return non_overlap


def export_run_to_jianying_draft(
    run_id: str,
    draft_name: str = "",
    draft_root: str = "",
    launch_jianying: bool = False,
) -> Dict[str, Any]:
    """0.1 秒将工作台批次导出为剪映 11.x 原生多轨草稿（视频轨 + 台词字幕轨），无需 GUI 点击。"""
    if not (os.path.isfile(JY_MCP_PYTHON) and os.path.isfile(JY_DRAFT_ENGINE)):
        raise RuntimeError("未检测到已安装的 jianying-draft-mcp 引擎。")

    run_dir = _resolve_run_dir(run_id)
    with _run_lock(run_dir.name):
        data = _load_run_raw(run_dir)
        entry = build_run_entry(run_dir)
        if not entry:
            raise FileNotFoundError(f"批次 {run_id} 数据不完整。")

        m = entry["media"]
        video_path = m["video_path"] or m["source_video_path"]
        if not video_path or not os.path.isfile(video_path):
            raise FileNotFoundError("当前批次缺少可导入剪映的视频文件。")

        plan = entry["plan"]
        total_dur = float(m.get("duration_sec") or 0.0)
        subtitles = _normalize_subtitles_for_jianying(
            list(plan.get("subtitles") or []),
            total_duration_sec=total_dur,
        )
        final_name = (draft_name or "").strip() or f"{plan['title'][:18]}_{run_id[-6:]}"

        cmd = [
            JY_MCP_PYTHON,
            JY_DRAFT_ENGINE,
            "quick-video",
            "--video",
            video_path,
            "--draft-name",
            final_name,
            "--subtitles-json",
            json.dumps(subtitles, ensure_ascii=False),
        ]
        if draft_root and str(draft_root).strip():
            cmd.extend(["--draft-root", str(draft_root).strip()])
        if launch_jianying:
            cmd.append("--launch")

        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        raw = (proc.stdout or "").strip()
        try:
            res = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            res = {"ok": False, "error": f"剪映草稿引擎输出异常：{raw[:300]}"}
        if proc.returncode != 0 or not res.get("ok"):
            raise RuntimeError(res.get("error") or proc.stderr.strip() or "导出剪映草稿失败")

        data["jianying_draft_dir"] = str(res.get("draft_dir") or "")
        data["note"] = (
            f"已用时 {res.get('elapsed_ms')} ms 生成剪映多轨草稿「{res.get('draft_name')}」，"
            "打开剪映专业版首页即可直接换曲精修或按 Ctrl+E 一键导出。"
        )
        _atomic_write_json(run_dir / "workflow_result.json", data)
        return {"ok": True, "run_id": run_id, "draft": res, "entry": build_run_entry(run_dir)}


def run_fast_edit_and_import(
    spec: Dict[str, Any],
    output_mp4: str = "",
    import_as_run: bool = True,
    title: str = "",
    caption_body: str = "",
    hashtags: Any = None,
    overlay_style: str = "none",
    overlay_title: str = "",
    overlay_subtitle: str = "",
    visibility: str = "public",
    account_nickname: str = DEFAULT_ACCOUNT_NICKNAME,
) -> Dict[str, Any]:
    """调用纯 CLI FFmpeg 秒级多分镜引擎直出 1080p MP4，并可选一键入队桌面工作台。"""
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4]
    out_dir = RUNS_DIR / "_fast_edits"
    out_dir.mkdir(parents=True, exist_ok=True)
    target_mp4 = output_mp4.strip() if output_mp4 else str(out_dir / f"fastedit_{ts}.mp4")
    cover_png = str(Path(target_mp4).with_suffix(".cover.png"))

    # v6.4 全栈融合：未显式关闭大师导演时默认自动启用 director_style="auto"，未指定文案时默认真人独立作者口语起草
    eff_spec = dict(spec)
    if "director_style" not in eff_spec:
        eff_spec["director_style"] = "auto"
    if "artisan_restraint" not in eff_spec and not eff_spec.get("subtitle_style"):
        eff_spec["artisan_restraint"] = True

    edit_res = render_fast_edit(eff_spec, output_mp4=target_mp4, cover_out_png=cover_png)
    if not import_as_run:
        return {"ok": True, "fast_edit": edit_res}

    raw_title = (title or str(eff_spec.get("title") or "")).strip()
    raw_caption = (caption_body or str(eff_spec.get("caption_body") or "")).strip()
    raw_tags = hashtags if hashtags is not None else eff_spec.get("hashtags")
    if not raw_title or not raw_caption:
        crafted = craft_human_douyin_copy(
            song_title=raw_title or str(eff_spec.get("song_title") or "随手记"),
            artist=str(eff_spec.get("artist") or ""),
            mood_hint=str(eff_spec.get("mood_hint") or ""),
            theme="snow_pavilion",
            persona="auto",
        )
        if not raw_title:
            raw_title = crafted["title"]
        if not raw_caption:
            raw_caption = crafted["caption_body"]
        if not raw_tags:
            raw_tags = crafted["hashtags"]

    code, imp_res = import_video_as_run(
        video_path=edit_res["output_mp4"],
        title=raw_title,
        caption_body=raw_caption,
        hashtags=raw_tags,
        cover_source=edit_res.get("cover_out_png") or None,
        overlay_style=overlay_style,
        overlay_title=overlay_title,
        overlay_subtitle=overlay_subtitle,
        account_nickname=account_nickname,
        visibility=visibility,
        allow_silent=not bool(edit_res["media"].get("has_valid_audio")),
        mode_label="Studio v6.4 大师极速混剪",
        prefix="fastedit",
    )
    if code != 0 or not imp_res.get("ok"):
        raise RuntimeError(f"极速混剪已完成但入队打包失败：{imp_res.get('error')}")

    # 将分镜字幕台词与大师导演编排同步写入批次，供剪映草稿、质检官与桌面工作台联动展示
    scene_subs = [str(sc.get("subtitle") or "").strip() for sc in (eff_spec.get("scenes") or []) if str(sc.get("subtitle") or "").strip()]
    rdir = _resolve_run_dir(imp_res["run_id"])
    raw_d = _load_run_raw(rdir)
    if scene_subs:
        raw_d.setdefault("plan", {})["subtitles"] = scene_subs
    if edit_res.get("director_style"):
        raw_d["director_style"] = edit_res.get("director_style")
    if isinstance(edit_res.get("director_plan"), dict):
        raw_d["director_plan"] = edit_res.get("director_plan")
    _atomic_write_json(rdir / "workflow_result.json", raw_d)
    imp_res["entry"] = build_run_entry(rdir)

    return {
        "ok": True,
        "run_id": imp_res["run_id"],
        "fast_edit": edit_res,
        "entry": imp_res["entry"],
    }


def collect_system_check() -> Dict[str, Any]:
    """收集工作流所需的全部 9 项本地依赖与配置健康状态。"""
    browser_exe = find_browser_exe()
    py_ok = os.path.isfile(PYTHON_EXE)
    pillow_ver = getattr(Image, "__version__", "unknown")

    douyin_ver = ""
    douyin_cli_ok = os.path.isfile(DOUYIN_CLI_EXE)
    if douyin_cli_ok:
        try:
            vp = subprocess.run(
                [DOUYIN_CLI_EXE, "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=6,
            )
            douyin_ver = (vp.stdout or vp.stderr or "").strip().splitlines()[0] if (vp.stdout or vp.stderr) else ""
        except Exception:
            douyin_ver = "已安装"

    items = [
        {
            "id": "python",
            "name": "Python 3.12 运行时 + Pillow / NumPy",
            "ok": py_ok,
            "detail": f"Python {sys.version.split()[0]} / Pillow {pillow_ver} / 立体声 DSP 就绪",
            "path": PYTHON_EXE,
        },
        {
            "id": "ffmpeg",
            "name": "FFmpeg / FFprobe + GPU 硬件编码加速",
            "ok": os.path.isfile(FFMPEG_EXE) and os.path.isfile(FFPROBE_EXE),
            "detail": (
                f"音画探测单遍缓存就绪 | 最佳 H.264 编码器: {detect_best_h264_encoder()['encoder']}"
                + (f"（硬件加速可用: {', '.join(detect_best_h264_encoder()['available_hw'])}）" if detect_best_h264_encoder()["is_hw"] else "（软件加速）")
            ),
            "path": FFMPEG_EXE,
        },
        {
            "id": "jianying",
            "name": "剪映专业版正版曲库引擎",
            "ok": os.path.isfile(JIANYING_EXE),
            "detail": "商业热歌正版对轨引擎就绪（并已配备 4 首免版权秒级内置曲库）" if os.path.isfile(JIANYING_EXE) else "未检测到默认安装路径",
            "path": JIANYING_EXE,
        },
        {
            "id": "browser",
            "name": "无头逐帧渲染 / 桌面壳浏览器",
            "ok": bool(browser_exe),
            "detail": Path(browser_exe).name if browser_exe else "未找到 Edge 或 Chrome",
            "path": browser_exe or "",
        },
        {
            "id": "cu_exe",
            "name": "computer-use 原生桌面助手",
            "ok": os.path.isfile(CU_EXE),
            "detail": "剪贴板与窗口协同工具就绪" if os.path.isfile(CU_EXE) else "缺失 cu.exe",
            "path": CU_EXE,
        },
        {
            "id": "douyin_cli",
            "name": "抖音开放接口客户端 (douyin-open-cli)",
            "ok": douyin_cli_ok,
            "detail": douyin_ver or ("已安装" if douyin_cli_ok else "未安装"),
            "path": DOUYIN_CLI_EXE,
        },
        {
            "id": "autopilot_cli",
            "name": "原生 MCP & CLI 操控中枢 (douyin-autopilot v5.0)",
            "ok": os.path.isfile(AUTOPILOT_CLI_PY) and os.path.isfile(DOUYIN_MCP_SERVER_PY),
            "detail": "23 个热重载原生 MCP 工具 + 电影级三引擎 WebGL2 渲染器 + 质检接触表 + 鼓点卡拍 + 线上作品管家",
            "path": DOUYIN_MCP_SERVER_PY,
        },
        {
            "id": "vibe_cinema_webgl",
            "name": "v5.1 HD-2D 像素小人互动 & WebGL2 多引擎渲染核",
            "ok": (
                (VENDOR_THREE_DIR / "build" / "three.module.js").is_file()
                and (VENDOR_WEBGL_DIR / "hd2d_pixel_engine.js").is_file()
                and (VENDOR_WEBGL_DIR / "cinema_engine.js").is_file()
                and (SCRIPT_DIR / "vibe_cinema_studio.py").is_file()
            ),
            "detail": "离线 Three.js 0.170 + HD-2D 高精双人像素小人互动剧场（雪夜古亭/雨夜车站/落日海滨）就绪",
            "path": str(VENDOR_WEBGL_DIR / "hd2d_pixel_engine.js"),
        },
        {
            "id": "playwright_autopublish",
            "name": "v4.0 自愈免弹窗直发、线上管家与全维质检引擎",
            "ok": (SCRIPT_DIR / "douyin_publisher.py").is_file() and (SCRIPT_DIR / "smart_bgm.py").is_file() and (SCRIPT_DIR / "quality_audit.py").is_file(),
            "detail": (
                "Playwright 自愈引擎 + 线上作品全维雷达 + 副歌鼓点 DSP + 成片黑屏/冻帧/接触表质检官已就绪"
                if (PROJECT_ROOT / "data" / "creator_profile").is_dir()
                else "引擎代码就绪（首次使用需在顶部扫码绑定一次创作者账号，永久免弹窗）"
            ),
            "path": str(SCRIPT_DIR / "douyin_publisher.py"),
        },
        {
            "id": "jianying_mcp",
            "name": "双擎极速剪辑 (FFmpeg CLI + 剪映草稿 MCP)",
            "ok": os.path.isfile(JY_MCP_PYTHON) and os.path.isfile(JY_MCP_SERVER) and os.path.isfile(FAST_EDIT_CLI_PY),
            "detail": "1~3s 零 GUI 混剪烧字幕 + 0.1s pyJianYingDraft 草稿直写 MCP 已就绪",
            "path": JY_MCP_SERVER,
        },
        {
            "id": "workflow_py",
            "name": "四阶段多智能体编排脚本 (workflow.py)",
            "ok": (PROJECT_ROOT / "workflow.py").is_file(),
            "detail": "支持全自动直发、待审暂停 (stop_at) 与批次原样续发 (resume_run_id)",
            "path": str(PROJECT_ROOT / "workflow.py"),
        },
        {
            "id": "director_craft_skill",
            "name": "v6.1 大师级导演运镜 · 转场 · 剪辑技能引擎",
            "ok": SKILL_DIRECTOR_MD.is_file() and (SCRIPT_DIR / "director_craft.py").is_file(),
            "detail": (
                "全局技能 cinematic-director-craft + 6大电影大师预设 + 12种非线性运镜 + 14种电影转场 + R4三频段卡拍护栏就绪"
                if (SKILL_DIRECTOR_MD.is_file() and (SCRIPT_DIR / "director_craft.py").is_file())
                else "大师导演技能或核心模块缺失"
            ),
            "path": str(SKILL_DIRECTOR_MD if SKILL_DIRECTOR_MD.is_file() else (SCRIPT_DIR / "director_craft.py")),
        },
        {
            "id": "human_creator_craft",
            "name": "v6.2 真人创作者去 AI 味与留白美学门禁",
            "ok": SKILL_HUMAN_CREATOR_MD.is_file() and (SCRIPT_DIR / "humanizer_craft.py").is_file(),
            "detail": (
                "全局技能 human-creator-craft + 中文去机器味密度门限 + 5套真人语态 + 视频留白美学就绪"
                if (SKILL_HUMAN_CREATOR_MD.is_file() and (SCRIPT_DIR / "humanizer_craft.py").is_file())
                else "去 AI 味技能或内核缺失"
            ),
            "path": str(SKILL_HUMAN_CREATOR_MD if SKILL_HUMAN_CREATOR_MD.is_file() else (SCRIPT_DIR / "humanizer_craft.py")),
        },
        {
            "id": "global_skill",
            "name": "Antigravity 原生插件与常驻肌肉记忆规则",
            "ok": GLOBAL_SKILL_MD.is_file() or LEGACY_SKILL_MD.is_file(),
            "detail": (
                "已封装为全局原生插件（含常驻 AGENTS.md、/douyin-autopilot 技能与原生 MCP）"
                if NATIVE_PLUGIN_JSON.is_file()
                else ("全局技能就绪" if (GLOBAL_SKILL_MD.is_file() or LEGACY_SKILL_MD.is_file()) else "技能缺失")
            ),
            "path": str(GLOBAL_SKILL_MD if GLOBAL_SKILL_MD.is_file() else LEGACY_SKILL_MD),
        },
    ]

    all_ok = all(item["ok"] for item in items)
    return {
        "ok": True,
        "version": "5.0",
        "all_healthy": all_ok,
        "checked_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "project_root": str(PROJECT_ROOT),
        "launcher_exe": str(LAUNCHER_EXE),
        "launcher_exists": LAUNCHER_EXE.is_file(),
        "items": items,
    }


def check_desktop_server_online() -> Dict[str, Any]:
    """检测桌面工作台服务当前是否在线。"""
    if not SERVER_STATE_FILE.is_file():
        return {"online": False, "url": "", "port": None, "pid": None}
    try:
        info = json.loads(SERVER_STATE_FILE.read_text(encoding="utf-8"))
        port = info.get("port")
        if not port:
            return {"online": False, "url": "", "port": None, "pid": None}
        url = f"http://127.0.0.1:{port}/api/health"
        with urllib.request.urlopen(url, timeout=1.5) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            if body.get("ok"):
                return {
                    "online": True,
                    "url": f"http://127.0.0.1:{port}/",
                    "port": port,
                    "pid": body.get("pid"),
                    "version": body.get("version", "1.0"),
                }
    except Exception:
        pass
    return {"online": False, "url": "", "port": None, "pid": None}


def _load_recent_vibe_engines(limit: int = 3) -> List[str]:
    """从 data/daily_mv_history.json 读取近几次使用过的剧场主题/引擎，用于自动防疲劳轮换。"""
    hist_fp = PROJECT_ROOT / "data" / "daily_mv_history.json"
    if not hist_fp.is_file():
        return []
    try:
        raw = json.loads(hist_fp.read_text(encoding="utf-8-sig"))
        records = raw if isinstance(raw, list) else (raw.get("records") or raw.get("history") or [])
        items: List[str] = []
        for item in records:
            if not isinstance(item, dict):
                continue
            val = str(item.get("world") or item.get("palette") or item.get("theme") or item.get("engine") or "").strip()
            if val:
                items.append(val)
        return items[-limit:]
    except Exception:
        return []


def _load_recent_directors(limit: int = 3) -> List[str]:
    """从 data/daily_mv_history.json 读取近几次使用过的大师导演风格，用于自动防疲劳轮换。"""
    hist_fp = PROJECT_ROOT / "data" / "daily_mv_history.json"
    if not hist_fp.is_file():
        return []
    try:
        raw = json.loads(hist_fp.read_text(encoding="utf-8-sig"))
        records = raw if isinstance(raw, list) else (raw.get("records") or raw.get("history") or [])
        items: List[str] = []
        for item in records:
            if not isinstance(item, dict):
                continue
            val = str(item.get("director_style") or "").strip()
            if val:
                items.append(val)
        return items[-limit:]
    except Exception:
        return []


def plan_song_creative_bible(
    song_title: str = "",
    artist: str = "",
    mood_hint: str = "",
    lyrics: Optional[List[Dict[str, Any]]] = None,
    duration_sec: float = 60.0,
    audio_path: str = "",
    preferred_world: Optional[str] = None,
    preferred_arc: Optional[str] = None,
    preferred_director: Optional[str] = None,
    bayer_dither: float = 0.24,
    enable_multishot: bool = True,
    aspect_ratio: str = "16:9",
    lyric_style: str = "auto",
) -> Dict[str, Any]:
    """Studio v8.0 一歌一世界创意圣经 + 多景别总谱规划器。"""
    return build_song_creative_bible(
        song_title=str(song_title or "").strip(),
        artist=str(artist or "").strip(),
        mood_hint=str(mood_hint or "").strip(),
        lyrics=lyrics,
        duration_sec=float(duration_sec or 60.0),
        audio_path=str(audio_path or "").strip() or None,
        preferred_world=str(preferred_world or "").strip() or None,
        preferred_arc=str(preferred_arc or "").strip() or None,
        preferred_director=str(preferred_director or "").strip() or None,
        bayer_dither=float(bayer_dither),
        enable_multishot=bool(enable_multishot),
        aspect_ratio=str(aspect_ratio or "16:9"),
        lyric_style=str(lyric_style or "auto"),
    )


def analyze_song_structure(
    audio_path: str = "",
    duration_sec: float = 60.0,
    raw_lyrics: Any = None,
) -> Dict[str, Any]:
    """Studio v8.0 真实音乐功能结构分割 (Foote SSM + Chroma) 与歌词毫秒级对齐。"""
    struct = analyze_music_structure(
        audio_path=str(audio_path or "").strip() or None,
        duration_sec=float(duration_sec or 60.0),
    )
    out: Dict[str, Any] = {"ok": True, "structure": struct}
    if raw_lyrics:
        out["aligned_lyrics"] = align_lyrics_to_structure(
            raw_lyrics,
            audio_path=str(audio_path or "").strip() or None,
            duration_sec=float(struct["duration_sec"]),
            structure=struct,
        )
    return out


def plan_director_score(
    song_title: str,
    artist: str = "",
    mood_hint: str = "",
    lyrics: Optional[List[Dict[str, Any]]] = None,
    duration_sec: float = 60.0,
    audio_path: str = "",
    preferred_world: Optional[str] = None,
    preferred_arc: Optional[str] = None,
    preferred_director: Optional[str] = None,
    bayer_dither: float = 0.24,
    save_portfolio: bool = False,
) -> Dict[str, Any]:
    """生成并校验 Studio v8.0 音乐先导多景别导演总谱 (director_score.json) 与 Character Bank。"""
    bible = build_song_creative_bible(
        song_title=str(song_title or "").strip(),
        artist=str(artist or "").strip(),
        mood_hint=str(mood_hint or "").strip(),
        lyrics=lyrics,
        duration_sec=float(duration_sec or 60.0),
        audio_path=str(audio_path or "").strip() or None,
        preferred_world=str(preferred_world or "").strip() or None,
        preferred_arc=str(preferred_arc or "").strip() or None,
        preferred_director=str(preferred_director or "").strip() or None,
        bayer_dither=float(bayer_dither),
    )
    score = bible["director_score"]
    portfolio = None
    if save_portfolio:
        portfolio = save_song_portfolio(
            song_title=bible["song_title"],
            artist=bible["artist"],
            director_score=score,
            song_bible=bible,
            lyrics=lyrics,
        )
    return {
        "ok": bool((score.get("validation") or {}).get("ok", True)),
        "world": bible["world"],
        "world_name": bible["world_name"],
        "narrative_arc": bible["narrative_arc"],
        "director_style": bible["director_style"],
        "director_score": score,
        "portfolio": portfolio,
    }


def get_song_portfolios() -> Dict[str, Any]:
    return list_song_portfolios()


def plan_director_cut(
    song_title: str = "",
    artist: str = "",
    mood_hint: str = "",
    director_style: str = "auto",
    duration_sec: float = 60.0,
    scene_count: int = 8,
    audio_path: str = "",
    scenes: Optional[List[Dict[str, Any]]] = None,
    lyrics: Optional[List[Dict[str, Any]]] = None,
    preferred_world: Optional[str] = None,
    preferred_arc: Optional[str] = None,
) -> Dict[str, Any]:
    """生成大师级导演分镜策划、三频段鼓点网格、R4 防狂震大冲击清单、审美合规报告与 v7.0 一歌一世界创意圣经。"""
    recent_dirs = _load_recent_directors(limit=3)
    plan = build_director_shotlist(
        song_title=str(song_title or "").strip(),
        artist=str(artist or "").strip(),
        mood_hint=str(mood_hint or "").strip(),
        director_style=str(director_style or "auto").strip() or "auto",
        duration_sec=float(duration_sec or 60.0),
        scene_count=int(scene_count or 8),
        audio_path=str(audio_path or "").strip() or None,
        scenes=scenes,
        recent_directors=recent_dirs,
    )
    if str(song_title or "").strip():
        plan["song_bible"] = build_song_creative_bible(
            song_title=str(song_title or "").strip(),
            artist=str(artist or "").strip(),
            mood_hint=str(mood_hint or "").strip(),
            lyrics=lyrics,
            duration_sec=float(duration_sec or 60.0),
            audio_path=str(audio_path or "").strip() or None,
            preferred_world=str(preferred_world or "").strip() or None,
            preferred_arc=str(preferred_arc or "").strip() or None,
            preferred_director=str(director_style or "").strip() if director_style != "auto" else None,
        )
    return plan


def humanize_run_copy(
    run_id: str,
    persona: str = "auto",
    clean_cover_overlay: bool = True,
) -> Dict[str, Any]:
    """一键将指定批次的机器味文案/封面工程词清洗并重写为真人独立创作者口语（≥90 分 HUMAN）。"""
    run_dir = _resolve_run_dir(run_id)
    with _run_lock(run_dir.name):
        data = _load_run_raw(run_dir)
        plan = data.setdefault("plan", {})
        old_title = str(plan.get("title") or "").strip()
        old_caption = str(plan.get("caption_body") or "").strip()
        old_tags = normalize_hashtags(plan.get("hashtags"))
        vc = data.get("vibe_cinema") or {}
        raw_song = str(vc.get("song_title") or old_title or "随手记").strip()
        song_guess, _ = sanitize_cover_text(raw_song, "")
        song_guess = song_guess or "随手记"
        artist_guess = str(vc.get("artist") or "").strip()
        theme_guess = str(vc.get("palette") or "snow_pavilion").strip()

        before_audit = audit_human_copy(
            title=old_title,
            caption_body=old_caption,
            hashtags=old_tags,
        )
        crafted = craft_human_douyin_copy(
            song_title=song_guess,
            artist=artist_guess,
            mood_hint="",
            theme=theme_guess,
            persona=str(persona or "auto").strip() or "auto",
        )
        plan["title"] = crafted["title"]
        plan["caption_body"] = crafted["caption_body"]
        plan["hashtags"] = crafted["hashtags"]

        if clean_cover_overlay:
            pkg = data.get("publish_package") or {}
            cov_ov = pkg.get("cover_overlay") or {}
            if cov_ov.get("title") or cov_ov.get("subtitle"):
                clean_ct, clean_cs = sanitize_cover_text(
                    str(cov_ov.get("title") or ""),
                    str(cov_ov.get("subtitle") or ""),
                )
                cov_ov["title"] = clean_ct
                cov_ov["subtitle"] = clean_cs
                pkg["cover_overlay"] = cov_ov
                data["publish_package"] = pkg

        data["note"] = (
            f"已执行真人去 AI 味重写（{before_audit['human_score']} → {crafted['audit']['human_score']}/100，"
            f"语态：{crafted['persona_name']}）"
        )
        _atomic_write_json(run_dir / "workflow_result.json", data)
        entry = build_run_entry(run_dir)
        return {
            "ok": True,
            "run_id": run_id,
            "before_score": before_audit["human_score"],
            "after_score": crafted["audit"]["human_score"],
            "persona": crafted["persona"],
            "persona_name": crafted["persona_name"],
            "crafted": crafted,
            "entry": entry,
        }


def humanize_douyin_copy(
    mode: str = "craft",
    song_title: str = "",
    artist: str = "",
    mood_hint: str = "",
    theme: str = "snow_pavilion",
    persona: str = "auto",
    title: str = "",
    caption_body: str = "",
    hashtags: Optional[Any] = None,
    cover_title: str = "",
    cover_subtitle: str = "",
) -> Dict[str, Any]:
    """审校现有抖音文案的真人感（mode=audit），或生成去 AI 味的真人创作者文案（mode=craft）。"""
    m = str(mode or "craft").strip().lower()
    if m == "audit":
        tags = normalize_hashtags(hashtags) if hashtags is not None else []
        return audit_human_copy(
            title=str(title or ""),
            caption_body=str(caption_body or ""),
            hashtags=tags,
            cover_title=str(cover_title or ""),
            cover_subtitle=str(cover_subtitle or ""),
        )
    return craft_human_douyin_copy(
        song_title=str(song_title or title or "这首歌"),
        artist=str(artist or ""),
        mood_hint=str(mood_hint or ""),
        theme=str(theme or "snow_pavilion"),
        persona=str(persona or "auto"),
    )


def create_vibe_cinema_mv_run(
    song_title: str,
    artist: str = "",
    audio_path: str = "",
    envelope_path: str = "",
    engine: Optional[str] = None,
    palette: Optional[str] = None,
    mood_hint: str = "",
    duration_sec: Optional[float] = None,
    lyrics: Optional[List[Dict[str, Any]]] = None,
    output_dir: str = "",
    import_as_run: bool = True,
    title: str = "",
    caption_body: str = "",
    hashtags: Optional[Any] = None,
    overlay_style: str = "none",
    overlay_title: str = "",
    overlay_subtitle: str = "",
    visibility: str = "public",
    account_nickname: str = DEFAULT_ACCOUNT_NICKNAME,
    music_query: str = "",
    ai_declared: bool = True,
    director_style: Optional[str] = None,
    artisan_restraint: bool = True,
    world: Optional[str] = None,
    narrative_arc: Optional[str] = None,
    custom_scene_js: str = "",
    bayer_dither: float = 0.24,
    enable_multishot: bool = True,
    aspect_ratio: str = "16:9",
    lyric_style: str = "auto",
) -> Dict[str, Any]:
    """
    Studio v7.0 一歌一世界电影级多引擎 Vibe Coding MV 一键出片 + 封面双轨打包入队。
    """
    clean_song = str(song_title or "").strip()
    if not clean_song:
        raise ValueError("缺少 song_title 歌曲名称。")

    slug = re.sub(r"[^A-Za-z0-9]+", "_", clean_song).strip("_")[:24] or "mv"
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    proj_dir = (
        Path(output_dir).expanduser().resolve()
        if str(output_dir or "").strip()
        else (PROJECT_ROOT / "projects" / f"vibe_cinema_{ts}_{slug}")
    )
    proj_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = proj_dir / f"{slug}_cinema_mv.mp4"
    poster_png = proj_dir / "poster_clean.png"

    recent_engines = _load_recent_vibe_engines(limit=3)
    recent_directors = _load_recent_directors(limit=3)
    custom_js_path = Path(custom_scene_js).expanduser().resolve() if str(custom_scene_js or "").strip() else None
    render_res = render_vibe_cinema_mv(
        output_mp4=out_mp4,
        song_title=clean_song,
        artist=str(artist or "").strip(),
        audio_path=Path(audio_path).expanduser().resolve() if str(audio_path or "").strip() else None,
        envelope_path=Path(envelope_path).expanduser().resolve() if str(envelope_path or "").strip() else None,
        engine=str(engine).strip() if engine else None,
        palette=str(palette).strip() if palette else None,
        mood_hint=str(mood_hint or "").strip(),
        recent_engines=recent_engines,
        duration_sec=duration_sec,
        lyrics=lyrics,
        poster_png=poster_png,
        director_style=str(director_style).strip() if director_style else None,
        recent_directors=recent_directors,
        artisan_restraint=bool(artisan_restraint),
        world=str(world).strip() if world else None,
        narrative_arc=str(narrative_arc).strip() if narrative_arc else None,
        custom_scene_js=custom_js_path,
        bayer_dither=float(bayer_dither),
        enable_multishot=bool(enable_multishot),
        aspect_ratio=str(aspect_ratio or "16:9"),
        lyric_style=str(lyric_style or "auto"),
    )

    result: Dict[str, Any] = {
        "ok": True,
        "version": "5.0",
        "project_dir": str(proj_dir),
        "render": render_res,
    }
    if not import_as_run:
        return result

    eng_name = render_res.get("engine_name") or render_res.get("engine")
    # 默认使用真人创作者去 AI 味文案（按每首歌专属世界观呈现真实画面细节！）
    crafted = craft_human_douyin_copy(
        song_title=clean_song,
        artist=str(artist or "").strip(),
        mood_hint=str(mood_hint or "").strip(),
        theme=str(render_res.get("world") or render_res.get("palette") or "snow_pavilion"),
    )
    final_title = str(title or "").strip() or crafted["title"]
    final_caption = str(caption_body or "").strip() or crafted["caption_body"]
    if hashtags is None or (isinstance(hashtags, str) and not hashtags.strip()):
        tag_list = crafted["hashtags"]
    else:
        tag_list = hashtags

    cov_style = str(overlay_style or "none").strip() or "none"
    raw_ct = str(overlay_title or "").strip() or ("" if cov_style == "none" else crafted["cover_title"])
    raw_cs = str(overlay_subtitle or "").strip()
    cov_title, cov_sub = sanitize_cover_text(raw_ct, raw_cs)

    mq = str(music_query or "").strip() or f"{clean_song} {artist}".strip()
    code, imp_res = import_video_as_run(
        video_path=str(out_mp4),
        title=final_title,
        caption_body=final_caption,
        hashtags=tag_list,
        cover_source=str(poster_png) if poster_png.is_file() else None,
        overlay_style=cov_style,
        overlay_title=cov_title,
        overlay_subtitle=cov_sub,
        visibility=visibility,
        account_nickname=account_nickname,
        music_query=mq,
        mode_label=f"Studio v7.0 · {eng_name}",
        prefix="vibecinema",
    )
    run_id = imp_res.get("run_id") or ((imp_res.get("entry") or {}).get("run_id"))
    if run_id:
        run_dir = RUNS_DIR / run_id
        wf_fp = run_dir / "workflow_result.json"
        if wf_fp.is_file():
            try:
                wf_data = json.loads(wf_fp.read_text(encoding="utf-8-sig"))
                plan_obj = dict(wf_data.get("plan") or {})
                plan_obj["is_ai_generated"] = bool(ai_declared)
                plan_obj["bgm_search_query"] = mq
                plan_obj["need_commercial_bgm"] = bool(mq)
                if lyrics:
                    plan_obj["subtitles"] = list(lyrics)
                wf_data["plan"] = plan_obj
                custom_meta = ((render_res.get("webgl_info") or {}).get("customSceneMeta")) or {}
                eff_shot_count = int(
                    custom_meta.get("shotCount")
                    or ((render_res.get("director_score") or {}).get("shot_count"))
                    or 0
                )
                wf_data["vibe_cinema"] = {
                    "engine": render_res.get("engine"),
                    "engine_name": eng_name,
                    "palette": render_res.get("palette"),
                    "world": render_res.get("world"),
                    "world_name": render_res.get("world_name"),
                    "narrative_arc": render_res.get("narrative_arc"),
                    "narrative_arc_name": render_res.get("narrative_arc_name"),
                    "has_custom_scene": bool(render_res.get("has_custom_scene")),
                    "custom_scene_meta": custom_meta if isinstance(custom_meta, dict) else {},
                    "aspect_ratio": render_res.get("aspect_ratio") or "16:9",
                    "bayer_dither": render_res.get("bayer_dither"),
                    "shot_count": eff_shot_count,
                    "selected_closeups": ((render_res.get("director_score") or {}).get("selected_closeups")) or {},
                    "portfolio_dir": ((render_res.get("portfolio") or {}).get("song_dir")) or "",
                    "director_style": render_res.get("director_style"),
                    "director_name": render_res.get("director_name"),
                    "director_audit": render_res.get("director_audit"),
                    "skills_fused": render_res.get("skills_fused"),
                    "route_reason": render_res.get("route_reason"),
                }
                _atomic_write_json(wf_fp, wf_data)
                imp_res["entry"] = build_run_entry(run_dir)
            except Exception:
                pass
    result["import_code"] = code
    result["run_id"] = run_id
    result["entry"] = imp_res.get("entry")
    return result


def analyze_audio_beats(
    audio_path: str,
    bucket_sec: float = 2.0,
    max_anchors: int = 12,
) -> Dict[str, Any]:
    """一键提取全曲精确 BPM、4 拍小节秒数、每 2 秒能量轮廓与段落突变锚点。"""
    return analyze_song_beats_and_structure(
        audio_path=audio_path,
        bucket_sec=bucket_sec,
        max_anchors=max_anchors,
    )


def fetch_full_song_bgm(
    query: str,
    out_wav_path: str,
    fade_in_sec: float = 0.15,
    fade_out_sec: float = 1.50,
    allow_online_fetch: bool = True,
    headless: bool = True,
    peak_guard: bool = True,
) -> Dict[str, Any]:
    """一键拉取/命中完整原曲并输出 -14 LUFS 零截断、零削波保护母带 WAV 与全曲节拍坐标。"""
    return resolve_and_cut_smart_bgm(
        query=query,
        target_duration_sec=180.0,
        out_wav_path=out_wav_path,
        fade_in_sec=fade_in_sec,
        fade_out_sec=fade_out_sec,
        allow_online_fetch=allow_online_fetch,
        headless=headless,
        full_song=True,
        peak_guard=peak_guard,
    )


def render_vibe_preview_grid(
    output_grid_path: str,
    timestamps_sec: List[float],
    labels: Optional[List[str]] = None,
    song_title: str = "预览工程",
    artist: str = "",
    audio_path: str = "",
    engine: str = "hd2d_pixel_story",
    palette: Optional[str] = None,
    director_style: Optional[str] = None,
    world: Optional[str] = None,
    narrative_arc: Optional[str] = None,
    custom_scene_js: str = "",
    lyrics: Optional[List[Dict[str, Any]]] = None,
    duration_sec: float = 60.0,
    aspect_ratio: str = "16:9",
    lyric_style: str = "auto",
    cols: int = 4,
    poster_png: str = "",
    poster_timestamp_sec: Optional[float] = None,
    save_individual_dir: str = "",
) -> Dict[str, Any]:
    """单次 WebGL2 会话批量输出多镜审片网格与纯净封面。"""
    return render_preview_contact_grid(
        output_grid_path=Path(output_grid_path),
        timestamps_sec=timestamps_sec,
        labels=labels,
        engine=engine,
        palette=palette,
        song_title=song_title,
        artist=artist,
        audio_path=Path(audio_path) if str(audio_path or "").strip() else None,
        lyrics=lyrics,
        duration_sec=duration_sec,
        director_style=director_style,
        world=world,
        narrative_arc=narrative_arc,
        custom_scene_js=Path(custom_scene_js) if str(custom_scene_js or "").strip() else None,
        aspect_ratio=aspect_ratio,
        lyric_style=str(lyric_style or "auto"),
        cols=cols,
        poster_png=Path(poster_png) if str(poster_png or "").strip() else None,
        poster_timestamp_sec=poster_timestamp_sec,
        save_individual_dir=Path(save_individual_dir) if str(save_individual_dir or "").strip() else None,
    )


def get_presets_payload() -> Dict[str, Any]:
    return {
        "ok": True,
        "bgm_presets": BGM_PRESETS,
        "cover_styles": COVER_STYLES,
        "recommended_hashtags": RECOMMENDED_HASHTAGS,
        "vibe_engines": VIBE_ENGINES,
        "bespoke_worlds": BESPOKE_WORLDS,
        "narrative_arcs": NARRATIVE_ARCS,
        "lyric_closeups": LYRIC_CLOSEUP_CATALOG,
        "director_craft": get_director_presets_payload(),
        "human_personas": HUMAN_PERSONAS,
    }
