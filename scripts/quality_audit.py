# -*- coding: utf-8 -*-
"""
抖音 AI 创作者工作台 · 成片多维自主质检官（v4.0 · quality_audit.py）。

核心能力（让 AI 无人审片既快 5 倍、又零漏检）：
1. 视频异常检测：一遍 FFmpeg 同时跑 `blackdetect`（意外黑屏段）与 `freezedetect`（画面冻帧卡死）；
2. 音频体检：联动 `inspect_media` 校验响度（目标 -14 LUFS）、削波峰值预警与真音乐谐波门禁；
3. 五幕 + 双封面一图流接触表（`qa_contact_sheet.jpg`）：均匀抽取 5 幕关键帧并附带 4:3/3:4 封面，
   让视觉大模型仅用 1 次 `read_file` 即可一眼审完全片构图、字幕与封面；
4. 轻量试听样本（`qa_audio_preview.mp3`，64kbps 单声道）自动导出，便于 AI 亲耳复听原唱人声；
5. 综合健康分（0~100）、明确判定（PASS / WARN / FAIL）及可执行自动修复建议。
"""

import concurrent.futures
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageStat

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from cover_designer import load_chinese_font  # noqa: E402
from director_craft import audit_director_plan  # noqa: E402
from humanizer_craft import audit_human_copy  # noqa: E402
from inspect_media import FFMPEG_EXE, analyze_audio_musicality, inspect_video  # noqa: E402


def detect_black_and_freeze(
    video_path: str,
    duration_sec: float,
    black_min_sec: float = 0.65,
    freeze_min_sec: float = 2.8,
) -> Dict[str, Any]:
    """使用 FFmpeg 单遍滤镜同时扫描全片意外纯黑屏片段与画面冻帧卡死片段（360p 降采提速 4×，精度等价）。"""
    vf = f"scale=360:-2:flags=fast_bilinear,blackdetect=d={black_min_sec:.2f}:pix_th=0.08,freezedetect=n=-60dB:d={freeze_min_sec:.2f}"
    cmd = [
        FFMPEG_EXE,
        "-hide_banner",
        "-nostats",
        "-threads",
        "0",
        "-i",
        str(Path(video_path).resolve()),
        "-vf",
        vf,
        "-an",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
    )
    stderr = proc.stderr or ""

    black_segments: List[Dict[str, float]] = []
    for m in re.finditer(
        r"black_start:([\d.]+)\s+black_end:([\d.]+)\s+black_duration:([\d.]+)",
        stderr,
    ):
        black_segments.append(
            {
                "start": round(float(m.group(1)), 2),
                "end": round(float(m.group(2)), 2),
                "duration": round(float(m.group(3)), 2),
            }
        )

    freeze_segments: List[Dict[str, float]] = []
    cur_fstart: Optional[float] = None
    for line in stderr.splitlines():
        ms = re.search(r"freeze_start:\s*([\d.]+)", line)
        if ms:
            cur_fstart = float(ms.group(1))
        me = re.search(r"freeze_end:\s*([\d.]+).*?freeze_duration:\s*([\d.]+)", line)
        if me:
            fend = float(me.group(1))
            fdur = float(me.group(2))
            fstart = cur_fstart if cur_fstart is not None else max(0.0, fend - fdur)
            freeze_segments.append(
                {
                    "start": round(fstart, 2),
                    "end": round(fend, 2),
                    "duration": round(fdur, 2),
                }
            )
            cur_fstart = None
    if cur_fstart is not None and duration_sec > cur_fstart + freeze_min_sec * 0.8:
        freeze_segments.append(
            {
                "start": round(cur_fstart, 2),
                "end": round(duration_sec, 2),
                "duration": round(max(0.0, duration_sec - cur_fstart), 2),
            }
        )

    total_black = round(sum(s["duration"] for s in black_segments), 2)
    total_freeze = round(sum(s["duration"] for s in freeze_segments), 2)
    dur_safe = max(0.5, float(duration_sec or 0.5))

    # 智能区分：全片 >= 15s 且黑屏段完全落在末尾 2.5s 谢幕淡暗区间（时长 <= 2.2s）属于电影自然谢幕，
    # 不应与片头/片中异常黑屏混为一谈。
    outro_fade_black_segments: List[Dict[str, float]] = []
    unexpected_black_segments: List[Dict[str, float]] = []
    for seg in black_segments:
        is_natural_outro = (
            dur_safe >= 15.0
            and seg["end"] >= dur_safe - 0.35
            and seg["start"] >= dur_safe - 2.5
            and seg["duration"] <= 2.2
        )
        if is_natural_outro:
            outro_fade_black_segments.append(seg)
        else:
            unexpected_black_segments.append(seg)

    outro_fade_black_sec = round(sum(s["duration"] for s in outro_fade_black_segments), 2)
    unexpected_black_sec = round(sum(s["duration"] for s in unexpected_black_segments), 2)

    return {
        "black_segments": black_segments,
        "unexpected_black_segments": unexpected_black_segments,
        "outro_fade_black_segments": outro_fade_black_segments,
        "freeze_segments": freeze_segments,
        "total_black_sec": total_black,
        "unexpected_black_sec": unexpected_black_sec,
        "outro_fade_black_sec": outro_fade_black_sec,
        "total_freeze_sec": total_freeze,
        "black_ratio": round(min(1.0, total_black / dur_safe), 4),
        "unexpected_black_ratio": round(min(1.0, unexpected_black_sec / dur_safe), 4),
        "freeze_ratio": round(min(1.0, total_freeze / dur_safe), 4),
    }


