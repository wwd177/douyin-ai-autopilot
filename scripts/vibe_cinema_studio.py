#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Douyin Autopilot Studio v5.0 — Cinema Multi-Engine Vibe Coding 渲染管线。

功能：
1. select_vibe_engine：按歌曲名/歌手/情绪关键词智能路由三大电影级 WebGL2 引擎，并支持与近几日历史引擎自动轮换防审美疲劳；
2. extract_30fps_audio_envelope：用本机 FFmpeg + NumPy 从任意原唱母带提取 30fps 16 频段 FFT + 低音鼓点包络；
3. render_vibe_cinema_mv：本机回环静态伺服离线 Three.js + Playwright WebGL2 逐帧同步渲染 + 管道直喂 FFmpeg 一步封装 1080×1920 电影级成片与纯净大师封面；
4. render_engine_preview_frame：快速渲染单帧 1080×1920 校验图（用于多引擎验收与可视化调试）。
"""

import base64
import functools
import http.server
import json
import math
import os
import queue
import re
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
VENDOR_WEBGL_DIR = PROJECT_ROOT / "vendor" / "webgl_studio"
VENDOR_THREE_DIR = VENDOR_WEBGL_DIR / "node_modules" / "three"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from inspect_media import FFMPEG_EXE, FFPROBE_EXE, detect_best_h264_encoder, inspect_video  # noqa: E402
from director_craft import (  # noqa: E402
    DIRECTOR_ORDER,
    build_director_shotlist,
    select_director_profile,
)
from song_director_bible import (  # noqa: E402
    BESPOKE_WORLDS,
    NARRATIVE_ARCS,
    WORLD_ORDER,
    build_song_creative_bible,
)
from director_score_engine import save_song_portfolio  # noqa: E402
from music_structure_analyzer import align_lyrics_to_structure  # noqa: E402

VIBE_ENGINES: Dict[str, Dict[str, Any]] = {
    "hd2d_pixel_story": {
        "name": "HD-2D 唯美映画像素小人互动剧场",
        "default_palette": "snow_pavilion",
        "entry_html": "hd2d_pixel_engine.html",
        "skills": [
            "cinematic-director-craft",
            "threejs-shaders",
            "threejs-postprocessing",
            "disney-animation-rule-skill",
            "colorize",
            "video-shotcraft",
        ],
        "keywords": [
            "像素", "小人", "互动", "hd2d", "hd-2d", "pixel", "发如雪", "浪人琵琶",
            "江南", "雪", "梅", "亭", "桥", "雨夜", "车站", "落日", "海", "灯塔",
            "恋人", "故事", "古风", "唯美", "治愈", "周杰伦", "李荣浩",
        ],
    },
    "chladni_cosmic": {
        "name": "3D 克拉尼声波宇宙粒子",
        "default_palette": "crimson_snow",
        "entry_html": "cinema_engine.html",
        "skills": [
            "3d-chladni-render",
            "threejs-shaders",
            "threejs-postprocessing",
            "light-spotlight-render",
            "claude-typer",
            "disney-animation-rule-skill",
        ],
        "keywords": [
            "雪", "月", "霜", "江湖", "古风", "红尘", "琵琶", "剑", "星", "宇宙",
            "星河", "梦", "风", "雨", "离别", "海", "空", "诗", "花", "发如雪",
            "周杰伦", "国风", "唯美", "伤感", "史诗", "chladni", "cosmic",
        ],
    },
    "cyber_fisheye_3d": {
        "name": "3D 赛博光影 + 屏摄鱼眼摩尔纹",
        "default_palette": "cyber_neon",
        "entry_html": "cinema_engine.html",
        "skills": [
            "threejs-fundamentals",
            "threejs-shaders",
            "threejs-postprocessing",
            "fisheye-motion",
            "claude-typer",
            "disney-animation-rule-skill",
        ],
        "keywords": [
            "赛博", "电音", "dj", "edm", "rap", "说唱", "嘻哈", "摇滚", "燃",
            "霓虹", "未来", "代码", "极客", "夜", "高速", "都市", "狂", "战",
            "炸", "神曲", "disco", "synth", "cyber", "fisheye", "rock", "trap",
        ],
    },
    "vinyl_tyndall_cinema": {
        "name": "复古 3D 黑胶 + 丁达尔黑白转全彩",
        "default_palette": "amber_vinyl",
        "entry_html": "cinema_engine.html",
        "skills": [
            "remotion-vinyl-player",
            "colorize",
            "video-shotcraft",
            "light-spotlight-render",
            "claude-typer",
            "disney-animation-rule-skill",
        ],
        "keywords": [
            "恋人", "旧", "磁带", "黑胶", "复古", "港风", "民谣", "治愈", "深夜",
            "情歌", "回忆", "咖啡", "爵士", "钢琴", "吉他", "温柔", "慢", "初恋",
            "拥抱", "晚风", "黄昏", "落日", "李荣浩", "陈奕迅", "邓紫棋", "vinyl", "retro",
        ],
    },
}

ENGINE_ORDER: Tuple[str, ...] = ("chladni_cosmic", "cyber_fisheye_3d", "vinyl_tyndall_cinema")
ALL_ENGINES: Tuple[str, ...] = ("hd2d_pixel_story", "chladni_cosmic", "cyber_fisheye_3d", "vinyl_tyndall_cinema")
LEGACY_HD2D_THEMES: Tuple[str, ...] = ("snow_pavilion", "rain_station", "sunset_seaside")
BESPOKE_WORLD_IDS: Tuple[str, ...] = tuple(WORLD_ORDER)
HD2D_THEMES: Tuple[str, ...] = (
    "subway_empty_seat",
    "seaside_highway_ride",
    "classroom_summer_window",
    "rooftop_city_dawn",
    "midnight_convenience_rain",
    "snow_pavilion",
    "rain_station",
    "sunset_seaside",
)
VALID_PALETTES: Tuple[str, ...] = (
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
)


def select_hd2d_theme(
    song_title: str,
    artist: str = "",
    mood_hint: str = "",
    recent_themes: Optional[List[str]] = None,
    preferred_theme: Optional[str] = None,
) -> Dict[str, Any]:
    """按热歌情绪自动路由 HD-2D 像素小人互动三大唯美剧场，并隔日防审美疲劳轮换。"""
    if preferred_theme and preferred_theme in HD2D_THEMES:
        return {"theme": preferred_theme, "rotated": False, "reason": f"显式指定 HD-2D 剧场 {preferred_theme}"}

    text_lower = f"{song_title} {artist} {mood_hint}".lower()
    theme_kw = {
        "snow_pavilion": ("雪", "月", "红", "梅", "琵琶", "剑", "古风", "发如雪", "江湖", "亭", "红尘", "周杰伦", "国风"),
        "rain_station": ("雨", "夜", "恋人", "车站", "地铁", "霓虹", "城市", "深夜", "孤独", "磁带", "李荣浩", "电音", "赛博", "回忆"),
        "sunset_seaside": ("海", "夏", "落日", "夕阳", "晚风", "青春", "烟花", "晴天", "灯塔", "治愈", "甜", "明朗", "民谣", "橘子"),
    }
    scores = {k: sum(1 for kw in kws if kw in text_lower) for k, kws in theme_kw.items()}
    ranked = sorted(LEGACY_HD2D_THEMES, key=lambda k: (-scores[k], LEGACY_HD2D_THEMES.index(k)))
    chosen = ranked[0]
    rotated = False
    clean_recent = [x for x in (recent_themes or []) if x in LEGACY_HD2D_THEMES]

    if scores[chosen] == 0:
        if clean_recent:
            last = clean_recent[-1]
            chosen = LEGACY_HD2D_THEMES[(LEGACY_HD2D_THEMES.index(last) + 1) % len(LEGACY_HD2D_THEMES)]
            rotated = True
            reason = f"按昨日像素剧场 {last} 自动轮换至 {chosen}"
        else:
            chosen = "snow_pavilion"
            reason = "默认选用江南雪夜红梅水榭像素剧场"
    elif clean_recent and clean_recent[-1] == chosen:
        alts = [k for k in ranked if k != clean_recent[-1]]
        if alts:
            prev = chosen
            chosen = alts[0]
            rotated = True
            reason = f"曲风偏好 {prev}，因昨日已用同场景，自动防疲劳轮换至 {chosen}"
        else:
            reason = f"命中 HD-2D 场景关键词 ({chosen})"
    else:
        reason = f"命中 HD-2D 场景关键词 ({chosen})"

    return {"theme": chosen, "rotated": rotated, "reason": reason}


def _select_palette_for_song(engine: str, text_lower: str) -> str:
    if engine == "hd2d_pixel_story":
        return select_hd2d_theme(text_lower)["theme"]
    if engine == "cyber_fisheye_3d":
        return "cyber_neon"
    if engine == "vinyl_tyndall_cinema":
        return "amber_vinyl"
    # chladni_cosmic 按情绪细分红梅映雪 vs 深空量子青
    eastern_keys = ("雪", "红", "梅", "琵琶", "剑", "古风", "发如雪", "红尘", "周杰伦", "国风", "花")
    if any(k in text_lower for k in eastern_keys):
        return "crimson_snow"
    return "nebula_cyan"


def select_vibe_engine(
    song_title: str,
    artist: str = "",
    mood_hint: str = "",
    recent_engines: Optional[List[str]] = None,
    preferred_engine: Optional[str] = None,
    preferred_palette: Optional[str] = None,
) -> Dict[str, Any]:
    """根据歌曲情绪智能路由三大电影级 WebGL2 引擎，并结合近期历史自动轮换防审美疲劳。"""
    text = f"{song_title} {artist} {mood_hint}".strip()
    text_lower = text.lower()

    if preferred_engine and preferred_engine in VIBE_ENGINES:
        chosen = preferred_engine
        reason = f"显式指定引擎 {chosen}"
        rotated = False
    else:
        scores: Dict[str, int] = {k: 0 for k in ENGINE_ORDER}
        matched: Dict[str, List[str]] = {k: [] for k in ENGINE_ORDER}
        for eng_id in ENGINE_ORDER:
            meta = VIBE_ENGINES[eng_id]
            for kw in meta["keywords"]:
                if kw in text_lower:
                    scores[eng_id] += 2 if len(kw) >= 2 else 1
                    matched[eng_id].append(kw)

        ranked = sorted(
            ENGINE_ORDER,
            key=lambda e: (-scores[e], ENGINE_ORDER.index(e)),
        )
        chosen = ranked[0]
        rotated = False

        # 若无明确关键词命中，按历史顺序轮换；若昨日已用同款引擎且有高分替代则轮换防审美疲劳
        clean_recent = [e for e in (recent_engines or []) if e in VIBE_ENGINES]
        if scores[chosen] == 0:
            if clean_recent:
                last = clean_recent[-1]
                chosen = ENGINE_ORDER[(ENGINE_ORDER.index(last) + 1) % len(ENGINE_ORDER)]
                rotated = True
                reason = f"未命中特定情绪关键词，按昨日引擎 {last} 自动轮换至 {chosen}"
            else:
                chosen = "chladni_cosmic"
                reason = "默认首选 3D 克拉尼声波宇宙粒子引擎"
        else:
            if clean_recent and clean_recent[-1] == chosen:
                # 若连续两天命中同一引擎，优先切到未连续重复的次优引擎
                candidates = [e for e in ranked if e != clean_recent[-1]]
                if candidates:
                    prev_chosen = chosen
                    chosen = candidates[0]
                    rotated = True
                    reason = (
                        f"曲风偏好 {prev_chosen}（命中 {matched[prev_chosen][:3]}），"
                        f"因昨日已用同款引擎，自动防疲劳轮换至 {chosen}"
                    )
                else:
                    reason = f"命中情绪关键词 {matched[chosen][:4]}"
            else:
                reason = f"命中情绪关键词 {matched[chosen][:4]}"

    palette = (
        preferred_palette
        if preferred_palette in VALID_PALETTES
        else _select_palette_for_song(chosen, text_lower)
    )
    meta = VIBE_ENGINES[chosen]
    return {
        "engine": chosen,
        "engine_name": meta["name"],
        "palette": palette,
        "skills": list(meta["skills"]),
        "rotated": rotated,
        "reason": reason,
    }


def extract_30fps_audio_envelope(
    audio_path: Path,
    fps: int = 30,
    max_duration_sec: Optional[float] = None,
    save_json_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """用 FFmpeg + NumPy 提取 30fps 逐帧 bass/mid/high/rms/kick 与 16 对数频段包络。"""
    src = Path(audio_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"音频文件不存在：{src}")

    sr = 22050
    cmd = [FFMPEG_EXE, "-v", "error", "-i", str(src)]
    if max_duration_sec and max_duration_sec > 0:
        cmd += ["-t", f"{float(max_duration_sec):.3f}"]
    cmd += ["-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]

    proc = subprocess.run(cmd, capture_output=True, check=False)
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(f"FFmpeg 解码音频失败：{proc.stderr.decode('utf-8', 'ignore')[:400]}")

    samples = np.frombuffer(proc.stdout, dtype=np.float32)
    if samples.size < 1024:
        raise RuntimeError(f"音频样本过短（{samples.size} samples），无法提取频谱包络")

    duration_sec = round(float(samples.size) / float(sr), 3)
    total_frames = max(1, int(round(duration_sec * fps)))
    hop = sr / float(fps)
    n_fft = 2048
    win = np.hanning(n_fft).astype(np.float32)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)

    # 16 个对数频段边界 (40Hz ~ 10kHz)
    band_edges = np.geomspace(40.0, 10000.0, 17)
    band_masks = [(freqs >= band_edges[k]) & (freqs < band_edges[k + 1]) for k in range(16)]
    bass_mask = (freqs >= 35.0) & (freqs < 220.0)
    mid_mask = (freqs >= 220.0) & (freqs < 2400.0)
    high_mask = (freqs >= 2400.0) & (freqs < 10500.0)

    # v6.3 性能优化：NumPy 批量矩阵向量化 FFT（一次算出全部帧 16 频段频谱，提速 3×~5×）
    half = n_fft // 2
    padded = np.pad(samples, (half, n_fft))
    centers = np.round(np.arange(total_frames, dtype=np.float64) * hop).astype(np.int64)
    starts = np.clip(centers, 0, max(0, padded.size - n_fft))
    idx_mat = starts[:, None] + np.arange(n_fft, dtype=np.int64)[None, :]
    frames = padded[idx_mat]

    raw_rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12).astype(np.float32)
    spec_all = np.abs(np.fft.rfft(frames * win[None, :], axis=1)).astype(np.float32)
    raw_bass = np.mean(spec_all[:, bass_mask], axis=1) if np.any(bass_mask) else np.zeros(total_frames, dtype=np.float32)
    raw_mid = np.mean(spec_all[:, mid_mask], axis=1) if np.any(mid_mask) else np.zeros(total_frames, dtype=np.float32)
    raw_high = np.mean(spec_all[:, high_mask], axis=1) if np.any(high_mask) else np.zeros(total_frames, dtype=np.float32)
    raw_bands = np.zeros((total_frames, 16), dtype=np.float32)
    for b in range(16):
        m = band_masks[b]
        if np.any(m):
            raw_bands[:, b] = np.mean(spec_all[:, m], axis=1)

    def _norm(arr: np.ndarray, ceil: float = 1.25) -> np.ndarray:
        p92 = float(np.percentile(arr, 92)) if arr.size else 1.0
        scale = max(1e-6, p92)
        return np.clip(arr / scale, 0.0, ceil)

    bass = _norm(raw_bass)
    mid = _norm(raw_mid)
    high = _norm(raw_high)
    rms = _norm(raw_rms)

    bands_norm = np.zeros_like(raw_bands)
    for b in range(16):
        bands_norm[:, b] = _norm(raw_bands[:, b])

    # 低音瞬态冲击检测 (Kick onset flux)
    flux = np.zeros(total_frames, dtype=np.float32)
    flux[1:] = np.maximum(0.0, bass[1:] - bass[:-1])
    flux_p92 = max(0.08, float(np.percentile(flux[flux > 0], 88)) if np.any(flux > 0) else 0.25)
    kick = np.clip(flux / flux_p92, 0.0, 1.0)
    kick[kick < 0.22] = 0.0

    envelope: Dict[str, Any] = {
        "fps": int(fps),
        "duration_sec": duration_sec,
        "total_frames": int(total_frames),
        "bass": [round(float(x), 3) for x in bass],
        "mid": [round(float(x), 3) for x in mid],
        "high": [round(float(x), 3) for x in high],
        "rms": [round(float(x), 3) for x in rms],
        "kick": [round(float(x), 3) for x in kick],
        "bands": [[round(float(v), 2) for v in row] for row in bands_norm],
    }

    if save_json_path:
        out_fp = Path(save_json_path).resolve()
        out_fp.parent.mkdir(parents=True, exist_ok=True)
        out_fp.write_text(json.dumps(envelope, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    return envelope


class _CinemaAssetHandler(http.server.SimpleHTTPRequestHandler):
    """安全只读本机回环 HTTP 处理器：映射 /vendor/three/、/vendor/ 与可选单曲 /custom_scene.js，零外网依赖。"""

    def __init__(
        self,
        *args: Any,
        vendor_dir: Path,
        three_dir: Path,
        custom_scene_js: Optional[Path] = None,
        **kwargs: Any,
    ) -> None:
        self._vendor_dir = vendor_dir.resolve()
        self._three_dir = three_dir.resolve()
        self._custom_scene_js = custom_scene_js.resolve() if (custom_scene_js and Path(custom_scene_js).is_file()) else None
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        return  # 静默静态请求日志

    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        super().do_GET()

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean == "/custom_scene.js" and self._custom_scene_js and self._custom_scene_js.is_file():
            return str(self._custom_scene_js)
        if clean.startswith("/vendor/three/"):
            rel = clean[len("/vendor/three/"):].lstrip("/")
            candidate = (self._three_dir / rel).resolve()
            if str(candidate).startswith(str(self._three_dir)):
                return str(candidate)
            return str(self._three_dir / "__forbidden__")
        if clean.startswith("/vendor/"):
            rel = clean[len("/vendor/"):].lstrip("/")
            candidate = (self._vendor_dir / rel).resolve()
            if str(candidate).startswith(str(self._vendor_dir)):
                return str(candidate)
            return str(self._vendor_dir / "__forbidden__")
        if clean in ("", "/"):
            return str(self._vendor_dir / "cinema_engine.html")
        return str(self._vendor_dir / "__forbidden__")

    def guess_type(self, path: str) -> str:
        if path.endswith(".js") or path.endswith(".mjs"):
            return "application/javascript; charset=utf-8"
        if path.endswith(".html"):
            return "text/html; charset=utf-8"
        return super().guess_type(path)


class _QuietThreadingTCPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _start_local_vendor_server(
    custom_scene_js: Optional[Path] = None,
) -> Tuple[_QuietThreadingTCPServer, str, threading.Thread]:
    if not (VENDOR_THREE_DIR / "build" / "three.module.js").is_file():
        raise RuntimeError(
            f"本地离线 Three.js 内核缺失：{VENDOR_THREE_DIR / 'build' / 'three.module.js'}，"
            "请在 vendor/webgl_studio 下执行 npm.cmd install"
        )
    resolved_custom: Optional[Path] = None
    if custom_scene_js:
        p = Path(custom_scene_js).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"单曲定制场景 JS 文件不存在：{p}")
        resolved_custom = p
    handler = functools.partial(
        _CinemaAssetHandler,
        vendor_dir=VENDOR_WEBGL_DIR,
        three_dir=VENDOR_THREE_DIR,
        custom_scene_js=resolved_custom,
    )
    server = _QuietThreadingTCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}/", thread


def _find_webgl_browser_exe() -> Optional[str]:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


DEFAULT_ASPECT_RATIO = "16:9"


def resolve_aspect_dimensions(aspect_ratio: Optional[str] = None) -> Dict[str, Any]:
    """解析目标画幅分辨率：全局默认 16:9 电影横屏 (1920×1080 / 640×360)，兼容 9:16 (1080×1920 / 360×640)。"""
    raw = str(aspect_ratio or DEFAULT_ASPECT_RATIO).strip().lower()
    if raw in ("9:16", "portrait", "vertical", "1080x1920"):
        return {
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "pixel_width": 360,
            "pixel_height": 640,
        }
    return {
        "aspect_ratio": "16:9",
        "width": 1920,
        "height": 1080,
        "pixel_width": 640,
        "pixel_height": 360,
    }


def _launch_webgl_page(
    playwright: Any,
    base_url: str,
    width: int = 1920,
    height: int = 1080,
) -> Tuple[Any, Any, List[str]]:
    exe = _find_webgl_browser_exe()
    launch_kwargs: Dict[str, Any] = {
        "headless": True,
        "args": [
            "--enable-webgl",
            "--ignore-gpu-blocklist",
            "--use-gl=angle",
            "--disable-dev-shm-usage",
            "--no-sandbox",
            f"--window-size={int(width)},{int(height)}",
        ],
    }
    if exe:
        launch_kwargs["executable_path"] = exe

    browser = playwright.chromium.launch(**launch_kwargs)
    page = browser.new_page(viewport={"width": int(width), "height": int(height)}, device_scale_factor=1)
    page_errors: List[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: page_errors.append(f"[console.{msg.type}] {msg.text}")
        if msg.type == "error"
        else None,
    )
    page.goto(base_url, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_function("() => window.__VIBE_MODULE_READY__ === true", timeout=20000)
    return browser, page, page_errors


def _decode_data_url(data_url: str) -> bytes:
    idx = data_url.find(",")
    if idx < 0:
        raise ValueError("无效的 Canvas DataURL")
    return base64.b64decode(data_url[idx + 1 :])


def build_default_lyrics(
    song_title: str,
    artist: str,
    duration_sec: float,
    engine_name: str,
) -> List[Dict[str, Any]]:
    """当未提供逐句歌词时，生成高契合度极客诗意四幕字幕。"""
    seg = max(2.5, (duration_sec - 1.2) / 4.0)
    return [
        {
            "start": round(0.4, 2),
            "end": round(seg, 2),
            "line1": f"当《{song_title}》的旋律化作代码粒子",
            "line2": f"SHADER.BOOT('{engine_name}')",
        },
        {
            "start": round(seg + 0.1, 2),
            "end": round(seg * 2.0, 2),
            "line1": f"{artist or '原唱'} 声波在 3D 空间物理共振",
            "line2": "AUDIO_FFT.SYNC(30FPS, 16_BANDS)",
        },
        {
            "start": round(seg * 2.0 + 0.1, 2),
            "end": round(seg * 3.0, 2),
            "line1": "每一拍低音鼓点  都在重塑宇宙驻波",
            "line2": "BLOOM.OVERDRIVE(KICK_FLUX)",
        },
        {
            "start": round(seg * 3.0 + 0.1, 2),
            "end": round(max(seg * 3.5, duration_sec - 0.5), 2),
            "line1": f"纯代码织就一场《{song_title}》的浪漫梦境",
            "line2": "VIBE_CINEMA.COMMIT()",
        },
    ]


def _engine_entry_url(base_url: str, engine: str) -> str:
    entry = VIBE_ENGINES.get(engine, {}).get("entry_html", "cinema_engine.html")
    if entry == "cinema_engine.html":
        return base_url
    return f"{base_url}vendor/{entry}"


def render_engine_preview_frame(
    output_png: Path,
    engine: str = "hd2d_pixel_story",
    palette: Optional[str] = None,
    song_title: str = "发如雪",
    artist: str = "周杰伦",
    frame_idx: int = 180,
    poster_mode: bool = False,
    envelope: Optional[Dict[str, Any]] = None,
    lyrics: Optional[List[Dict[str, Any]]] = None,
    duration_sec: float = 60.0,
    director_style: Optional[str] = None,
    artisan_restraint: bool = True,
    world: Optional[str] = None,
    narrative_arc: Optional[str] = None,
    mood_hint: str = "",
    story_script: Optional[Dict[str, Any]] = None,
    custom_scene_js: Optional[Path] = None,
    bayer_dither: float = 0.24,
    enable_multishot: bool = True,
    aspect_ratio: str = DEFAULT_ASPECT_RATIO,
    lyric_style: str = "auto",
) -> Dict[str, Any]:
    """渲染单帧电影画面 PNG（默认 16:9 1920×1080，兼容 9:16 1080×1920；支持 v8.0 多景别总谱、微距特写与单曲 JS 热插拔）。"""
    from playwright.sync_api import sync_playwright

    dims = resolve_aspect_dimensions(aspect_ratio)

    if engine not in VIBE_ENGINES:
        raise ValueError(f"未知引擎 {engine}，可选：{', '.join(ALL_ENGINES)}")

    dur = float((envelope or {}).get("duration_sec") or duration_sec)
    bible: Optional[Dict[str, Any]] = None
    explicit_legacy_theme = (
        not world
        and palette in ("rain_station", "sunset_seaside")
    )
    if engine == "hd2d_pixel_story" and not explicit_legacy_theme:
        pref_w = world or (palette if palette in BESPOKE_WORLDS else None)
        bible = build_song_creative_bible(
            song_title=song_title,
            artist=artist,
            mood_hint=mood_hint,
            lyrics=lyrics,
            duration_sec=dur,
            preferred_world=pref_w,
            preferred_arc=narrative_arc,
            preferred_director=director_style if (director_style and director_style != "auto") else None,
            recent_history=[],
            bayer_dither=bayer_dither,
            enable_multishot=enable_multishot,
        )
        chosen_palette = bible["world"]
        eff_story_script = story_script or bible["story_script"]
        dir_prof = select_director_profile(
            song_title=song_title,
            artist=artist,
            preferred_director=(
                director_style
                if (director_style and director_style != "auto")
                else bible["director_style"]
            ),
        )
    else:
        chosen_palette = palette if palette in VALID_PALETTES else VIBE_ENGINES[engine]["default_palette"]
        eff_story_script = story_script
        dir_prof = select_director_profile(
            song_title=song_title,
            artist=artist,
            preferred_director=director_style or "auto",
        )
    dir_webgl_cfg = {"directorStyle": dir_prof["id"], **dir_prof["webgl_params"], "slamTimesSec": []}

    out_path = Path(output_png).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    custom_js_path = Path(custom_scene_js).resolve() if custom_scene_js else None

    server, base_url, _ = _start_local_vendor_server(custom_scene_js=custom_js_path)
    try:
        with sync_playwright() as p:
            browser, page, page_errors = _launch_webgl_page(
                p,
                _engine_entry_url(base_url, engine),
                width=dims["width"],
                height=dims["height"],
            )
            try:
                cfg = {
                    "engine": engine,
                    "palette": chosen_palette,
                    "theme": chosen_palette if chosen_palette in HD2D_THEMES else "snow_pavilion",
                    "world": (eff_story_script or {}).get("world") or (world or chosen_palette),
                    "storyScript": eff_story_script,
                    "aspectRatio": dims["aspect_ratio"],
                    "width": dims["width"],
                    "height": dims["height"],
                    "pixelWidth": dims["pixel_width"],
                    "pixelHeight": dims["pixel_height"],
                    "fps": 30,
                    "durationSec": dur,
                    "songTitle": song_title,
                    "artist": artist,
                    "heroHeadline": song_title if (song_title.startswith("《") and song_title.endswith("》")) else f"《{song_title}》",
                    "artistSubtitle": f"{artist} · {VIBE_ENGINES[engine]['name']}",
                    "posterMode": bool(poster_mode),
                    "artisanRestraint": bool(artisan_restraint),
                    "lyricStyle": str(lyric_style or "auto"),
                    "showIntro": not bool(poster_mode),
                    "lyrics": lyrics or build_default_lyrics(song_title, artist, dur, engine),
                    "directorConfig": dir_webgl_cfg,
                }
                gl_info = page.evaluate("([cfg, env]) => window.VibeCinema.init(cfg, env)", [cfg, envelope])
                if custom_js_path and engine == "hd2d_pixel_story":
                    load_res = page.evaluate("async (u) => await window.VibeCinema.loadCustomScene(u)", "/custom_scene.js")
                    gl_info["hasCustomScene"] = bool((load_res or {}).get("loaded"))
                    gl_info["customSceneMeta"] = (load_res or {}).get("meta")
                data_url = page.evaluate("(idx) => window.VibeCinema.capturePngDataUrl(idx)", int(frame_idx))
                if page_errors:
                    raise RuntimeError(f"WebGL2 渲染页发生错误：{'; '.join(page_errors[:3])}")
                raw = _decode_data_url(data_url)
                out_path.write_bytes(raw)
                return {
                    "ok": True,
                    "output_png": str(out_path),
                    "bytes": len(raw),
                    "engine": engine,
                    "palette": chosen_palette,
                    "world": (bible or {}).get("world") or chosen_palette,
                    "world_name": (bible or {}).get("world_name") or chosen_palette,
                    "narrative_arc": (bible or {}).get("narrative_arc") or "epic_reunion",
                    "has_custom_scene": bool(custom_js_path),
                    "director_style": dir_prof["id"],
                    "director_name": dir_prof["name"],
                    "aspect_ratio": dims["aspect_ratio"],
                    "width": dims["width"],
                    "height": dims["height"],
                    "webgl_info": gl_info,
                }
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


def render_preview_contact_grid(
    output_grid_path: Path,
    timestamps_sec: List[float],
    labels: Optional[List[str]] = None,
    engine: str = "hd2d_pixel_story",
    palette: Optional[str] = None,
    song_title: str = "预览工程",
    artist: str = "",
    audio_path: Optional[Path] = None,
    envelope: Optional[Dict[str, Any]] = None,
    lyrics: Optional[List[Dict[str, Any]]] = None,
    duration_sec: float = 60.0,
    fps: int = 30,
    director_style: Optional[str] = None,
    artisan_restraint: bool = True,
    world: Optional[str] = None,
    narrative_arc: Optional[str] = None,
    mood_hint: str = "",
    story_script: Optional[Dict[str, Any]] = None,
    custom_scene_js: Optional[Path] = None,
    bayer_dither: float = 0.24,
    enable_multishot: bool = True,
    aspect_ratio: str = DEFAULT_ASPECT_RATIO,
    lyric_style: str = "auto",
    cols: int = 4,
    poster_png: Optional[Path] = None,
    poster_timestamp_sec: Optional[float] = None,
    save_individual_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    单次 Playwright WebGL2 会话批量抓取任意多时间戳关键帧并拼出高清带标头审片网格图（可选顺带输出纯净封面）。
    彻底替代每首单曲手写 preview_*_shots.py，1 次 read_file 即可验收全部 12~18 个分镜与转场。
    """
    import io
    from PIL import Image, ImageDraw
    from playwright.sync_api import sync_playwright
    from cover_designer import load_chinese_font

    dims = resolve_aspect_dimensions(aspect_ratio)
    if engine not in VIBE_ENGINES:
        raise ValueError(f"未知引擎 {engine}，可选：{', '.join(ALL_ENGINES)}")

    clean_ts = [max(0.0, float(x)) for x in (timestamps_sec or [])]
    if not clean_ts:
        clean_ts = [round(duration_sec * r, 2) for r in (0.02, 0.15, 0.30, 0.45, 0.60, 0.75, 0.88, 0.96)]

    eff_env = envelope
    if eff_env is None and audio_path and Path(audio_path).is_file():
        eff_env = extract_30fps_audio_envelope(Path(audio_path), fps=fps, max_duration_sec=duration_sec if duration_sec > 0 else None)

    dur = float((eff_env or {}).get("duration_sec") or duration_sec or max(clean_ts) + 1.0)
    bible: Optional[Dict[str, Any]] = None
    explicit_legacy_theme = not world and palette in ("rain_station", "sunset_seaside")
    if engine == "hd2d_pixel_story" and not explicit_legacy_theme:
        pref_w = world or (palette if palette in BESPOKE_WORLDS else None)
        bible = build_song_creative_bible(
            song_title=song_title,
            artist=artist,
            mood_hint=mood_hint,
            lyrics=lyrics,
            duration_sec=dur,
            preferred_world=pref_w,
            preferred_arc=narrative_arc,
            preferred_director=director_style if (director_style and director_style != "auto") else None,
            recent_history=[],
            bayer_dither=bayer_dither,
            enable_multishot=enable_multishot,
        )
        chosen_palette = bible["world"]
        eff_story_script = story_script or bible["story_script"]
        dir_prof = select_director_profile(
            song_title=song_title,
            artist=artist,
            preferred_director=(
                director_style
                if (director_style and director_style != "auto")
                else bible["director_style"]
            ),
        )
    else:
        chosen_palette = palette if palette in VALID_PALETTES else VIBE_ENGINES[engine]["default_palette"]
        eff_story_script = story_script
        dir_prof = select_director_profile(
            song_title=song_title,
            artist=artist,
            preferred_director=director_style or "auto",
        )
    dir_webgl_cfg = {"directorStyle": dir_prof["id"], **dir_prof["webgl_params"], "slamTimesSec": []}

    out_grid = Path(output_grid_path).resolve()
    out_grid.parent.mkdir(parents=True, exist_ok=True)
    custom_js_path = Path(custom_scene_js).resolve() if custom_scene_js else None
    indiv_dir = Path(save_individual_dir).resolve() if save_individual_dir else None
    if indiv_dir:
        indiv_dir.mkdir(parents=True, exist_ok=True)

    captured_images: List[Tuple[float, str, Image.Image]] = []
    saved_frames: List[str] = []
    poster_saved = ""
    gl_info: Dict[str, Any] = {}

    server, base_url, _ = _start_local_vendor_server(custom_scene_js=custom_js_path)
    try:
        with sync_playwright() as p:
            browser, page, page_errors = _launch_webgl_page(
                p,
                _engine_entry_url(base_url, engine),
                width=dims["width"],
                height=dims["height"],
            )
            try:
                cfg = {
                    "engine": engine,
                    "palette": chosen_palette,
                    "theme": chosen_palette if chosen_palette in HD2D_THEMES else "snow_pavilion",
                    "world": (eff_story_script or {}).get("world") or (world or chosen_palette),
                    "storyScript": eff_story_script,
                    "aspectRatio": dims["aspect_ratio"],
                    "width": dims["width"],
                    "height": dims["height"],
                    "pixelWidth": dims["pixel_width"],
                    "pixelHeight": dims["pixel_height"],
                    "fps": int(fps),
                    "durationSec": dur,
                    "songTitle": song_title,
                    "artist": artist,
                    "heroHeadline": song_title if (song_title.startswith("《") and song_title.endswith("》")) else f"《{song_title}》",
                    "artistSubtitle": f"{artist} · {VIBE_ENGINES[engine]['name']}",
                    "posterMode": False,
                    "artisanRestraint": bool(artisan_restraint),
                    "lyricStyle": str(lyric_style or "auto"),
                    "showIntro": True,
                    "lyrics": lyrics or build_default_lyrics(song_title, artist, dur, engine),
                    "directorConfig": dir_webgl_cfg,
                }
                gl_info = page.evaluate("([cfg, env]) => window.VibeCinema.init(cfg, env)", [cfg, eff_env])
                if custom_js_path and engine == "hd2d_pixel_story":
                    load_res = page.evaluate("async (u) => await window.VibeCinema.loadCustomScene(u)", "/custom_scene.js")
                    gl_info["hasCustomScene"] = bool((load_res or {}).get("loaded"))
                    gl_info["customSceneMeta"] = (load_res or {}).get("meta")

                max_frame = max(0, int(round(dur * fps)) - 1)
                for i, ts in enumerate(clean_ts):
                    f_idx = max(0, min(max_frame, int(round(ts * fps))))
                    data_url = page.evaluate("(idx) => window.VibeCinema.capturePngDataUrl(idx)", f_idx)
                    raw = _decode_data_url(data_url)
                    if indiv_dir:
                        fp = indiv_dir / f"shot_{i + 1:02d}_{ts:.2f}s.png"
                        fp.write_bytes(raw)
                        saved_frames.append(str(fp))
                    im = Image.open(io.BytesIO(raw)).convert("RGB")
                    lbl = (labels[i] if (labels and i < len(labels)) else f"Shot {i + 1}").strip()
                    captured_images.append((ts, lbl, im))

                if poster_png is not None:
                    p_out = Path(poster_png).resolve()
                    p_out.parent.mkdir(parents=True, exist_ok=True)
                    p_ts = poster_timestamp_sec if poster_timestamp_sec is not None else clean_ts[min(len(clean_ts) - 1, len(clean_ts) // 2)]
                    p_idx = max(0, min(max_frame, int(round(float(p_ts) * fps))))
                    p_cfg = dict(cfg)
                    p_cfg["posterMode"] = True
                    p_cfg["showIntro"] = False
                    page.evaluate("([cfg, env]) => window.VibeCinema.init(cfg, env)", [p_cfg, eff_env])
                    p_url = page.evaluate("(idx) => window.VibeCinema.capturePngDataUrl(idx)", p_idx)
                    p_out.write_bytes(_decode_data_url(p_url))
                    poster_saved = str(p_out)

                if page_errors:
                    raise RuntimeError(f"WebGL2 批量审片渲染出错：{'; '.join(page_errors[:4])}")
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()

    # 拼接带镜号与时间戳标注的高清审片网格图
    is_landscape = dims["width"] >= dims["height"]
    tile_w, tile_h = (480, 270) if is_landscape else (270, 480)
    eff_cols = max(1, min(int(cols or 4), len(captured_images)))
    rows = int(math.ceil(len(captured_images) / float(eff_cols)))
    pad = 14
    header_h = 52
    bar_h = 28
    grid_w = pad + eff_cols * (tile_w + pad)
    grid_h = header_h + pad + rows * (tile_h + bar_h + pad)

    canvas = Image.new("RGB", (grid_w, grid_h), (10, 14, 24))
    draw = ImageDraw.Draw(canvas)
    f_head = load_chinese_font(22)
    f_lbl = load_chinese_font(15)

    draw.rectangle([0, 0, grid_w, header_h], fill=(17, 24, 39))
    draw.text(
        (pad, 13),
        f"审片网格 · 《{song_title}》{(' - ' + artist) if artist else ''} | {dims['aspect_ratio']} | {len(captured_images)} 镜 · {dir_prof['id']}",
        fill=(241, 245, 249),
        font=f_head,
    )

    for idx, (ts, lbl, im) in enumerate(captured_images):
        r = idx // eff_cols
        c = idx % eff_cols
        x = pad + c * (tile_w + pad)
        y = header_h + pad + r * (tile_h + bar_h + pad)
        draw.rectangle([x, y, x + tile_w, y + bar_h], fill=(15, 23, 42))
        draw.text((x + 8, y + 5), f"#{idx + 1:02d} · {ts:.2f}s · {lbl}"[:36], fill=(56, 189, 248), font=f_lbl)
        resized = im.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        canvas.paste(resized, (x, y + bar_h))
        draw.rectangle([x, y, x + tile_w, y + bar_h + tile_h], outline=(51, 65, 85), width=2)

    if out_grid.suffix.lower() in (".jpg", ".jpeg"):
        canvas.save(out_grid, format="JPEG", quality=90)
    else:
        canvas.save(out_grid, format="PNG")

    return {
        "ok": True,
        "output_grid_path": str(out_grid),
        "grid_size": [grid_w, grid_h],
        "frame_count": len(captured_images),
        "timestamps_sec": clean_ts,
        "saved_frames": saved_frames,
        "poster_clean_path": poster_saved,
        "engine": engine,
        "director_style": dir_prof["id"],
        "aspect_ratio": dims["aspect_ratio"],
        "has_custom_scene": bool(custom_js_path),
        "webgl_info": gl_info,
    }


def render_vibe_cinema_mv(
    output_mp4: Path,
    song_title: str,
    artist: str = "",
    audio_path: Optional[Path] = None,
    envelope_path: Optional[Path] = None,
    engine: Optional[str] = None,
    palette: Optional[str] = None,
    mood_hint: str = "",
    recent_engines: Optional[List[str]] = None,
    duration_sec: Optional[float] = None,
    fps: int = 30,
    lyrics: Optional[List[Dict[str, Any]]] = None,
    poster_png: Optional[Path] = None,
    poster_frame_idx: Optional[int] = None,
    show_intro: bool = True,
    crf: int = 21,
    maxrate: str = "10M",
    jpeg_quality: float = 0.93,
    director_style: Optional[str] = None,
    recent_directors: Optional[List[str]] = None,
    artisan_restraint: bool = True,
    world: Optional[str] = None,
    narrative_arc: Optional[str] = None,
    story_script: Optional[Dict[str, Any]] = None,
    custom_scene_js: Optional[Path] = None,
    bayer_dither: float = 0.24,
    enable_multishot: bool = True,
    save_portfolio: bool = True,
    aspect_ratio: str = DEFAULT_ASPECT_RATIO,
    lyric_style: str = "auto",
) -> Dict[str, Any]:
    """
    端到端渲染电影级多引擎 WebGL2 Vibe Coding MV 成片 + 纯净大师封面（默认 16:9 1920×1080，兼容 9:16 1080×1920）。
    支持 Studio v7.0「一歌一世界」自动创意圣经路由 + 单曲 custom_scene.js 零复用热插拔。
    直接通过内存 JPEG 管道喂入 FFmpeg 同步封装原唱母带，零中间帧垃圾文件。
    """
    from playwright.sync_api import sync_playwright

    dims = resolve_aspect_dimensions(aspect_ratio)

    t0 = time.time()
    out_mp4 = Path(output_mp4).resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    poster_out = Path(poster_png).resolve() if poster_png else (out_mp4.parent / "poster_clean.png")
    resolved_audio: Optional[Path] = Path(audio_path).resolve() if audio_path else None
    custom_js_path: Optional[Path] = Path(custom_scene_js).resolve() if custom_scene_js else None

    # 1. 准备 30fps 音频频谱包络（先提取以获取真实时长与音频能量）
    envelope: Optional[Dict[str, Any]] = None
    if envelope_path and Path(envelope_path).is_file():
        envelope = json.loads(Path(envelope_path).read_text(encoding="utf-8-sig"))
        if duration_sec is not None and duration_sec > 0:
            envelope["duration_sec"] = min(float(envelope.get("duration_sec", duration_sec)), float(duration_sec))
            envelope["total_frames"] = max(1, int(round(envelope["duration_sec"] * fps)))
    elif resolved_audio and resolved_audio.is_file():
        save_env = out_mp4.parent / "audio_envelope.json"
        envelope = extract_30fps_audio_envelope(
            resolved_audio,
            fps=fps,
            max_duration_sec=duration_sec,
            save_json_path=save_env,
        )

    final_duration = float(
        duration_sec
        if (duration_sec and duration_sec > 0)
        else ((envelope or {}).get("duration_sec") or 12.0)
    )
    total_frames = max(1, int(round(final_duration * fps)))
    if envelope and envelope.get("bass"):
        env_len = len(envelope["bass"])
        if not duration_sec:
            total_frames = min(total_frames, env_len)
        elif env_len > 0 and env_len < total_frames:
            # 当原音频（如 26s 官方高潮切片）短于微电影目标时长（如 60s）时，无缝循环扩展 30fps 频谱包络防后半程视觉冻结
            reps = (total_frames // env_len) + 2
            for k in ("bass", "mid", "high", "rms", "kick", "bands"):
                seq = envelope.get(k)
                if isinstance(seq, list) and seq:
                    envelope[k] = (seq * reps)[:total_frames]
            envelope["duration_sec"] = round(total_frames / float(fps), 3)
            envelope["total_frames"] = total_frames

    # 1.2 Studio v7.0 一歌一世界创意圣经路由（完全保留老 rain_station / sunset_seaside 显式指定兼容性）
    song_bible: Optional[Dict[str, Any]] = None
    explicit_legacy_theme = (
        (not engine or engine == "hd2d_pixel_story")
        and not world
        and not custom_js_path
        and palette in ("rain_station", "sunset_seaside")
    )
    if not engine or engine == "hd2d_pixel_story":
        meta = VIBE_ENGINES["hd2d_pixel_story"]
        if explicit_legacy_theme:
            route = {
                "engine": "hd2d_pixel_story",
                "engine_name": meta["name"],
                "palette": str(palette),
                "skills": list(meta["skills"]),
                "rotated": False,
                "reason": f"显式指定经典 HD-2D 剧场 {palette}",
            }
        else:
            hist_override = (
                [{"world": w} for w in recent_engines if w]
                if recent_engines is not None
                else None
            )
            pref_w = world or (palette if palette in BESPOKE_WORLDS else None)
            song_bible = build_song_creative_bible(
                song_title=song_title,
                artist=artist,
                mood_hint=mood_hint,
                lyrics=lyrics,
                duration_sec=final_duration,
                audio_path=str(resolved_audio) if (resolved_audio and resolved_audio.is_file()) else None,
                preferred_world=pref_w,
                preferred_arc=narrative_arc,
                preferred_director=director_style if (director_style and director_style != "auto") else None,
                recent_history=hist_override,
                bayer_dither=bayer_dither,
                enable_multishot=enable_multishot,
            )
            route = {
                "engine": "hd2d_pixel_story",
                "engine_name": f"{meta['name']} · {song_bible['world_name']}",
                "palette": song_bible["world"],
                "skills": list(meta["skills"]),
                "rotated": bool(song_bible["world_rotated"]),
                "reason": song_bible["world_reason"],
            }
    else:
        route = select_vibe_engine(
            song_title=song_title,
            artist=artist,
            mood_hint=mood_hint,
            recent_engines=recent_engines,
            preferred_engine=engine,
            preferred_palette=palette,
        )
    chosen_engine = route["engine"]
    chosen_palette = route["palette"]
    eff_story_script = story_script or (song_bible["story_script"] if song_bible else None)

    if lyrics is not None:
        if isinstance(lyrics, str) or (isinstance(lyrics, list) and lyrics and isinstance(lyrics[0], str)):
            final_lyrics = align_lyrics_to_structure(
                lyrics,
                audio_path=str(resolved_audio) if (resolved_audio and resolved_audio.is_file()) else None,
                duration_sec=final_duration,
            ).get("lyrics") or []
        else:
            final_lyrics = lyrics
    else:
        final_lyrics = build_default_lyrics(song_title, artist, final_duration, chosen_engine)

    portfolio_info: Optional[Dict[str, Any]] = None
    if save_portfolio and song_bible and song_bible.get("director_score"):
        try:
            portfolio_info = save_song_portfolio(
                song_title=song_title,
                artist=artist,
                director_score=song_bible["director_score"],
                song_bible=song_bible,
                lyrics=final_lyrics,
                custom_scene_js=custom_js_path,
            )
        except Exception:
            portfolio_info = None

    # 1.5 调用大师级导演编排引擎生成 6 大电影大师光学配置与 R4 最强 Slam 拍点护栏
    effective_dir_pref = (
        director_style
        if (director_style and director_style != "auto")
        else (song_bible["director_style"] if song_bible else "auto")
    )
    director_plan = build_director_shotlist(
        song_title=song_title,
        artist=artist,
        mood_hint=mood_hint,
        director_style=effective_dir_pref,
        duration_sec=final_duration,
        scene_count=8,
        audio_path=str(resolved_audio) if (resolved_audio and resolved_audio.is_file()) else None,
        recent_directors=recent_directors,
    )
    dir_webgl_cfg = director_plan["webgl_director_config"]

    # 2. 启动本机离线 Three.js 伺服 + Playwright WebGL2 Chrome + GPU/异步并行编码管道
    # 针对 60s 与 3~5 分钟全曲长片自动适配码率并强制标准 tv-range yuv420p，一步直通 fast_remux 零二压损画质！
    eff_crf = max(int(crf), 22) if final_duration > 45.0 else int(crf)
    if final_duration > 90.0 and str(maxrate).upper() == "10M":
        eff_maxrate = "4.2M"
        eff_bufsize = "8.4M"
    elif final_duration > 45.0 and str(maxrate).upper() == "10M":
        eff_maxrate = "4.8M"
        eff_bufsize = "9.6M"
    else:
        eff_maxrate = str(maxrate)
        eff_bufsize = "9.6M" if final_duration > 45.0 else "16M"
    hw_info = detect_best_h264_encoder()
    chosen_vcodec = hw_info.get("encoder") or "libx264"

    server, base_url, _ = _start_local_vendor_server(custom_scene_js=custom_js_path)
    gl_info: Dict[str, Any] = {}
    ffmpeg_cmd = [
        FFMPEG_EXE,
        "-y",
        "-v",
        "error",
        "-f",
        "image2pipe",
        "-vcodec",
        "mjpeg",
        "-framerate",
        str(fps),
        "-i",
        "-",
    ]
    if resolved_audio and resolved_audio.is_file():
        # 使用 -stream_loop -1 防止短音频提前耗尽触发 -shortest 关闭 stdin 导致 Broken pipe 崩溃
        ffmpeg_cmd += ["-stream_loop", "-1", "-i", str(resolved_audio)]

    exact_out_sec = total_frames / float(fps)
    fade_out_d = round(min(1.6, max(0.25, exact_out_sec * 0.18)), 3)
    fade_out_st = round(max(0.0, exact_out_sec - fade_out_d), 3)

    # 强制转为标准 tv-range yuv420p，避免 JPEG full-range 导致的 yuvj420p 触发后续重复重编码
    ffmpeg_cmd += [
        "-t",
        f"{exact_out_sec:.3f}",
        "-vf",
        "scale=in_range=full:out_range=tv,format=yuv420p",
        "-color_range",
        "tv",
        "-c:v",
        chosen_vcodec,
    ]
    if chosen_vcodec == "h264_nvenc":
        ffmpeg_cmd += ["-preset", "p4", "-rc", "vbr", "-cq", str(eff_crf), "-b:v", "0", "-maxrate", eff_maxrate, "-bufsize", eff_bufsize]
    elif chosen_vcodec == "h264_amf":
        ffmpeg_cmd += ["-quality", "balanced", "-b:v", eff_maxrate, "-maxrate", eff_maxrate, "-bufsize", eff_bufsize]
    else:
        ffmpeg_cmd += ["-preset", "fast", "-crf", str(eff_crf), "-maxrate", eff_maxrate, "-bufsize", eff_bufsize]

    ffmpeg_cmd += [
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(fps),
        "-movflags",
        "+faststart",
    ]
    if resolved_audio and resolved_audio.is_file():
        ffmpeg_cmd += [
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-af", f"afade=t=out:st={fade_out_st:.3f}:d={fade_out_d:.3f}",
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "44100",
        ]
    else:
        ffmpeg_cmd += ["-an"]
    ffmpeg_cmd.append(str(out_mp4))

    ff_proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    frame_queue: "queue.Queue[Optional[str]]" = queue.Queue(maxsize=32)
    writer_err: List[BaseException] = []
    cancel_evt = threading.Event()

    def _pipe_writer() -> None:
        assert ff_proc.stdin is not None
        try:
            while not cancel_evt.is_set():
                try:
                    b64_item = frame_queue.get(timeout=0.25)
                except queue.Empty:
                    continue
                if b64_item is None:
                    break
                ff_proc.stdin.write(base64.b64decode(b64_item))
        except BaseException as exc:  # noqa: BLE001
            if not cancel_evt.is_set():
                writer_err.append(exc)
        finally:
            try:
                if ff_proc.stdin and not ff_proc.stdin.closed:
                    ff_proc.stdin.close()
            except Exception:
                pass

    writer_thread = threading.Thread(target=_pipe_writer, daemon=True)
    writer_thread.start()

    try:
        with sync_playwright() as p:
            browser, page, page_errors = _launch_webgl_page(
                p,
                _engine_entry_url(base_url, chosen_engine),
                width=dims["width"],
                height=dims["height"],
            )
            try:
                cfg = {
                    "engine": chosen_engine,
                    "palette": chosen_palette,
                    "theme": chosen_palette if chosen_palette in HD2D_THEMES else "snow_pavilion",
                    "world": (eff_story_script or {}).get("world") or (world or chosen_palette),
                    "storyScript": eff_story_script,
                    "aspectRatio": dims["aspect_ratio"],
                    "width": dims["width"],
                    "height": dims["height"],
                    "pixelWidth": dims["pixel_width"],
                    "pixelHeight": dims["pixel_height"],
                    "fps": int(fps),
                    "durationSec": round(total_frames / float(fps), 3),
                    "songTitle": song_title,
                    "artist": artist or "原唱",
                    "heroHeadline": song_title if (song_title.startswith("《") and song_title.endswith("》")) else f"《{song_title}》",
                    "artistSubtitle": f"{artist or '原唱'} · {route['engine_name']}",
                    "posterMode": False,
                    "artisanRestraint": bool(artisan_restraint),
                    "lyricStyle": str(lyric_style or "auto"),
                    "showIntro": bool(show_intro),
                    "lyrics": final_lyrics,
                    "directorConfig": dir_webgl_cfg,
                }
                gl_info = page.evaluate("([cfg, env]) => window.VibeCinema.init(cfg, env)", [cfg, envelope])
                if not gl_info or not gl_info.get("isWebGL2"):
                    raise RuntimeError(f"浏览器未成功启用 WebGL2 上下文：{gl_info}")
                if custom_js_path and chosen_engine == "hd2d_pixel_story":
                    load_res = page.evaluate("async (u) => await window.VibeCinema.loadCustomScene(u)", "/custom_scene.js")
                    gl_info["hasCustomScene"] = bool((load_res or {}).get("loaded"))
                    gl_info["customSceneMeta"] = (load_res or {}).get("meta")

                # 微批 IPC (每批 6 帧) + 后台异步解码写入线程：GPU 渲染与 H.264 硬件编码 100% 流水线并发！
                has_batch_fn = bool(page.evaluate("() => typeof window.VibeCinema.captureJpegBatch === 'function'"))
                batch_size = 6 if has_batch_fn else 1
                idx = 0
                next_log = 150
                while idx < total_frames:
                    if writer_err:
                        raise RuntimeError(f"FFmpeg 异步管道写入异常：{writer_err[0]}")
                    cnt = min(batch_size, total_frames - idx)
                    if has_batch_fn:
                        b64_list = page.evaluate(
                            "([s, c, q]) => window.VibeCinema.captureJpegBatch(s, c, q)",
                            [idx, cnt, float(jpeg_quality)],
                        )
                        for b64_s in b64_list:
                            frame_queue.put(b64_s)
                    else:
                        data_url = page.evaluate(
                            "([i, q]) => window.VibeCinema.captureJpegDataUrl(i, q)",
                            [idx, float(jpeg_quality)],
                        )
                        frame_queue.put(data_url[data_url.find(",") + 1 :])
                    idx += cnt
                    if idx >= next_log or idx == total_frames:
                        elapsed = time.time() - t0
                        sys.stderr.write(
                            f"[vibe_cinema] {chosen_engine} ({chosen_vcodec}) 进度 {idx}/{total_frames} 帧 "
                            f"({idx / max(0.01, elapsed):.1f} fps)\n"
                        )
                        sys.stderr.flush()
                        next_log = idx + 150

                frame_queue.put(None)
                writer_thread.join(timeout=60)
                if writer_err:
                    raise RuntimeError(f"FFmpeg 异步管道写入异常：{writer_err[0]}")

                # 3. 紧接着在同一 WebGL2 上下文导出纯净无字大师封面 (poster_clean.png)
                p_idx = int(poster_frame_idx) if poster_frame_idx is not None else min(
                    total_frames - 1, max(1, int(total_frames * 0.45))
                )
                poster_cfg = dict(cfg)
                poster_cfg["posterMode"] = True
                poster_cfg["showIntro"] = False
                page.evaluate("([cfg, env]) => window.VibeCinema.init(cfg, env)", [poster_cfg, envelope])
                poster_url = page.evaluate("(idx) => window.VibeCinema.capturePngDataUrl(idx)", p_idx)
                poster_out.parent.mkdir(parents=True, exist_ok=True)
                poster_out.write_bytes(_decode_data_url(poster_url))

                if page_errors:
                    raise RuntimeError(f"WebGL2 渲染期间出现前端错误：{'; '.join(page_errors[:4])}")
            finally:
                browser.close()
    except Exception:
        cancel_evt.set()
        try:
            frame_queue.put_nowait(None)
        except Exception:
            pass
        try:
            if ff_proc.stdin and not ff_proc.stdin.closed:
                ff_proc.stdin.close()
        except Exception:
            pass
        ff_proc.kill()
        ff_proc.wait(timeout=10)
        raise
    finally:
        server.shutdown()
        server.server_close()

    _, stderr_bytes = ff_proc.communicate(timeout=120)
    if ff_proc.returncode != 0 or not out_mp4.is_file():
        raise RuntimeError(
            f"FFmpeg 封装失败 (rc={ff_proc.returncode})：{stderr_bytes.decode('utf-8', 'ignore')[:500]}"
        )

    probe = inspect_video(str(out_mp4))
    elapsed_total = round(time.time() - t0, 2)
    return {
        "ok": True,
        "video_path": str(out_mp4),
        "poster_clean_path": str(poster_out),
        "engine": chosen_engine,
        "engine_name": route["engine_name"],
        "palette": chosen_palette,
        "world": (song_bible or {}).get("world") or chosen_palette,
        "world_name": (song_bible or {}).get("world_name") or route["engine_name"],
        "narrative_arc": (song_bible or {}).get("narrative_arc") or "epic_reunion",
        "narrative_arc_name": (song_bible or {}).get("narrative_arc_name") or "",
        "has_custom_scene": bool(custom_js_path),
        "bayer_dither": float(bayer_dither),
        "enable_multishot": bool(enable_multishot),
        "director_score": (song_bible or {}).get("director_score"),
        "character_bank": (song_bible or {}).get("character_bank"),
        "portfolio": portfolio_info,
        "song_bible": song_bible,
        "skills_fused": list(dict.fromkeys([*route["skills"], *director_plan["director_profile"]["skills_fused"]])),
        "route_reason": route["reason"],
        "rotated": route["rotated"],
        "director_style": director_plan["director_profile"]["id"],
        "director_name": director_plan["director_profile"]["name"],
        "director_audit": director_plan["aesthetic_audit"],
        "webgl_info": gl_info,
        "total_frames": total_frames,
        "fps": fps,
        "aspect_ratio": dims["aspect_ratio"],
        "duration_sec": probe.get("duration_sec", round(total_frames / float(fps), 2)),
        "width": probe.get("width", dims["width"]),
        "height": probe.get("height", dims["height"]),
        "has_audio": bool(probe.get("has_valid_audio") or probe.get("has_audio_stream")),
        "elapsed_sec": elapsed_total,
    }


def _cli() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Douyin Autopilot Studio v5.0 电影级多引擎 WebGL2 渲染器")
    parser.add_argument("--output", required=True, help="输出 MP4 路径（或 --preview-only 时为 PNG 路径）")
    parser.add_argument("--song-title", required=True, help="歌曲名")
    parser.add_argument("--artist", default="", help="歌手名")
    parser.add_argument("--audio", default="", help="原唱母带音频路径 (.wav/.mp3)")
    parser.add_argument("--envelope", default="", help="可选：已有 30fps audio_envelope.json 路径")
    parser.add_argument("--engine", default="", help="可选：强制引擎 chladni_cosmic / cyber_fisheye_3d / vinyl_tyndall_cinema")
    parser.add_argument("--palette", default="", help="可选：强制配色或剧场")
    parser.add_argument("--world", default="", help=f"可选：指定专属电影世界 ({' / '.join(WORLD_ORDER)})")
    parser.add_argument("--narrative-arc", default="", help=f"可选：指定情感叙事结局弧 ({' / '.join(NARRATIVE_ARCS.keys())})")
    parser.add_argument("--custom-scene-js", default="", help="可选：单曲定制 JS 场景模块路径（热插拔零复用）")
    parser.add_argument("--aspect-ratio", default=DEFAULT_ASPECT_RATIO, choices=["16:9", "9:16"], help="输出画幅比例：默认 16:9 (1920×1080)，兼容 9:16 (1080×1920)")
    parser.add_argument("--mood-hint", default="", help="可选：曲风情绪提示词")
    parser.add_argument("--director-style", default="auto", choices=["auto", *DIRECTOR_ORDER], help="可选：6大电影大师导演风格")
    parser.add_argument("--no-artisan-restraint", action="store_true", help="关闭真人独立作者留白模式（恢复声波条/报幕栏/歌词胶囊）")
    parser.add_argument("--duration", type=float, default=0.0, help="可选：截取时长（秒）")
    parser.add_argument("--lyrics-json", default="", help="可选：歌词 JSON 文件路径")
    parser.add_argument("--poster", default="", help="可选：纯净大师封面输出路径")
    parser.add_argument("--preview-only", action="store_true", help="仅渲染单帧 PNG 校验")
    parser.add_argument("--frame", type=int, default=180, help="单帧预览时的帧索引")
    parser.add_argument("--poster-mode", action="store_true", help="单帧预览时启用纯净无字封面模式")
    args = parser.parse_args()

    lyrics_data = None
    if args.lyrics_json and Path(args.lyrics_json).is_file():
        lyrics_data = json.loads(Path(args.lyrics_json).read_text(encoding="utf-8-sig"))

    custom_js = Path(args.custom_scene_js) if args.custom_scene_js else None

    if args.preview_only:
        res = render_engine_preview_frame(
            output_png=Path(args.output),
            engine=args.engine or "hd2d_pixel_story",
            palette=args.palette or None,
            song_title=args.song_title,
            artist=args.artist,
            frame_idx=args.frame,
            poster_mode=args.poster_mode,
            lyrics=lyrics_data,
            duration_sec=args.duration if args.duration and args.duration > 0 else 60.0,
            director_style=args.director_style,
            artisan_restraint=not bool(args.no_artisan_restraint),
            world=args.world or None,
            narrative_arc=args.narrative_arc or None,
            mood_hint=args.mood_hint,
            custom_scene_js=custom_js,
            aspect_ratio=args.aspect_ratio,
        )
    else:
        res = render_vibe_cinema_mv(
            output_mp4=Path(args.output),
            song_title=args.song_title,
            artist=args.artist,
            audio_path=Path(args.audio) if args.audio else None,
            envelope_path=Path(args.envelope) if args.envelope else None,
            engine=args.engine or None,
            palette=args.palette or None,
            mood_hint=args.mood_hint,
            duration_sec=args.duration if args.duration > 0 else None,
            lyrics=lyrics_data,
            poster_png=Path(args.poster) if args.poster else None,
            director_style=args.director_style,
            artisan_restraint=not bool(args.no_artisan_restraint),
            world=args.world or None,
            narrative_arc=args.narrative_arc or None,
            custom_scene_js=custom_js,
            aspect_ratio=args.aspect_ratio,
        )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
