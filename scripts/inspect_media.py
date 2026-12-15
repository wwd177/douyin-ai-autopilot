# -*- coding: utf-8 -*-
"""
确定性媒体音画流探测与静音硬门禁检测器。
用于校验待发布成片的视频流、音频流、时长、文件大小以及真实响度（volumedetect），
防止无音轨或全静音的“哑巴视频”误发至抖音。
"""

import argparse
import copy
import json
import math
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import numpy as np  # type: ignore
except Exception:
    np = None  # type: ignore

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from runtime_env import FFMPEG_EXE, FFPROBE_EXE  # noqa: E402

MEAN_VOL_RE = re.compile(r"mean_volume:\s*([-+]?\d+(?:\.\d+)?|-inf)\s*dB", re.IGNORECASE)
MAX_VOL_RE = re.compile(r"max_volume:\s*([-+]?\d+(?:\.\d+)?|-inf)\s*dB", re.IGNORECASE)

_INSPECT_CACHE_LOCK = threading.Lock()
_INSPECT_CACHE: Dict[Tuple[str, int, int, float, float], Dict[str, Any]] = {}
_INSPECT_CACHE_MAX = 128

_HW_ENCODER_LOCK = threading.Lock()
_HW_ENCODER_INFO: Optional[Dict[str, Any]] = None


def detect_best_h264_encoder(force_refresh: bool = False) -> Dict[str, Any]:
    """
    进程内缓存探活本机最佳 H.264 硬件编码器（NVIDIA NVENC -> Intel QSV -> AMD AMF -> libx264 软编兜底）。
    通过极短 0.1s 真实黑帧编码测试确保驱动与硬件真实可用，杜绝误报。
    """
    global _HW_ENCODER_INFO
    with _HW_ENCODER_LOCK:
        if _HW_ENCODER_INFO is not None and not force_refresh:
            return dict(_HW_ENCODER_INFO)
        available: List[str] = []
        chosen = "libx264"
        is_hw = False
        if os.path.isfile(FFMPEG_EXE):
            for enc in ("h264_nvenc", "h264_qsv", "h264_amf"):
                try:
                    p = subprocess.run(
                        [
                            FFMPEG_EXE, "-y", "-v", "error",
                            "-f", "lavfi", "-i", "color=c=black:s=640x360:d=0.1:r=30",
                            "-c:v", enc, "-pix_fmt", "yuv420p", "-f", "null", "-",
                        ],
                        capture_output=True,
                        timeout=6,
                    )
                    if p.returncode == 0:
                        available.append(enc)
                except Exception:
                    continue
        if available:
            chosen = available[0]
            is_hw = True
        _HW_ENCODER_INFO = {
            "encoder": chosen,
            "is_hw": is_hw,
            "available_hw": available,
        }
        return dict(_HW_ENCODER_INFO)


def _analyze_pcm_volume_and_musicality(
    samples: Any,
    sr: int = 16000,
    silence_threshold_db: float = -45.0,
) -> Dict[str, Any]:
    """基于单次解码的 float32 PCM 向量化计算真实响度 (dB) 与谐波音乐性门禁，零多余子进程。"""
    out: Dict[str, Any] = {
        "mean_volume_db": None,
        "max_volume_db": None,
        "has_valid_audio": False,
        "spectral_flatness": None,
        "spectral_crest": None,
        "tonal_score": None,
        "is_noise_only": False,
    }
    if np is None or samples is None or samples.size < 64:
        return out

    rms_all = float(np.sqrt(np.mean(samples.astype(np.float64) ** 2)))
    peak_all = float(np.max(np.abs(samples)))
    mean_db = round(20.0 * math.log10(rms_all), 1) if rms_all > 1e-7 else None
    max_db = round(20.0 * math.log10(peak_all), 1) if peak_all > 1e-7 else None
    out["mean_volume_db"] = mean_db
    out["max_volume_db"] = max_db

    if mean_db is None or max_db is None or mean_db <= silence_threshold_db or max_db <= -35.0:
        return out

    out["has_valid_audio"] = True
    # 音乐性仅需采样前 30s 即可精准判定
    max_n = min(samples.size, sr * 30)
    sub = samples[:max_n]
    frame_len = 1024
    hop = 512
    n_frames = 1 + (sub.size - frame_len) // hop
    if n_frames <= 0:
        return out

    stride = sub.strides[0]
    frames = np.lib.stride_tricks.as_strided(
        sub,
        shape=(n_frames, frame_len),
        strides=(hop * stride, stride),
    )
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    active = frames[rms > 2e-4]
    if active.shape[0] < 3:
        return out

    window = np.hanning(frame_len).astype(np.float32)
    spec = np.fft.rfft(active * window[None, :], axis=1)
    power = (spec.real * spec.real + spec.imag * spec.imag).astype(np.float64)
    freqs = np.fft.rfftfreq(frame_len, d=1.0 / sr)
    band = power[:, (freqs >= 140.0) & (freqs <= 4500.0)]
    if band.shape[1] < 8:
        return out

    eps = 1e-12
    geom_mean = np.exp(np.mean(np.log(band + eps), axis=1))
    arith_mean = np.mean(band, axis=1) + eps
    sf = geom_mean / arith_mean
    crest = np.max(band, axis=1) / (np.median(band, axis=1) + eps)

    med_sf = float(np.median(sf))
    med_crest = float(np.median(crest))
    is_noise_only = bool(med_sf > 0.36 and med_crest < 18.0)

    sf_part = max(0.0, min(1.0, 1.0 - med_sf / 0.55))
    crest_part = max(0.0, min(1.0, math.log10(max(1.0, med_crest)) / 2.6))
    tonal_score = round(sf_part * 0.6 + crest_part * 0.4, 3)

    out["spectral_flatness"] = round(med_sf, 4)
    out["spectral_crest"] = round(med_crest, 2)
    out["tonal_score"] = tonal_score
    out["is_noise_only"] = is_noise_only
    return out


