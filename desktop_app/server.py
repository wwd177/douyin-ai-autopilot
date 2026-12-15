# -*- coding: utf-8 -*-
"""
抖音 AI 自动创作与发布工作台 v2.0（Douyin Autopilot Studio）本地多线程后端服务。

特性：
- 仅绑定本机回环地址 127.0.0.1（绝不对外暴露）；
- 与 scripts/autopilot_cli.py、workflow.py 100% 共享 scripts/studio_ops.py 同源业务内核；
- 支持 HTTP 206 Partial Content（Range）流式拖动播放本地 MP4 视频与 WAV 试听音频；
- 严格媒体路径白名单（防止越界任意文件读取，非授权路径返回 403）；
- 支持全窗口拖拽二进制流导入（/api/upload-local-file）、在线改稿审批、
  当前播放帧抓拍 + 爆款花字双封面重制、内置 4 首免版权立体声曲风试听与秒级混音、
  douyin-open-cli 脱敏作品监控、9 项环境健康检查与底层行为自测。
"""

import argparse
import datetime
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
RUNS_DIR = PROJECT_ROOT / "runs"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from bgm_mixer import ALLOWED_AUDIO_EXTS, BGM_PRESET_MAP, synthesize_bgm_wav  # noqa: E402
from inspect_media import inspect_video  # noqa: E402
from prepare_publish_package import prepare_package  # noqa: E402
from studio_ops import (  # noqa: E402
    DEFAULT_ACCOUNT_NICKNAME,
    DOUYIN_CLI_EXE,
    LAUNCHER_EXE,
    PYTHON_EXE,
    RENDER_PS1,
    TEMPLATE_DIR,
    TEST_PIPELINE_PY,
    apply_smart_bgm_to_run,
    audit_run_quality,
    auto_publish_run,
    build_run_entry,
    collect_system_check,
    compute_runs_digest,
    create_vibe_cinema_mv_run,
    evict_run_cache,
    execute_creator_work_action,
    export_run_multi_platform,
    export_run_to_jianying_draft,
    get_analytics_feedback_report,
    get_creator_auth_status,
    get_creator_works_radar,
    get_presets_payload,
    get_song_portfolios,
    humanize_douyin_copy,
    humanize_run_copy,
    import_video_as_run,
    list_runs,
    mix_run_bgm,
    plan_director_cut,
    plan_director_score,
    plan_song_creative_bible,
    reframe_run_cover,
    run_autopilot_doctor,
    run_fast_edit_and_import,
    run_unattended_queue,
    trigger_creator_login,
    update_run_metadata,
    verify_published_run,
)

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_MEDIA_EXTS = VIDEO_EXTS | IMAGE_EXTS | ALLOWED_AUDIO_EXTS
MAX_UPLOAD_BYTES = 250 * 1024 * 1024  # 250 MiB 本地回环拖拽上限

_STATE_LOCK = threading.Lock()
ALLOWED_EXTERNAL_FILES: Set[str] = set()
IDLE_CLIENT_TIMEOUT_SEC = 1800.0
ALL_LEFT_GRACE_SEC = 5.0
HEARTBEAT_STATE: Dict[str, Any] = {
    "client_connected_once": False,
    "last_heartbeat": time.monotonic(),
    "active_clients": {},
    "all_clients_left_at": None,
    "shutdown_requested_at": None,
}


def _register_external_file(path_str: str) -> Optional[Path]:
    """将用户显式选中的存在媒体文件加入本会话白名单。"""
    if not path_str:
        return None
    try:
        resolved = Path(path_str).expanduser().resolve()
    except Exception:
        return None
    if resolved.is_file() and resolved.suffix.lower() in ALLOWED_MEDIA_EXTS:
        with _STATE_LOCK:
            ALLOWED_EXTERNAL_FILES.add(str(resolved).lower())
        return resolved
    return None


def _register_entry_media(entry: Optional[Dict[str, Any]]) -> None:
    """确保批次引用到的合法媒体和截图文件均可只读预览。"""
    if not entry:
        return
    media = entry.get("media") or {}
    for key in ("video_path", "source_video_path", "cover_4x3_path", "cover_3x4_path", "manage_screenshot_path"):
        p = media.get(key)
        if p and os.path.isfile(p):
            _register_external_file(str(p))


def _is_relative_to_root(target: Path, root: Path) -> bool:
    try:
        target.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _is_allowed_media_path(raw_path: str) -> Tuple[bool, Optional[Path]]:
    """严格校验媒体读取权限，杜绝任意路径穿越读取系统敏感文件。"""
    if not raw_path:
        return False, None
    try:
        resolved = Path(raw_path).expanduser().resolve()
    except Exception:
        return False, None
    if not resolved.is_file():
        return False, None
    if resolved.suffix.lower() not in ALLOWED_MEDIA_EXTS:
        return False, None
    if _is_relative_to_root(resolved, PROJECT_ROOT):
        return True, resolved
    with _STATE_LOCK:
        if str(resolved).lower() in ALLOWED_EXTERNAL_FILES:
            return True, resolved
    return False, None


def _is_allowed_explorer_path(raw_path: str) -> Tuple[bool, Optional[Path]]:
    """校验允许在资源管理器打开的路径。"""
    if not raw_path:
        return False, None
    try:
        resolved = Path(raw_path).expanduser().resolve()
    except Exception:
        return False, None
    if not resolved.exists():
        return False, None
    if _is_relative_to_root(resolved, PROJECT_ROOT):
        return True, resolved
    with _STATE_LOCK:
        if str(resolved).lower() in ALLOWED_EXTERNAL_FILES:
            return True, resolved
    return False, None


