# -*- coding: utf-8 -*-
"""
抖音沙箱上传包准备脚本：
1. 执行音画与静音硬门禁校验（未传 --allow-silent 时严格拦截无声/全静音视频）；
2. 将视频适配压制至内置浏览器上传上限以内（默认 <= 45 MiB）并输出纯 ASCII 文件名；
3. 自动抽取明亮高光帧（或使用指定封面源图）并裁切 4:3 横封面与 3:4 竖封面；
4. 若传入 --artifact-dir，将三份纯 ASCII 产物原子暂存至 <artifact-dir>/browser_sandbox/uploads/。
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageOps, ImageStat

# 确保可直接导入同目录的 inspect_media
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from cover_designer import apply_cover_overlay  # noqa: E402
from inspect_media import FFMPEG_EXE, detect_best_h264_encoder, inspect_video, resolve_max_size_mib  # noqa: E402

UPLOAD_VIDEO_NAME = "douyin_upload_final.mp4"
COVER_4X3_NAME = "cover_4x3.jpg"
COVER_3X4_NAME = "cover_3x4.jpg"


def _atomic_replace_file(tmp_path: Path, dst_path: Path, retries: int = 5, delay_sec: float = 0.06) -> None:
    """带重试的同盘原子替换，规避前端 HTTP Range 并发读取时的瞬时文件共享锁冲突。"""
    last_exc: Optional[BaseException] = None
    for attempt in range(max(1, retries)):
        try:
            os.replace(str(tmp_path), str(dst_path))
            return
        except (PermissionError, OSError) as exc:
            last_exc = exc
            if attempt + 1 < retries:
                time.sleep(delay_sec)
    try:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
    except Exception:
        pass
    if last_exc is not None:
        raise last_exc


def _run_ffmpeg(cmd: List[str]) -> Tuple[int, str]:
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, (proc.stderr or proc.stdout or "").strip()


def _extract_frame(video_path: Path, timestamp_sec: float, out_png: Path) -> bool:
    cmd = [
        FFMPEG_EXE,
        "-y",
        "-loglevel",
        "error",
        "-ss",
        f"{max(0.0, timestamp_sec):.3f}",
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-update",
        "1",
        str(out_png),
    ]
    code, _ = _run_ffmpeg(cmd)
    return code == 0 and out_png.is_file() and out_png.stat().st_size > 0


def _frame_luma_mean(img_path: Path) -> float:
    with Image.open(img_path) as im:
        gray = im.convert("L")
        return float(ImageStat.Stat(gray).mean[0])


def select_cover_source(
    video_path: Path,
    duration_sec: float,
    work_dir: Path,
    cover_source: Optional[str],
    cover_timestamp_sec: Optional[float],
) -> Tuple[Path, Optional[float]]:
    """确定封面源图路径；若未指定源图，则按黄金时间点自动抽帧并规避过暗黑帧。"""
    if cover_source:
        src = Path(cover_source).resolve()
        if not src.is_file():
            raise FileNotFoundError(f"指定的封面源图不存在：{src}")
        return src, None

    safe_max = max(0.0, duration_sec - 0.15)
    if cover_timestamp_sec is not None:
        primary_t = min(max(0.0, cover_timestamp_sec), safe_max)
        candidates = [primary_t]
    else:
        default_t = min(max(1.0, duration_sec * 0.55), max(0.2, duration_sec - 0.5))
        default_t = min(default_t, safe_max)
        candidates = [
            default_t,
            min(duration_sec * 0.35, safe_max),
            min(duration_sec * 0.75, safe_max),
            min(duration_sec * 0.15, safe_max),
        ]

    best_path: Optional[Path] = None
    best_t: Optional[float] = None
    best_luma = -1.0

    for idx, ts in enumerate(candidates):
        cand_png = work_dir / f"_cover_cand_{idx}.png"
        if not _extract_frame(video_path, ts, cand_png):
            continue
        luma = _frame_luma_mean(cand_png)
        if luma > best_luma:
            best_luma = luma
            best_path = cand_png
            best_t = round(ts, 3)
        # 首个目标时刻亮度已足够清晰（>= 12）时直接采用
        if idx == 0 and luma >= 12.0:
            break

    if best_path is None:
        raise RuntimeError("无法从视频中抽取有效封面帧。")

    final_raw = work_dir / "cover_source_auto.png"
    shutil.copy2(best_path, final_raw)
    # 清理候选临时帧
    for idx in range(len(candidates)):
        p = work_dir / f"_cover_cand_{idx}.png"
        if p.exists():
            p.unlink(missing_ok=True)
    return final_raw, best_t


def crop_aspect(
    img: Image.Image,
    target_w_ratio: int,
    target_h_ratio: int,
    min_short_edge: int = 720,
    max_long_edge: int = 1920,
) -> Image.Image:
    """按中心取最大内接目标宽高比矩形裁切，并确保短边 >= 720 且长边 <= 1920。"""
    src_w, src_h = img.size
    target_ratio = target_w_ratio / float(target_h_ratio)
    src_ratio = src_w / float(src_h)

    if src_ratio > target_ratio:
        # 源图偏宽：按高度定标，居中裁切左右
        crop_h = src_h
        crop_w = int(round(crop_h * target_ratio))
    else:
        # 源图偏高：按宽度定标，居中裁切上下
        crop_w = src_w
        crop_h = int(round(crop_w / target_ratio))

    crop_w = max(2, min(src_w, crop_w))
    crop_h = max(2, min(src_h, crop_h))

    left = (src_w - crop_w) // 2
    top = (src_h - crop_h) // 2
    cropped = img.crop((left, top, left + crop_w, top + crop_h))

    cw, ch = cropped.size
    short_edge = min(cw, ch)
    long_edge = max(cw, ch)

    scale = 1.0
    if short_edge < min_short_edge:
        scale = min_short_edge / float(short_edge)
    elif long_edge > max_long_edge:
        scale = max_long_edge / float(long_edge)

    if abs(scale - 1.0) > 1e-4:
        # 按精确比例计算缩放后尺寸，避免舍入引入比例偏差
        if target_w_ratio >= target_h_ratio:
            new_h = max(min_short_edge, int(round(ch * scale)))
            new_w = int(round(new_h * target_ratio))
        else:
            new_w = max(min_short_edge, int(round(cw * scale)))
            new_h = int(round(new_w / target_ratio))
        cropped = cropped.resize((new_w, new_h), Image.Resampling.LANCZOS)

    return cropped


def generate_dual_covers(
    cover_source_path: Path,
    output_dir: Path,
    overlay_style: str = "none",
    overlay_title: str = "",
    overlay_subtitle: str = "",
) -> Tuple[Path, Tuple[int, int], Path, Tuple[int, int]]:
    """生成 4:3 横封面与 3:4 竖封面（可选压印安全区爆款花字），返回各自路径与像素宽高。"""
    with Image.open(cover_source_path) as raw:
        oriented = ImageOps.exif_transpose(raw).convert("RGB")
        img_4x3 = crop_aspect(oriented, 4, 3, min_short_edge=720, max_long_edge=1920)
        img_3x4 = crop_aspect(oriented, 3, 4, min_short_edge=720, max_long_edge=1920)

        style_clean = (overlay_style or "none").strip().lower()
        if style_clean != "none" and (str(overlay_title or "").strip() or str(overlay_subtitle or "").strip()):
            img_4x3 = apply_cover_overlay(
                img_4x3,
                title=overlay_title,
                subtitle=overlay_subtitle,
                style=style_clean,
                aspect_tag="4:3",
            )
            img_3x4 = apply_cover_overlay(
                img_3x4,
                title=overlay_title,
                subtitle=overlay_subtitle,
                style=style_clean,
                aspect_tag="3:4",
            )

        out_4x3 = output_dir / COVER_4X3_NAME
        out_3x4 = output_dir / COVER_3X4_NAME
        tmp_4x3 = output_dir / f"._tmp_{uuid.uuid4().hex[:8]}_{COVER_4X3_NAME}"
        tmp_3x4 = output_dir / f"._tmp_{uuid.uuid4().hex[:8]}_{COVER_3X4_NAME}"
        try:
            img_4x3.save(tmp_4x3, format="JPEG", quality=95, subsampling=0)
            img_3x4.save(tmp_3x4, format="JPEG", quality=95, subsampling=0)
            _atomic_replace_file(tmp_4x3, out_4x3)
            _atomic_replace_file(tmp_3x4, out_3x4)
        finally:
            tmp_4x3.unlink(missing_ok=True)
            tmp_3x4.unlink(missing_ok=True)
        return out_4x3, img_4x3.size, out_3x4, img_3x4.size


def _encode_video(
    src_video: Path,
    out_mp4: Path,
    video_kbps: int,
    audio_kbps: int,
    crf: int,
    has_audio: bool,
    keep_aac_copy: bool,
    strict_cbr_cap: bool,
) -> Tuple[int, str]:
    # 极限低码率硬卡上限或二压兜底优先用压缩率最严苛的 libx264，常规压制走 GPU 硬件加速提速 3×~5×
    if strict_cbr_cap:
        enc = "libx264"
    else:
        hw = detect_best_h264_encoder()
        enc = hw.get("encoder") or "libx264"

    def _build_cmd(use_enc: str) -> List[str]:
        cmd = [
            FFMPEG_EXE,
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(src_video),
            "-vf",
            "scale=trunc(iw/2)*2:trunc(ih/2)*2",
            "-c:v",
            use_enc,
        ]
        if use_enc == "h264_nvenc":
            cmd.extend(["-preset", "p4", "-rc", "vbr"])
            if strict_cbr_cap:
                cmd.extend(["-b:v", f"{video_kbps}k", "-maxrate", f"{video_kbps}k", "-bufsize", f"{max(video_kbps, 200)}k"])
            else:
                cmd.extend(["-cq", str(crf), "-b:v", "0", "-maxrate", f"{video_kbps}k", "-bufsize", f"{video_kbps * 2}k"])
        elif use_enc == "h264_amf":
            cmd.extend(["-quality", "balanced", "-b:v", f"{video_kbps}k", "-maxrate", f"{video_kbps}k", "-bufsize", f"{video_kbps * 2}k"])
        else:
            cmd.extend(["-preset", "fast"])
            if strict_cbr_cap:
                cmd.extend(["-b:v", f"{video_kbps}k", "-maxrate", f"{video_kbps}k", "-bufsize", f"{max(video_kbps, 200)}k"])
            else:
                cmd.extend(["-crf", str(crf), "-maxrate", f"{video_kbps}k", "-bufsize", f"{video_kbps * 2}k"])

        cmd.extend(["-pix_fmt", "yuv420p", "-color_range", "tv"])
        if has_audio:
            if keep_aac_copy:
                cmd.extend(["-c:a", "copy"])
            else:
                cmd.extend(["-c:a", "aac", "-b:a", f"{audio_kbps}k"])
        else:
            cmd.append("-an")
        cmd.extend(["-movflags", "+faststart", str(out_mp4)])
        return cmd

    code, err = _run_ffmpeg(_build_cmd(enc))
    if code != 0 and enc != "libx264":
        code, err = _run_ffmpeg(_build_cmd("libx264"))
    return code, err


def transcode_or_remux(
    src_video: Path,
    src_info: Dict[str, Any],
    out_mp4: Path,
    max_size_mib: float,
    silence_threshold_db: float,
) -> Tuple[Dict[str, Any], str]:
    """根据体积与编码兼容性选择无损快速重封装或智能码率压制，并复测结果。"""
    # yuv420p 与 yuvj420p (JPEG-range H.264) 均 100% 兼容抖音，免除重复重编码浪费与画质损失！
    can_fast_copy = (
        src_info.get("video_codec") == "h264"
        and src_info.get("pix_fmt") in ("yuv420p", "yuvj420p")
        and float(src_info.get("size_mib") or 0.0) <= max_size_mib
        and src_video.suffix.lower() == ".mp4"
        and (
            not src_info.get("has_audio_stream")
            or src_info.get("audio_codec") == "aac"
        )
    )

    mode_used = "fast_remux"
    if can_fast_copy:
        code, err = _run_ffmpeg(
            [
                FFMPEG_EXE,
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(src_video),
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(out_mp4),
            ]
        )
        if code != 0:
            raise RuntimeError(f"快速重封装失败：{err}")
    else:
        mode_used = "reencode"
        duration_sec = max(float(src_info.get("duration_sec") or 1.0), 1.0)
        has_audio = bool(src_info.get("has_audio_stream"))

        # 计算总码率预算（保留 12% 封装与波动余量）
        target_total_kbps = int((max_size_mib * 8192.0 * 0.88) / duration_sec)
        if not has_audio:
            audio_kbps = 0
        elif target_total_kbps >= 800:
            audio_kbps = 192
        else:
            # 极限体积预算下自动缩放音频码率，防止音轨挤爆上限
            audio_kbps = max(48, min(128, int(target_total_kbps * 0.25)))

        video_kbps = max(80, min(4000, target_total_kbps - audio_kbps))
        strict_cap = target_total_kbps < 1200
        keep_aac_copy = (
            has_audio
            and src_info.get("audio_codec") == "aac"
            and target_total_kbps >= 1200
        )

        code, err = _encode_video(
            src_video=src_video,
            out_mp4=out_mp4,
            video_kbps=video_kbps,
            audio_kbps=audio_kbps,
            crf=21,
            has_audio=has_audio,
            keep_aac_copy=keep_aac_copy,
            strict_cbr_cap=strict_cap,
        )
        if code != 0:
            raise RuntimeError(f"视频压制失败：{err}")

        # 复测体积；若仍超出上限则按 0.7x 码率执行二压兜底
        first_check = inspect_video(
            str(out_mp4),
            silence_threshold_db=silence_threshold_db,
            max_size_mib=max_size_mib,
        )
        if first_check["ok"] and first_check["size_mib"] > max_size_mib:
            mode_used = "reencode_second_pass"
            ratio = (max_size_mib / max(first_check["size_mib"], 0.01)) * 0.72
            retry_v_kbps = max(60, int(video_kbps * ratio))
            retry_a_kbps = max(32, min(audio_kbps, int(audio_kbps * 0.8))) if has_audio else 0
            code2, err2 = _encode_video(
                src_video=src_video,
                out_mp4=out_mp4,
                video_kbps=retry_v_kbps,
                audio_kbps=retry_a_kbps,
                crf=28,
                has_audio=has_audio,
                keep_aac_copy=False,
                strict_cbr_cap=True,
            )
            if code2 != 0:
                raise RuntimeError(f"二压兜底失败：{err2}")

    final_info = inspect_video(
        str(out_mp4),
        silence_threshold_db=silence_threshold_db,
        max_size_mib=max_size_mib,
    )
    if not final_info["ok"]:
        raise RuntimeError(f"输出视频复测失败：{final_info.get('error')}")
    return final_info, mode_used


def stage_to_browser_uploads(artifact_dir: str, files: List[Path]) -> str:
    """将纯 ASCII 文件原子暂存至执行发布 Agent 自己的 browser_sandbox/uploads/ 目录。"""
    uploads_dir = Path(artifact_dir).resolve() / "browser_sandbox" / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    # 清理旧暂存残留，避免误选历史文件
    for item in uploads_dir.iterdir():
        if item.is_dir():
            shutil.rmtree(item, ignore_errors=True)
        else:
            item.unlink(missing_ok=True)

    for src in files:
        dst = uploads_dir / src.name
        shutil.copy2(src, dst)
        if not dst.is_file() or dst.stat().st_size <= 0:
            raise RuntimeError(f"沙箱上传区暂存校验失败：{dst}")

    return str(uploads_dir)


def prepare_package(
    video_path: str,
    output_dir: str,
    cover_source: Optional[str] = None,
    cover_timestamp_sec: Optional[float] = None,
    artifact_dir: Optional[str] = None,
    max_size_mib: Optional[float] = None,
    silence_threshold_db: float = -45.0,
    allow_silent: bool = False,
    overlay_style: str = "none",
    overlay_title: str = "",
    overlay_subtitle: str = "",
) -> Tuple[int, Dict[str, Any]]:
    """执行完整校验、压制、双封面生成与可选沙箱暂存，返回 (exit_code, result_dict)。"""
    src_video = Path(video_path).resolve()
    out_dir = Path(output_dir).resolve()

    src_info = inspect_video(
        str(src_video),
        silence_threshold_db=silence_threshold_db,
        max_size_mib=max_size_mib,
    )
    if not src_info["ok"]:
        return 1, {
            "ok": False,
            "error_code": "INVALID_VIDEO",
            "error": src_info.get("error") or "视频探测失败",
            "source_media": src_info,
        }

    eff_max_size_mib = resolve_max_size_mib(
        float(src_info.get("duration_sec") or 0.0),
        max_size_mib,
    )

    # 硬性静音拦截门禁：严禁无声或全静音视频流入上传区
    if not src_info["has_valid_audio"] and not allow_silent:
        return 2, {
            "ok": False,
            "error_code": "SILENT_OR_NO_AUDIO_REJECTED",
            "error": (
                "成片无有效音频轨或响度低于静音阈值，已被发布门禁拦截。"
                "请先通过剪映专业版配乐对轨，或在明确需求下传入 --allow-silent。"
            ),
            "source_media": src_info,
        }

    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / UPLOAD_VIDEO_NAME
    tmp_mp4 = out_dir / f"._tmp_{uuid.uuid4().hex[:8]}_{UPLOAD_VIDEO_NAME}"

    try:
        final_info, mode_used = transcode_or_remux(
            src_video=src_video,
            src_info=src_info,
            out_mp4=tmp_mp4,
            max_size_mib=eff_max_size_mib,
            silence_threshold_db=silence_threshold_db,
        )

        if not allow_silent and not final_info["has_valid_audio"]:
            return 2, {
                "ok": False,
                "error_code": "POST_TRANSCODE_AUDIO_LOST",
                "error": "压制后复测音频响度异常丢失，中止打包。",
                "final_media": final_info,
            }

        if final_info["size_mib"] > eff_max_size_mib:
            return 3, {
                "ok": False,
                "error_code": "SIZE_LIMIT_EXCEEDED",
                "error": f"压制后体积仍超出上限：{final_info['size_mib']} MiB > {eff_max_size_mib} MiB",
                "final_media": final_info,
            }

        _atomic_replace_file(tmp_mp4, out_mp4)
    finally:
        tmp_mp4.unlink(missing_ok=True)

    cover_src_path, auto_ts = select_cover_source(
        video_path=out_mp4,
        duration_sec=float(final_info.get("duration_sec") or 1.0),
        work_dir=out_dir,
        cover_source=cover_source,
        cover_timestamp_sec=cover_timestamp_sec,
    )
    cover_4x3_path, size_4x3, cover_3x4_path, size_3x4 = generate_dual_covers(
        cover_source_path=cover_src_path,
        output_dir=out_dir,
        overlay_style=overlay_style,
        overlay_title=overlay_title,
        overlay_subtitle=overlay_subtitle,
    )

    staged_dir: Optional[str] = None
    if artifact_dir:
        staged_dir = stage_to_browser_uploads(
            artifact_dir=artifact_dir,
            files=[out_mp4, cover_4x3_path, cover_3x4_path],
        )

    payload: Dict[str, Any] = {
        "ok": True,
        "transcode_mode": mode_used,
        "video_path": str(out_mp4),
        "video_size_bytes": final_info["size_bytes"],
        "video_size_mib": final_info["size_mib"],
        "max_size_mib": eff_max_size_mib,
        "duration_sec": final_info["duration_sec"],
        "resolution": f"{final_info['width']}x{final_info['height']}",
        "has_valid_audio": final_info["has_valid_audio"],
        "mean_volume_db": final_info["mean_volume_db"],
        "max_volume_db": final_info["max_volume_db"],
        "spectral_flatness": final_info.get("spectral_flatness"),
        "tonal_score": final_info.get("tonal_score"),
        "is_noise_only": bool(final_info.get("is_noise_only", False)),
        "cover_source_used": str(cover_src_path),
        "cover_auto_timestamp_sec": auto_ts,
        "cover_4x3_path": str(cover_4x3_path),
        "cover_4x3_size": list(size_4x3),
        "cover_3x4_path": str(cover_3x4_path),
        "cover_3x4_size": list(size_3x4),
        "cover_overlay": {
            "style": (overlay_style or "none").strip().lower(),
            "title": str(overlay_title or "").strip(),
            "subtitle": str(overlay_subtitle or "").strip(),
        },
        "staged_upload_dir": staged_dir,
        "browser_upload_filenames": {
            "video": UPLOAD_VIDEO_NAME,
            "cover_4x3": COVER_4X3_NAME,
            "cover_3x4": COVER_3X4_NAME,
        },
    }
    return 0, payload


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="抖音沙箱上传包压制、双封面裁切与暂存工具。")
    parser.add_argument("--video", required=True, help="待打包的有声成片路径")
    parser.add_argument("--output-dir", required=True, help="本地打包产物输出目录")
    parser.add_argument("--cover-source", default=None, help="可选自定义封面源图路径")
    parser.add_argument(
        "--cover-timestamp-sec",
        type=float,
        default=None,
        help="可选自动抽帧时刻（秒）",
    )
    parser.add_argument(
        "--artifact-dir",
        default=None,
        help="可选：当前执行发布的 Agent 自己的 Artifact Directory Path，用于暂存至 browser_sandbox/uploads",
    )
    parser.add_argument(
        "--max-size-mib",
        type=float,
        default=None,
        help="输出视频最大体积限制（MiB）；默认留空按时长自适应（<=60s 为 45 MiB，>60s 按 0.75 MiB/s 放宽至 512 MiB）",
    )
    parser.add_argument(
        "--silence-threshold-db",
        type=float,
        default=-45.0,
        help="静音门禁阈值（dB），默认 -45.0",
    )
    parser.add_argument(
        "--allow-silent",
        action="store_true",
        help="允许无声视频打包（默认禁止）",
    )
    parser.add_argument(
        "--overlay-style",
        default="none",
        help="可选封面花字模板：none / cyber / gold / cinema / warm",
    )
    parser.add_argument(
        "--overlay-title",
        default="",
        help="可选封面花字主标题",
    )
    parser.add_argument(
        "--overlay-subtitle",
        default="",
        help="可选封面花字副标题角标",
    )
    args = parser.parse_args()

    try:
        code, result = prepare_package(
            video_path=args.video,
            output_dir=args.output_dir,
            cover_source=args.cover_source,
            cover_timestamp_sec=args.cover_timestamp_sec,
            artifact_dir=args.artifact_dir,
            max_size_mib=args.max_size_mib,
            silence_threshold_db=args.silence_threshold_db,
            allow_silent=args.allow_silent,
            overlay_style=args.overlay_style,
            overlay_title=args.overlay_title,
            overlay_subtitle=args.overlay_subtitle,
        )
    except Exception as exc:
        print(
            json.dumps(
                {"ok": False, "error_code": "PACKAGE_EXCEPTION", "error": str(exc)},
                ensure_ascii=False,
                allow_nan=False,
            )
        )
        return 1

    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
