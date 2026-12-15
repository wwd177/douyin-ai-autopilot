#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
抖音 AI 创作者工作台原生 MCP Server（douyin-autopilot）。

将整个抖音工作流（查队列/用户批注、秒级多分镜与视觉卡直出、导入视频、在线改稿审批、
抓帧压印爆款花字双封面、0.5s 免版权立体声混音、0.08s 剪映多轨草稿直写、
发布前硬门禁核验+沙箱原子暂存+自动生成 browser 子代理指令、回写发布状态、唤醒桌面窗口）
封装为 12 个强类型、零 PowerShell 转义负担的 Antigravity 原生 MCP 工具。
"""

import importlib
import json
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

SERVER_NAME = "douyin-autopilot"
SERVER_VERSION = "5.0.0"
MAX_CONTENT_LENGTH_BYTES = 16 * 1024 * 1024

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import studio_ops  # noqa: E402
from runtime_env import DEFAULT_ACCOUNT_NICKNAME  # noqa: E402

_HOT_MODULES = (
    "inspect_media",
    "bgm_mixer",
    "cover_designer",
    "prepare_publish_package",
    "quality_audit",
    "smart_bgm",
    "douyin_publisher",
    "director_craft",
    "music_structure_analyzer",
    "director_score_engine",
    "song_director_bible",
    "humanizer_craft",
    "analytics_feedback",
    "multi_platform_export",
    "fast_edit_cli",
    "vibe_cinema_studio",
    "studio_ops",
)
_HOT_RELOAD_LOCK = threading.Lock()
_MODULE_MTIMES: Dict[str, int] = {}


def _snapshot_module_mtimes() -> Dict[str, int]:
    snap: Dict[str, int] = {}
    for mod_name in _HOT_MODULES:
        fp = SCRIPT_DIR / f"{mod_name}.py"
        try:
            snap[mod_name] = fp.stat().st_mtime_ns if fp.is_file() else 0
        except OSError:
            snap[mod_name] = 0
    return snap


_MODULE_MTIMES = _snapshot_module_mtimes()


def _get_fresh_ops() -> Any:
    """按文件 mtime 自动热重载发生变更的底层业务模块，彻底消除常驻 MCP 缓存旧代码的陷阱。"""
    global studio_ops, _MODULE_MTIMES
    with _HOT_RELOAD_LOCK:
        cur = _snapshot_module_mtimes()
        changed = [m for m in _HOT_MODULES if cur.get(m, 0) != _MODULE_MTIMES.get(m, 0)]
        if changed:
            for mod_name in _HOT_MODULES:
                if mod_name in sys.modules:
                    try:
                        importlib.reload(sys.modules[mod_name])
                    except Exception as exc:
                        log_err(f"热重载模块 {mod_name} 失败：{exc}")
            studio_ops = sys.modules.get("studio_ops") or importlib.import_module("studio_ops")
            _MODULE_MTIMES = cur
            log_err(f"已自动热重载更新模块：{', '.join(changed)}")
        return studio_ops


def log_err(msg: str) -> None:
    try:
        sys.stderr.write(f"[{SERVER_NAME}] {msg}\n")
        sys.stderr.flush()
    except Exception:
        pass


class StdioTransport:
    """自适应 NDJSON 与 Content-Length 两种 MCP stdio 帧格式。"""

    def __init__(self) -> None:
        self.stdin = sys.stdin.buffer
        self.stdout = sys.stdout.buffer
        self.write_lock = threading.Lock()
        self.use_content_length = False
        self.broken = False

    def _read_exact(self, n: int) -> Optional[bytes]:
        chunks: List[bytes] = []
        remaining = n
        while remaining > 0:
            chunk = self.stdin.read(remaining)
            if not chunk:
                return None
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def read_message(self) -> Optional[Dict[str, Any]]:
        while True:
            line = self.stdin.readline()
            if not line:
                return None
            stripped = line.strip()
            if not stripped:
                continue

            lower = stripped.lower()
            if lower.startswith(b"content-length:") or (b":" in stripped and not stripped.startswith(b"{")):
                self.use_content_length = True
                headers: Dict[str, str] = {}
                cur_line = stripped
                while True:
                    if b":" in cur_line:
                        k, v = cur_line.split(b":", 1)
                        headers[k.decode("ascii", errors="ignore").strip().lower()] = v.decode(
                            "ascii", errors="ignore"
                        ).strip()
                    nxt = self.stdin.readline()
                    if not nxt:
                        return None
                    if nxt in (b"\r\n", b"\n"):
                        break
                    cur_line = nxt.strip()

                cl_raw = headers.get("content-length")
                if not cl_raw:
                    raise ValueError("缺少 Content-Length 头")
                length = int(cl_raw)
                if length <= 0 or length > MAX_CONTENT_LENGTH_BYTES:
                    raise ValueError(f"Content-Length 超出范围：{length}")
                body = self._read_exact(length)
                if body is None:
                    return None
                parsed = json.loads(body.decode("utf-8"))
                if not isinstance(parsed, dict):
                    raise ValueError("JSON-RPC 消息体必须为 JSON Object")
                return parsed

            parsed = json.loads(stripped.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError("JSON-RPC 消息体必须为 JSON Object")
            return parsed

    def write_message(self, payload: Dict[str, Any]) -> None:
        if self.broken:
            return
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        try:
            with self.write_lock:
                if self.use_content_length:
                    header = f"Content-Length: {len(data)}\r\n\r\n".encode("ascii")
                    self.stdout.write(header + data)
                else:
                    self.stdout.write(data + b"\n")
                self.stdout.flush()
        except (BrokenPipeError, OSError, ValueError):
            self.broken = True


def build_tools_schema() -> List[Dict[str, Any]]:
    return [
        {
            "name": "dy_studio_status",
            "description": "一键感知抖音 AI 工作台全局态势：10 项链路健康、桌面窗口在线状态、审批队列计数、最近 8 条批次摘要（含用户在桌面端写的返工批注 review_note）及内置曲风/花字样式列表。",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "dy_queue_list",
            "description": "按审批状态列出抖音工作台队列中的所有作品批次（包含标题、音量、6 项硬门禁状态与用户批注 review_note）。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "filter": {
                        "type": "string",
                        "enum": ["all", "pending", "pending_review", "approved", "needs_revision", "published", "blocked"],
                        "description": "筛选条件，默认 all",
                    }
                },
            },
        },
        {
            "name": "dy_queue_show",
            "description": "查看指定批次 run_id 的完整详情、音画参数、双封面尺寸、花字配置、风险词雷达预警与用户批注。",
            "inputSchema": {
                "type": "object",
                "properties": {"run_id": {"type": "string", "description": "批次 run_id"}},
                "required": ["run_id"],
            },
        },
        {
            "name": "dy_fast_create_video",
            "description": "零 GUI 极速创作：2~4 秒将多分镜（支持本地图片/视频路径，或在无外部素材时直接传 card_title/card_body 自动绘制 1080p 视觉分镜卡）+ 动态运镜 + xfade 转场 + 中文 ASS 花字字幕 + 免版权/本地 BGM 渲染成有声成片，并自动打包带花字双封面入队桌面工作台！",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "抖音作品标题（≤30 字）"},
                    "caption_body": {"type": "string", "description": "作品简介正文（严禁重复完整标题）"},
                    "hashtags": {"description": "3~5 个话题标签（数组或空格分隔字符串，无需 #）"},
                    "scenes": {
                        "type": "array",
                        "description": "分镜列表：每项可提供本地图片/视频 path，或留空 path 并提供 card_title/card_body 自动绘图",
                        "items": {
                            "type": "object",
                            "properties": {
                                "path": {"type": "string", "description": "可选本地图片或视频绝对路径；留空自动绘制视觉卡"},
                                "card_title": {"type": "string", "description": "无素材时视觉分镜卡主标题"},
                                "card_body": {"type": "string", "description": "无素材时视觉分镜卡副文案"},
                                "card_theme": {"type": "string", "enum": ["cyber", "gold", "cinema", "warm"]},
                                "duration_sec": {"type": "number", "description": "该分镜时长（秒），默认 2.5"},
                                "start_sec": {"type": "number", "description": "视频片段起始秒"},
                                "motion": {
                                    "type": "string",
                                    "enum": [
                                        "breathing_dolly", "dolly_zoom", "whip_pan_right", "whip_pan_left",
                                        "crane_up", "crane_down", "crash_zoom", "arc_drift",
                                        "zoom_in", "zoom_out", "pan_right", "pan_left", "static",
                                    ],
                                    "description": "v6.1 13 种非线性电影大师运镜",
                                },
                                "transition_out": {
                                    "type": "string",
                                    "enum": [
                                        "none", "fade", "dissolve", "fadeblack", "fadewhite",
                                        "whip_left", "whip_right", "smoothleft", "smoothright",
                                        "diagtl", "radial", "zoomin", "circleopen", "pixelize", "wipeleft",
                                    ],
                                    "description": "v6.1 可选：逐切点异构电影转场",
                                },
                                "transition_sec": {"type": "number", "description": "可选：本切点转场时长（秒）"},
                                "subtitle": {"type": "string", "description": "烧录在该分镜底部的中文花字台词"},
                            },
                        },
                    },
                    "width": {"type": "integer", "description": "视频宽度，默认 1920（16:9 横屏）"},
                    "height": {"type": "integer", "description": "视频高度，默认 1080（16:9 横屏）"},
                    "director_style": {
                        "type": "string",
                        "enum": ["", "auto", "shinkai_makoto", "wong_kar_wai", "nolan_imax", "hitchcock_vertigo", "kurosawa_epic", "wes_anderson"],
                        "description": "v6.1 一键套用 6 大电影大师导演风格（自动分配非线性运镜、逐切点转场、胶片调色与宽银幕呼吸）",
                    },
                    "color_grade": {
                        "type": "string",
                        "enum": ["none", "shinkai", "wong", "nolan", "hitchcock", "kurosawa", "wes"],
                        "description": "v6.1 广播级电影色彩分级 LUT",
                    },
                    "letterbox": {"type": "boolean", "description": "v6.1 是否启用 2.39:1 电影宽银幕黑边"},
                    "audio_ducking": {"type": "boolean", "description": "v6.1 开启后当人声与 BGM 共存时自动触发 sidechaincompress 人声闪避"},
                    "transition": {
                        "type": "string",
                        "enum": [
                            "fade", "dissolve", "fadeblack", "fadewhite",
                            "whip_left", "whip_right", "smoothleft", "smoothright",
                            "diagtl", "radial", "zoomin", "circleopen", "pixelize", "wipeleft", "none",
                        ],
                    },
                    "subtitle_style": {"type": "string", "enum": ["minimal", "cyber", "gold", "cinema", "warm"]},
                    "artisan_restraint": {"type": "boolean", "description": "v6.4 默认 true：启用独立电影无框留白字幕与首幕呼吸空镜"},
                    "bgm_preset": {"type": "string", "enum": ["", "cyber_neon", "healing_piano", "upbeat_tech", "epic_cinematic"]},
                    "bgm_file": {"type": "string", "description": "可选本地音频文件绝对路径"},
                    "smart_bgm_query": {"type": "string", "description": "v4.0 可选：直接按歌名抓抖音原唱并裁高潮混入（如：浪人琵琶 胡66）"},
                    "beat_sync": {"type": "boolean", "description": "v4.0 可选：开启后自动提取原曲 BPM 与鼓点并将分镜切点对齐至音乐强拍"},
                    "cover_style": {"type": "string", "enum": ["none", "cyber", "gold", "cinema", "warm"]},
                    "cover_title": {"type": "string", "description": "封面大字主标题"},
                    "cover_subtitle": {"type": "string", "description": "封面顶部胶囊副标题"},
                    "visibility": {"type": "string", "enum": ["public", "private", "friends"]},
                    "account_nickname": {"type": "string", "description": "目标账号昵称（默认读取 DOUYIN_ACCOUNT_NICKNAME）"},
                },
                "required": ["scenes"],
            },
        },
        {
            "name": "dy_import_video",
            "description": "将已有本地视频（可选一键混入免版权 BGM 并生成爆款花字 4:3/3:4 双封面）打包入队桌面工作台，桌面端实时自动同步可见。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "video_path": {"type": "string", "description": "本地视频绝对路径"},
                    "title": {"type": "string"},
                    "caption_body": {"type": "string"},
                    "hashtags": {"description": "话题标签（数组或空格分隔字符串）"},
                    "bgm_preset": {"type": "string", "enum": ["", "cyber_neon", "healing_piano", "upbeat_tech", "epic_cinematic"]},
                    "bgm_file": {"type": "string"},
                    "cover_style": {"type": "string", "enum": ["none", "cyber", "gold", "cinema", "warm"]},
                    "cover_title": {"type": "string"},
                    "cover_subtitle": {"type": "string"},
                    "cover_timestamp_sec": {"type": "number"},
                    "visibility": {"type": "string", "enum": ["public", "private", "friends"]},
                    "schedule_at": {"type": "string", "description": "可选定时发布时间 YYYY-MM-DD HH:MM"},
                    "approve": {"type": "boolean", "description": "是否直接标记为已批准待发"},
                    "allow_silent": {"type": "boolean"},
                },
                "required": ["video_path"],
            },
        },
        {
            "name": "dy_edit_run",
            "description": "修改指定批次的标题、简介、话题标签、可见性、定时时间、AI 声明、审批状态（pending_review/approved/needs_revision）与审片批注，修改后桌面工作台自动无感热刷新。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string"},
                    "title": {"type": "string"},
                    "caption_body": {"type": "string"},
                    "hashtags": {"description": "标签数组或字符串"},
                    "visibility": {"type": "string", "enum": ["public", "private", "friends", "公开", "仅自己可见", "好友可见"]},
                    "account_nickname": {"type": "string"},
                    "schedule_at": {"type": "string"},
                    "is_ai_generated": {"type": "boolean"},
                    "bgm_search_query": {"type": "string"},
                    "review_status": {"type": "string", "enum": ["pending_review", "approved", "needs_revision", "published", "blocked"]},
                    "review_note": {"type": "string"},
                },
                "required": ["run_id"],
            },
        },
        {
            "name": "dy_reframe_cover",
            "description": "按指定播放秒数或新底图重截并压印爆款花字双封面（4:3 横封面与 3:4 竖封面各自防裁切排版），桌面工作台实时刷新预览。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string"},
                    "timestamp_sec": {"type": "number", "description": "可选视频抽帧秒数"},
                    "cover_source": {"type": "string", "description": "可选自定义封面底图路径"},
                    "overlay_style": {"type": "string", "enum": ["none", "cyber", "gold", "cinema", "warm"]},
                    "overlay_title": {"type": "string"},
                    "overlay_subtitle": {"type": "string"},
                },
                "required": ["run_id"],
            },
        },
        {
            "name": "dy_mix_bgm",
            "description": "0.5 秒为指定批次混入 4 首内置免版权立体声曲风或本地 MP3/WAV 音频并刷新打包成片，无需打开剪映 GUI。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string"},
                    "preset_id": {"type": "string", "enum": ["", "cyber_neon", "healing_piano", "upbeat_tech", "epic_cinematic"]},
                    "bgm_file": {"type": "string", "description": "可选本地音频绝对路径"},
                    "bgm_query": {"type": "string", "description": "v3.0 可选热歌关键词（自动搜曲库+DSP副歌高潮剪辑混入）"},
                    "bgm_volume": {"type": "number", "description": "BGM 音量（默认 0.85）"},
                    "original_volume": {"type": "number", "description": "保留原声比例（默认 0.0）"},
                    "fade_in_sec": {"type": "number"},
                    "fade_out_sec": {"type": "number"},
                },
                "required": ["run_id"],
            },
        },
        {
            "name": "dy_to_jianying_draft",
            "description": "0.08 秒将指定批次直接写入本机剪映 11.x 草稿箱（含视频轨与台词字幕轨），无需任何鼠标操作。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string"},
                    "draft_name": {"type": "string"},
                    "draft_root": {"type": "string", "description": "可选覆盖剪映草稿根目录"},
                    "launch_jianying": {"type": "boolean", "description": "是否同时启动剪映客户端"},
                },
                "required": ["run_id"],
            },
        },
        {
            "name": "dy_stage_for_publish",
            "description": "发抖音前必调黄金门禁工具：核验 6 项硬门禁与审批锁（若被标为 needs_revision 立即阻断），将三份纯 ASCII 文件原子暂存至 <artifact_dir>/browser_sandbox/uploads/，并直接返回开箱即用的 browser_subagent_prompt！",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string"},
                    "artifact_dir": {"type": "string", "description": "当前会话的 Artifact Directory Path"},
                    "require_approved": {"type": "boolean", "description": "是否强制要求已在桌面台点批准（默认 false）"},
                },
                "required": ["run_id", "artifact_dir"],
            },
        },
        {
            "name": "dy_record_publish",
            "description": "抖音发布完成后回写结果（published / blocked / failed）与后台截图路径至批次台账，桌面工作台实时同步状态。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string"},
                    "status": {"type": "string", "enum": ["published", "blocked", "failed"]},
                    "account_verified": {"type": "string"},
                    "manage_screenshot_path": {"type": "string"},
                    "open_cli_verified": {"type": "boolean"},
                    "reason": {"type": "string"},
                    "summary": {"type": "string"},
                },
                "required": ["run_id", "status"],
            },
        },
        {
            "name": "dy_open_workbench",
            "description": "非阻塞拉起或聚焦桌面工作台 DouyinAutopilotInspector.exe 并自动选中指定批次 run_id。",
            "inputSchema": {
                "type": "object",
                "properties": {"run_id": {"type": "string", "description": "可选定位批次 run_id"}},
            },
        },
        {
            "name": "dy_auth_status",
            "description": "v3.0 秒查专属持久化创作者浏览器是否已绑定抖音账号登录态及当前昵称。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "account_nickname": {"type": "string", "description": "期望核验昵称（默认读取 DOUYIN_ACCOUNT_NICKNAME）"}
                },
            },
        },
        {
            "name": "dy_auth_login",
            "description": "v3.0 弹出专属创作者扫码窗口绑定一次抖音账号（绝不触碰个人浏览器目录，绑定后永久免上传确认弹窗直发）。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "account_nickname": {"type": "string", "description": "期望核验昵称（默认读取 DOUYIN_ACCOUNT_NICKNAME）"},
                    "timeout_sec": {"type": "integer", "description": "等待扫码超时秒数，默认 180"},
                },
            },
        },
        {
            "name": "dy_smart_bgm",
            "description": "v3.0 全自动热歌配乐引擎：检索本地缓存或抖音创作者同源曲库抓原曲 -> 纯 DSP 自动定位副歌高潮 -> -14 LUFS 母带裁切并混入指定批次（同时写入底部官方同名音乐卡关键词）。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string"},
                    "query": {"type": "string", "description": "歌名与歌手，例如：浪人琵琶 胡66"},
                    "start_sec": {"type": "number", "description": "可选手动起切秒数，留空自动 DSP 寻优副歌高潮"},
                    "bgm_volume": {"type": "number"},
                    "original_volume": {"type": "number"},
                    "allow_online_fetch": {"type": "boolean"},
                },
                "required": ["run_id", "query"],
            },
        },
        {
            "name": "dy_auto_publish",
            "description": "v4.0 端到端无人值守一键直发抖音：按需自动补齐智能热歌 -> SHA-256 幂等防重发校验 -> 可选全维成片质检 -> 零弹窗直传视频、双封面、音乐卡、文案蓝标与 AI 声明、二次强制断言可见性并自愈验收！",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string"},
                    "visibility": {"type": "string", "enum": ["public", "private", "friends", "公开", "仅自己可见", "好友可见"]},
                    "bgm_query": {"type": "string", "description": "可选：发布前自动搜歌并截取副歌高潮混入"},
                    "headless": {"type": "boolean", "description": "是否无头运行（默认 false 以便自动接入可见桌面 Chrome）"},
                    "cleanup_old_private": {"type": "boolean", "description": "私密发布成功后是否自动清理排在后面的同名旧私密测试稿"},
                    "require_approved": {"type": "boolean"},
                    "cdp_url": {"type": "string", "description": "可选：接管已启动的桌面可见 Chrome CDP 地址（如 http://127.0.0.1:9333）"},
                    "force_republish": {"type": "boolean", "description": "强制忽略同 SHA-256 成片幂等防重发护栏"},
                    "run_quality_audit": {"type": "boolean", "description": "发布前是否强制执行黑屏/冻帧/音乐性全维质检"},
                },
                "required": ["run_id"],
            },
        },
        {
            "name": "dy_verify_publish",
            "description": "v4.0 验证后一键收尾核验：用户亲自通过抖音短信/扫码安全验证后调用，自愈等待内容管理页加载完成、核验新作首位、按需安全清理旧私密测试稿并回写台账。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string"},
                    "cleanup_old_private": {"type": "boolean"},
                    "cdp_url": {"type": "string"},
                },
                "required": ["run_id"],
            },
        },
        {
            "name": "dy_audit_run",
            "description": "v4.0 成片全维自主质检官：3 秒自动检测黑屏段、冻帧卡死、真音乐谐波、响度与削波、封面对比度，并自动生成 5 幕+双封面一图流接触表（qa_contact_sheet.jpg）与轻量试听音频（qa_audio_preview.mp3）。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string"},
                    "generate_artifacts": {"type": "boolean", "description": "是否生成一图流接触表和轻量试听 MP3（默认 true）"},
                },
                "required": ["run_id"],
            },
        },
        {
            "name": "dy_creator_works",
            "description": "v4.0 线上作品全维雷达：2~4 秒直采抖音创作者中心内容管理页全部作品（含私密作品、精确发布时间、时长、播放/点赞/评论/分享/收藏/完播率/2秒跳出率/吸粉量）。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "description": "拉取条数，默认 20"},
                    "account_nickname": {"type": "string", "description": "期望核验账号昵称（默认读取 DOUYIN_ACCOUNT_NICKNAME）"},
                    "cdp_url": {"type": "string"},
                },
            },
        },
        {
            "name": "dy_creator_work_action",
            "description": "v4.0 线上作品确定性闭环管家：支持私密转公开 / 公开转私密（set_visibility），或安全清理旧私密测试稿（delete，内置 allow_delete_public=false 公开作品防误删硬锁与 keep_newest 保护），全过程写入审计日志。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["set_visibility", "delete"]},
                    "title_keyword": {"type": "string", "description": "作品标题匹配关键词（至少 2 字）"},
                    "visibility": {"type": "string", "enum": ["public", "private", "friends", "公开", "仅自己可见", "好友可见"]},
                    "time_hint": {"type": "string", "description": "可选精确时间匹配（如 2026年12月08日 18:50）"},
                    "keep_newest": {"type": "integer", "description": "批量清理旧稿时保留最新的前 N 条不删（默认 1）"},
                    "allow_delete_public": {"type": "boolean", "description": "默认 false 硬锁禁止删除任何公开作品"},
                    "account_nickname": {"type": "string"},
                    "cdp_url": {"type": "string"},
                },
                "required": ["action", "title_keyword"],
            },
        },
        {
            "name": "dy_run_queue",
            "description": "v4.0 无人值守批量队列调度器：自动扫描待发批次，逐条补齐热歌、执行全维质检、SHA-256 防重发校验与无人直发（遇网络抖动退避重试，遇安全验证优雅暂停不连环触发风控）。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "max_items": {"type": "integer", "description": "单次最多推进条数，默认 5"},
                    "dry_run": {"type": "boolean", "description": "是否仅预演质检不实际发布"},
                    "visibility": {"type": "string", "enum": ["public", "private", "friends", "公开", "仅自己可见", "好友可见"]},
                    "cleanup_old_private": {"type": "boolean"},
                    "require_approved": {"type": "boolean", "description": "默认 true 仅执行已批准批次"},
                    "run_audit": {"type": "boolean", "description": "默认 true 发布前自动全维质检"},
                    "cdp_url": {"type": "string"},
                    "headless": {"type": "boolean"},
                },
            },
        },
        {
            "name": "dy_doctor",
            "description": "v5.0 全栈环境与无人值守健康体检：全面核查 Python/FFmpeg/Playwright/Three.js WebGL2/剪映/桌面服务/CDP/曲库缓存/磁盘空间，并支持自动清理僵尸无头 creator_profile 进程。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "auto_fix": {"type": "boolean", "description": "是否自动清理僵尸无头进程，默认 true"},
                    "check_auth": {"type": "boolean", "description": "是否顺带深度校验创作者浏览器登录态"},
                    "account_nickname": {"type": "string"},
                },
            },
        },
        {
            "name": "dy_vibe_cinema_mv",
            "description": "v5.1 HD-2D 唯美映画像素小人互动剧场 & WebGL2 多引擎 MV 一键渲染与入队：默认使用 hd2d_pixel_story（360×640 高精双人像素小人递伞/抚琴/牵手/放天灯互动 + 真实丁达尔体积光/湖面波纹倒影/移轴景深），按曲风自动在 snow_pavilion / rain_station / sunset_seaside 三大剧场间轮换；也支持显式切换 chladni_cosmic / cyber_fisheye_3d / vinyl_tyndall_cinema。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "song_title": {"type": "string", "description": "歌曲名（必填）"},
                    "artist": {"type": "string", "description": "歌手名"},
                    "audio_path": {"type": "string", "description": "原唱母带音频路径 (.wav/.mp3)"},
                    "envelope_path": {"type": "string", "description": "可选：已有 30fps audio_envelope.json 路径"},
                    "engine": {
                        "type": "string",
                        "enum": ["hd2d_pixel_story", "chladni_cosmic", "cyber_fisheye_3d", "vinyl_tyndall_cinema"],
                        "description": "可选：默认 hd2d_pixel_story（HD-2D 高精双人像素小人互动剧场）",
                    },
                    "palette": {
                        "type": "string",
                        "enum": [
                            "subway_empty_seat",
                            "seaside_highway_ride",
                            "classroom_summer_window",
                            "rooftop_city_dawn",
                            "midnight_convenience_rain",
                            "snow_pavilion",
                            "rain_station",
                            "sunset_seaside",
                            "crimson_snow",
                            "nebula_cyan",
                            "cyber_neon",
                            "amber_vinyl",
                        ],
                        "description": "可选：配色或定制电影世界 ID（留空则由 v7.0 一歌一世界圣经引擎按歌词自动定制）",
                    },
                    "world": {
                        "type": "string",
                        "enum": [
                            "subway_empty_seat",
                            "seaside_highway_ride",
                            "classroom_summer_window",
                            "rooftop_city_dawn",
                            "midnight_convenience_rain",
                            "snow_pavilion",
                        ],
                        "description": "v7.0 专属空间透视像素世界（留空自动按歌名/歌词/历史防重复路由）",
                    },
                    "narrative_arc": {
                        "type": "string",
                        "enum": ["bittersweet_departure", "soaring_journey", "nostalgic_summer", "solitary_nocturne", "epic_reunion"],
                        "description": "v7.0 情感结局弧线（拒绝千篇一律重逢放烟花）",
                    },
                    "custom_scene_js": {
                        "type": "string",
                        "description": "v7.0 可选：单曲专属 JS 场景模块绝对路径（热插拔零复用渲染）",
                    },
                    "aspect_ratio": {
                        "type": "string",
                        "enum": ["16:9", "9:16"],
                        "description": "输出画幅比例：默认 16:9 电影横屏 (1920×1080 / 640×360)，兼容 9:16 (1080×1920 / 360×640)",
                    },
                    "bayer_dither": {
                        "type": "number",
                        "description": "v8.0 可选：GPU 4×4 Bayer 独立游戏有序像素抖动强度 (0.0~0.65，默认 0.24)",
                    },
                    "enable_multishot": {
                        "type": "boolean",
                        "description": "v8.0 默认 true：启用音乐先导 5~6 景别自动切镜与歌词专属微距特写",
                    },
                    "mood_hint": {"type": "string", "description": "情绪或曲风提示词"},
                    "director_style": {
                        "type": "string",
                        "enum": ["auto", "shinkai_makoto", "wong_kar_wai", "nolan_imax", "hitchcock_vertigo", "kurosawa_epic", "wes_anderson"],
                        "description": "v6.1 大师级电影导演风格（驱动 WebGL2 调色 LUT、甩镜模糊、希区柯克拉伸、王家卫抽帧拖影与 R4 防狂震护栏）",
                    },
                    "artisan_restraint": {
                        "type": "boolean",
                        "description": "v6.2 默认 true：启用真人独立作者留白美学（去声波条/去PPT报幕/无框极简电影字幕/静雪空镜呼吸）",
                    },
                    "duration_sec": {"type": "number", "description": "可选截取时长（秒）"},
                    "lyrics": {"type": "array", "description": "可选逐句歌词时间轴数组 [{start,end,line1,line2}]"},
                    "title": {"type": "string"},
                    "caption_body": {"type": "string"},
                    "hashtags": {"type": "array", "items": {"type": "string"}},
                    "cover_style": {"type": "string", "enum": ["none", "cyber", "gold", "cinema", "warm"]},
                    "cover_title": {"type": "string"},
                    "cover_subtitle": {"type": "string"},
                    "visibility": {"type": "string", "enum": ["public", "private", "friends", "公开", "仅自己可见", "好友可见"]},
                    "account_nickname": {"type": "string"},
                    "music_query": {"type": "string"},
                    "import_as_run": {"type": "boolean", "description": "默认 true 自动压印双封面入队桌面工作台"},
                },
                "required": ["song_title"],
            },
        },
        {
            "name": "dy_director_plan",
            "description": (
                "v6.1 大师级导演运镜 · 转场 · 剪辑策划器（cinematic-director-craft）："
                "按曲风自动路由 6 大电影大师流派（新海诚/王家卫/诺兰/希区柯克/黑泽明/韦斯·安德森），"
                "对真实音频提取 Kick/Snare/HiHat 三频段节拍网格与 R4 防狂震最强 Slam 拍点（≤3 处），"
                "输出 Walter Murch 六维分镜表、逐镜头非线性运镜、逐切点异构转场与审美合规自检报告。"
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "song_title": {"type": "string", "description": "歌曲名或主题名"},
                    "artist": {"type": "string", "description": "歌手名"},
                    "mood_hint": {"type": "string", "description": "情绪或曲风提示词"},
                    "director_style": {
                        "type": "string",
                        "enum": ["auto", "shinkai_makoto", "wong_kar_wai", "nolan_imax", "hitchcock_vertigo", "kurosawa_epic", "wes_anderson"],
                        "description": "默认 auto 按曲风匹配并防疲劳轮换",
                    },
                    "duration_sec": {"type": "number", "description": "目标总时长（秒），默认 60"},
                    "scene_count": {"type": "integer", "description": "规划分镜数量，默认 8"},
                    "audio_path": {"type": "string", "description": "可选：本地音频路径，启用三频段真实节拍网格拟合"},
                    "scenes": {"type": "array", "description": "可选：已有分镜列表"},
                    "lyrics": {"type": "array", "description": "v7.0 可选：歌词数组，自动同步返回一歌一世界创意圣经 song_bible"},
                    "preferred_world": {
                        "type": "string",
                        "enum": ["subway_empty_seat", "seaside_highway_ride", "classroom_summer_window", "rooftop_city_dawn", "midnight_convenience_rain", "snow_pavilion"],
                    },
                },
            },
        },
        {
            "name": "dy_humanize_copy",
            "description": (
                "v6.2 真人创作者去 AI 味（Anti-AI-Slop）审计与口语文案工具（human-creator-craft）："
                "mode='audit' 扫描标题/简介/封面字中的技术黑话、版本号、营销自夸与剧透说明文并输出 0-100 真人度评分；"
                "mode='craft' 按 5 种真实独立创作者语感生成极简克制、不剧透且带留白的抖音文案与纯净封面方案。"
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["craft", "audit"], "description": "craft 起草真人文案 / audit 审校去 AI 味"},
                    "song_title": {"type": "string"},
                    "artist": {"type": "string"},
                    "mood_hint": {"type": "string"},
                    "theme": {
                        "type": "string",
                        "enum": [
                            "subway_empty_seat",
                            "seaside_highway_ride",
                            "classroom_summer_window",
                            "rooftop_city_dawn",
                            "midnight_convenience_rain",
                            "snow_pavilion",
                            "rain_station",
                            "sunset_seaside",
                        ],
                    },
                    "persona": {
                        "type": "string",
                        "enum": ["auto", "late_night_diary", "poetic_restraint", "understated_hook", "nostalgic_memo", "minimal_silence"],
                    },
                    "title": {"type": "string", "description": "待审校标题（audit 模式）"},
                    "caption_body": {"type": "string", "description": "待审校简介（audit 模式）"},
                    "hashtags": {"description": "待审校话题标签"},
                    "cover_title": {"type": "string"},
                    "cover_subtitle": {"type": "string"},
                },
            },
        },
    ]


def _handle_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    ops = _get_fresh_ops()

    if name == "dy_studio_status":
        sys_info = ops.collect_system_check()
        desktop_info = ops.check_desktop_server_online()
        runs = ops.list_runs("all")
        return {
            "ok": True,
            "version": "5.0",
            "all_healthy": sys_info["all_healthy"],
            "desktop_ui": desktop_info,
            "queue_counts": {
                "total": len(runs),
                "pending_review": sum(1 for r in runs if r["review_status"] == "pending_review"),
                "approved": sum(1 for r in runs if r["review_status"] == "approved"),
                "needs_revision": sum(1 for r in runs if r["review_status"] == "needs_revision"),
                "published": sum(1 for r in runs if r["review_status"] == "published"),
                "blocked": sum(1 for r in runs if r["review_status"] == "blocked"),
            },
            "recent_runs": [
                {
                    "run_id": r["run_id"],
                    "title": r["plan"]["title"],
                    "status": r["status"],
                    "review_status": r["review_status"],
                    "review_note": r["review_note"],
                    "all_hard_gates_ok": r["checks"]["all_hard_gates_ok"],
                    "schedule_at": r["schedule_at"],
                    "updated_at": r["updated_at"],
                }
                for r in runs[:8]
            ],
            "presets": ops.get_presets_payload(),
        }

    if name == "dy_queue_list":
        flt = str(args.get("filter") or "all")
        runs = ops.list_runs(flt)
        return {
            "ok": True,
            "filter": flt,
            "count": len(runs),
            "runs": [
                {
                    "run_id": r["run_id"],
                    "title": r["plan"]["title"],
                    "status": r["status"],
                    "review_status": r["review_status"],
                    "review_note": r["review_note"],
                    "visibility": r["visibility"],
                    "schedule_at": r["schedule_at"],
                    "mean_volume_db": r["media"]["mean_volume_db"],
                    "all_hard_gates_ok": r["checks"]["all_hard_gates_ok"],
                    "risk_warnings": r["checks"]["risk_warnings"],
                }
                for r in runs
            ],
        }

    if name == "dy_queue_show":
        return {"ok": True, "entry": ops.get_run(str(args["run_id"]))}

    if name == "dy_fast_create_video":
        smart_q = str(args.get("smart_bgm_query") or "").strip()
        spec: Dict[str, Any] = {
            "width": int(args.get("width") or 1920),
            "height": int(args.get("height") or 1080),
            "fps": 30,
            "color_grade": str(args.get("color_grade") or ""),
            "letterbox": args.get("letterbox"),
            "audio_ducking": bool(args.get("audio_ducking", False)),
            "transition": str(args.get("transition") or "fade"),
            "bgm_preset": "" if smart_q else str(args.get("bgm_preset") if args.get("bgm_preset") is not None else "cyber_neon"),
            "bgm_file": str(args.get("bgm_file") or ""),
            "smart_bgm_query": smart_q,
            "beat_sync": bool(args.get("beat_sync", False)),
            "scenes": list(args.get("scenes") or []),
            "title": str(args.get("title") or ""),
            "caption_body": str(args.get("caption_body") or ""),
            "hashtags": args.get("hashtags"),
        }
        if args.get("director_style"):
            spec["director_style"] = str(args["director_style"])
        if args.get("subtitle_style"):
            spec["subtitle_style"] = str(args["subtitle_style"])
        if args.get("artisan_restraint") is not None:
            spec["artisan_restraint"] = bool(args["artisan_restraint"])
        return ops.run_fast_edit_and_import(
            spec=spec,
            import_as_run=True,
            title=str(args.get("title") or ""),
            caption_body=str(args.get("caption_body") or ""),
            hashtags=args.get("hashtags"),
            overlay_style=str(args.get("cover_style") or "none"),
            overlay_title=str(args.get("cover_title") or (args.get("title") if str(args.get("cover_style") or "none") != "none" else "")),
            overlay_subtitle=str(args.get("cover_subtitle") or ""),
            visibility=str(args.get("visibility") or "public"),
            account_nickname=str(args.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME),
        )

    if name == "dy_import_video":
        _code, res = ops.import_video_as_run(
            video_path=str(args["video_path"]),
            title=str(args.get("title") or ""),
            caption_body=str(args.get("caption_body") or ""),
            hashtags=args.get("hashtags"),
            cover_timestamp_sec=float(args["cover_timestamp_sec"]) if args.get("cover_timestamp_sec") is not None else None,
            overlay_style=str(args.get("cover_style") or "none"),
            overlay_title=str(args.get("cover_title") or ""),
            overlay_subtitle=str(args.get("cover_subtitle") or ""),
            bgm_preset=str(args.get("bgm_preset") or ""),
            bgm_file=str(args.get("bgm_file") or ""),
            visibility=str(args.get("visibility") or "public"),
            schedule_at=str(args.get("schedule_at") or ""),
            approve=bool(args.get("approve", False)),
            allow_silent=bool(args.get("allow_silent", False)),
            mode_label="MCP · 原生导入入队",
            prefix="mcp",
        )
        return res

    if name == "dy_edit_run":
        return ops.update_run_metadata(
            run_id=str(args["run_id"]),
            title=args.get("title"),
            caption_body=args.get("caption_body"),
            hashtags=args.get("hashtags"),
            visibility=args.get("visibility"),
            account_nickname=args.get("account_nickname"),
            schedule_at=args.get("schedule_at"),
            is_ai_generated=args.get("is_ai_generated"),
            bgm_search_query=args.get("bgm_search_query"),
            review_status=args.get("review_status"),
            review_note=args.get("review_note"),
        )

    if name == "dy_reframe_cover":
        return ops.reframe_run_cover(
            run_id=str(args["run_id"]),
            timestamp_sec=float(args["timestamp_sec"]) if args.get("timestamp_sec") is not None else None,
            cover_source=args.get("cover_source"),
            overlay_style=args.get("overlay_style"),
            overlay_title=args.get("overlay_title"),
            overlay_subtitle=args.get("overlay_subtitle"),
        )

    if name == "dy_mix_bgm":
        return ops.mix_run_bgm(
            run_id=str(args["run_id"]),
            preset_id=str(args.get("preset_id") or ""),
            bgm_file=str(args.get("bgm_file") or ""),
            bgm_query=str(args.get("bgm_query") or ""),
            bgm_volume=float(args.get("bgm_volume") if args.get("bgm_volume") is not None else 0.85),
            original_volume=float(args.get("original_volume") if args.get("original_volume") is not None else 0.0),
            fade_in_sec=float(args.get("fade_in_sec") if args.get("fade_in_sec") is not None else 0.4),
            fade_out_sec=float(args.get("fade_out_sec") if args.get("fade_out_sec") is not None else 1.2),
        )

    if name == "dy_to_jianying_draft":
        return ops.export_run_to_jianying_draft(
            run_id=str(args["run_id"]),
            draft_name=str(args.get("draft_name") or ""),
            draft_root=str(args.get("draft_root") or ""),
            launch_jianying=bool(args.get("launch_jianying", False)),
        )

    if name == "dy_stage_for_publish":
        _code, res = ops.stage_run_for_browser(
            run_id=str(args["run_id"]),
            artifact_dir=str(args["artifact_dir"]),
            require_approved=bool(args.get("require_approved", False)),
        )
        return res

    if name == "dy_record_publish":
        return ops.record_publish_outcome(
            run_id=str(args["run_id"]),
            outcome_status=str(args["status"]),
            account_verified=str(args.get("account_verified") or ""),
            manage_screenshot_path=str(args.get("manage_screenshot_path") or ""),
            open_cli_verified=bool(args.get("open_cli_verified", False)),
            reason=str(args.get("reason") or ""),
            summary=str(args.get("summary") or ""),
        )

    if name == "dy_open_workbench":
        if not ops.LAUNCHER_EXE.is_file():
            return {"ok": False, "error": f"未找到桌面启动器：{ops.LAUNCHER_EXE}"}
        cmd = [str(ops.LAUNCHER_EXE), "--detach"]
        rid = str(args.get("run_id") or "").strip()
        if rid:
            cmd.extend(["--select-run", rid])
        subprocess.Popen(cmd, cwd=str(ops.PROJECT_ROOT))
        return {"ok": True, "launched": str(ops.LAUNCHER_EXE), "selected_run_id": rid}

    if name == "dy_auth_status":
        return ops.get_creator_auth_status(expected_nickname=str(args.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME))

    if name == "dy_auth_login":
        return ops.trigger_creator_login(
            expected_nickname=str(args.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME),
            timeout_sec=int(args.get("timeout_sec") or 180),
        )

    if name == "dy_smart_bgm":
        return ops.apply_smart_bgm_to_run(
            run_id=str(args["run_id"]),
            query=str(args["query"]),
            start_sec=float(args["start_sec"]) if args.get("start_sec") is not None else None,
            bgm_volume=float(args.get("bgm_volume") if args.get("bgm_volume") is not None else 1.0),
            original_volume=float(args.get("original_volume") if args.get("original_volume") is not None else 0.0),
            allow_online_fetch=bool(args.get("allow_online_fetch", True)),
        )

    if name == "dy_auto_publish":
        return ops.auto_publish_run(
            run_id=str(args["run_id"]),
            visibility=args.get("visibility"),
            bgm_query=args.get("bgm_query"),
            headless=bool(args.get("headless", False)),
            cleanup_previous_private_same_title=bool(args.get("cleanup_old_private", False)),
            require_approved=bool(args.get("require_approved", False)),
            cdp_url=args.get("cdp_url"),
            force_republish=bool(args.get("force_republish", False)),
            run_quality_audit=bool(args.get("run_quality_audit", False)),
        )

    if name == "dy_verify_publish":
        return ops.verify_published_run(
            run_id=str(args["run_id"]),
            cleanup_previous_private_same_title=bool(args.get("cleanup_old_private", False)),
            cdp_url=args.get("cdp_url"),
        )

    if name == "dy_audit_run":
        return ops.audit_run_quality(
            run_id=str(args["run_id"]),
            generate_artifacts=bool(args.get("generate_artifacts", True)),
        )

    if name == "dy_creator_works":
        return ops.get_creator_works_radar(
            limit=int(args.get("limit") or 20),
            account_nickname=str(args.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME),
            cdp_url=args.get("cdp_url"),
        )

    if name == "dy_creator_work_action":
        return ops.execute_creator_work_action(
            action=str(args["action"]),
            title_keyword=str(args["title_keyword"]),
            target_visibility=str(args.get("visibility") or "public"),
            time_hint=str(args.get("time_hint") or ""),
            keep_newest=int(args.get("keep_newest") if args.get("keep_newest") is not None else 1),
            allow_delete_public=bool(args.get("allow_delete_public", False)),
            account_nickname=str(args.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME),
            cdp_url=args.get("cdp_url"),
        )

    if name == "dy_run_queue":
        return ops.run_unattended_queue(
            max_items=int(args.get("max_items") or 5),
            dry_run=bool(args.get("dry_run", False)),
            visibility=args.get("visibility"),
            cleanup_old_private=bool(args.get("cleanup_old_private", False)),
            require_approved=bool(args.get("require_approved", True)),
            run_audit=bool(args.get("run_audit", True)),
            cdp_url=args.get("cdp_url"),
            headless=bool(args.get("headless", False)),
        )

    if name == "dy_doctor":
        return ops.run_autopilot_doctor(
            auto_fix=bool(args.get("auto_fix", True)),
            check_auth=bool(args.get("check_auth", False)),
            account_nickname=str(args.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME),
        )

    if name == "dy_vibe_cinema_mv":
        return ops.create_vibe_cinema_mv_run(
            song_title=str(args["song_title"]),
            artist=str(args.get("artist") or ""),
            audio_path=str(args.get("audio_path") or ""),
            envelope_path=str(args.get("envelope_path") or ""),
            engine=args.get("engine"),
            palette=args.get("palette"),
            mood_hint=str(args.get("mood_hint") or ""),
            duration_sec=float(args["duration_sec"]) if args.get("duration_sec") else None,
            lyrics=args.get("lyrics"),
            import_as_run=bool(args.get("import_as_run", True)),
            title=str(args.get("title") or ""),
            caption_body=str(args.get("caption_body") or ""),
            hashtags=args.get("hashtags"),
            overlay_style=str(args.get("cover_style") or "none"),
            overlay_title=str(args.get("cover_title") or ""),
            overlay_subtitle=str(args.get("cover_subtitle") or ""),
            visibility=str(args.get("visibility") or "public"),
            account_nickname=str(args.get("account_nickname") or DEFAULT_ACCOUNT_NICKNAME),
            music_query=str(args.get("music_query") or ""),
            director_style=args.get("director_style"),
            artisan_restraint=bool(args.get("artisan_restraint", True)),
            world=args.get("world"),
            narrative_arc=args.get("narrative_arc"),
            custom_scene_js=str(args.get("custom_scene_js") or ""),
            bayer_dither=float(args["bayer_dither"]) if args.get("bayer_dither") is not None else 0.24,
            enable_multishot=bool(args.get("enable_multishot", True)),
            aspect_ratio=str(args.get("aspect_ratio") or "16:9"),
        )

    if name == "dy_humanize_copy":
        return ops.humanize_douyin_copy(
            mode=str(args.get("mode") or "craft"),
            song_title=str(args.get("song_title") or ""),
            artist=str(args.get("artist") or ""),
            mood_hint=str(args.get("mood_hint") or ""),
            theme=str(args.get("theme") or "snow_pavilion"),
            persona=str(args.get("persona") or "auto"),
            title=str(args.get("title") or ""),
            caption_body=str(args.get("caption_body") or ""),
            hashtags=args.get("hashtags"),
            cover_title=str(args.get("cover_title") or ""),
            cover_subtitle=str(args.get("cover_subtitle") or ""),
        )

    if name == "dy_director_plan":
        return ops.plan_director_cut(
            song_title=str(args.get("song_title") or ""),
            artist=str(args.get("artist") or ""),
            mood_hint=str(args.get("mood_hint") or ""),
            director_style=str(args.get("director_style") or "auto"),
            duration_sec=float(args["duration_sec"]) if args.get("duration_sec") else 60.0,
            scene_count=int(args["scene_count"]) if args.get("scene_count") else 8,
            audio_path=str(args.get("audio_path") or ""),
            scenes=args.get("scenes"),
            lyrics=args.get("lyrics"),
            preferred_world=args.get("preferred_world"),
        )

    raise ValueError(f"未知工具：{name}")


def dispatch(transport: StdioTransport, msg: Dict[str, Any]) -> None:
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    if req_id is None:
        return

    if method == "initialize":
        client_ver = params.get("protocolVersion") or "2025-03-26"
        transport.write_message(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": client_ver,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                    "instructions": (
                        "抖音 AI 创作者工作台原生 MCP（Studio v6.4 全栈大师导演 + 真人留白 + GPU 硬件加速版）：提供 25 个强类型热重载原生工具，"
                        "内置 HD-2D 60s 8 幕大师剧情像素微电影与离线 WebGL2 三引擎、6 大电影大师运镜转场 LUT、真人去 AI 味文案门禁、"
                        "NVENC GPU 硬件编码与零重编码直通、全维质检接触表、自愈零弹窗直发与线上作品管家。"
                    ),
                },
            }
        )
        return

    if method == "ping":
        transport.write_message({"jsonrpc": "2.0", "id": req_id, "result": {}})
        return

    if method == "tools/list":
        transport.write_message({"jsonrpc": "2.0", "id": req_id, "result": {"tools": build_tools_schema()}})
        return

    if method == "tools/call":
        tool_name = str(params.get("name") or "")
        tool_args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        try:
            res = _handle_tool(tool_name, tool_args)
            transport.write_message(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}],
                        "isError": not bool(res.get("ok", True)),
                    },
                }
            )
        except Exception as exc:
            transport.write_message(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)}],
                        "isError": True,
                    },
                }
            )
        return

    transport.write_message(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }
    )


def main() -> None:
    transport = StdioTransport()
    while not transport.broken:
        try:
            msg = transport.read_message()
            if msg is None:
                break
            dispatch(transport, msg)
        except KeyboardInterrupt:
            break
        except Exception as exc:
            log_err(f"处理消息异常: {exc}")


if __name__ == "__main__":
    main()