def _fetch_douyin_overview() -> Dict[str, Any]:
    """调用官方 douyin-open-cli 获取脱敏后的授权状态与近期作品公开互动数据（绝不泄露任何凭据）。"""
    result: Dict[str, Any] = {
        "ok": True,
        "cli_installed": os.path.isfile(DOUYIN_CLI_EXE),
        "auth": {
            "authenticated": False,
            "nickname": DEFAULT_ACCOUNT_NICKNAME,
            "status_text": "未检测到 douyin-open-cli",
        },
        "videos": [],
        "fetched_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "notice": "",
    }
    if not result["cli_installed"]:
        return result

    try:
        st_proc = subprocess.run(
            [DOUYIN_CLI_EXE, "auth", "status"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        st_json = json.loads((st_proc.stdout or "{}").strip() or "{}")
        st_data = st_json.get("data") or {}
        if st_json.get("ok"):
            is_logged = bool(
                st_data.get("authenticated")
                or st_data.get("logged_in")
                or st_data.get("status") in ("authenticated", "valid", "active", "ok")
                or st_data.get("has_token")
            )
            expires = str(st_data.get("expires_at") or st_data.get("access_token_expires_at") or "")
            result["auth"]["authenticated"] = is_logged
            if is_logged:
                result["auth"]["status_text"] = (
                    f"已授权可用（到期参考：{expires[:19].replace('T', ' ')}）" if expires else "已授权可用"
                )
            else:
                result["auth"]["status_text"] = "未登录或授权待续期（业务调用时将自动尝试刷新）"
        else:
            err_msg = ((st_json.get("error") or {}).get("message")) or "登录态不可用"
            result["auth"]["status_text"] = f"状态检查提示：{err_msg}"
    except Exception as exc:
        result["auth"]["status_text"] = f"授权状态检查超时或异常：{exc}"

    try:
        vl_proc = subprocess.run(
            [DOUYIN_CLI_EXE, "video", "list", "--count", "10"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        vl_json = json.loads((vl_proc.stdout or "{}").strip() or "{}")
        if vl_json.get("ok"):
            result["auth"]["authenticated"] = True
            if "未登录" in result["auth"]["status_text"] or "提示" in result["auth"]["status_text"]:
                result["auth"]["status_text"] = "已授权可用（已验证成功拉取作品列表）"
            aweme_list = (((vl_json.get("data") or {}).get("data") or {}).get("AwemeList")) or []
            videos: List[Dict[str, Any]] = []
            for item in aweme_list:
                item_info = item.get("ItemInfo") or {}
                base = item_info.get("BaseInfo") or {}
                share = item_info.get("ShareInfo") or {}
                video_info = item_info.get("VideoInfo") or {}
                cover = video_info.get("Cover") or {}
                cover_urls = cover.get("UrlList") or []
                stats = item.get("StatisticsInfo") or {}

                related = item.get("RelatedUserInfo") or {}
                for rinfo in related.values():
                    rbase = (rinfo or {}).get("BaseInfo") or {}
                    nick = str(rbase.get("Nickname") or "").strip()
                    if nick and (nick == DEFAULT_ACCOUNT_NICKNAME or result["auth"]["nickname"] == DEFAULT_ACCOUNT_NICKNAME):
                        result["auth"]["nickname"] = nick

                ctime = base.get("CreateTime")
                ctime_str = ""
                if isinstance(ctime, (int, float)) and ctime > 0:
                    try:
                        ctime_str = datetime.datetime.fromtimestamp(ctime).strftime("%Y-%m-%d %H:%M")
                    except Exception:
                        ctime_str = str(ctime)

                videos.append(
                    {
                        "id": str(base.get("Id") or ""),
                        "title": str(base.get("ItemTitle") or "").strip() or "（无独立标题）",
                        "desc": str(base.get("Desc") or "").strip(),
                        "create_time": ctime_str,
                        "cover_url": str(cover_urls[0]) if cover_urls else "",
                        "share_url": str(share.get("Url") or ""),
                        "digg": int(stats.get("DiggCountI64") or 0),
                        "comment": int(stats.get("CommentCountI64") or 0),
                        "collect": int(stats.get("CollectCount") or 0),
                        "share": int(stats.get("ShareCountI64") or 0),
                    }
                )
            result["videos"] = videos
        else:
            err_obj = vl_json.get("error") or {}
            code = str(err_obj.get("code") or "")
            if code == "AUTH_REQUIRED":
                result["notice"] = "当前开放平台授权票据已过期，可在对话中让 AI 执行 douyin-open-cli 扫码续期；网页端创作者中心登录态不受此影响。"
            else:
                result["notice"] = str(err_obj.get("message") or "暂未拉取到开放接口作品列表。")
    except Exception as exc:
        result["notice"] = f"拉取抖音作品列表时发生异常：{exc}"

    return result


def _open_native_file_dialog(kind: str) -> str:
    """在隔离短生命周期子进程中弹出 Windows 原生置顶文件选择对话框，避免 Tk 跨线程冲突。"""
    if kind == "image":
        title = "选择自定义封面图片"
        filetypes = [("图片文件", "*.png *.jpg *.jpeg *.webp"), ("所有文件", "*.*")]
    elif kind == "audio":
        title = "选择本地背景音乐（BGM）"
        filetypes = [("音频文件", "*.mp3 *.wav *.m4a *.flac *.aac *.ogg"), ("所有文件", "*.*")]
    else:
        title = "选择待检查或发布的本地视频"
        filetypes = [("视频文件", "*.mp4 *.mov *.mkv *.webm *.avi"), ("所有文件", "*.*")]

    code = (
        "import json, sys, tkinter as tk\n"
        "from tkinter import filedialog\n"
        "root = tk.Tk()\n"
        "root.withdraw()\n"
        "root.attributes('-topmost', True)\n"
        f"path = filedialog.askopenfilename(title={title!r}, filetypes={filetypes!r})\n"
        "root.destroy()\n"
        "print(json.dumps({'path': path or ''}, ensure_ascii=False))\n"
    )
    proc = subprocess.run(
        [PYTHON_EXE, "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"打开文件对话框失败：{proc.stderr.strip()}")
    payload = json.loads((proc.stdout or "{}").strip() or "{}")
    return str(payload.get("path") or "")


def _generate_demo_run() -> Dict[str, Any]:
    """渲染一段 3 秒 1080x1920 有声示范短片并打包为标准检查记录，供用户开箱检视。"""
    run_id = "demo_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4]
    run_dir = RUNS_DIR / run_id
    studio_dir = run_dir / "studio"
    pkg_dir = run_dir / "publish_pkg"
    studio_dir.mkdir(parents=True, exist_ok=True)

    master_mp4 = studio_dir / "demo_neon_convenience_3s.mp4"
    cover_png = studio_dir / "demo_cover_source.png"

    render_proc = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            RENDER_PS1,
            "-ProjectDir",
            TEMPLATE_DIR,
            "-EntryHtml",
            "render_protocol_example.html",
            "-OutputMp4",
            str(master_mp4),
            "-CoverOutPath",
            str(cover_png),
            "-TotalFrames",
            "90",
            "-Fps",
            "30",
            "-Width",
            "1920",
            "-Height",
            "1080",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    if render_proc.returncode != 0:
        raise RuntimeError(f"演练样片渲染失败：{render_proc.stderr or render_proc.stdout}")

    code, pkg_result = prepare_package(
        video_path=str(master_mp4),
        output_dir=str(pkg_dir),
        cover_source=str(cover_png) if cover_png.is_file() else None,
        artifact_dir=str(run_dir / "dry_run_artifact"),
    )
    if code != 0 or not pkg_result.get("ok"):
        raise RuntimeError(f"演练样片打包失败：{pkg_result.get('error')}")

    report = {
        "ok": True,
        "status": "DRY_RUN_READY",
        "review_status": "pending_review",
        "review_note": "",
        "run_id": run_id,
        "mode": "工作台 · 一键演练样片",
        "account_nickname": DEFAULT_ACCOUNT_NICKNAME,
        "visibility": "公开",
        "schedule_at": "",
        "source_video_path": str(master_mp4),
        "plan": {
            "project_slug": "neon-convenience-404-demo",
            "title": "凌晨四点的404号雨夜便利店",
            "caption_body": "雨停前把最后两盏霓虹灯补亮了，发出来存个档。",
            "hashtags": ["像素动画", "雨夜", "深夜治愈"],
            "subtitles": [
                "零点后的霓虹雨，总替沉默的人亮着灯",
                "每一帧代码，都是一封写给夜晚的情书",
            ],
            "creative_concept": "3 秒 1080×1920 竖屏霓虹夜雨与动态频谱程序化示范样片，内置 OfflineAudioContext 立体声和弦配乐，可用于直观体验抖音真机预览遮罩、抓帧压印爆款花字双封面与秒级换 BGM 混音。",
            "need_commercial_bgm": False,
            "bgm_search_query": "",
            "bgm_start_sec": 0.0,
            "fade_in_sec": 0.25,
            "fade_out_sec": 0.35,
            "is_ai_generated": True,
        },
        "publish_package": pkg_result,
        "note": "本记录为本地安全演练样片（未向线上抖音账号发布），可直接在下方体验抖音真机预览、抓帧花字双封面、秒级混音与在线改稿审批。",
    }
    (run_dir / "workflow_result.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    entry = build_run_entry(run_dir)
    _register_entry_media(entry)
    return {"ok": True, "run_id": run_id, "entry": entry}


def _create_desktop_shortcut() -> Dict[str, Any]:
    """在用户真实桌面创建指向 DouyinAutopilotInspector.exe 的快捷方式（含专属霓虹图标）。"""
    if not LAUNCHER_EXE.is_file():
        return {"ok": False, "error": f"未找到启动器：{LAUNCHER_EXE}"}

    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        "$desktop = [Environment]::GetFolderPath('Desktop'); "
        "$lnkPath = Join-Path $desktop '抖音AI自动发布检查台.lnk'; "
        "$sc = $ws.CreateShortcut($lnkPath); "
        f"$sc.TargetPath = '{str(LAUNCHER_EXE)}'; "
        f"$sc.WorkingDirectory = '{str(PROJECT_ROOT)}'; "
        f"$sc.IconLocation = '{str(LAUNCHER_EXE)},0'; "
        "$sc.Description = '抖音 AI 自动创作与发布桌面工作台 Studio v2.0'; "
        "$sc.Save(); "
        "Write-Output $lnkPath"
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    if proc.returncode != 0:
        return {"ok": False, "error": (proc.stderr or proc.stdout).strip()}
    return {"ok": True, "shortcut_path": proc.stdout.strip()}


def _get_or_create_bgm_preview(preset_id: str) -> Optional[Path]:
    pid = (preset_id or "").strip().lower()
    if pid not in BGM_PRESET_MAP:
        return None
    preview_dir = RUNS_DIR / "_bgm_previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    wav_path = preview_dir / f"{pid}_preview_3p8s.wav"
    if not wav_path.is_file() or wav_path.stat().st_size < 1024:
        synthesize_bgm_wav(pid, 3.8, wav_path)
    return wav_path


class InspectorRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, payload: Dict[str, Any], status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(min(length, 4 * 1024 * 1024))
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def _serve_static(self, rel_path: str) -> None:
        clean = "index.html" if rel_path in ("", "/") else rel_path.lstrip("/")
        target = (STATIC_DIR / clean).resolve()
        if not _is_relative_to_root(target, STATIC_DIR) or not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Static file not found")
            return
        mime, _ = mimetypes.guess_type(str(target))
        if target.suffix.lower() == ".js":
            mime = "application/javascript; charset=utf-8"
        elif target.suffix.lower() == ".css":
            mime = "text/css; charset=utf-8"
        elif target.suffix.lower() == ".html":
            mime = "text/html; charset=utf-8"
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _serve_file_with_range(self, resolved: Path) -> None:
        file_size = resolved.stat().st_size
        ext = resolved.suffix.lower()
        mime, _ = mimetypes.guess_type(str(resolved))
        if ext == ".mp4":
            mime = "video/mp4"
        elif ext in (".jpg", ".jpeg"):
            mime = "image/jpeg"
        elif ext == ".png":
            mime = "image/png"
        elif ext == ".wav":
            mime = "audio/wav"
        elif ext == ".mp3":
            mime = "audio/mpeg"
        content_type = mime or "application/octet-stream"

        range_header = (self.headers.get("Range") or "").strip()
        if range_header.lower().startswith("bytes="):
            spec = range_header[6:].split(",", 1)[0].strip()
            match = re.fullmatch(r"(\d*)-(\d*)", spec)
            if not match:
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", f"bytes */{file_size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return

            start_s, end_s = match.group(1), match.group(2)
            if start_s == "" and end_s == "":
                start, end = 0, file_size - 1
            elif start_s == "":
                suffix_len = int(end_s)
                start = max(0, file_size - suffix_len)
                end = file_size - 1
            else:
                start = int(start_s)
                end = int(end_s) if end_s else file_size - 1

            if file_size == 0 or start >= file_size or start > end:
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", f"bytes */{file_size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return

            end = min(end, file_size - 1)
            chunk_len = end - start + 1

            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-Type", content_type)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Content-Length", str(chunk_len))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()

            try:
                with resolved.open("rb") as fh:
                    fh.seek(start)
                    remaining = chunk_len
                    while remaining > 0:
                        buf = fh.read(min(65536, remaining))
                        if not buf:
                            break
                        self.wfile.write(buf)
                        remaining -= len(buf)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return
            return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(file_size))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            with resolved.open("rb") as fh:
                while True:
                    buf = fh.read(65536)
                    if not buf:
                        break
                    self.wfile.write(buf)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return

    def _serve_media(self, raw_path: str) -> None:
        allowed, resolved = _is_allowed_media_path(raw_path)
        if not allowed or resolved is None:
            self._send_json(
                {"ok": False, "error": "拒绝访问：仅允许读取工作流目录内或已选定的合法媒体文件。"},
                status=HTTPStatus.FORBIDDEN,
            )
            return
        self._serve_file_with_range(resolved)

    def _handle_upload_local_file(self) -> None:
        """接收桌面端全窗口拖拽导入的本地视频/图片/音频二进制流并落盘至 runs/_imports。"""
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            self._send_json({"ok": False, "error": "上传内容为空。"}, status=HTTPStatus.BAD_REQUEST)
            return
        if length > MAX_UPLOAD_BYTES:
            self._send_json(
                {"ok": False, "error": f"文件超出单次拖拽导入上限（{MAX_UPLOAD_BYTES // (1024 * 1024)} MiB）。"},
                status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            )
            return

        raw_name = urllib.parse.unquote(self.headers.get("X-File-Name") or "upload.mp4")
        base_name = Path(raw_name).name
        ext = Path(base_name).suffix.lower()
        if ext not in ALLOWED_MEDIA_EXTS:
            self._send_json(
                {"ok": False, "error": f"不支持拖拽该文件类型：{ext or '无扩展名'}（仅支持视频/图片/音频）。"},
                status=HTTPStatus.BAD_REQUEST,
            )
            return

        kind = "video" if ext in VIDEO_EXTS else ("image" if ext in IMAGE_EXTS else "audio")
        safe_stem = re.sub(r"[^A-Za-z0-9_\-]+", "_", Path(base_name).stem).strip("_")[:40] or kind
        imports_dir = RUNS_DIR / "_imports"
        imports_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = imports_dir / f"{ts}_{uuid.uuid4().hex[:6]}_{safe_stem}{ext}"

        remaining = length
        try:
            with dest.open("wb") as fh:
                while remaining > 0:
                    chunk = self.rfile.read(min(131072, remaining))
                    if not chunk:
                        break
                    fh.write(chunk)
                    remaining -= len(chunk)
        except Exception as exc:
            dest.unlink(missing_ok=True)
            self._send_json({"ok": False, "error": f"保存拖拽文件失败：{exc}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        _register_external_file(str(dest))
        self._send_json(
            {
                "ok": True,
                "path": str(dest),
                "kind": kind,
                "original_name": base_name,
                "size_bytes": dest.stat().st_size,
            }
        )

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/api/health":
            with _STATE_LOCK:
                active_cnt = len(HEARTBEAT_STATE.get("active_clients") or {})
            self._send_json(
                {
                    "ok": True,
                    "version": "5.0",
                    "pid": os.getpid(),
                    "port": self.server.server_port,
                    "active_clients": active_cnt,
                    "project_root": str(PROJECT_ROOT),
                }
            )
            return

        if path == "/api/creator-auth/status":
            account = (qs.get("account") or [DEFAULT_ACCOUNT_NICKNAME])[0]
            self._send_json(get_creator_auth_status(expected_nickname=account))
            return

        if path == "/api/doctor":
            auto_fix = (qs.get("auto_fix") or ["true"])[0].lower() != "false"
            check_auth = (qs.get("check_auth") or ["false"])[0].lower() == "true"
            self._send_json(run_autopilot_doctor(auto_fix=auto_fix, check_auth=check_auth))
            return

        if path == "/api/creator/works":
            limit = int((qs.get("limit") or ["20"])[0])
            account = (qs.get("account") or [DEFAULT_ACCOUNT_NICKNAME])[0]
            try:
                self._send_json(get_creator_works_radar(limit=limit, account_nickname=account))
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        if path == "/api/runs/digest":
            self._send_json(compute_runs_digest())
            return

        if path == "/api/system-check":
            self._send_json(collect_system_check())
            return

        if path == "/api/presets":
            self._send_json(get_presets_payload())
            return

        if path == "/api/songs":
            self._send_json(get_song_portfolios())
            return

        if path == "/api/metrics-report":
            limit = int((qs.get("limit") or ["7"])[0])
            self._send_json(get_analytics_feedback_report(recent_limit=limit))
            return

        if path == "/api/runs":
            flt = (qs.get("filter") or ["all"])[0]
            runs = list_runs(flt)
            for item in runs:
                _register_entry_media(item)
            self._send_json({"ok": True, "runs": runs})
            return

        if path == "/api/douyin/overview":
            self._send_json(_fetch_douyin_overview())
            return

        if path == "/api/bgm/preview":
            preset = (qs.get("preset") or ["cyber_neon"])[0]
            wav_path = _get_or_create_bgm_preview(preset)
            if not wav_path:
                self._send_json({"ok": False, "error": f"未知曲风预设：{preset}"}, status=HTTPStatus.BAD_REQUEST)
                return
            self._serve_file_with_range(wav_path)
            return

        if path == "/api/media":
            raw_p = (qs.get("path") or [""])[0]
            self._serve_media(raw_p)
            return

        if path in ("/", "/index.html"):
            with _STATE_LOCK:
                HEARTBEAT_STATE["client_connected_once"] = True
                HEARTBEAT_STATE["last_heartbeat"] = time.monotonic()
                HEARTBEAT_STATE["all_clients_left_at"] = None
                HEARTBEAT_STATE["shutdown_requested_at"] = None

        self._serve_static(path)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/upload-local-file":
            self._handle_upload_local_file()
            return

        body = self._read_json_body()

        if path == "/api/heartbeat":
            client_id = str(body.get("client_id") or "legacy_default").strip() or "legacy_default"
            now = time.monotonic()
            with _STATE_LOCK:
                clients = HEARTBEAT_STATE.setdefault("active_clients", {})
                clients[client_id] = now
                HEARTBEAT_STATE["client_connected_once"] = True
                HEARTBEAT_STATE["last_heartbeat"] = now
                HEARTBEAT_STATE["all_clients_left_at"] = None
                HEARTBEAT_STATE["shutdown_requested_at"] = None
                active_cnt = len(clients)
            self._send_json({"ok": True, "active_clients": active_cnt})
            return

        if path == "/api/client-leave":
            client_id = str(body.get("client_id") or "legacy_default").strip() or "legacy_default"
            now = time.monotonic()
            with _STATE_LOCK:
                clients = HEARTBEAT_STATE.setdefault("active_clients", {})
                clients.pop(client_id, None)
                remaining = len(clients)
                if HEARTBEAT_STATE.get("client_connected_once") and remaining == 0:
                    HEARTBEAT_STATE["all_clients_left_at"] = now
                else:
                    HEARTBEAT_STATE["all_clients_left_at"] = None
            self._send_json({"ok": True, "remaining_clients": remaining})
            return

        if path == "/api/shutdown":
            with _STATE_LOCK:
                HEARTBEAT_STATE["shutdown_requested_at"] = time.monotonic()
            self._send_json({"ok": True})
            return

        if path == "/api/dialog/pick-file":
            kind = str(body.get("kind") or "video")
            try:
                selected = _open_native_file_dialog(kind)
                if selected:
                    _register_external_file(selected)
                self._send_json(
                    {
                        "ok": True,
                        "cancelled": not bool(selected),
                        "path": selected,
                    }
                )
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        if path == "/api/inspect-video":
            video_path = str(body.get("video_path") or "").strip()
            silence_db = float(body.get("silence_threshold_db", -45.0))
            max_mib = float(body.get("max_size_mib", 45.0))
            if not video_path:
                self._send_json({"ok": False, "error": "请提供视频路径。"}, status=HTTPStatus.BAD_REQUEST)
                return
            _register_external_file(video_path)
            info = inspect_video(video_path, silence_threshold_db=silence_db, max_size_mib=max_mib)
            self._send_json(info)
            return

        if path == "/api/prepare-package":
            video_path = str(body.get("video_path") or "").strip()
            cover_source = str(body.get("cover_source") or "").strip() or None
            ts_raw = body.get("cover_timestamp_sec")
            cover_ts = float(ts_raw) if ts_raw not in (None, "") else None
            max_mib = float(body.get("max_size_mib", 45.0))
            silence_db = float(body.get("silence_threshold_db", -45.0))
            allow_silent = bool(body.get("allow_silent", False))

            if not video_path:
                self._send_json({"ok": False, "error": "请先选择待打包的本地视频。"}, status=HTTPStatus.BAD_REQUEST)
                return

            _register_external_file(video_path)
            if cover_source:
                _register_external_file(cover_source)
            bgm_file = str(body.get("bgm_file") or "").strip()
            if bgm_file:
                _register_external_file(bgm_file)

            try:
                _code, res = import_video_as_run(
                    video_path=video_path,
                    title=str(body.get("title") or ""),
                    caption_body=str(body.get("caption_body") or ""),
                    hashtags=body.get("hashtags"),
                    cover_source=cover_source,
                    cover_timestamp_sec=cover_ts,
                    overlay_style=str(body.get("overlay_style") or "none"),
                    overlay_title=str(body.get("overlay_title") or ""),
                    overlay_subtitle=str(body.get("overlay_subtitle") or ""),
                    bgm_preset=str(body.get("bgm_preset") or ""),
                    bgm_file=bgm_file,
                    bgm_volume=float(body.get("bgm_volume", 0.85)),
                    original_volume=float(body.get("original_volume", 0.0)),
                    account_nickname=str(body.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME),
                    visibility=str(body.get("visibility") or "public"),
                    schedule_at=str(body.get("schedule_at") or ""),
                    music_query=str(body.get("music_query") or ""),
                    music_start_sec=float(body.get("music_start_sec") or 0.0),
                    max_size_mib=max_mib,
                    silence_threshold_db=silence_db,
                    allow_silent=allow_silent,
                    approve=bool(body.get("approve", False)),
                )
                if res.get("ok"):
                    _register_entry_media(res.get("entry"))
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error_code": "PACKAGE_EXCEPTION", "error": str(exc)})
            return

        if path == "/api/runs/update":
            run_id = str(body.get("run_id") or "").strip()
            if not run_id:
                self._send_json({"ok": False, "error": "缺少 run_id。"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                res = update_run_metadata(
                    run_id=run_id,
                    title=body.get("title"),
                    caption_body=body.get("caption_body"),
                    hashtags=body.get("hashtags"),
                    visibility=body.get("visibility"),
                    account_nickname=body.get("account_nickname"),
                    schedule_at=body.get("schedule_at"),
                    is_ai_generated=body.get("is_ai_generated"),
                    bgm_search_query=body.get("bgm_search_query"),
                    bgm_start_sec=body.get("bgm_start_sec"),
                    review_status=body.get("review_status"),
                    review_note=body.get("review_note"),
                )
                _register_entry_media(res.get("entry"))
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/runs/reframe-cover":
            run_id = str(body.get("run_id") or "").strip()
            if not run_id:
                self._send_json({"ok": False, "error": "缺少 run_id。"}, status=HTTPStatus.BAD_REQUEST)
                return
            ts_raw = body.get("timestamp_sec")
            ts_val = float(ts_raw) if ts_raw not in (None, "") else None
            cover_src = str(body.get("cover_source") or "").strip() or None
            if cover_src:
                _register_external_file(cover_src)
            try:
                res = reframe_run_cover(
                    run_id=run_id,
                    timestamp_sec=ts_val,
                    cover_source=cover_src,
                    overlay_style=body.get("overlay_style"),
                    overlay_title=body.get("overlay_title"),
                    overlay_subtitle=body.get("overlay_subtitle"),
                )
                _register_entry_media(res.get("entry"))
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/runs/mix-bgm":
            run_id = str(body.get("run_id") or "").strip()
            if not run_id:
                self._send_json({"ok": False, "error": "缺少 run_id。"}, status=HTTPStatus.BAD_REQUEST)
                return
            bgm_file = str(body.get("bgm_file") or "").strip()
            if bgm_file:
                _register_external_file(bgm_file)
            try:
                res = mix_run_bgm(
                    run_id=run_id,
                    preset_id=str(body.get("preset_id") or ""),
                    bgm_file=bgm_file,
                    bgm_query=str(body.get("bgm_query") or ""),
                    bgm_volume=float(body.get("bgm_volume", 0.85)),
                    original_volume=float(body.get("original_volume", 0.0)),
                    fade_in_sec=float(body.get("fade_in_sec", 0.4)),
                    fade_out_sec=float(body.get("fade_out_sec", 1.2)),
                )
                _register_entry_media(res.get("entry"))
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/creator-auth/login":
            account = str(body.get("account") or DEFAULT_ACCOUNT_NICKNAME).strip() or DEFAULT_ACCOUNT_NICKNAME
            timeout_sec = int(body.get("timeout_sec") or 180)
            try:
                self._send_json(trigger_creator_login(expected_nickname=account, timeout_sec=timeout_sec))
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/runs/smart-bgm":
            run_id = str(body.get("run_id") or "").strip()
            query = str(body.get("query") or "").strip()
            if not run_id or not query:
                self._send_json({"ok": False, "error": "缺少 run_id 或歌曲关键词 query。"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                res = apply_smart_bgm_to_run(
                    run_id=run_id,
                    query=query,
                    start_sec=float(body["start_sec"]) if body.get("start_sec") is not None else None,
                    bgm_volume=float(body.get("bgm_volume", 1.0)),
                    original_volume=float(body.get("original_volume", 0.0)),
                    allow_online_fetch=bool(body.get("allow_online_fetch", True)),
                    headless=bool(body.get("headless", True)),
                )
                _register_entry_media(res.get("entry"))
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/runs/auto-publish":
            run_id = str(body.get("run_id") or "").strip()
            if not run_id:
                self._send_json({"ok": False, "error": "缺少 run_id。"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                res = auto_publish_run(
                    run_id=run_id,
                    visibility=body.get("visibility"),
                    bgm_query=body.get("bgm_query"),
                    headless=bool(body.get("headless", False)),
                    cleanup_previous_private_same_title=bool(body.get("cleanup_old_private", False)),
                    require_approved=bool(body.get("require_approved", False)),
                    cdp_url=body.get("cdp_url"),
                    force_republish=bool(body.get("force_republish", False)),
                    run_quality_audit=bool(body.get("run_quality_audit", False)),
                )
                _register_entry_media(res.get("entry"))
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/runs/verify-publish":
            run_id = str(body.get("run_id") or "").strip()
            if not run_id:
                self._send_json({"ok": False, "error": "缺少 run_id。"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                res = verify_published_run(
                    run_id=run_id,
                    cleanup_previous_private_same_title=bool(body.get("cleanup_old_private", False)),
                    cdp_url=body.get("cdp_url"),
                )
                _register_entry_media(res.get("entry"))
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/runs/audit":
            run_id = str(body.get("run_id") or "").strip()
            if not run_id:
                self._send_json({"ok": False, "error": "缺少 run_id。"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                res = audit_run_quality(
                    run_id=run_id,
                    generate_artifacts=bool(body.get("generate_artifacts", True)),
                )
                if res.get("contact_sheet_path"):
                    _register_external_file(res["contact_sheet_path"])
                if res.get("audio_preview_path"):
                    _register_external_file(res["audio_preview_path"])
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/creator/work-action":
            try:
                res = execute_creator_work_action(
                    action=str(body.get("action") or ""),
                    title_keyword=str(body.get("title_keyword") or ""),
                    target_visibility=str(body.get("visibility") or "public"),
                    time_hint=str(body.get("time_hint") or ""),
                    keep_newest=int(body.get("keep_newest") if body.get("keep_newest") is not None else 1),
                    allow_delete_public=bool(body.get("allow_delete_public", False)),
                    account_nickname=str(body.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME),
                    cdp_url=body.get("cdp_url"),
                )
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/queue/run":
            try:
                res = run_unattended_queue(
                    max_items=int(body.get("max_items") or 5),
                    dry_run=bool(body.get("dry_run", False)),
                    visibility=body.get("visibility"),
                    cleanup_old_private=bool(body.get("cleanup_old_private", False)),
                    require_approved=bool(body.get("require_approved", True)),
                    run_audit=bool(body.get("run_audit", True)),
                    cdp_url=body.get("cdp_url"),
                    headless=bool(body.get("headless", False)),
                )
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/vibe-cinema":
            song_title = str(body.get("song_title") or "").strip()
            if not song_title:
                self._send_json({"ok": False, "error": "缺少 song_title 歌曲名称。"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                res = create_vibe_cinema_mv_run(
                    song_title=song_title,
                    artist=str(body.get("artist") or ""),
                    audio_path=str(body.get("audio_path") or ""),
                    envelope_path=str(body.get("envelope_path") or ""),
                    engine=body.get("engine"),
                    palette=body.get("palette"),
                    mood_hint=str(body.get("mood_hint") or ""),
                    duration_sec=float(body["duration_sec"]) if body.get("duration_sec") else None,
                    lyrics=body.get("lyrics"),
                    import_as_run=bool(body.get("import_as_run", True)),
                    title=str(body.get("title") or ""),
                    caption_body=str(body.get("caption_body") or ""),
                    hashtags=body.get("hashtags"),
                    overlay_style=str(body.get("cover_style") or "none"),
                    overlay_title=str(body.get("cover_title") or ""),
                    overlay_subtitle=str(body.get("cover_subtitle") or ""),
                    visibility=str(body.get("visibility") or "public"),
                    account_nickname=str(body.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME),
                    music_query=str(body.get("music_query") or ""),
                    director_style=body.get("director_style"),
                    artisan_restraint=bool(body.get("artisan_restraint", True)),
                    world=body.get("world"),
                    narrative_arc=body.get("narrative_arc"),
                    custom_scene_js=str(body.get("custom_scene_js") or ""),
                    bayer_dither=float(body["bayer_dither"]) if body.get("bayer_dither") is not None else 0.24,
                    enable_multishot=bool(body.get("enable_multishot", True)),
                    aspect_ratio=str(body.get("aspect_ratio") or "16:9"),
                )
                _register_entry_media(res.get("entry"))
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/director-score":
            try:
                res = plan_director_score(
                    song_title=str(body.get("song_title") or ""),
                    artist=str(body.get("artist") or ""),
                    mood_hint=str(body.get("mood_hint") or ""),
                    lyrics=body.get("lyrics"),
                    duration_sec=float(body.get("duration_sec") or 60.0),
                    audio_path=str(body.get("audio_path") or ""),
                    preferred_world=body.get("world") or body.get("preferred_world"),
                    preferred_arc=body.get("narrative_arc") or body.get("preferred_arc"),
                    preferred_director=body.get("director_style"),
                    bayer_dither=float(body["bayer_dither"]) if body.get("bayer_dither") is not None else 0.24,
                    save_portfolio=bool(body.get("save_portfolio", False)),
                )
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/export-platforms":
            rid = str(body.get("run_id") or "").strip()
            if not rid:
                self._send_json({"ok": False, "error": "缺少 run_id 参数。"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                plats = body.get("platforms")
                if isinstance(plats, str):
                    plats = [p.strip() for p in plats.split(",") if p.strip()]
                res = export_run_multi_platform(run_id=rid, platforms=plats)
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/song-bible":
            try:
                res = plan_song_creative_bible(
                    song_title=str(body.get("song_title") or ""),
                    artist=str(body.get("artist") or ""),
                    mood_hint=str(body.get("mood_hint") or ""),
                    lyrics=body.get("lyrics"),
                    duration_sec=float(body.get("duration_sec") or 60.0),
                    audio_path=str(body.get("audio_path") or ""),
                    preferred_world=body.get("world") or body.get("preferred_world"),
                    preferred_arc=body.get("narrative_arc") or body.get("preferred_arc"),
                    preferred_director=body.get("director_style"),
                )
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/runs/humanize-copy":
            run_id = str(body.get("run_id") or "").strip()
            if not run_id:
                self._send_json({"ok": False, "error": "缺少 run_id。"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                res = humanize_run_copy(
                    run_id=run_id,
                    persona=str(body.get("persona") or "auto"),
                    clean_cover_overlay=bool(body.get("clean_cover_overlay", True)),
                )
                _register_entry_media(res.get("entry"))
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/humanize-copy":
            try:
                res = humanize_douyin_copy(
                    mode=str(body.get("mode") or "audit"),
                    title=str(body.get("title") or ""),
                    caption_body=str(body.get("caption_body") or ""),
                    hashtags=body.get("hashtags"),
                    cover_title=str(body.get("cover_title") or ""),
                    cover_subtitle=str(body.get("cover_subtitle") or ""),
                    song_title=str(body.get("song_title") or ""),
                    artist=str(body.get("artist") or ""),
                    mood_hint=str(body.get("mood_hint") or ""),
                    theme=str(body.get("theme") or "snow_pavilion"),
                    persona=str(body.get("persona") or "auto"),
                )
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/director-plan":
            try:
                res = plan_director_cut(
                    song_title=str(body.get("song_title") or ""),
                    artist=str(body.get("artist") or ""),
                    mood_hint=str(body.get("mood_hint") or ""),
                    director_style=str(body.get("director_style") or "auto"),
                    duration_sec=float(body.get("duration_sec") or 60.0),
                    scene_count=int(body.get("scene_count") or 8),
                    audio_path=str(body.get("audio_path") or ""),
                )
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/runs/export-jianying-draft":
            run_id = str(body.get("run_id") or "").strip()
            if not run_id:
                self._send_json({"ok": False, "error": "缺少 run_id。"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                res = export_run_to_jianying_draft(
                    run_id=run_id,
                    draft_name=str(body.get("draft_name") or ""),
                    draft_root=str(body.get("draft_root") or ""),
                    launch_jianying=bool(body.get("launch_jianying", False)),
                )
                _register_entry_media(res.get("entry"))
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/fast-edit":
            spec = body.get("spec")
            if not isinstance(spec, dict):
                self._send_json({"ok": False, "error": "请提供合法的 spec 对象。"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                res = run_fast_edit_and_import(
                    spec=spec,
                    output_mp4=str(body.get("output_mp4") or ""),
                    import_as_run=bool(body.get("import_as_run", True)),
                    title=str(body.get("title") or ""),
                    caption_body=str(body.get("caption_body") or ""),
                    hashtags=body.get("hashtags"),
                    overlay_style=str(body.get("overlay_style") or "none"),
                    overlay_title=str(body.get("overlay_title") or ""),
                    overlay_subtitle=str(body.get("overlay_subtitle") or ""),
                    visibility=str(body.get("visibility") or "public"),
                    account_nickname=str(body.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME),
                )
                _register_entry_media(res.get("entry"))
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/generate-demo":
            try:
                res = _generate_demo_run()
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        if path == "/api/runs/delete":
            run_id = str(body.get("run_id") or "").strip()
            if not run_id or "/" in run_id or "\\" in run_id or ".." in run_id or run_id.startswith("_"):
                self._send_json({"ok": False, "error": "非法的 run_id。"}, status=HTTPStatus.BAD_REQUEST)
                return
            target = (RUNS_DIR / run_id).resolve()
            if not _is_relative_to_root(target, RUNS_DIR) or not target.is_dir():
                self._send_json({"ok": False, "error": "指定的运行目录不存在。"}, status=HTTPStatus.NOT_FOUND)
                return
            shutil.rmtree(target, ignore_errors=True)
            evict_run_cache(target)
            self._send_json({"ok": True, "deleted": run_id})
            return

        if path == "/api/run-self-tests":
            try:
                started = time.monotonic()
                proc = subprocess.run(
                    [PYTHON_EXE, TEST_PIPELINE_PY],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=120,
                )
                elapsed = round(time.monotonic() - started, 2)
                self._send_json(
                    {
                        "ok": proc.returncode == 0,
                        "exit_code": proc.returncode,
                        "elapsed_sec": elapsed,
                        "output": ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip(),
                    }
                )
            except Exception as exc:
                self._send_json({"ok": False, "exit_code": -1, "output": str(exc)})
            return

        if path == "/api/open-explorer":
            target_str = str(body.get("path") or str(PROJECT_ROOT)).strip()
            allowed, resolved = _is_allowed_explorer_path(target_str)
            if not allowed or resolved is None:
                self._send_json({"ok": False, "error": "拒绝打开非工作流授权路径。"}, status=HTTPStatus.FORBIDDEN)
                return
            if resolved.is_file():
                subprocess.Popen(["explorer.exe", f"/select,{str(resolved)}"])
            else:
                subprocess.Popen(["explorer.exe", str(resolved)])
            self._send_json({"ok": True, "opened": str(resolved)})
            return

        if path in ("/api/create-desktop-shortcut", "/api/create-shortcut"):
            self._send_json(_create_desktop_shortcut())
            return

        self._send_json({"ok": False, "error": f"未知接口：{path}"}, status=HTTPStatus.NOT_FOUND)


def _start_lifecycle_watchdog(httpd: ThreadingHTTPServer, no_autoshutdown: bool) -> None:
    if no_autoshutdown:
        return

    def _watch() -> None:
        while True:
            time.sleep(0.5)
            now = time.monotonic()
            should_stop = False
            with _STATE_LOCK:
                clients = HEARTBEAT_STATE.setdefault("active_clients", {})
                expired = [cid for cid, seen_at in list(clients.items()) if (now - seen_at) >= IDLE_CLIENT_TIMEOUT_SEC]
                for cid in expired:
                    clients.pop(cid, None)

                req_at = HEARTBEAT_STATE.get("shutdown_requested_at")
                connected = HEARTBEAT_STATE.get("client_connected_once")
                all_left_at = HEARTBEAT_STATE.get("all_clients_left_at")
                last_hb = HEARTBEAT_STATE.get("last_heartbeat", now)

                if req_at is not None and (now - req_at) >= 1.5:
                    should_stop = True
                elif all_left_at is not None and len(clients) == 0 and (now - all_left_at) >= ALL_LEFT_GRACE_SEC:
                    should_stop = True
                elif connected and len(clients) == 0 and all_left_at is None and (now - last_hb) >= IDLE_CLIENT_TIMEOUT_SEC:
                    should_stop = True
            if should_stop:
                httpd.shutdown()
                return

    t = threading.Thread(target=_watch, daemon=True)
    t.start()


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="抖音 AI 自动创作与发布桌面工作台 v2.0 本地服务。")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址（仅建议 127.0.0.1）")
    parser.add_argument("--port", type=int, default=0, help="监听端口，0 表示自动分配空闲端口")
    parser.add_argument("--state-file", default="", help="服务就绪后写入端口与 PID 的状态文件路径")
    parser.add_argument(
        "--no-autoshutdown",
        action="store_true",
        help="禁用无心跳自动退出（测试或调试时使用）",
    )
    args = parser.parse_args()

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    httpd = ThreadingHTTPServer((args.host, args.port), InspectorRequestHandler)
    actual_port = httpd.server_port
    state_path = Path(args.state_file).resolve() if args.state_file else None

    if state_path:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = state_path.with_suffix(".tmp")
        state_payload = {
            "host": args.host,
            "port": actual_port,
            "pid": os.getpid(),
            "version": "5.0",
            "url": f"http://{args.host}:{actual_port}/",
            "started_at": datetime.datetime.now().isoformat(),
        }
        tmp_path.write_text(json.dumps(state_payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp_path.replace(state_path)

    print(
        json.dumps(
            {
                "ok": True,
                "version": "5.0",
                "url": f"http://{args.host}:{actual_port}/",
                "port": actual_port,
                "pid": os.getpid(),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )

    _start_lifecycle_watchdog(httpd, no_autoshutdown=args.no_autoshutdown)
    try:
        httpd.serve_forever(poll_interval=0.4)
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        if state_path and state_path.is_file():
            try:
                cur = json.loads(state_path.read_text(encoding="utf-8"))
                if cur.get("pid") == os.getpid():
                    state_path.unlink(missing_ok=True)
            except Exception:
                pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
