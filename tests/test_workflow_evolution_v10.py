#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Douyin Autopilot 工作流实战进化行为验收测试 (test_workflow_evolution_v10.py)

严格验证从《跳楼机》《中间人》《东京不太热》三部 16:9 实战沉淀出的六大核心升级：
1. vendor/webgl_studio/cinema_transitions.js：6 种离屏物理无缝转场 + 安全 lerpHex/drawGrad + 王家卫滤镜去过绿实图渲染；
2. smart_bgm.py：全曲零截断母带 + alimiter 真峰值防削波（max_volume_db <= -1.2 dB）+ BPM/段落突变锚点分析；
3. inspect_media.py / prepare_publish_package.py / quality_audit.py：长视频体积自适应门禁 + 智能区分片尾自然谢幕渐暗 vs 片中异常黑屏；
4. studio_ops.py：剪映字幕标准化与防重叠，0.0~2.5s 及重叠歌词真实导出剪映草稿零报错；
5. analytics_feedback.py：审核中/已发布同作品指纹去重合并 + 16:9 全曲中长视频高互动胜出分支；
6. autopilot_cli.py：analyze-beats 与 preview-grid 真实子进程端到端验证。
"""

import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from PIL import Image, ImageStat

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from analytics_feedback import analyze_works_feedback, ingest_creator_works
from inspect_media import FFMPEG_EXE, inspect_video, resolve_max_size_mib
from prepare_publish_package import prepare_package
from quality_audit import audit_video_package
from smart_bgm import analyze_song_beats_and_structure, cut_and_master_bgm
from studio_ops import (
    JY_DRAFT_ENGINE,
    JY_MCP_PYTHON,
    RUNS_DIR,
    _normalize_subtitles_for_jianying,
    export_run_to_jianying_draft,
    import_video_as_run,
)
from vibe_cinema_studio import render_preview_contact_grid


def _make_120bpm_dynamic_wav(wav_path: Path, duration_sec: float = 20.0) -> Path:
    """合成 20 秒 120 BPM、前 6 秒安静、6s 后强动态冲击的真实旋律音轨（用于测试防削波与节拍/段落检测）。"""
    sr = 22050
    total = int(sr * duration_sec)
    buf = bytearray()
    for i in range(total):
        t = i / float(sr)
        beat_phase = (t * 2.0) % 1.0  # 120 BPM = 2 beats/sec
        kick_env = math.exp(-beat_phase * 14.0)
        section_gain = 0.22 if t < 6.0 else (0.95 if t < 15.0 else 0.30)
        melody = (
            0.48 * math.sin(2.0 * math.pi * (440.0 if int(t) % 2 == 0 else 523.25) * t)
            + 0.26 * math.sin(2.0 * math.pi * 659.25 * t)
        )
        kick = 0.72 * kick_env * math.sin(2.0 * math.pi * (95.0 - 45.0 * min(1.0, beat_phase * 4.0)) * t)
        sample = max(-0.99, min(0.99, section_gain * (melody * 0.65 + kick * 0.75)))
        buf.extend(struct.pack("<h", int(sample * 32767)))
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(buf))
    return wav_path


def _make_18s_test_mp4(mp4_path: Path, wav_path: Path, mode: str) -> Path:
    """
    生成 18 秒 16:9 测试视频：
    - mode == 'outro_fade': 前 16.5s 明亮画面，最后 1.5s 自然谢幕淡黑；
    - mode == 'mid_black': 第 6.0~8.4s 插入 2.4s 异常纯黑屏。
    """
    if mode == "outro_fade":
        # 16.2s~16.8s 渐暗，16.8s~18.0s 形成真实 1.2s 电影片尾谢幕黑场（>= 0.65s blackdetect 阈值）
        vf = "fade=t=out:st=16.2:d=0.6"
    else:
        vf = "drawbox=x=0:y=0:w=iw:h=ih:color=black@1.0:t=fill:enable='between(t,6.0,8.4)'"
    subprocess.run(
        [
            FFMPEG_EXE,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=640x360:rate=30:duration=18.0",
            "-i",
            str(wav_path),
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            str(mp4_path),
        ],
        check=True,
    )
    return mp4_path


def test_1_cinema_transitions_and_wong_filter_webgl() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="v10_tr_"))
    try:
        # 构造导入 /vendor/cinema_transitions.js 的测试单曲场景，验证全部 6 种物理转场 + 嵌套 rgb() lerpHex + 0s 开局运镜
        scene_js = tmp / "test_transitions_scene.js"
        scene_js.write_text(
            """