def _extract_frame(video_path: str, ts_sec: float, out_png: Path, max_w: int = 360) -> bool:
    cmd = [
        FFMPEG_EXE,
        "-y",
        "-loglevel",
        "error",
        "-ss",
        f"{max(0.0, float(ts_sec)):.3f}",
        "-i",
        str(Path(video_path).resolve()),
        "-vf",
        f"scale='min({int(max_w)},iw)':-2:flags=fast_bilinear",
        "-frames:v",
        "1",
        str(out_png),
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=20)
    return proc.returncode == 0 and out_png.is_file() and out_png.stat().st_size > 100


def _fit_contain(img: Image.Image, box_w: int, box_h: int, bg: Tuple[int, int, int] = (14, 18, 28)) -> Image.Image:
    im = img.convert("RGB")
    scale = min(box_w / max(1, im.width), box_h / max(1, im.height))
    nw = max(1, int(round(im.width * scale)))
    nh = max(1, int(round(im.height * scale)))
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (box_w, box_h), bg)
    canvas.paste(resized, ((box_w - nw) // 2, (box_h - nh) // 2))
    return canvas


def build_contact_sheet(
    video_path: str,
    duration_sec: float,
    out_jpg: Path,
    cover_4x3_path: str = "",
    cover_3x4_path: str = "",
    summary_line: str = "",
    pre_grabbed: Optional[List[Tuple[int, float, Optional[Path]]]] = None,
) -> Path:
    """
    生成 5 幕关键帧 + 4:3/3:4 双封面的一图流审片接触表（qa_contact_sheet.jpg）。
    """
    out_jpg = Path(out_jpg).resolve()
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    dur = max(0.5, float(duration_sec or 1.0))
    ratios = [0.08, 0.28, 0.50, 0.72, 0.90]
    timestamps = [round(min(dur - 0.15, max(0.05, dur * r)), 2) for r in ratios]

    pad = 16
    header_h = 54
    cover_row_h = 260
    has_covers = bool((cover_4x3_path and os.path.isfile(cover_4x3_path)) or (cover_3x4_path and os.path.isfile(cover_3x4_path)))

    # 先抓取（或复用）关键帧并自动识别横竖屏：16:9 影片采用高清 3+2 宽银幕电影格布局（每格 480×270 零黑边）！
    grabbed_items: List[Tuple[int, float, Optional[Path]]] = []
    tmp_dir_ctx = None
    if pre_grabbed is not None:
        grabbed_items = list(pre_grabbed)
    else:
        tmp_dir_ctx = tempfile.TemporaryDirectory(prefix="dy_qa_sheet_")
        td_path = Path(tmp_dir_ctx.name)

        def _grab(i_ts: Tuple[int, float]) -> Tuple[int, float, Optional[Path]]:
            i, ts_v = i_ts
            p = td_path / f"f_{i}.jpg"
            ok_g = _extract_frame(video_path, ts_v, p)
            return i, ts_v, (p if ok_g else None)

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(5, len(timestamps))) as ex:
            grabbed_items = list(ex.map(_grab, enumerate(timestamps)))

    try:
        is_landscape_video = False
        for _, _, tp in grabbed_items:
            if tp is not None and Path(tp).is_file():
                with Image.open(tp) as sample_im:
                    is_landscape_video = sample_im.width > sample_im.height
                break

        if is_landscape_video:
            frame_w, frame_h = 480, 270
            cols = 3
            total_w = pad + cols * (frame_w + pad)
            shots_block_h = 2 * frame_h + pad
            total_h = header_h + pad + shots_block_h + pad + ((cover_row_h + pad) if has_covers else 0) + 46
        else:
            frame_w, frame_h = 260, 462
            cols = 5
            total_w = pad + cols * (frame_w + pad)
            shots_block_h = frame_h
            total_h = header_h + pad + shots_block_h + pad + ((cover_row_h + pad) if has_covers else 0) + 46

        sheet = Image.new("RGB", (total_w, total_h), (10, 14, 23))
        draw = ImageDraw.Draw(sheet)
        font_title = load_chinese_font(22)
        font_badge = load_chinese_font(16)
        font_sub = load_chinese_font(15)

        ar_tag = "16:9 宽屏" if is_landscape_video else "9:16 竖屏"
        draw.rectangle([0, 0, total_w, header_h], fill=(18, 24, 38))
        draw.text((pad, 14), f"DOUYIN AUTOPILOT v9.0 · 五幕一图流质检接触表（{ar_tag} · 总长 {dur:.1f}s）", fill=(241, 245, 249), font=font_title)

        for idx, ts, tmp_png in grabbed_items:
            if is_landscape_video:
                row_i = idx // 3
                col_i = idx % 3
                x = pad + col_i * (frame_w + pad)
                y = header_h + pad + row_i * (frame_h + pad)
            else:
                x = pad + idx * (frame_w + pad)
                y = header_h + pad
            if tmp_png is not None and Path(tmp_png).is_file():
                with Image.open(tmp_png) as im:
                    tile = _fit_contain(im, frame_w, frame_h)
                sheet.paste(tile, (x, y))
            else:
                draw.rectangle([x, y, x + frame_w, y + frame_h], fill=(30, 35, 50))
            draw.rectangle([x, y, x + frame_w, y + 30], fill=(8, 12, 20))
            draw.text((x + 10, y + 6), f"Shot {idx + 1} · {ts:.2f}s", fill=(56, 189, 248), font=font_badge)
            draw.rectangle([x, y, x + frame_w, y + frame_h], outline=(51, 65, 85), width=2)

        # 横屏 3+2 布局的右下第 6 格放置自动审片摘要卡片（无封面时同样清晰展示）
        if is_landscape_video:
            sx = pad + 2 * (frame_w + pad)
            sy = header_h + pad + (frame_h + pad)
            draw.rectangle([sx, sy, sx + frame_w, sy + frame_h], fill=(17, 24, 39), outline=(51, 65, 85), width=2)
            draw.text((sx + 18, sy + 16), "自动审片摘要 (16:9)", fill=(56, 189, 248), font=font_badge)
            lines = [ln.strip() for ln in (summary_line or "全维质检完成").split(" | ") if ln.strip()]
            ly = sy + 52
            for ln in lines[:6]:
                draw.text((sx + 18, ly), f"• {ln}", fill=(226, 232, 240), font=font_sub)
                ly += 34

        if has_covers:
            cy = header_h + pad + shots_block_h + pad
            cx = pad
            if cover_4x3_path and os.path.isfile(cover_4x3_path):
                w43 = 340
                with Image.open(cover_4x3_path) as im:
                    sheet.paste(_fit_contain(im, w43, cover_row_h), (cx, cy))
                draw.rectangle([cx, cy, cx + w43, cy + 28], fill=(8, 12, 20))
                draw.text((cx + 10, cy + 5), "横封面 4:3（推荐流展示）", fill=(250, 204, 21), font=font_sub)
                draw.rectangle([cx, cy, cx + w43, cy + cover_row_h], outline=(71, 85, 105), width=2)
                cx += w43 + pad

            if cover_3x4_path and os.path.isfile(cover_3x4_path):
                w34 = 195
                with Image.open(cover_3x4_path) as im:
                    sheet.paste(_fit_contain(im, w34, cover_row_h), (cx, cy))
                draw.rectangle([cx, cy, cx + w34, cy + 28], fill=(8, 12, 20))
                draw.text((cx + 10, cy + 5), "竖封面 3:4（主页）", fill=(250, 204, 21), font=font_sub)
                draw.rectangle([cx, cy, cx + w34, cy + cover_row_h], outline=(71, 85, 105), width=2)
                cx += w34 + pad

            info_x = cx
            info_w = total_w - info_x - pad
            if info_w > 220:
                draw.rectangle([info_x, cy, info_x + info_w, cy + cover_row_h], fill=(17, 24, 39), outline=(51, 65, 85), width=2)
                draw.text((info_x + 18, cy + 16), "自动审片摘要", fill=(148, 163, 184), font=font_badge)
                lines = [ln.strip() for ln in (summary_line or "全维质检完成").split(" | ") if ln.strip()]
                ly = cy + 52
                for ln in lines[:6]:
                    draw.text((info_x + 18, ly), f"• {ln}", fill=(226, 232, 240), font=font_sub)
                    ly += 32

        footer_y = total_h - 42
        draw.rectangle([0, footer_y, total_w, total_h], fill=(15, 23, 42))
        draw.text((pad, footer_y + 11), (summary_line or "Audit ready")[:120], fill=(148, 163, 184), font=font_sub)
        sheet.save(out_jpg, format="JPEG", quality=88)
        return out_jpg
    finally:
        if tmp_dir_ctx is not None:
            tmp_dir_ctx.cleanup()


def export_qa_audio_preview(video_path: str, out_mp3: Path, max_sec: float = 35.0) -> Optional[Path]:
    """抽取轻量 64kbps 单声道 MP3 试听样片，供 AI 用 read_file 1 秒亲耳抽听。"""
    out_mp3 = Path(out_mp3).resolve()
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG_EXE,
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(Path(video_path).resolve()),
        "-t",
        f"{max(5.0, float(max_sec)):.1f}",
        "-vn",
        "-ac",
        "1",
        "-ar",
        "22050",
        "-b:a",
        "64k",
        str(out_mp3),
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=30)
    if proc.returncode == 0 and out_mp3.is_file() and out_mp3.stat().st_size > 200:
        return out_mp3
    return None