def _parse_fps(rate_str: Optional[str]) -> float:
    """将 ffprobe 返回的分数帧率字符串（如 '30/1'）转换为浮点数。"""
    if not rate_str:
        return 0.0
    if "/" in rate_str:
        parts = rate_str.split("/", 1)
        try:
            num = float(parts[0])
            den = float(parts[1])
            return round(num / den, 3) if den > 0 else 0.0
        except ValueError:
            return 0.0
    try:
        return round(float(rate_str), 3)
    except ValueError:
        return 0.0


def _parse_db_value(raw: Optional[str]) -> Optional[float]:
    """解析分贝字符串；若为 -inf（数字全静音）则返回 None。"""
    if raw is None:
        return None
    val = raw.strip().lower()
    if val == "-inf" or val == "inf":
        return None
    try:
        return float(val)
    except ValueError:
        return None


def analyze_audio_musicality(media_path: str, max_seconds: float = 30.0) -> Dict[str, Any]:
    """
    真音乐谐波门禁分析器（Musicality Gate）：
    基于短时功率谱平坦度（Spectral Flatness）与窄带谐波峰比（Spectral Crest），
    精准识别“仅有雨声/白噪等宽带底噪、未混入真正乐音/人声旋律”的假 BGM。
    """
    default_out = {
        "spectral_flatness": None,
        "spectral_crest": None,
        "tonal_score": None,
        "is_noise_only": False,
    }
    if np is None or not os.path.isfile(FFMPEG_EXE) or not os.path.isfile(media_path):
        return default_out

    sr = 16000
    cmd = [
        FFMPEG_EXE,
        "-hide_banner",
        "-loglevel",
        "error",
        "-t",
        f"{max(2.0, float(max_seconds)):.2f}",
        "-i",
        str(media_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(sr),
        "-f",
        "f32le",
        "pipe:1",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=20)
        if proc.returncode != 0 or not proc.stdout:
            return default_out
        samples = np.frombuffer(proc.stdout, dtype=np.float32)
        if samples.size < 2048:
            return default_out

        frame_len = 1024
        hop = 512
        n_frames = 1 + (samples.size - frame_len) // hop
        if n_frames <= 0:
            return default_out

        # 构造分帧视图并加汉宁窗
        stride = samples.strides[0]
        frames = np.lib.stride_tricks.as_strided(
            samples,
            shape=(n_frames, frame_len),
            strides=(hop * stride, stride),
        )
        rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
        active = frames[rms > 2e-4]
        if active.shape[0] < 3:
            return default_out

        window = np.hanning(frame_len).astype(np.float32)
        spec = np.fft.rfft(active * window[None, :], axis=1)
        power = (spec.real * spec.real + spec.imag * spec.imag).astype(np.float64)
        freqs = np.fft.rfftfreq(frame_len, d=1.0 / sr)
        band = power[:, (freqs >= 140.0) & (freqs <= 4500.0)]
        if band.shape[1] < 8:
            return default_out

        eps = 1e-12
        geom_mean = np.exp(np.mean(np.log(band + eps), axis=1))
        arith_mean = np.mean(band, axis=1) + eps
        sf = geom_mean / arith_mean
        crest = np.max(band, axis=1) / (np.median(band, axis=1) + eps)

        med_sf = float(np.median(sf))
        med_crest = float(np.median(crest))
        # 纯白噪/粉红雨声：平坦度高（>0.36）且缺乏显著谐波尖峰（crest < 18）
        is_noise_only = bool(med_sf > 0.36 and med_crest < 18.0)

        sf_part = max(0.0, min(1.0, 1.0 - med_sf / 0.55))
        crest_part = max(0.0, min(1.0, math.log10(max(1.0, med_crest)) / 2.6))
        tonal_score = round(sf_part * 0.6 + crest_part * 0.4, 3)

        return {
            "spectral_flatness": round(med_sf, 4),
            "spectral_crest": round(med_crest, 2),
            "tonal_score": tonal_score,
            "is_noise_only": is_noise_only,
        }
    except Exception:
        return default_out


def resolve_max_size_mib(
    duration_sec: float,
    explicit_max_size_mib: Optional[float] = None,
) -> float:
    """
    统一视频上传体积上限计算器：
    - 显式传入正数上限时严格尊重调用方指定值；
    - 未显式指定时：<=60s 短视频保持 45.0 MiB（兼容既有门禁），>60s 全曲长片按时长自适应放宽至 0.75 MiB/s（封顶 512 MiB），
      彻底杜绝 3~5 分钟 16:9 电影长片被误压画质。
    """
    if explicit_max_size_mib is not None and float(explicit_max_size_mib) > 0:
        return round(float(explicit_max_size_mib), 2)
    dur = max(0.0, float(duration_sec or 0.0))
    if dur > 60.0:
        return max(45.0, min(512.0, round(dur * 0.75, 1)))
    return 45.0


def inspect_video(
    video_path: str,
    silence_threshold_db: float = -45.0,
    max_size_mib: Optional[float] = None,
) -> Dict[str, Any]:
    """探测视频音画参数与真实响度，返回结构化结果字典。"""
    resolved = Path(video_path).resolve()
    req_max = float(max_size_mib) if (max_size_mib is not None and float(max_size_mib) > 0) else None
    result: Dict[str, Any] = {
        "ok": False,
        "path": str(resolved),
        "exists": resolved.is_file(),
        "duration_sec": 0.0,
        "size_bytes": 0,
        "size_mib": 0.0,
        "width": 0,
        "height": 0,
        "fps": 0.0,
        "video_codec": None,
        "pix_fmt": None,
        "has_audio_stream": False,
        "audio_codec": None,
        "audio_sample_rate": None,
        "audio_channels": None,
        "mean_volume_db": None,
        "max_volume_db": None,
        "has_valid_audio": False,
        "spectral_flatness": None,
        "spectral_crest": None,
        "tonal_score": None,
        "is_noise_only": False,
        "within_size_limit": False,
        "needs_compression": False,
        "silence_threshold_db": silence_threshold_db,
        "max_size_mib": req_max if req_max is not None else 45.0,
        "error": None,
    }

    if not resolved.is_file():
        result["error"] = f"视频文件不存在：{resolved}"
        return result

    if not os.path.isfile(FFPROBE_EXE) or not os.path.isfile(FFMPEG_EXE):
        result["error"] = f"未找到 FFmpeg/FFprobe：{FFMPEG_EXE} / {FFPROBE_EXE}"
        return result

    st_info = resolved.stat()
    size_bytes = st_info.st_size
    cache_key = (
        str(resolved),
        int(st_info.st_mtime_ns),
        int(size_bytes),
        float(silence_threshold_db),
        -1.0 if req_max is None else float(req_max),
    )
    with _INSPECT_CACHE_LOCK:
        cached = _INSPECT_CACHE.get(cache_key)
        if cached is not None:
            return copy.deepcopy(cached)

    size_mib = round(size_bytes / (1024 * 1024), 4)
    result["size_bytes"] = size_bytes
    result["size_mib"] = size_mib

    probe_cmd = [
        FFPROBE_EXE,
        "-v",
        "error",
        "-show_entries",
        "format=duration,size,bit_rate:stream=index,codec_type,codec_name,width,height,r_frame_rate,pix_fmt,sample_rate,channels",
        "-of",
        "json",
        str(resolved),
    ]
    probe = subprocess.run(
        probe_cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if probe.returncode != 0:
        result["error"] = f"ffprobe 探测失败（exit={probe.returncode}）：{probe.stderr.strip()}"
        return result

    try:
        probe_data = json.loads(probe.stdout or "{}")
    except json.JSONDecodeError as exc:
        result["error"] = f"ffprobe JSON 解析失败：{exc}"
        return result

    fmt = probe_data.get("format") or {}
    streams = probe_data.get("streams") or []

    try:
        duration_sec = round(float(fmt.get("duration") or 0.0), 3)
    except (TypeError, ValueError):
        duration_sec = 0.0
    result["duration_sec"] = duration_sec
    eff_max_size_mib = resolve_max_size_mib(duration_sec, req_max)
    result["max_size_mib"] = eff_max_size_mib
    result["within_size_limit"] = bool(size_mib <= eff_max_size_mib)
    result["needs_compression"] = size_mib > eff_max_size_mib

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    if not video_stream:
        result["error"] = "文件中未检测到有效视频流。"
        return result

    result["width"] = int(video_stream.get("width") or 0)
    result["height"] = int(video_stream.get("height") or 0)
    result["fps"] = _parse_fps(video_stream.get("r_frame_rate"))
    result["video_codec"] = video_stream.get("codec_name")
    result["pix_fmt"] = video_stream.get("pix_fmt")

    if audio_stream:
        result["has_audio_stream"] = True
        result["audio_codec"] = audio_stream.get("codec_name")
        try:
            result["audio_sample_rate"] = int(audio_stream.get("sample_rate") or 0)
        except (TypeError, ValueError):
            result["audio_sample_rate"] = None
        try:
            result["audio_channels"] = int(audio_stream.get("channels") or 0)
        except (TypeError, ValueError):
            result["audio_channels"] = None

        # v6.3 性能优化：单遍纯音频流解码 (-vn 跳过 1080p 视频软解)，一次算出响度 + 真音乐谐波（提速 6×~10×）
        single_pass_done = False
        if np is not None:
            sr_fast = 16000
            pcm_cmd = [
                FFMPEG_EXE,
                "-hide_banner",
                "-loglevel",
                "error",
                "-t",
                "90.0",
                "-i",
                str(resolved),
                "-vn",
                "-ac",
                "1",
                "-ar",
                str(sr_fast),
                "-f",
                "f32le",
                "pipe:1",
            ]
            try:
                pcm_proc = subprocess.run(pcm_cmd, capture_output=True, timeout=20)
                if pcm_proc.returncode == 0 and pcm_proc.stdout:
                    arr_pcm = np.frombuffer(pcm_proc.stdout, dtype=np.float32)
                    if arr_pcm.size >= 64:
                        a_metrics = _analyze_pcm_volume_and_musicality(
                            arr_pcm,
                            sr=sr_fast,
                            silence_threshold_db=silence_threshold_db,
                        )
                        result.update(a_metrics)
                        single_pass_done = True
            except Exception:
                single_pass_done = False

        if not single_pass_done:
            # 兜底：带 -vn 跳过视频解码执行 volumedetect
            vol_cmd = [
                FFMPEG_EXE,
                "-hide_banner",
                "-i",
                str(resolved),
                "-vn",
                "-af",
                "volumedetect",
                "-f",
                "null",
                "NUL",
            ]
            vol = subprocess.run(
                vol_cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            vol_output = (vol.stderr or "") + "\n" + (vol.stdout or "")
            mean_m = MEAN_VOL_RE.search(vol_output)
            max_m = MAX_VOL_RE.search(vol_output)
            mean_db = _parse_db_value(mean_m.group(1)) if mean_m else None
            max_db = _parse_db_value(max_m.group(1)) if max_m else None

            result["mean_volume_db"] = mean_db
            result["max_volume_db"] = max_db

            if (
                mean_db is not None
                and max_db is not None
                and mean_db > silence_threshold_db
                and max_db > -35.0
            ):
                result["has_valid_audio"] = True
                musicality = analyze_audio_musicality(str(resolved))
                result["spectral_flatness"] = musicality["spectral_flatness"]
                result["spectral_crest"] = musicality["spectral_crest"]
                result["tonal_score"] = musicality["tonal_score"]
                result["is_noise_only"] = musicality["is_noise_only"]

    result["ok"] = True
    with _INSPECT_CACHE_LOCK:
        if len(_INSPECT_CACHE) >= _INSPECT_CACHE_MAX:
            _INSPECT_CACHE.pop(next(iter(_INSPECT_CACHE)))
        _INSPECT_CACHE[cache_key] = copy.deepcopy(result)
    return result


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="探测抖音待发布视频的音画流与真实音量响度。")
    parser.add_argument("--video", required=True, help="待检测的视频文件路径")
    parser.add_argument(
        "--silence-threshold-db",
        type=float,
        default=-45.0,
        help="静音判定阈值（dB），默认 -45.0",
    )
    parser.add_argument(
        "--max-size-mib",
        type=float,
        default=None,
        help="上传安全体积阈值（MiB）；默认留空按时长自适应（<=60s 为 45 MiB，>60s 按 0.75 MiB/s 放宽至最高 512 MiB）",
    )
    args = parser.parse_args()

    info = inspect_video(
        video_path=args.video,
        silence_threshold_db=args.silence_threshold_db,
        max_size_mib=args.max_size_mib,
    )
    print(json.dumps(info, ensure_ascii=False, allow_nan=False))
    return 0 if info["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