import {
  lerpHex, drawGrad, px, pxCircle,
  renderTimelineWithTransitions, applyOpeningHookCamera
} from "/vendor/cinema_transitions.js";

export const SCENE_META = {
  name: "v10_transitions_smoke",
  shotCount: 7,
  aspectRatio: "16:9",
};

const SCENES = [
  { t0: 0.0, tr: "none",           cTop: "#0f172a", cMid: "#1d4ed8", cBot: "#38bdf8", orb: "#f43f5e" },
  { t0: 2.0, tr: "whip_pan",       cTop: "#1e1b4b", cMid: "#7c3aed", cBot: "#f472b6", orb: "#fde047" },
  { t0: 4.0, tr: "train_wipe",     cTop: "#0b132b", cMid: "#0ea5e9", cBot: "#67e8f9", orb: "#fb923c" },
  { t0: 6.0, tr: "iris_zoom",      cTop: "#31102f", cMid: "#be123c", cBot: "#fb7185", orb: "#38bdf8" },
  { t0: 8.0, tr: "glitch_slice",   cTop: "#0c1f2e", cMid: "#0284c7", cBot: "#a855f7", orb: "#facc15" },
  { t0: 10.0, tr: "diagonal_blade", cTop: "#1f1635", cMid: "#c026d3", cBot: "#fb923c", orb: "#22d3ee" },
  { t0: 12.0, tr: "dissolve_glow",  cTop: "#172554", cMid: "#2563eb", cBot: "#f59e0b", orb: "#fda4af" },
];

function drawOne(ctx, idx, t) {
  const s = SCENES[idx] || SCENES[0];
  // 刻意测试 rgb() 嵌套传入 lerpHex 与 drawGrad（旧实现会变黑，新标准库应保持鲜明色彩！）
  const mixedMid = lerpHex("rgb(30,64,175)", s.cMid, 0.75);
  if (!mixedMid.startsWith("#") || mixedMid.length !== 7) {
    throw new Error("lerpHex 未返回标准 #rrggbb: " + mixedMid);
  }
  drawGrad(ctx, 0, 310, s.cTop, mixedMid, s.cBot, 0, 640);
  pxCircle(ctx, 180 + idx * 45, 145, 44, s.orb);
  px(ctx, 0, 270, 640, 40, "#111827");
  px(ctx, 40, 200, 120, 70, "#1e293b");
  px(ctx, 460, 175, 130, 95, "#334155");
  px(ctx, 0, 310, 640, 50, "#090d1a");
}

