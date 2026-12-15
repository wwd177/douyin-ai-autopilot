# -*- coding: utf-8 -*-
"""
纯 CLI FFmpeg 秒级多分镜混剪与 ASS 爆款花字烧录引擎（fast_edit_cli.py）。

彻底替代慢吞吞的桌面 GUI computer-use 剪辑操作：
- 支持图片与视频片段混合编排（Storyboard JSON）；
- 图片自动平滑 Ken Burns 运镜（zoom_in / zoom_out / pan_right / pan_left / static）；
- 统一 timebase (30000) 杜绝 FFmpeg xfade 拼接报错，支持 fade / smoothleft / circleopen / dissolve / none 转场；
- 原生 libass 烧录中文粗体双层描边 ASS 爆款花字字幕（在隔离 cwd 使用相对路径 ass=subtitles.ass，规避 Windows 盘符冒号转义坑）；
- 无缝集成 bgm_mixer.py 秒级混入 4 首免版权立体声曲风或本地音频文件，1~3 秒零 GUI 直出 1080p 有声 MP4。
"""

import argparse
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from PIL import Image, ImageDraw

from bgm_mixer import mix_video_bgm  # noqa: E402
from cover_designer import load_chinese_font  # noqa: E402
from director_craft import (  # noqa: E402
    COLOR_GRADE_FILTERS,
    DIRECTOR_PROFILES,
    MASTER_MOTIONS,
    MASTER_TRANSITIONS,
    build_director_shotlist,
    normalize_director_style,
)
from inspect_media import FFMPEG_EXE, detect_best_h264_encoder, inspect_video  # noqa: E402

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi"}

VALID_MOTIONS = MASTER_MOTIONS
VALID_TRANSITIONS = set(MASTER_TRANSITIONS.keys())

# ASS 颜色为 &HAABBGGRR 格式
SUBTITLE_THEMES: Dict[str, Dict[str, Any]] = {
    "minimal": {
        # human-creator-craft 极简独立电影无框留白细字（柔和微投影、零荧光粗边）
        "primary": "&H00F4F6FA",
        "outline": "&H480A0D14",
        "back": "&H90000000",
        "bold": 0,
        "outline_w": 1.2,
        "shadow_d": 1.8,
        "size_ratio": 0.042,
        "spacing": 2.4,
    },
    "cyber": {
        "primary": "&H00FFFFFF",
        "outline": "&H0026180A",
        "back": "&H68552CFE",
    },
    "gold": {
        "primary": "&H0066DAFF",
        "outline": "&H00080C14",
        "back": "&H88000000",
    },
    "cinema": {
        "primary": "&H00F8FAFC",
        "outline": "&H000A0C12",
        "back": "&H80000000",
    },
    "warm": {
        "primary": "&H00E8F6FF",
        "outline": "&H001C263B",
        "back": "&H70000000",
    },
}


def _vcodec_args(use_enc: str, crf: int = 19) -> List[str]:
    if use_enc == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p3", "-rc", "vbr", "-cq", str(crf + 1), "-b:v", "0", "-maxrate", "10M", "-bufsize", "16M"]
    if use_enc == "h264_amf":
        return ["-c:v", "h264_amf", "-quality", "speed", "-b:v", "8M", "-maxrate", "10M", "-bufsize", "16M"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf)]


def _run_ffmpeg_video(
    cmd_builder,
    cwd: Optional[str] = None,
    timeout: int = 180,
    prefer_hw: bool = True,
) -> Tuple[int, str]:
    enc = (detect_best_h264_encoder().get("encoder") or "libx264") if prefer_hw else "libx264"
    code, err = _run_ffmpeg(cmd_builder(enc), cwd=cwd, timeout=timeout)
    if code != 0 and enc != "libx264":
        code, err = _run_ffmpeg(cmd_builder("libx264"), cwd=cwd, timeout=timeout)
    return code, err


def _run_ffmpeg(cmd: List[str], cwd: Optional[str] = None, timeout: int = 180) -> Tuple[int, str]:
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return proc.returncode, (proc.stderr or proc.stdout or "").strip()


def _format_ass_time(sec: float) -> str:
    s = max(0.0, float(sec))
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    rem = s % 60.0
    cs = int(round((rem - int(rem)) * 100))
    sec_i = int(rem)
    if cs >= 100:
        cs = 0
        sec_i += 1
    return f"{h}:{m:02d}:{sec_i:02d}.{cs:02d}"


def _escape_ass_text(text: str) -> str:
    return (
        str(text or "")
        .replace("\\", "\\\\")
        .replace("{", "(")
        .replace("}", ")")
        .replace("\r\n", "\\N")
        .replace("\n", "\\N")
        .strip()
    )


