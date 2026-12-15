# -*- coding: utf-8 -*-
"""
内置免版权立体声曲库与秒级视频混音引擎（BGM Mixer）。

借鉴 MoneyPrinterTurbo 的内建 BGM 自动混音思路，结合 numpy 向量化 DSP 合成与 FFmpeg 无损视频合流：
- 零外部联网依赖、零版权风险、不抢占用户桌面焦点；
- 支持 4 套 44.1kHz 立体声高审美氛围曲风在线试听与一键混入；
- 支持用户自定义任意本地 MP3/WAV/M4A/FLAC/AAC 音频文件循环对齐混音与原声比例调节。
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from inspect_media import FFMPEG_EXE, inspect_video  # noqa: E402

ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac", ".ogg"}

BGM_PRESETS: List[Dict[str, Any]] = [
    {
        "id": "cyber_neon",
        "name": "赛博霓虹夜雨 · Synthwave",
        "mood": "科技 / 像素 / 赛博夜景",
        "bpm": 100,
    },
    {
        "id": "healing_piano",
        "name": "深夜治愈微光 · Lo-Fi Ambient",
        "mood": "治愈 / 温柔 / 情绪独白",
        "bpm": 76,
    },
    {
        "id": "upbeat_tech",
        "name": "科技节奏律动 · Electro Pulse",
        "mood": "代码展示 / 产品测评 / 效率工具",
        "bpm": 118,
    },
    {
        "id": "epic_cinematic",
        "name": "史诗大片弦音 · Cinematic Rise",
        "mood": "视觉大片 / 3D 渲染 / 震撼转场",
        "bpm": 84,
    },
]

BGM_PRESET_MAP = {item["id"]: item for item in BGM_PRESETS}


def _midi_to_hz(midi_note: float) -> float:
    return 440.0 * (2.0 ** ((midi_note - 69.0) / 12.0))


def _apply_stereo_echo(left: np.ndarray, right: np.ndarray, sr: int, delay_sec: float = 0.19, decay: float = 0.28) -> tuple:
    """轻量 Ping-Pong 立体声回声混响，消除干涩电子感。"""
    delay_samples = max(1, int(sr * delay_sec))
    out_l = left.copy()
    out_r = right.copy()
    if delay_samples < len(left):
        out_l[delay_samples:] += right[:-delay_samples] * decay
        out_r[delay_samples:] += left[:-delay_samples] * decay
    delay2 = delay_samples * 2
    if delay2 < len(left):
        out_l[delay2:] += left[:-delay2] * (decay * 0.45)
        out_r[delay2:] += right[:-delay2] * (decay * 0.45)
    return out_l, out_r


def synthesize_bgm_wav(
    preset_id: str,
    duration_sec: float,
    out_wav: Path,
    sample_rate: int = 44100,
) -> Path:
    """利用 numpy 向量化 DSP 在数十毫秒内生成 44.1kHz 16-bit 立体声高审美配乐 WAV。"""
    pid = (preset_id or "cyber_neon").strip().lower()
    if pid not in BGM_PRESET_MAP:
        raise ValueError(f"未知的内置曲风 preset_id：{preset_id!r}，可选：{list(BGM_PRESET_MAP.keys())}")

    dur = max(1.0, float(duration_sec))
    total_samples = int(round(dur * sample_rate))
    t = np.linspace(0.0, dur, total_samples, endpoint=False, dtype=np.float64)

    left = np.zeros(total_samples, dtype=np.float64)
    right = np.zeros(total_samples, dtype=np.float64)

    if pid == "cyber_neon":
        # Cm9 -> Abmaj7 -> Fm9 -> G7sus4（经典赛博夜雨进行）
        chords = [
            [48, 55, 60, 63, 67, 70],
            [44, 51, 56, 60, 63, 67],
            [41, 48, 53, 56, 60, 63],
            [43, 50, 55, 60, 62, 67],
        ]
        bar_sec = 2.4
        arp_step = 0.30
        detune = 0.55
    elif pid == "healing_piano":
        # Fmaj7 -> G6 -> Em7 -> Am9（温暖治愈日系进行）
        chords = [
            [53, 60, 64, 69, 72],
            [55, 62, 64, 67, 71],
            [52, 59, 62, 67, 71],
            [45, 57, 60, 64, 71],
        ]
        bar_sec = 2.8
        arp_step = 0.45
        detune = 0.35
    elif pid == "upbeat_tech":
        # Am7 -> Fmaj7 -> Cmaj7 -> G6（明快科技律动）
        chords = [
            [45, 57, 60, 64, 67],
            [41, 53, 57, 60, 64],
            [48, 60, 64, 67, 71],
            [43, 55, 59, 62, 67],
        ]
        bar_sec = 2.0
        arp_step = 0.25
        detune = 0.48
    else:  # epic_cinematic
        # Dm9 -> Bbmaj7 -> Csus4 -> Dm(add9)（深沉宽广电影弦乐）
        chords = [
            [38, 50, 57, 62, 65, 69],
            [34, 46, 53, 58, 62, 65],
            [36, 48, 55, 60, 65, 67],
            [38, 50, 57, 62, 64, 69],
        ]
        bar_sec = 3.0
        arp_step = 0.50
        detune = 0.65

    bar_idx = (np.floor(t / bar_sec).astype(np.int64)) % len(chords)
    bar_pos = np.mod(t, bar_sec) / bar_sec
    # 柔和每小节呼吸感包络
    pad_env = np.minimum(1.0, bar_pos * 5.0) * np.minimum(1.0, (1.0 - bar_pos) * 6.0 + 0.35)

    for c_idx, notes in enumerate(chords):
        mask = bar_idx == c_idx
        if not np.any(mask):
            continue
        tm = t[mask]
        em = pad_env[mask]

        pad_l = np.zeros_like(tm)
        pad_r = np.zeros_like(tm)
        for n_i, midi in enumerate(notes):
            f = _midi_to_hz(midi)
            weight = 0.34 if n_i == 0 else (0.18 if n_i <= 2 else 0.11)
            # 温暖基频 + 二次/三次柔和泛音 + 左右微失谐宽声场
            osc_l = (
                np.sin(2.0 * np.pi * (f + detune * 0.5) * tm)
                + 0.26 * np.sin(2.0 * np.pi * (f * 2.0) * tm + 0.3)
                + 0.08 * np.sin(2.0 * np.pi * (f * 3.0) * tm)
            )
            osc_r = (
                np.sin(2.0 * np.pi * (f - detune * 0.5) * tm + 0.2)
                + 0.26 * np.sin(2.0 * np.pi * (f * 2.0) * tm + 0.6)
                + 0.08 * np.sin(2.0 * np.pi * (f * 3.0) * tm + 0.4)
            )
            pad_l += osc_l * weight
            pad_r += osc_r * weight

        left[mask] += pad_l * em * 0.72
        right[mask] += pad_r * em * 0.72

        # 叠加清澈琶音/律动点缀
        step_idx = np.floor(tm / arp_step).astype(np.int64)
        step_phase = np.mod(tm, arp_step) / arp_step
        pluck_env = np.exp(-step_phase * (5.2 if pid != "epic_cinematic" else 3.2)) * np.minimum(1.0, step_phase * 25.0)

        arp_notes = notes[1:] if len(notes) > 2 else notes
        arp_freqs = np.array([_midi_to_hz(n + 12) for n in arp_notes], dtype=np.float64)
        chosen_f = arp_freqs[step_idx % len(arp_freqs)]
        arp_wave = (
            np.sin(2.0 * np.pi * chosen_f * tm)
            + 0.30 * np.sin(2.0 * np.pi * chosen_f * 2.0 * tm)
        ) * pluck_env

        pan_l = np.where((step_idx % 2) == 0, 0.30, 0.16)
        pan_r = np.where((step_idx % 2) == 0, 0.16, 0.30)
        left[mask] += arp_wave * pan_l
        right[mask] += arp_wave * pan_r

    # 科技与赛博曲风加入低频律动脉冲（低切干净、不轰头）
    if pid in ("cyber_neon", "upbeat_tech"):
        beat_sec = 60.0 / float(BGM_PRESET_MAP[pid]["bpm"])
        beat_phase = np.mod(t, beat_sec) / beat_sec
        kick_freq = 48.0 + 75.0 * np.exp(-beat_phase * 26.0)
        kick_env = np.exp(-beat_phase * 14.0) * np.minimum(1.0, beat_phase * 60.0)
        kick = np.sin(2.0 * np.pi * kick_freq * beat_phase * beat_sec) * kick_env * (0.28 if pid == "upbeat_tech" else 0.20)
        left += kick
        right += kick

    # 立体声回声混响
    left, right = _apply_stereo_echo(left, right, sample_rate, delay_sec=0.19, decay=0.28)

    # 轻度首尾防爆音平滑包络
    edge_samples = min(int(sample_rate * 0.08), total_samples // 4)
    if edge_samples > 1:
        ramp = np.linspace(0.0, 1.0, edge_samples, dtype=np.float64)
        left[:edge_samples] *= ramp
        right[:edge_samples] *= ramp
        left[-edge_samples:] *= ramp[::-1]
        right[-edge_samples:] *= ramp[::-1]

    # 柔和软限幅 + 归一化到 -3.5 dBFS（确保视频混音后响度饱满在 -16 ~ -22 dB 左右）
    left = np.tanh(left * 0.85)
    right = np.tanh(right * 0.85)
    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-6)
    target_peak = 0.68
    left = left * (target_peak / peak)
    right = right * (target_peak / peak)

    stereo = np.empty((total_samples, 2), dtype=np.int16)
    stereo[:, 0] = np.clip(left * 32767.0, -32767.0, 32767.0).astype(np.int16)
    stereo[:, 1] = np.clip(right * 32767.0, -32767.0, 32767.0).astype(np.int16)

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(stereo.tobytes())

    return out_wav


def mix_video_bgm(
    video_path: str,
    out_video_path: str,
    preset_id: str = "",
    bgm_file: str = "",
    bgm_volume: float = 0.85,
    original_volume: float = 0.0,
    fade_in_sec: float = 0.4,
    fade_out_sec: float = 1.2,
) -> Dict[str, Any]:
    """将内置曲风预设或本地音频文件极速无损合流至视频，返回最新音画体检报告。"""
    src = Path(video_path).expanduser().resolve()
    if not src.is_file():
        raise FileNotFoundError(f"待混音视频不存在：{src}")

    info = inspect_video(str(src))
    if not info.get("ok"):
        raise RuntimeError(f"视频探测失败：{info.get('error')}")

    dur = max(0.5, float(info.get("duration_sec") or 1.0))
    has_orig_audio = bool(info.get("has_audio_stream"))

    bgm_vol = max(0.05, min(2.0, float(bgm_volume)))
    orig_vol = max(0.0, min(1.5, float(original_volume)))
    fin = max(0.0, min(dur * 0.45, float(fade_in_sec)))
    fout = max(0.0, min(dur * 0.45, float(fade_out_sec)))
    fade_out_start = max(0.0, dur - fout)

    out_path = Path(out_video_path).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    temp_dir = Path(tempfile.mkdtemp(prefix="bgm_mix_"))
    try:
        bgm_source_label = ""
        use_loop = False
        if bgm_file and str(bgm_file).strip():
            bgm_src = Path(bgm_file).expanduser().resolve()
            if not bgm_src.is_file():
                raise FileNotFoundError(f"指定的本地音乐文件不存在：{bgm_src}")
            if bgm_src.suffix.lower() not in ALLOWED_AUDIO_EXTS:
                raise ValueError(f"不支持的音频格式：{bgm_src.suffix}（仅支持 {', '.join(sorted(ALLOWED_AUDIO_EXTS))}）")
            audio_input = bgm_src
            bgm_source_label = f"本地音频：{bgm_src.name}"
            use_loop = True
        else:
            pid = (preset_id or "cyber_neon").strip().lower()
            audio_input = temp_dir / f"{pid}.wav"
            synthesize_bgm_wav(pid, dur + 0.5, audio_input)
            bgm_source_label = BGM_PRESET_MAP[pid]["name"]

        bgm_chain = [
            f"atrim=0:{dur:.3f}",
            "asetpts=PTS-STARTPTS",
            f"volume={bgm_vol:.3f}",
        ]
        if fin > 0.02:
            bgm_chain.append(f"afade=t=in:st=0:d={fin:.3f}")
        if fout > 0.02:
            bgm_chain.append(f"afade=t=out:st={fade_out_start:.3f}:d={fout:.3f}")
        bgm_filter = ",".join(bgm_chain)

        cmd: List[str] = [
            FFMPEG_EXE,
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(src),
        ]
        if use_loop:
            cmd.extend(["-stream_loop", "-1"])
        cmd.extend(["-i", str(audio_input)])

        if has_orig_audio and orig_vol > 0.01:
            filter_complex = (
                f"[0:a]atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,volume={orig_vol:.3f}[orig];"
                f"[1:a]{bgm_filter}[bgm];"
                f"[orig][bgm]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]"
            )
        else:
            filter_complex = f"[1:a]{bgm_filter}[aout]"

        tmp_out = temp_dir / "mixed_out.mp4"
        cmd.extend(
            [
                "-filter_complex",
                filter_complex,
                "-map",
                "0:v:0",
                "-map",
                "[aout]",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "44100",
                "-ac",
                "2",
                "-shortest",
                "-movflags",
                "+faststart",
                str(tmp_out),
            ]
        )

        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        if proc.returncode != 0 or not tmp_out.is_file():
            raise RuntimeError(f"FFmpeg 混音失败（exit={proc.returncode}）：{(proc.stderr or proc.stdout).strip()}")

        staged_tmp = out_path.parent / f"._tmp_{uuid.uuid4().hex[:8]}_{out_path.name}"
        try:
            shutil.copy2(tmp_out, staged_tmp)
            last_exc: Optional[BaseException] = None
            for attempt in range(5):
                try:
                    os.replace(str(staged_tmp), str(out_path))
                    last_exc = None
                    break
                except (PermissionError, OSError) as exc:
                    last_exc = exc
                    if attempt < 4:
                        time.sleep(0.06)
            if last_exc is not None:
                raise last_exc
        finally:
            staged_tmp.unlink(missing_ok=True)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    post_info = inspect_video(str(out_path))
    return {
        "ok": True,
        "output_video_path": str(out_path),
        "bgm_source": bgm_source_label,
        "preset_id": (preset_id or "").strip().lower() if not bgm_file else "",
        "bgm_file": str(Path(bgm_file).resolve()) if bgm_file else "",
        "bgm_volume": bgm_vol,
        "original_volume": orig_vol,
        "fade_in_sec": fin,
        "fade_out_sec": fout,
        "media": post_info,
    }