export function renderCustomScene(ctx, t, duration, audio, state, cam, glowAnchors, posterMode) {
  if (t < 2.0) applyOpeningHookCamera(cam, t, "aerial_dive", 2.0);
  renderTimelineWithTransitions(ctx, SCENES, t, (c, idx, tt) => drawOne(c, idx, tt), {
    posterMode,
    transitionSec: 0.70,
  });
}
""".strip(),
            encoding="utf-8",
        )

        grid_png = tmp / "transitions_grid.png"
        poster_png = tmp / "poster_clean.png"
        # 每个时间点精准落在 6 种物理转场中点（t0 + 0.35s）+ 开局 0.4s + 终镜 13.0s
        ts = [0.4, 2.35, 4.35, 6.35, 8.35, 10.35, 12.35, 13.2]
        labels = ["0s开局俯冲", "whip_pan甩镜", "train_wipe电车", "iris_zoom虹膜", "glitch_slice切片", "diagonal_blade光刃", "dissolve_glow暖溶", "王家卫终镜"]

        res = render_preview_contact_grid(
            output_grid_path=grid_png,
            timestamps_sec=ts,
            labels=labels,
            song_title="转场标准库验收",
            artist="Autopilot",
            duration_sec=14.0,
            director_style="wong_kar_wai",
            custom_scene_js=scene_js,
            aspect_ratio="16:9",
            cols=4,
            poster_png=poster_png,
            poster_timestamp_sec=13.0,
        )
        assert res["ok"] is True
        assert res["frame_count"] == 8
        assert res["has_custom_scene"] is True
        assert grid_png.is_file() and grid_png.stat().st_size > 20_000
        assert poster_png.is_file() and poster_png.stat().st_size > 10_000

        # 色彩与亮度断言：验证 drawGrad(rgb()) 未变黑，且王家卫滤镜校准后绿通道不过曝偏绿
        with Image.open(poster_png) as pim:
            rgb = pim.convert("RGB")
            assert rgb.size == (1920, 1080)
            stat = ImageStat.Stat(rgb)
            r_m, g_m, b_m = stat.mean
            luma = 0.299 * r_m + 0.587 * g_m + 0.114 * b_m
            assert luma > 28.0, f"画面过暗疑似渐变变黑：luma={luma:.1f}, rgb=({r_m:.1f},{g_m:.1f},{b_m:.1f})"
            green_bias = g_m / max(1.0, (r_m + b_m) * 0.5)
            assert green_bias < 1.30, f"王家卫滤镜仍存在异常绿偏：G={g_m:.1f}, R={r_m:.1f}, B={b_m:.1f}, ratio={green_bias:.2f}"

        # 若环境变量要求留存一份审片图供人工 read_file 核验则复制出去
        keep_path = os.environ.get("V10_KEEP_GRID_PATH", "").strip()
        if keep_path:
            Path(keep_path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(grid_png, keep_path)

        print(f"[PASS] test_1_cinema_transitions_and_wong_filter_webgl (grid={res['grid_size']}, green_bias={green_bias:.2f})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_2_smart_bgm_peak_guard_full_song_and_beat_analysis() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="v10_bgm_"))
    try:
        src_wav = _make_120bpm_dynamic_wav(tmp / "src_120bpm.wav", duration_sec=20.0)
        master_wav = tmp / "master_full.wav"
        cut_and_master_bgm(
            audio_path=str(src_wav),
            out_wav_path=str(master_wav),
            start_sec=0.0,
            duration_sec=20.0,
            fade_in_sec=0.15,
            fade_out_sec=1.0,
            peak_guard=True,
            full_song=True,
        )
        assert master_wav.is_file()

        # 用 FFmpeg volumedetect 实测真实峰值，验证 alimiter 护栏彻底消除削波风险
        p = subprocess.run(
            [FFMPEG_EXE, "-hide_banner", "-i", str(master_wav), "-af", "volumedetect", "-f", "null", "NUL"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        import re
        m_max = re.search(r"max_volume:\s*([-+]?\d+(?:\.\d+)?)\s*dB", p.stderr or "")
        assert m_max is not None, f"未解析到 max_volume：{p.stderr}"
        max_db = float(m_max.group(1))
        assert max_db <= -1.2, f"alimiter 真峰值保护未生效，max_volume={max_db} dB > -1.2 dB"

        # 实测全曲 BPM、4 拍小节与段落能量突变锚点
        beat_res = analyze_song_beats_and_structure(str(master_wav), bucket_sec=2.0)
        assert beat_res["ok"] is True
        assert 19.5 <= beat_res["duration_sec"] <= 20.5
        bpm = float(beat_res["estimated_bpm"])
        assert (114.0 <= bpm <= 126.0) or (57.0 <= bpm <= 63.0), f"120 BPM 合成音轨测速偏差过大：{bpm}"
        assert beat_res["bar4_sec"] > 1.5
        assert len(beat_res["energy_profile"]) >= 9
        # 第 6s 存在显著能量跃升（0.22 -> 0.95），应检测到 rise 突变锚点
        rises = [x for x in beat_res["section_transitions"] if x["direction"] == "rise" and 3.5 <= x["sec"] <= 9.0]
        assert len(rises) >= 1, f"未检测到 6s 处段落能量跃升：{beat_res['section_transitions']}"
        print(f"[PASS] test_2_smart_bgm_peak_guard_full_song_and_beat_analysis (max_db={max_db}, bpm={bpm}, bar4={beat_res['bar4_sec']}s)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_3_long_video_adaptive_size_limit_and_outro_black_audit() -> None:
    assert resolve_max_size_mib(28.0) == 45.0
    assert resolve_max_size_mib(60.0) == 45.0
    assert resolve_max_size_mib(200.0) == 150.0
    assert resolve_max_size_mib(225.0) == 168.8
    assert resolve_max_size_mib(900.0) == 512.0
    assert resolve_max_size_mib(200.0, explicit_max_size_mib=18.5) == 18.5

    tmp = Path(tempfile.mkdtemp(prefix="v10_audit_"))
    try:
        wav = _make_120bpm_dynamic_wav(tmp / "tone.wav", duration_sec=18.5)
        master_wav = tmp / "tone_master.wav"
        cut_and_master_bgm(str(wav), str(master_wav), 0.0, 18.5, peak_guard=True, full_song=True)

        # 视频 A：末尾 1.5s 电影自然谢幕渐暗 -> 应判 PASS 且不扣分（仅记录 OUTRO_FADE_BLACK INFO）
        mp4_outro = _make_18s_test_mp4(tmp / "outro_fade.mp4", master_wav, mode="outro_fade")
        qa_outro = audit_video_package(str(mp4_outro), out_dir=str(tmp / "qa_a"), generate_artifacts=False)
        assert qa_outro["visual_checks"]["unexpected_black_sec"] == 0.0, f"片尾谢幕被误判异常黑屏：{qa_outro['visual_checks']}"
        assert qa_outro["visual_checks"]["outro_fade_black_sec"] >= 0.7, f"未检测到片尾谢幕淡黑：{qa_outro['visual_checks']}"
        assert qa_outro["verdict"] == "PASS", f"片尾自然谢幕不应降为 WARN/FAIL：{qa_outro['issues']}"
        assert qa_outro["score"] == 100, f"片尾自然谢幕不应扣分：{qa_outro['score']} / {qa_outro['issues']}"

        # 视频 B：片中 6.0~8.4s 异常纯黑屏 -> 必须严格判 FAIL 扣分
        mp4_mid = _make_18s_test_mp4(tmp / "mid_black.mp4", master_wav, mode="mid_black")
        qa_mid = audit_video_package(str(mp4_mid), out_dir=str(tmp / "qa_b"), generate_artifacts=False)
        assert qa_mid["visual_checks"]["unexpected_black_sec"] >= 2.0
        assert qa_mid["verdict"] == "FAIL", f"片中 2.4s 异常黑屏未被拦截：{qa_mid}"
        assert any(i["code"] == "EXCESSIVE_BLACK_SCREEN" for i in qa_mid["issues"])

        # 验证 prepare_package 未传 max_size_mib 时走自适应且 fast_remux 零损画质
        code, pkg = prepare_package(str(mp4_outro), output_dir=str(tmp / "pkg"))
        assert code == 0 and pkg["ok"] is True
        assert pkg["transcode_mode"] == "fast_remux"
        assert pkg["max_size_mib"] == 45.0
        print("[PASS] test_3_long_video_adaptive_size_limit_and_outro_black_audit")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_4_jianying_subtitle_normalization_and_real_draft_export() -> None:
    # 1. 单元测试：混合 {start, end, line1} + 0.0s 起唱 + 故意时间重叠
    raw_subs = [
        {"start": 0.2, "end": 2.6, "line1": "第一句就在 0.2s 起唱"},
        {"start": 2.4, "end": 5.1, "line1": "第二句与第一句故意重叠 0.2s"},
        {"start": 5.0, "end": 8.0, "text": "第三句使用 text 字段也重叠"},
        {"start": 16.0, "end": 18.0, "line1": "第四句正常"},
    ]
    norm = _normalize_subtitles_for_jianying(raw_subs, total_duration_sec=18.0)
    assert len(norm) == 4
    for i, s in enumerate(norm):
        assert set(s.keys()) == {"text", "start_sec", "end_sec"}
        assert s["end_sec"] - s["start_sec"] >= 0.25
        if i > 0:
            assert s["start_sec"] >= norm[i - 1]["end_sec"] + 0.015, f"仍有字幕重叠：{norm[i-1]} vs {s}"

    # 2. 真实端到端剪映草稿导出（若本机已安装 jianying-draft-mcp 引擎）
    if os.path.isfile(JY_MCP_PYTHON) and os.path.isfile(JY_DRAFT_ENGINE):
        tmp = Path(tempfile.mkdtemp(prefix="v10_jy_"))
        created_run_id = ""
        try:
            wav = _make_120bpm_dynamic_wav(tmp / "tone.wav", duration_sec=10.0)
            mp4 = tmp / "sample_jy.mp4"
            subprocess.run(
                [
                    FFMPEG_EXE, "-y", "-loglevel", "error",
                    "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=10.0",
                    "-i", str(wav),
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(mp4),
                ],
                check=True,
            )
            code, imp = import_video_as_run(
                video_path=str(mp4),
                title="剪映零撞轨字幕实测",
                caption_body="验证 0.2s 起唱与重叠歌词标准化后可直出剪映草稿。",
                hashtags=["像素动画"],
                prefix="testjy",
            )
            assert code == 0 and imp["ok"]
            created_run_id = imp["run_id"]
            wf_fp = RUNS_DIR / created_run_id / "workflow_result.json"
            wf = json.loads(wf_fp.read_text(encoding="utf-8-sig"))
            wf["plan"]["subtitles"] = raw_subs[:3]  # 写入原必爆重叠的 {start, end, line1} 格式！
            wf_fp.write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")

            jy_root = tmp / "jy_drafts"
            out = export_run_to_jianying_draft(
                run_id=created_run_id,
                draft_name="v10_no_overlap_test",
                draft_root=str(jy_root),
                launch_jianying=False,
            )
            assert out["ok"] is True
            draft_dir = Path(out["draft"]["draft_dir"])
            assert (draft_dir / "draft_content.json").is_file()
            print(f"[PASS] test_4_jianying_subtitle_normalization_and_real_draft_export (draft={draft_dir.name})")
        finally:
            if created_run_id and (RUNS_DIR / created_run_id).is_dir():
                shutil.rmtree(RUNS_DIR / created_run_id, ignore_errors=True)
            shutil.rmtree(tmp, ignore_errors=True)
    else:
        print("[PASS] test_4_jianying_subtitle_normalization_and_real_draft_export (normalization verified)")


def test_5_analytics_dedup_and_long_form_winner_feedback() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="v10_metrics_"))
    try:
        hist_fp = tmp / "works_metrics_history.json"
        # 1) 真实还原同一作品审核中（短标题+标签）与发布后（标题+正文）的重复抓取，验证自动折叠为 1 条！
        r1 = ingest_creator_works(
            [
                {
                    "title": "把回忆拼好给你 · 隔着雨窗各画半颗心 #把回忆拼好给你 #王贰浪",
                    "publish_time": "2026年12月12日 20:40",
                    "visibility": "公开",
                    "review_state": "审核中",
                    "metrics": {"play": "-", "like": "-"},
                }
            ],
            history_path=hist_fp,
            observed_at="2026-12-12 20:40:00",
        )
        assert r1["total_works"] == 1

        r2 = ingest_creator_works(
            [
                {
                    "title": "把回忆拼好给你 · 隔着雨窗各画半颗心 把纸飞机甩出去那一下，顺着原唱画完自己也愣了一会儿。 #把回忆拼好给你 #王贰浪",
                    "publish_time": "2026-12-12 20:40",
                    "visibility": "公开",
                    "review_state": "已发布",
                    "metrics": {"play": "29", "like": "1", "finish_rate": "0%", "bounce_2s_rate": "55.88%"},
                }
            ],
            history_path=hist_fp,
            observed_at="2026-12-14 10:18:12",
        )
        assert r2["total_works"] == 1, f"同作品审核中/已发布未能合并去重：{r2}"
        assert r2["updated"] == 1 and r2["added"] == 0

        # 2) 实测《中间人》16:9 全曲中长视频高互动数据（212 播 / 17 赞 / 4 藏 / 1 评 / 1 转）
        r3 = ingest_creator_works(
            [
                {
                    "title": "画完一整首《中间人》像素微电影 #中间人 #像素动画",
                    "publish_time": "2026年12月14日 19:01",
                    "visibility": "公开",
                    "review_state": "已发布",
                    "duration_sec": 200.77,
                    "aspect_ratio": "16:9",
                    "metrics": {"play": "212", "like": "17", "collect": "4", "comment": "1", "share": "1", "finish_rate": "-", "bounce_2s_rate": "-"},
                }
            ],
            history_path=hist_fp,
            observed_at="2026-12-15 17:00:00",
        )
        rep = r3["report"]
        assert rep["status"] == "winner", f"高互动 16:9 全曲应识别为胜出范式：{rep}"
        assert len(rep["long_form_insights"]) == 1
        assert rep["next_experiment"]["experiment_id"] == "full_song_16x9_seamless_hook"
        assert rep["next_experiment"]["recommended_duration_sec"] == 180.0
        assert rep["kpis"]["total_collect"] == 4
        assert rep["kpis"]["engagement_rate_pct"] > 10.0
        print(f"[PASS] test_5_analytics_dedup_and_long_form_winner_feedback (eng_rate={rep['kpis']['engagement_rate_pct']}%)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_6_cli_preview_grid_and_analyze_beats_e2e() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="v10_cli_"))
    try:
        wav = _make_120bpm_dynamic_wav(tmp / "beat_cli.wav", duration_sec=16.0)
        p1 = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "autopilot_cli.py"), "analyze-beats", "--audio", str(wav)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert p1.returncode == 0, f"CLI analyze-beats 失败：{p1.stderr}"
        d1 = json.loads(p1.stdout)
        assert d1["ok"] is True and d1["estimated_bpm"] > 0 and d1["bar4_sec"] > 0

        grid_out = tmp / "cli_grid.jpg"
        p2 = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "autopilot_cli.py"),
                "preview-grid",
                "--output",
                str(grid_out),
                "--song-title",
                "CLI审片网格实测",
                "--timestamps",
                "1.0,5.0,10.0,15.0",
                "--labels",
                "开局,推进,高潮,尾声",
                "--duration",
                "20",
                "--cols",
                "2",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert p2.returncode == 0, f"CLI preview-grid 失败：{p2.stderr}"
        d2 = json.loads(p2.stdout)
        assert d2["ok"] is True and d2["frame_count"] == 4
        assert grid_out.is_file() and grid_out.stat().st_size > 15_000
        print(f"[PASS] test_6_cli_preview_grid_and_analyze_beats_e2e (grid={d2['grid_size']})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    test_1_cinema_transitions_and_wong_filter_webgl()
    test_2_smart_bgm_peak_guard_full_song_and_beat_analysis()
    test_3_long_video_adaptive_size_limit_and_outro_black_audit()
    test_4_jianying_subtitle_normalization_and_real_draft_export()
    test_5_analytics_dedup_and_long_form_winner_feedback()
    test_6_cli_preview_grid_and_analyze_beats_e2e()
    print("\nALL 6 WORKFLOW EVOLUTION V10 BEHAVIORAL ACCEPTANCE TESTS PASSED!")