def _write_ass_file(
    subtitles: List[Dict[str, Any]],
    out_ass: Path,
    width: int,
    height: int,
    style_name: str = "minimal",
) -> Path:
    sname = (style_name or "minimal").lower()
    theme = SUBTITLE_THEMES.get(sname, SUBTITLE_THEMES["minimal"])
    is_portrait = height >= width
    size_ratio = float(theme.get("size_ratio") or (0.060 if is_portrait else 0.056))
    font_size = int(width * size_ratio) if is_portrait else int(height * size_ratio)
    margin_v = int(height * (0.145 if sname == "minimal" else 0.165)) if is_portrait else int(height * 0.085)
    margin_lr = int(width * 0.07)
    bold_flag = int(theme.get("bold", -1))
    outline_w = float(theme.get("outline_w", 4.5))
    shadow_d = float(theme.get("shadow_d", 2.5))
    spacing = float(theme.get("spacing", 1.5))

    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 1",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,Microsoft YaHei,{font_size},{theme['primary']},&H000000FF,{theme['outline']},{theme['back']},"
        f"{bold_flag},0,0,0,100,100,{spacing},0,1,{outline_w},{shadow_d},2,{margin_lr},{margin_lr},{margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    fade_ms = 260 if sname == "minimal" else 160
    for item in subtitles:
        txt = _escape_ass_text(item.get("text") or "")
        if not txt:
            continue
        st = float(item.get("start_sec") or 0.0)
        ed = float(item.get("end_sec") or (st + 2.5))
        if ed <= st + 0.05:
            ed = st + 0.5
        lines.append(
            f"Dialogue: 0,{_format_ass_time(st)},{_format_ass_time(ed)},Default,,0,0,0,,{{\\fad({fade_ms},{fade_ms})}}{txt}"
        )

    # UTF-8 BOM 确保 Windows libass 中文完美识别
    out_ass.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    return out_ass


def _render_image_segment(
    img_path: Path,
    out_mp4: Path,
    duration_sec: float,
    width: int,
    height: int,
    fps: int,
    motion: str,
) -> None:
    frames = max(2, int(round(duration_sec * fps)))
    den = max(1, frames - 1)
    m = motion if motion in VALID_MOTIONS else "zoom_in"

    if m == "static":
        vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps={fps},setsar=1,format=yuv420p"
        )
        code, err = _run_ffmpeg_video(
            lambda enc: [
                FFMPEG_EXE, "-y", "-loglevel", "error",
                "-loop", "1", "-t", f"{duration_sec:.3f}",
                "-i", str(img_path),
                "-f", "lavfi", "-t", f"{duration_sec:.3f}",
                "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-vf", vf,
                "-map", "0:v:0", "-map", "1:a:0",
                *_vcodec_args(enc, crf=19),
                "-video_track_timescale", "30000",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
                "-shortest", str(out_mp4),
            ]
        )
    else:
        # 按运镜最大放大倍率精确设定缓冲分辨率（1.25×~1.35×），兼顾丝滑无锯齿与 1.45× 渲染提速
        buf_scale = 1.35 if m in ("crash_zoom", "dolly_zoom") else 1.25
        buf_w = (int(width * buf_scale) // 2) * 2
        buf_h = (int(height * buf_scale) // 2) * 2
        exact_dur = frames / float(fps)
        # 余弦平滑缓动曲线 p = 0.5 - 0.5*cos(PI*on/den)，贯彻迪士尼 Slow In / Slow Out 与 R2 法则
        ease = f"(0.5-0.5*cos(PI*on/{den}))"
        if m == "zoom_in":
            zp = f"zoompan=z='min(1.20,1+0.18*{ease})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}"
        elif m == "zoom_out":
            zp = f"zoompan=z='max(1.0,1.18-0.18*{ease})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}"
        elif m == "breathing_dolly":
            zp = f"zoompan=z='1.02+0.12*{ease}':x='iw/2-(iw/zoom/2)':y='max(0,min(ih-ih/zoom,ih/2-(ih/zoom/2)+ih*0.015*sin(2*PI*on/{den})))':d={frames}:s={width}x{height}:fps={fps}"
        elif m == "dolly_zoom":
            # 希区柯克心理拉扯变焦：先疾推逼近心理顶点再失重反拉
            zp = f"zoompan=z='1.02+0.26*sin(PI*on/{den})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}"
        elif m == "crash_zoom":
            # 诺兰重拍冲击快推：蓄力后指数急推
            zp = f"zoompan=z='min(1.32,1+0.30*pow(on/{den},2.6))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}"
        elif m == "crane_up":
            zp = f"zoompan=z='1.18-0.12*{ease}':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*(1-{ease})':d={frames}:s={width}x{height}:fps={fps}"
        elif m == "crane_down":
            zp = f"zoompan=z='1.16':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*{ease}':d={frames}:s={width}x{height}:fps={fps}"
        elif m == "whip_pan_right":
            zp = f"zoompan=z='1.22':x='(iw-iw/zoom)*pow(on/{den},2.8)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}"
        elif m == "whip_pan_left":
            zp = f"zoompan=z='1.22':x='(iw-iw/zoom)*(1-pow(on/{den},2.8))':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}"
        elif m == "arc_drift":
            zp = f"zoompan=z='1.18':x='(iw-iw/zoom)*{ease}':y='(ih-ih/zoom)*(0.5-0.30*sin(PI*on/{den}))':d={frames}:s={width}x{height}:fps={fps}"
        elif m == "pan_right":
            zp = f"zoompan=z='1.16':x='(iw-iw/zoom)*{ease}':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}"
        else:  # pan_left
            zp = f"zoompan=z='1.16':x='(iw-iw/zoom)*(1-{ease})':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}"

        vf = (
            f"scale={buf_w}:{buf_h}:force_original_aspect_ratio=increase,"
            f"crop={buf_w}:{buf_h},{zp},setsar=1,format=yuv420p"
        )
        code, err = _run_ffmpeg_video(
            lambda enc: [
                FFMPEG_EXE, "-y", "-loglevel", "error",
                "-i", str(img_path),
                "-f", "lavfi", "-t", f"{exact_dur:.3f}",
                "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-vf", vf,
                "-map", "0:v:0", "-map", "1:a:0",
                "-frames:v", str(frames),
                *_vcodec_args(enc, crf=19),
                "-video_track_timescale", "30000",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
                "-shortest", str(out_mp4),
            ]
        )

    if code != 0 or not out_mp4.is_file():
        raise RuntimeError(f"图片分镜渲染失败 ({img_path.name}): {err}")


def _render_video_segment(
    vid_path: Path,
    out_mp4: Path,
    start_sec: float,
    duration_sec: Optional[float],
    width: int,
    height: int,
    fps: int,
    fit: str = "cover",
    volume: float = 1.0,
) -> Tuple[float, bool]:
    info = inspect_video(str(vid_path))
    if not info.get("ok"):
        raise RuntimeError(f"视频分镜探测失败 ({vid_path.name}): {info.get('error')}")

    src_dur = max(0.3, float(info.get("duration_sec") or 2.0))
    st = max(0.0, min(float(start_sec or 0.0), max(0.0, src_dur - 0.25)))
    avail = max(0.25, src_dur - st)
    use_dur = min(avail, float(duration_sec)) if duration_sec else avail
    vol = max(0.0, min(2.5, float(volume)))

    if fit == "contain":
        vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
            f"fps={fps},setsar=1,format=yuv420p"
        )
    else:
        vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps={fps},setsar=1,format=yuv420p"
        )

    keep_src_audio = bool(info.get("has_audio_stream")) and vol > 0.0
    if keep_src_audio:
        af = f"aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={vol:.3f}"
        cmd = [
            FFMPEG_EXE, "-y", "-loglevel", "error",
            "-ss", f"{st:.3f}",
            "-t", f"{use_dur:.3f}",
            "-i", str(vid_path),
            "-map", "0:v:0", "-map", "0:a:0",
            "-vf", vf,
            "-af", af,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-video_track_timescale", "30000",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
            "-shortest", str(out_mp4),
        ]
        has_real_audio = bool(info.get("has_valid_audio"))
    else:
        cmd = [
            FFMPEG_EXE, "-y", "-loglevel", "error",
            "-ss", f"{st:.3f}",
            "-t", f"{use_dur:.3f}",
            "-i", str(vid_path),
            "-f", "lavfi", "-t", f"{use_dur:.3f}",
            "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-map", "0:v:0", "-map", "1:a:0",
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-video_track_timescale", "30000",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            "-shortest", str(out_mp4),
        ]
        has_real_audio = False

    code, err = _run_ffmpeg(cmd)
    if code != 0 or not out_mp4.is_file():
        raise RuntimeError(f"视频分镜标准化失败 ({vid_path.name}): {err}")
    return use_dur, has_real_audio