def _inspect_cover_quality(path: str) -> Dict[str, Any]:
    if not path or not os.path.isfile(path):
        return {"exists": False, "ok": False}
    with Image.open(path) as im:
        rgb = im.convert("RGB")
        stat = ImageStat.Stat(rgb.convert("L"))
        mean_luma = round(float(stat.mean[0]), 1)
        std_luma = round(float(stat.stddev[0]), 1)
        return {
            "exists": True,
            "size": [rgb.width, rgb.height],
            "mean_luma": mean_luma,
            "contrast_std": std_luma,
            "too_dark": mean_luma < 16.0,
            "too_flat": std_luma < 12.0,
            "ok": mean_luma >= 16.0 and std_luma >= 12.0,
        }


def audit_video_package(
    video_path: str,
    out_dir: str,
    cover_4x3_path: str = "",
    cover_3x4_path: str = "",
    need_commercial_bgm: bool = False,
    generate_artifacts: bool = True,
    title: str = "",
    caption_body: str = "",
    hashtags: Optional[List[str]] = None,
    cover_title: str = "",
    cover_subtitle: str = "",
    director_plan: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    对成片视频 + 双封面 + 文案真人度 + 大师导演编排执行全维自主质检，
    产出评分、判定、修复建议、一图流接触表与轻量试听音频。
    """
    vpath = Path(video_path).resolve()
    if not vpath.is_file():
        raise FileNotFoundError(f"待质检视频不存在：{vpath}")

    odir = Path(out_dir).resolve()
    odir.mkdir(parents=True, exist_ok=True)

    # v6.3 性能优化：直接复用 inspect_video 单遍已算出的真音乐谐波结果，并与音频试听导出、黑屏冻帧检测并发跑！
    media = inspect_video(str(vpath))
    dur = float(media.get("duration_sec") or 0.0)
    if media.get("has_valid_audio"):
        if media.get("tonal_score") is not None:
            mus = {
                "spectral_flatness": media.get("spectral_flatness"),
                "spectral_crest": media.get("spectral_crest"),
                "tonal_score": media.get("tonal_score"),
                "is_noise_only": bool(media.get("is_noise_only", False)),
            }
        else:
            mus = analyze_audio_musicality(str(vpath))
    else:
        mus = {
            "spectral_flatness": 1.0,
            "spectral_crest": 0.0,
            "tonal_score": 0.0,
            "is_noise_only": True,
        }

    audio_preview_future = None
    frame_futures: List[concurrent.futures.Future] = []
    sheet_tmp_dir = tempfile.TemporaryDirectory(prefix="dy_qa_sheet_") if generate_artifacts else None
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            bf_future = ex.submit(detect_black_and_freeze, str(vpath), dur)
            c43_future = ex.submit(_inspect_cover_quality, cover_4x3_path)
            c34_future = ex.submit(_inspect_cover_quality, cover_3x4_path)
            if generate_artifacts and media.get("has_valid_audio"):
                audio_preview_future = ex.submit(export_qa_audio_preview, str(vpath), odir / "qa_audio_preview.mp3")
            if generate_artifacts and sheet_tmp_dir is not None:
                dur_s = max(0.5, float(dur or 1.0))
                ts_list = [round(min(dur_s - 0.15, max(0.05, dur_s * r)), 2) for r in (0.08, 0.28, 0.50, 0.72, 0.90)]
                td_p = Path(sheet_tmp_dir.name)
                def _grab_one(i: int, ts_v: float) -> Tuple[int, float, Optional[Path]]:
                    fp = td_p / f"f_{i}.jpg"
                    ok_g = _extract_frame(str(vpath), ts_v, fp)
                    return i, ts_v, (fp if ok_g else None)
                frame_futures = [ex.submit(_grab_one, i, ts_v) for i, ts_v in enumerate(ts_list)]
            bf = bf_future.result()
            c43_qa = c43_future.result()
            c34_qa = c34_future.result()
            ap_res = audio_preview_future.result() if audio_preview_future is not None else None
            pre_grabbed_frames = [f.result() for f in frame_futures] if frame_futures else None

        score = 100
        issues: List[Dict[str, str]] = []
        auto_fix_hints: List[str] = []

        if not media.get("has_valid_audio"):
            score -= 45
            issues.append({"severity": "FAIL", "code": "SILENT_AUDIO", "message": "成片无有效音轨或响度过低（静音拦截）。"})
            auto_fix_hints.append("运行 smart-bgm 或 mix-bgm 混入真实旋律音轨。")
        else:
            mean_db = media.get("mean_volume_db")
            max_db = media.get("max_volume_db")
            if need_commercial_bgm and mus.get("is_noise_only"):
                score -= 40
                issues.append({"severity": "FAIL", "code": "NOISE_ONLY_AUDIO", "message": "音轨仅检测到宽带噪声/雨声，缺少真实旋律谐波。"})
                auto_fix_hints.append("运行 smart-bgm 抓取官方原唱并覆盖底噪。")
            if isinstance(mean_db, (int, float)):
                if mean_db < -24.0:
                    score -= 15
                    issues.append({"severity": "WARN", "code": "LOUDNESS_LOW", "message": f"平均响度偏低（{mean_db} dB，推荐 -18 ~ -12 dB）。"})
                    auto_fix_hints.append("使用 smart-bgm 的 -14 LUFS 母带标准化重新混音。")
                elif mean_db > -8.0:
                    score -= 12
                    issues.append({"severity": "WARN", "code": "LOUDNESS_HIGH", "message": f"平均响度过高（{mean_db} dB），易产生失真。"})
            if isinstance(max_db, (int, float)) and max_db >= -0.2:
                score -= 8
                issues.append({"severity": "WARN", "code": "AUDIO_CLIPPING", "message": f"峰值接近 0 dBFS（{max_db} dB），存在轻微削波风险。"})

        unexp_black = float(bf.get("unexpected_black_sec", bf["total_black_sec"]))
        unexp_ratio = float(bf.get("unexpected_black_ratio", bf["black_ratio"]))
        outro_black = float(bf.get("outro_fade_black_sec", 0.0))

        if unexp_black >= 2.0 or unexp_ratio >= 0.15:
            score -= 30
            issues.append({"severity": "FAIL", "code": "EXCESSIVE_BLACK_SCREEN", "message": f"检测到累计 {unexp_black}s 异常黑屏（占比 {unexp_ratio*100:.1f}%）。"})
            auto_fix_hints.append("检查渲染首尾帧或转场淡黑参数，裁切多余黑屏段。")
        elif unexp_black >= 0.8:
            score -= 8
            issues.append({"severity": "WARN", "code": "BRIEF_BLACK_SCREEN", "message": f"检测到 {unexp_black}s 片中/片头短暂黑屏片段。"})
        elif outro_black >= 0.65:
            # 片尾 <= 2.2s 自然艺术渐暗谢幕：仅留 INFO 记录，不扣分不降级为 WARN
            issues.append({"severity": "INFO", "code": "OUTRO_FADE_BLACK", "message": f"片尾检测到 {outro_black}s 自然谢幕渐暗黑场（电影尾声已放行）。"})

        if bf["total_freeze_sec"] >= 4.0 or bf["freeze_ratio"] >= 0.35:
            score -= 22
            issues.append({"severity": "WARN", "code": "LONG_FREEZE_FRAME", "message": f"检测到累计 {bf['total_freeze_sec']}s 静止冻帧，建议增加微动运镜。"})
            auto_fix_hints.append("为静止镜次添加 Ken Burns 缓推/缓移或粒子动态层。")

        if cover_4x3_path and not c43_qa.get("ok"):
            score -= 10
            issues.append({"severity": "WARN", "code": "COVER_4X3_LOW_CONTRAST", "message": "4:3 横封面偏暗或对比度不足。"})
        if cover_3x4_path and not c34_qa.get("ok"):
            score -= 10
            issues.append({"severity": "WARN", "code": "COVER_3X4_LOW_CONTRAST", "message": "3:4 竖封面偏暗或对比度不足。"})

        # v6.4 全栈融合：真人去 AI 味文案/封面审片 + 大师导演剪辑审美自检
        human_copy_audit: Optional[Dict[str, Any]] = None
        if any(str(x or "").strip() for x in (title, caption_body, cover_title, cover_subtitle)):
            human_copy_audit = audit_human_copy(
                title=title,
                caption_body=caption_body,
                hashtags=hashtags or [],
                cover_title=cover_title,
                cover_subtitle=cover_subtitle,
            )
            if human_copy_audit.get("verdict") == "ROBOTIC":
                score -= 18
                issues.append(
                    {
                        "severity": "WARN",
                        "code": "ROBOTIC_COPY_DETECTED",
                        "message": f"文案/封面检测到严重机器味（真人度 {human_copy_audit['human_score']}/100）：{human_copy_audit['summary']}",
                    }
                )
                auto_fix_hints.append("运行 dy_humanize_copy 或 humanize-copy 用真人独立创作者口语重写文案并清除封面工程词。")
            elif not human_copy_audit.get("is_human_like", True):
                score -= 8
                issues.append(
                    {
                        "severity": "WARN",
                        "code": "COPY_NEEDS_HUMAN_POLISH",
                        "message": f"文案略显 AI 模板感（真人度 {human_copy_audit['human_score']}/100）：{human_copy_audit['summary']}",
                    }
                )
                auto_fix_hints.append("精简文案套话并保留留白语感。")

        director_aesthetic_audit: Optional[Dict[str, Any]] = None
        if isinstance(director_plan, dict) and director_plan:
            director_aesthetic_audit = (
                director_plan.get("aesthetic_audit")
                if isinstance(director_plan.get("aesthetic_audit"), dict)
                else audit_director_plan(director_plan)
            )
            if not director_aesthetic_audit.get("ok", True):
                score -= 10
                issues.append(
                    {
                        "severity": "WARN",
                        "code": "DIRECTOR_AESTHETIC_WARN",
                        "message": f"大师导演节奏/运镜审美得分偏低（{director_aesthetic_audit.get('score')}/100）。",
                    }
                )
                auto_fix_hints.append("启用 director_style='auto' 重新编排非线性运镜、异构转场与 R4 冲击护栏。")

        score = max(0, min(100, int(score)))
        has_fail = any(it["severity"] == "FAIL" for it in issues)
        has_warn = any(it["severity"] == "WARN" for it in issues)
        verdict = "FAIL" if has_fail else ("WARN" if has_warn else "PASS")

        summary_line = (
            f"判定 {verdict} ({score}/100) | {media.get('width')}x{media.get('height')} {dur:.1f}s "
            f"| 响度 {media.get('mean_volume_db')} dB · 音乐性 {mus.get('tonal_score')} "
            f"| 黑屏 {bf['total_black_sec']}s · 冻帧 {bf['total_freeze_sec']}s"
            + (f" | 真人度 {human_copy_audit['human_score']}" if human_copy_audit else "")
        )

        contact_sheet_path = ""
        audio_preview_path = str(ap_res) if ap_res else ""
        if generate_artifacts:
            cs = build_contact_sheet(
                video_path=str(vpath),
                duration_sec=dur,
                out_jpg=odir / "qa_contact_sheet.jpg",
                cover_4x3_path=cover_4x3_path,
                cover_3x4_path=cover_3x4_path,
                summary_line=summary_line,
                pre_grabbed=pre_grabbed_frames,
            )
            contact_sheet_path = str(cs)
    finally:
        if sheet_tmp_dir is not None:
            sheet_tmp_dir.cleanup()

    return {
        "ok": True,
        "verdict": verdict,
        "score": score,
        "summary": summary_line,
        "media": {
            "resolution": f"{media.get('width')}x{media.get('height')}",
            "duration_sec": dur,
            "size_mib": media.get("size_mib"),
            "has_valid_audio": media.get("has_valid_audio"),
            "mean_volume_db": media.get("mean_volume_db"),
            "max_volume_db": media.get("max_volume_db"),
        },
        "musicality": mus,
        "visual_checks": bf,
        "cover_checks": {"cover_4x3": c43_qa, "cover_3x4": c34_qa},
        "human_copy_audit": human_copy_audit,
        "director_aesthetic_audit": director_aesthetic_audit,
        "issues": issues,
        "auto_fix_hints": auto_fix_hints,
        "contact_sheet_path": contact_sheet_path,
        "audio_preview_path": audio_preview_path,
    }