def _render_text_card_png(
    out_png: Path,
    width: int,
    height: int,
    card_title: str = "",
    card_body: str = "",
    theme: str = "cyber",
    scene_index: int = 0,
) -> Path:
    """在无外部素材时自动绘制高审美 1080p 视觉分镜卡，支持动态运镜与转场直出。"""
    t = (theme or "cyber").strip().lower()
    palettes = {
        "cyber": ((10, 16, 36), (34, 14, 58), (37, 244, 238), (254, 44, 85), (255, 255, 255)),
        "gold": ((14, 12, 10), (42, 30, 14), (245, 190, 66), (255, 224, 130), (255, 244, 214)),
        "cinema": ((8, 12, 20), (22, 30, 46), (148, 163, 184), (245, 158, 11), (248, 250, 252)),
        "warm": ((44, 24, 34), (78, 42, 46), (254, 138, 113), (255, 214, 165), (255, 250, 242)),
    }
    c1, c2, accent1, accent2, fg = palettes.get(t, palettes["cyber"])
    if scene_index % 2 == 1:
        c1, c2 = c2, c1

    img = Image.new("RGB", (width, height), c1)
    draw = ImageDraw.Draw(img)
    step = max(8, height // 120)
    for y in range(0, height, step):
        r_ratio = y / float(max(1, height))
        rgb = (
            int(c1[0] * (1.0 - r_ratio) + c2[0] * r_ratio),
            int(c1[1] * (1.0 - r_ratio) + c2[1] * r_ratio),
            int(c1[2] * (1.0 - r_ratio) + c2[2] * r_ratio),
        )
        draw.rectangle([0, y, width, min(height, y + step)], fill=rgb)

    # 科技/氛围几何光环与网格线条
    cx, cy = width // 2, int(height * 0.42)
    rad = int(min(width, height) * 0.34)
    draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=accent1, width=max(4, width // 140))
    rad2 = int(rad * 0.78)
    draw.ellipse([cx - rad2, cy - rad2, cx + rad2, cy + rad2], outline=accent2, width=max(3, width // 200))

    bar_w = int(width * 0.22)
    draw.rounded_rectangle(
        [cx - bar_w // 2, int(height * 0.24), cx + bar_w // 2, int(height * 0.24) + 8],
        radius=4,
        fill=accent1,
    )

    title_str = str(card_title or "").strip()
    body_str = str(card_body or "").strip()
    title_font = load_chinese_font(max(36, int(width * 0.072)), bold=True)
    body_font = load_chinese_font(max(24, int(width * 0.042)), bold=False)

    def _draw_centered_wrapped(text: str, font, center_y: int, fill_rgb: tuple, max_w: int) -> None:
        if not text:
            return
        lines: List[str] = []
        cur = ""
        for ch in text:
            cand = cur + ch
            bb = draw.textbbox((0, 0), cand, font=font)
            if (bb[2] - bb[0]) <= max_w or not cur:
                cur = cand
            else:
                lines.append(cur)
                cur = ch
        if cur:
            lines.append(cur)
        lines = lines[:3]
        line_h = int(font.size * 1.38)
        y0 = center_y - (line_h * len(lines)) // 2
        for idx_l, ln in enumerate(lines):
            bb = draw.textbbox((0, 0), ln, font=font)
            tw = bb[2] - bb[0]
            tx = (width - tw) // 2 - bb[0]
            ty = y0 + idx_l * line_h
            draw.text((tx + 3, ty + 4), ln, font=font, fill=(6, 9, 16))
            draw.text((tx, ty), ln, font=font, fill=fill_rgb)

    if title_str:
        _draw_centered_wrapped(title_str, title_font, int(height * 0.42), fg, int(width * 0.80))
    if body_str:
        _draw_centered_wrapped(body_str, body_font, int(height * 0.56), accent2, int(width * 0.78))

    img.save(out_png, format="PNG")
    return out_png


def align_scenes_to_beats(
    scenes: List[Dict[str, Any]],
    beat_times: List[float],
    transition_sec: float = 0.35,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    v4.0 音乐节拍自动卡点对齐器：
    将每个分镜的切换点就近吸附至原曲真实强拍（beat_times），保证单镜最短时长不低于安全阈值。
    """
    cloned = [dict(sc) for sc in scenes]
    beats = sorted({round(float(b), 3) for b in (beat_times or []) if float(b) >= 0.0})
    if len(cloned) <= 1 or len(beats) < 2:
        return cloned, {"enabled": False, "reason": "单镜或无有效节拍点"}

    raw_durs = [max(0.8, float(sc.get("duration_sec") or 3.0)) for sc in cloned]
    eff_t = max(0.0, float(transition_sec))
    min_seg = max(1.1, eff_t * 2.5 + 0.25)

    # 计算原始视觉切换时间点（考虑转场重叠）
    boundaries: List[float] = [0.0]
    acc = 0.0
    for idx, d in enumerate(raw_durs):
        acc += d if idx == 0 else max(0.4, d - eff_t)
        boundaries.append(round(acc, 3))
    total_visual = boundaries[-1]

    snapped: List[float] = [0.0]
    for b_idx in range(1, len(boundaries) - 1):
        ideal = boundaries[b_idx]
        prev_b = snapped[-1]
        remaining_segs = (len(boundaries) - 1) - b_idx
        max_allowed = total_visual - remaining_segs * max(0.8, min_seg - eff_t)
        min_allowed = prev_b + max(0.8, min_seg - eff_t)
        valid_beats = [bt for bt in beats if min_allowed <= bt <= max_allowed]
        if valid_beats:
            best_bt = min(valid_beats, key=lambda bt: abs(bt - ideal))
            snapped.append(round(best_bt, 3))
        else:
            snapped.append(round(max(min_allowed, min(max_allowed, ideal)), 3))
    snapped.append(round(max(snapped[-1] + max(0.8, min_seg - eff_t), total_visual), 3))

    aligned_durs: List[float] = []
    for idx in range(len(cloned)):
        span = snapped[idx + 1] - snapped[idx]
        seg_d = round(span + (eff_t if idx > 0 else 0.0), 3)
        seg_d = max(min_seg, seg_d)
        cloned[idx]["duration_sec"] = seg_d
        aligned_durs.append(seg_d)

    return cloned, {
        "enabled": True,
        "snapped_boundaries_sec": snapped,
        "aligned_durations_sec": aligned_durs,
        "beat_count_used": len(beats),
    }


def render_fast_edit(
    spec: Dict[str, Any],
    output_mp4: str,
    cover_out_png: str = "",
) -> Dict[str, Any]:
    """
    执行纯 CLI 多分镜混剪 + 转场 + ASS 花字字幕 + 免版权/本地/智能热歌节拍卡点 BGM 混音。
    """
    started = time.monotonic()
    scenes = [dict(sc) for sc in (spec.get("scenes") or [])]
    if not scenes:
        raise ValueError("spec.scenes 不能为空，请至少提供 1 个图片或视频分镜。")

    # 强制宽高偶数对齐，杜绝奇数分辨率在 libx264 / yuv420p 编码下触发 width not divisible by 2 崩溃
    width = max(2, (int(spec.get("width") or 1920) // 2) * 2)
    height = max(2, (int(spec.get("height") or 1080) // 2) * 2)
    fps = int(spec.get("fps") or 30)
    director_style_req = normalize_director_style(spec.get("director_style"))
    director_plan: Optional[Dict[str, Any]] = None
    if director_style_req and (director_style_req == "auto" or director_style_req in DIRECTOR_PROFILES):
        est_init = sum(max(0.8, float(sc.get("duration_sec") or 3.0)) for sc in scenes)
        director_plan = build_director_shotlist(
            song_title=str(spec.get("song_title") or spec.get("title") or ""),
            artist=str(spec.get("artist") or ""),
            mood_hint=str(spec.get("mood_hint") or ""),
            director_style=director_style_req,
            duration_sec=est_init,
            scene_count=len(scenes),
            scenes=scenes,
        )
        # 将大师导演生成的运镜与逐切点异构转场安全回填到未显式指定的分镜上
        ov = director_plan["fast_edit_overrides"]
        scenes = ov["scenes"]
        if not spec.get("color_grade"):
            spec = dict(spec)
            spec["color_grade"] = ov["color_grade"]
        if spec.get("letterbox") is None:
            spec = dict(spec)
            spec["letterbox"] = ov["letterbox"]
        if spec.get("step_print") is None and ov.get("step_print"):
            spec = dict(spec)
            spec["step_print"] = ov["step_print"]

    transition = str(spec.get("transition") or ("fade" if not director_plan else director_plan["fast_edit_overrides"]["transition"])).strip().lower()
    if transition not in VALID_TRANSITIONS:
        transition = "fade"
    trans_sec_req = max(
        0.0,
        float(
            spec.get("transition_sec")
            if spec.get("transition_sec") is not None
            else (director_plan["fast_edit_overrides"]["transition_sec"] if director_plan else 0.35)
        ),
    )
    color_grade = str(spec.get("color_grade") or "none").strip().lower()
    if color_grade not in COLOR_GRADE_FILTERS:
        color_grade = "none"
    letterbox = bool(spec.get("letterbox", False))
    step_print = max(0.0, min(1.0, float(spec.get("step_print") or 0.0)))
    audio_ducking = bool(spec.get("audio_ducking", False))
    artisan_restraint = bool(spec.get("artisan_restraint", False))
    subtitle_style = str(spec.get("subtitle_style") or ("minimal" if artisan_restraint else "cyber")).strip().lower()
    if subtitle_style not in SUBTITLE_THEMES:
        subtitle_style = "minimal" if artisan_restraint else "cyber"
    bgm_preset = str(spec.get("bgm_preset") or "").strip().lower()
    bgm_file = str(spec.get("bgm_file") or "").strip()
    smart_bgm_query = str(spec.get("smart_bgm_query") or "").strip()
    beat_sync_req = bool(spec.get("beat_sync", False))
    bgm_volume = float(spec.get("bgm_volume") if spec.get("bgm_volume") is not None else (1.0 if smart_bgm_query else 0.85))
    explicit_orig_vol = spec.get("original_volume") is not None
    original_volume_req = float(spec["original_volume"]) if explicit_orig_vol else None
    fade_in_sec = float(spec.get("fade_in_sec") if spec.get("fade_in_sec") is not None else (0.15 if smart_bgm_query else 0.35))
    fade_out_sec = float(spec.get("fade_out_sec") if spec.get("fade_out_sec") is not None else 1.2)

    out_path = Path(output_mp4).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    temp_dir = Path(tempfile.mkdtemp(prefix="fast_edit_"))
    smart_bgm_meta: Dict[str, Any] = {}
    beat_sync_info: Dict[str, Any] = {"enabled": False}
    try:
        # 0. 可选：智能热歌拉取 + 鼓点提取 + 自动卡拍对齐分镜时长
        if smart_bgm_query and not bgm_file:
            from smart_bgm import resolve_and_cut_smart_bgm

            est_total = sum(max(0.8, float(sc.get("duration_sec") or 3.0)) for sc in scenes)
            if transition != "none" and len(scenes) > 1:
                est_total = max(3.0, est_total - trans_sec_req * (len(scenes) - 1))
            smart_wav = temp_dir / "smart_bgm_master.wav"
            smart_bgm_meta = resolve_and_cut_smart_bgm(
                query=smart_bgm_query,
                target_duration_sec=est_total,
                out_wav_path=str(smart_wav),
                start_sec=spec.get("smart_bgm_start_sec"),
                fade_in_sec=fade_in_sec,
                fade_out_sec=fade_out_sec,
                allow_online_fetch=bool(spec.get("allow_online_fetch", True)),
                headless=True,
            )
            bgm_file = str(smart_wav)
            if beat_sync_req:
                chorus_info = smart_bgm_meta.get("chorus") or {}
                scenes, beat_sync_info = align_scenes_to_beats(
                    scenes=scenes,
                    beat_times=chorus_info.get("beat_times") or [],
                    transition_sec=0.0 if transition == "none" else trans_sec_req,
                )
                beat_sync_info["estimated_bpm"] = chorus_info.get("estimated_bpm", 0.0)
        elif beat_sync_req and bgm_file and os.path.isfile(bgm_file):
            from smart_bgm import extract_beats_and_bpm

            est_total = sum(max(0.8, float(sc.get("duration_sec") or 3.0)) for sc in scenes)
            bpm, beats = extract_beats_and_bpm(bgm_file, start_sec=0.0, duration_sec=max(4.0, est_total))
            scenes, beat_sync_info = align_scenes_to_beats(
                scenes=scenes,
                beat_times=beats,
                transition_sec=0.0 if transition == "none" else trans_sec_req,
            )
            beat_sync_info["estimated_bpm"] = bpm
        seg_paths: List[Path] = []
        seg_durs: List[float] = []
        scene_subtitles: List[str] = [str(sc.get("subtitle") or "").strip() for sc in scenes]
        any_real_scene_audio = False

        # v6.3 性能优化：多核线程池并发渲染各分镜（保持输出顺序严格一致，4~8镜提速 2×~3×）
        def _build_one_scene(idx_sc: Tuple[int, Dict[str, Any]]) -> Tuple[int, Path, float, bool]:
            idx, sc = idx_sc
            raw_path = str(sc.get("path") or "").strip()
            seg_out = temp_dir / f"seg_{idx:03d}.mp4"
            if not raw_path:
                card_title = str(sc.get("card_title") or sc.get("subtitle") or f"SCENE {idx + 1}")
                card_body = str(sc.get("card_body") or "")
                card_theme = str(sc.get("card_theme") or subtitle_style or "cyber")
                src = _render_text_card_png(
                    temp_dir / f"card_{idx:03d}.png",
                    width=width,
                    height=height,
                    card_title=card_title,
                    card_body=card_body,
                    theme=card_theme,
                    scene_index=idx,
                )
            else:
                src = Path(raw_path).expanduser().resolve()
                if not src.is_file():
                    raise FileNotFoundError(f"第 {idx + 1} 个分镜素材不存在：{src}")

            ext = src.suffix.lower()
            if ext in IMAGE_EXTS:
                dur = max(0.8, float(sc.get("duration_sec") or 3.0))
                default_motion = VALID_MOTIONS[idx % 4]
                motion = str(sc.get("motion") or default_motion).strip().lower()
                _render_image_segment(src, seg_out, dur, width, height, fps, motion)
                return idx, seg_out, dur, False
            if ext in VIDEO_EXTS:
                dur_opt = float(sc["duration_sec"]) if sc.get("duration_sec") not in (None, "") else None
                sc_vol = float(sc["volume"]) if sc.get("volume") not in (None, "") else 1.0
                actual_dur, seg_has_audio = _render_video_segment(
                    src,
                    seg_out,
                    start_sec=float(sc.get("start_sec") or 0.0),
                    duration_sec=dur_opt,
                    width=width,
                    height=height,
                    fps=fps,
                    fit=str(sc.get("fit") or "cover").lower(),
                    volume=sc_vol,
                )
                return idx, seg_out, actual_dur, seg_has_audio
            raise ValueError(f"不支持的分镜素材扩展名：{ext}")

        if len(scenes) <= 1:
            results = [_build_one_scene((0, scenes[0]))]
        else:
            workers = min(4, len(scenes), max(2, (os.cpu_count() or 4) // 2))
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                results = list(ex.map(_build_one_scene, enumerate(scenes)))
            results.sort(key=lambda r: r[0])

        for _idx, sp, sd, sh in results:
            seg_paths.append(sp)
            seg_durs.append(sd)
            any_real_scene_audio = any_real_scene_audio or sh

        # 2. 拼接多段视频（支持逐切点异构电影转场 scene.transition_out 或 concat 极速拼接）
        joined_mp4 = temp_dir / "joined.mp4"
        cut_transitions: List[Tuple[str, float]] = []
        for idx in range(max(0, len(seg_paths) - 1)):
            raw_tr = str(scenes[idx].get("transition_out") or transition).strip().lower()
            if raw_tr not in VALID_TRANSITIONS:
                raw_tr = transition
            tr_meta = MASTER_TRANSITIONS[raw_tr]
            raw_tsec = (
                float(scenes[idx]["transition_sec"])
                if scenes[idx].get("transition_sec") is not None
                else (float(tr_meta["default_sec"]) if scenes[idx].get("transition_out") else trans_sec_req)
            )
            max_allowed = max(0.04, min(seg_durs[idx], seg_durs[idx + 1]) * 0.35)
            eff_d = 0.0 if raw_tr == "none" or raw_tsec <= 0.01 else min(raw_tsec, max_allowed)
            cut_transitions.append((raw_tr, round(eff_d, 3)))

        all_hard_cuts = all(d <= 0.01 for _, d in cut_transitions)
        effective_trans = (sum(d for _, d in cut_transitions) / len(cut_transitions)) if cut_transitions else 0.0
        transitions_used: List[str] = [t for t, _ in cut_transitions]

        # 2. 预先整理字幕与电影后处理滤镜链，合并进单遍 FFmpeg（彻底消灭 2 遍无谓重编码与代损！）
        explicit_subs = spec.get("subtitles")
        final_subs: List[Dict[str, Any]] = []
        if isinstance(explicit_subs, list) and explicit_subs:
            for item in explicit_subs:
                if isinstance(item, dict) and str(item.get("text") or "").strip():
                    st = float(item.get("start_sec") or 0.0)
                    ed = float(item.get("end_sec") if item.get("end_sec") is not None else (st + float(item.get("duration_sec") or 2.5)))
                    final_subs.append({"text": str(item["text"]).strip(), "start_sec": st, "end_sec": ed})
        else:
            cursor = 0.0
            for idx, txt in enumerate(scene_subtitles):
                d = seg_durs[idx]
                if txt:
                    # 留白模式下首幕保留 0.8s 呼吸空镜，避免一帧起手满屏压字
                    lead_in = 0.80 if (artisan_restraint and idx == 0 and d >= 1.5) else 0.12
                    st_t = round(cursor + lead_in, 3)
                    ed_t = round(cursor + max(lead_in + 0.45, d - effective_trans - 0.14), 3)
                    final_subs.append(
                        {
                            "text": txt,
                            "start_sec": st_t,
                            "end_sec": ed_t,
                        }
                    )
                cursor += max(0.1, d - effective_trans)

        post_filters: List[str] = []
        if step_print > 0.05:
            post_filters.append("tblend=all_mode=average,framestep=2,setpts=2*PTS,fps=" + str(fps))
        grade_vf = COLOR_GRADE_FILTERS.get(color_grade, "")
        if grade_vf:
            post_filters.append(grade_vf)
        if letterbox:
            bar_h = max(32, int(round(height * 0.048)))
            post_filters.append(f"drawbox=x=0:y=0:w=iw:h={bar_h}:color=black@0.94:t=fill")
            post_filters.append(f"drawbox=x=0:y=ih-{bar_h}:w=iw:h={bar_h}:color=black@0.94:t=fill")
        if final_subs:
            ass_path = temp_dir / "subtitles.ass"
            _write_ass_file(final_subs, ass_path, width=width, height=height, style_name=subtitle_style)
            post_filters.append("ass=subtitles.ass")

        subbed_mp4 = joined_mp4
        if len(seg_paths) == 1:
            if post_filters:
                code, err = _run_ffmpeg_video(
                    lambda enc: [
                        FFMPEG_EXE, "-y", "-loglevel", "error",
                        "-i", seg_paths[0].name,
                        "-vf", ",".join(post_filters),
                        *_vcodec_args(enc, crf=19),
                        "-pix_fmt", "yuv420p",
                        "-c:a", "copy",
                        "-movflags", "+faststart",
                        joined_mp4.name,
                    ],
                    cwd=str(temp_dir),
                )
                if code != 0 or not joined_mp4.is_file():
                    raise RuntimeError(f"单镜电影后处理/字幕烧录失败：{err}")
            else:
                shutil.copy2(seg_paths[0], joined_mp4)
        elif all_hard_cuts:
            list_txt = temp_dir / "concat.txt"
            list_txt.write_text(
                "\n".join([f"file '{p.name}'" for p in seg_paths]) + "\n",
                encoding="utf-8",
            )
            if post_filters:
                code, err = _run_ffmpeg_video(
                    lambda enc: [
                        FFMPEG_EXE, "-y", "-loglevel", "error",
                        "-f", "concat", "-safe", "0", "-i", "concat.txt",
                        "-vf", ",".join(post_filters),
                        *_vcodec_args(enc, crf=19),
                        "-pix_fmt", "yuv420p",
                        "-c:a", "copy",
                        "-movflags", "+faststart",
                        "joined.mp4",
                    ],
                    cwd=str(temp_dir),
                )
            else:
                code, err = _run_ffmpeg(
                    [
                        FFMPEG_EXE, "-y", "-loglevel", "error",
                        "-f", "concat", "-safe", "0", "-i", "concat.txt",
                        "-c", "copy", "joined.mp4",
                    ],
                    cwd=str(temp_dir),
                )
            if code != 0:
                raise RuntimeError(f"分镜拼接失败：{err}")
        else:
            filter_parts: List[str] = []
            prev_label = "[0:v]"
            eff_cut_durs: List[float] = []
            offset = seg_durs[0]
            for idx in range(1, len(seg_paths)):
                tr_name, tr_d = cut_transitions[idx - 1]
                xf_name = MASTER_TRANSITIONS[tr_name]["xfade"] or "fade"
                use_d = tr_d if tr_d > 0.01 else 0.04
                eff_cut_durs.append(use_d)
                offset_cut = max(0.0, offset - use_d)
                out_label = f"[v{idx}]" if idx < len(seg_paths) - 1 else "[vout]"
                filter_parts.append(
                    f"{prev_label}[{idx}:v]xfade=transition={xf_name}:duration={use_d:.3f}:offset={offset_cut:.3f}{out_label}"
                )
                prev_label = out_label
                offset = offset_cut + seg_durs[idx]

            final_v_label = "[vout]"
            if post_filters:
                filter_parts.append(f"[vout]{','.join(post_filters)}[vfinal]")
                final_v_label = "[vfinal]"

            prev_a = "[0:a]"
            for idx in range(1, len(seg_paths)):
                use_d = eff_cut_durs[idx - 1]
                out_a = f"[a{idx}]" if idx < len(seg_paths) - 1 else "[aout]"
                filter_parts.append(
                    f"{prev_a}[{idx}:a]acrossfade=d={use_d:.3f}:c1=tri:c2=tri{out_a}"
                )
                prev_a = out_a

            def _build_xfade_cmd(enc: str) -> List[str]:
                c = [FFMPEG_EXE, "-y", "-loglevel", "error"]
                for p in seg_paths:
                    c.extend(["-i", p.name])
                c.extend(
                    [
                        "-filter_complex", ";".join(filter_parts),
                        "-map", final_v_label,
                        "-map", "[aout]",
                        *_vcodec_args(enc, crf=19),
                        "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
                        "-movflags", "+faststart",
                        "joined.mp4",
                    ]
                )
                return c

            code, err = _run_ffmpeg_video(_build_xfade_cmd, cwd=str(temp_dir))
            if code != 0 or not joined_mp4.is_file():
                raise RuntimeError(f"xfade 转场拼接与电影后处理失败：{err}")

        # 4. 混入免版权或本地立体声 BGM（支持广播级音频自动闪避 Audio Ducking）
        bgm_info: Dict[str, Any] = {}
        ducking_applied = False
        effective_orig_vol = (
            float(original_volume_req)
            if explicit_orig_vol and original_volume_req is not None
            else (0.85 if (audio_ducking and any_real_scene_audio) else (0.35 if any_real_scene_audio else 0.0))
        )
        if audio_ducking and any_real_scene_audio and bgm_file and os.path.isfile(bgm_file):
            v_probe = inspect_video(str(subbed_mp4))
            vdur = max(1.0, float(v_probe.get("duration_sec") or 5.0))
            fout_st = max(0.0, vdur - fade_out_sec)
            fc = (
                f"[0:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={effective_orig_vol:.3f},asplit=2[vo_main][vo_sc];"
                f"[1:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=0:{vdur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d={fade_in_sec:.3f},afade=t=out:st={fout_st:.3f}:d={fade_out_sec:.3f},volume={bgm_volume:.3f}[bgm_raw];"
                f"[bgm_raw][vo_sc]sidechaincompress=threshold=0.04:ratio=5:attack=25:release=220:makeup=1[bgm_duck];"
                f"[vo_main][bgm_duck]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]"
            )
            d_rc, d_err = _run_ffmpeg(
                [
                    FFMPEG_EXE, "-y", "-loglevel", "error",
                    "-i", str(subbed_mp4),
                    "-stream_loop", "-1", "-i", str(bgm_file),
                    "-filter_complex", fc,
                    "-map", "0:v:0", "-map", "[aout]",
                    "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                    "-shortest", "-movflags", "+faststart",
                    str(out_path),
                ]
            )
            if d_rc == 0 and out_path.is_file():
                ducking_applied = True
                bgm_info = {
                    "bgm_source": "custom_file_ducked",
                    "preset_id": "",
                    "bgm_file": str(bgm_file),
                    "bgm_volume": bgm_volume,
                    "audio_ducking": True,
                }
        if not ducking_applied and (bgm_preset or bgm_file):
            mix_res = mix_video_bgm(
                video_path=str(subbed_mp4),
                out_video_path=str(out_path),
                preset_id=bgm_preset,
                bgm_file=bgm_file,
                bgm_volume=bgm_volume,
                original_volume=effective_orig_vol,
                fade_in_sec=fade_in_sec,
                fade_out_sec=fade_out_sec,
            )
            bgm_info = {
                "bgm_source": mix_res["bgm_source"],
                "preset_id": mix_res["preset_id"],
                "bgm_file": mix_res["bgm_file"],
                "bgm_volume": mix_res["bgm_volume"],
                "audio_ducking": False,
            }
        elif not ducking_applied:
            shutil.copy2(subbed_mp4, out_path)

        # 5. 可选抽取高光封面源图
        cover_saved = ""
        if cover_out_png:
            cp = Path(cover_out_png).expanduser().resolve()
            cp.parent.mkdir(parents=True, exist_ok=True)
            vinfo_tmp = inspect_video(str(out_path))
            mid_t = min(max(0.2, float(vinfo_tmp.get("duration_sec") or 2.0) * 0.45), max(0.1, float(vinfo_tmp.get("duration_sec") or 2.0) - 0.15))
            c_rc, _ = _run_ffmpeg(
                [
                    FFMPEG_EXE, "-y", "-loglevel", "error",
                    "-ss", f"{mid_t:.3f}", "-i", str(out_path),
                    "-frames:v", "1", "-update", "1", str(cp),
                ]
            )
            if c_rc == 0 and cp.is_file():
                cover_saved = str(cp)

        final_media = inspect_video(str(out_path))
        elapsed = round(time.monotonic() - started, 2)
        return {
            "ok": True,
            "engine": "ffmpeg-fast-edit-cli",
            "output_mp4": str(out_path),
            "cover_out_png": cover_saved,
            "scene_count": len(scenes),
            "subtitle_count": len(final_subs),
            "transition": transition if effective_trans > 0 else "none",
            "transitions_used": transitions_used,
            "director_style": director_plan["director_profile"]["id"] if director_plan else (director_style_req or "none"),
            "subtitle_style": subtitle_style,
            "artisan_restraint": artisan_restraint,
            "color_grade": color_grade,
            "letterbox": letterbox,
            "step_print": step_print,
            "audio_ducking": ducking_applied,
            "director_plan": director_plan,
            "bgm": bgm_info,
            "smart_bgm": smart_bgm_meta,
            "beat_sync": beat_sync_info,
            "elapsed_sec": elapsed,
            "media": final_media,
        }
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="纯 CLI FFmpeg 秒级多分镜混剪与 ASS 花字烧录引擎")
    parser.add_argument("--spec", required=True, help="分镜清单 JSON 文件路径")
    parser.add_argument("--output", required=True, help="输出 MP4 绝对路径")
    parser.add_argument("--cover-out", default="", help="可选同步导出封面源图 PNG 路径")
    args = parser.parse_args()

    try:
        spec_path = Path(args.spec).expanduser().resolve()
        spec_data = json.loads(spec_path.read_text(encoding="utf-8-sig"))
        res = render_fast_edit(spec_data, output_mp4=args.output, cover_out_png=args.cover_out)
        print(json.dumps(res, ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
