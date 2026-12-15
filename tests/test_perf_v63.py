# -*- coding: utf-8 -*-
"""
Studio v6.3 全链路性能优化与硬件加速行为验收测试（test_perf_v63.py）。

覆盖 6 项核心行为与边界条件（全部真机 FFmpeg / WebGL2 执行，零 Mock 占位）：
1. GPU 硬件编码器真实探活与进程内缓存；
2. inspect_video 单遍 -vn PCM 响度/谐波门禁（真旋律/静音/纯白噪三分支）+ mtime/size 缓存命中与修改即失效；
3. prepare_package 对合规 H.264 yuv420p 与 yuvj420p 双双命中 fast_remux 零重编码；
4. studio_ops.build_run_entry 文件指纹缓存命中与写入刷新防脏读；
5. fast_edit_cli 多分镜并发渲染 + 单遍 xfade/调色/黑边/ASS 字幕合流严格保序；
6. vibe_cinema_studio 微批 IPC + 异步管道 + 硬件编码产出标准 tv-range yuv420p，衔接 quality_audit 并发接触表。
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from PIL import Image, ImageStat

import fast_edit_cli  # noqa: E402
import inspect_media  # noqa: E402
import prepare_publish_package  # noqa: E402
import quality_audit  # noqa: E402
import studio_ops  # noqa: E402
import vibe_cinema_studio  # noqa: E402


def _make_video(
    out_mp4: Path,
    audio_expr: str,
    pix_fmt: str = "yuv420p",
    duration: float = 2.0,
    color: str = "0x18263a",
    size: str = "720x1280",
) -> Path:
    cmd = [
        inspect_media.FFMPEG_EXE,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c={color}:s={size}:d={duration:.2f}:r=30",
        "-f",
        "lavfi",
        "-i",
        audio_expr,
        "-t",
        f"{duration:.2f}",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        pix_fmt,
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-ar",
        "44100",
        "-shortest",
        str(out_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not out_mp4.is_file():
        raise RuntimeError(f"测试视频生成失败：{proc.stderr}")
    return out_mp4


class TestPerfV63(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="test_perf_v63_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_01_hw_encoder_probe_and_cache(self) -> None:
        """验证硬件编码器探活返回合法结构，且二次读取直接命中缓存 (<10ms)。"""
        info_cold = inspect_media.detect_best_h264_encoder(force_refresh=True)
        self.assertIn(info_cold["encoder"], ("h264_nvenc", "h264_qsv", "h264_amf", "libx264"))
        self.assertIsInstance(info_cold["is_hw"], bool)
        self.assertIsInstance(info_cold["available_hw"], list)
        if info_cold["is_hw"]:
            self.assertIn(info_cold["encoder"], info_cold["available_hw"])

        t0 = time.perf_counter()
        info_hot = inspect_media.detect_best_h264_encoder()
        dt = time.perf_counter() - t0
        self.assertEqual(info_cold, info_hot)
        self.assertLess(dt, 0.02, f"硬件编码器缓存未生效，耗时 {dt:.4f}s")

    def test_02_inspect_video_single_pass_gate_and_cache_invalidation(self) -> None:
        """验证单遍 -vn PCM 探测精准区分旋律/静音/白噪，且缓存命中及文件变更自动失效。"""
        melody_mp4 = _make_video(
            self.tmp_dir / "melody.mp4",
            audio_expr="aevalsrc=0.25*sin(2*PI*440*t)+0.18*sin(2*PI*554.37*t)+0.15*sin(2*PI*659.25*t):s=44100:d=2.0",
        )
        silent_mp4 = _make_video(
            self.tmp_dir / "silent.mp4",
            audio_expr="anullsrc=channel_layout=stereo:sample_rate=44100",
        )
        noise_mp4 = _make_video(
            self.tmp_dir / "noise.mp4",
            audio_expr="anoisesrc=color=white:amplitude=0.35:sample_rate=44100:duration=2.0",
        )

        inspect_media._INSPECT_CACHE.clear()
        m1 = inspect_media.inspect_video(str(melody_mp4))
        self.assertTrue(m1["ok"])
        self.assertTrue(m1["has_valid_audio"], f"真旋律视频被误判静音：{m1}")
        self.assertFalse(m1["is_noise_only"], f"真旋律视频被误判为纯噪声：{m1}")
        self.assertIsNotNone(m1["tonal_score"])
        self.assertGreater(m1["tonal_score"], 0.45)

        # 二次命中缓存应极快且返回独立拷贝防调用方污染缓存
        t0 = time.perf_counter()
        m2 = inspect_media.inspect_video(str(melody_mp4))
        dt_hot = time.perf_counter() - t0
        self.assertEqual(m1, m2)
        self.assertLess(dt_hot, 0.02, f"inspect_video 缓存未命中，耗时 {dt_hot:.4f}s")
        m2["tonal_score"] = -999.0
        m3 = inspect_media.inspect_video(str(melody_mp4))
        self.assertEqual(m3["tonal_score"], m1["tonal_score"], "缓存对象被外部浅拷贝污染！")

        # 静音拦截与纯白噪拦截边界校验
        s_info = inspect_media.inspect_video(str(silent_mp4))
        self.assertTrue(s_info["ok"])
        self.assertFalse(s_info["has_valid_audio"], f"静音视频未被拦截：{s_info}")

        n_info = inspect_media.inspect_video(str(noise_mp4))
        self.assertTrue(n_info["ok"])
        self.assertTrue(n_info["has_valid_audio"])
        self.assertTrue(n_info["is_noise_only"], f"纯白噪视频未被识破：{n_info}")

        # 覆写同一路径为静音文件，验证 mtime/size 指纹让缓存自动失效
        time.sleep(0.05)
        shutil.copyfile(silent_mp4, melody_mp4)
        m_after = inspect_media.inspect_video(str(melody_mp4))
        self.assertFalse(m_after["has_valid_audio"], "文件覆写后 inspect_video 返回了陈旧缓存！")

    def test_03_prepare_package_zero_reencode_fast_remux(self) -> None:
        """验证合规 H.264 yuv420p 与 yuvj420p 均命中 fast_remux 零重编码。"""
        for fmt in ("yuv420p", "yuvj420p"):
            vid = _make_video(
                self.tmp_dir / f"src_{fmt}.mp4",
                audio_expr="aevalsrc=0.28*sin(2*PI*392*t)+0.16*sin(2*PI*493.88*t):s=44100:d=2.0",
                pix_fmt=fmt,
                color="0x3366aa",
            )
            out_dir = self.tmp_dir / f"pkg_{fmt}"
            rc, res = prepare_publish_package.prepare_package(
                video_path=str(vid),
                output_dir=str(out_dir),
            )
            self.assertEqual(rc, 0, f"{fmt} 入包失败：{res}")
            self.assertEqual(
                res.get("transcode_mode"),
                "fast_remux",
                f"{fmt} 未走 fast_remux 零重编码：{res.get('transcode_mode')}",
            )
            self.assertTrue(Path(res["cover_4x3_path"]).is_file())
            self.assertTrue(Path(res["cover_3x4_path"]).is_file())

    def test_04_studio_ops_run_entry_cache_and_invalidation(self) -> None:
        """验证 build_run_entry 缓存命中，且更新 workflow_result.json 后立即刷新。"""
        run_dir = self.tmp_dir / "fake_run_001"
        run_dir.mkdir(parents=True, exist_ok=True)
        res_json = run_dir / "workflow_result.json"
        payload = {
            "run_id": "fake_run_001",
            "mode_label": "Studio v6.3",
            "status": "ready_for_review",
            "created_at": "2026-12-10T12:00:00+08:00",
            "plan": {
                "title": "旧标题测试",
                "caption_body": "旧正文",
                "hashtags": ["雪夜"],
            },
        }
        res_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        studio_ops._RUN_ENTRY_CACHE.clear()
        e1 = studio_ops.build_run_entry(run_dir)
        self.assertIsNotNone(e1)
        self.assertEqual(e1["plan"]["title"], "旧标题测试")

        # 缓存命中且外部修改返回 dict 不污染缓存
        e2 = studio_ops.build_run_entry(run_dir)
        self.assertEqual(e2["plan"]["title"], "旧标题测试")
        e2["plan"]["title"] = "外部篡改"
        e3 = studio_ops.build_run_entry(run_dir)
        self.assertEqual(e3["plan"]["title"], "旧标题测试")

        # 更新落盘文件后缓存立刻失效刷新
        time.sleep(0.05)
        payload["plan"]["title"] = "刷新后的新标题"
        payload["status"] = "published"
        res_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        e4 = studio_ops.build_run_entry(run_dir)
        self.assertEqual(e4["plan"]["title"], "刷新后的新标题", "workflow_result.json 修改后缓存未刷新！")

    def test_05_fast_edit_parallel_order_and_single_pass_filters(self) -> None:
        """验证多分镜并发渲染 + 单遍 xfade/调色/字幕合流严格保持分镜顺序且音画合法。"""
        # 构造 4 张亮度明显递增的纯色测试图（黑 -> 暗灰 -> 浅灰 -> 亮白），校验拼接后时序严格单调递增
        img_paths = []
        luma_vals = [25, 95, 165, 235]
        for idx, lv in enumerate(luma_vals):
            p = self.tmp_dir / f"seq_{idx}.png"
            Image.new("RGB", (720, 1280), (lv, lv, lv)).save(p)
            img_paths.append(p)

        out_mp4 = self.tmp_dir / "parallel_order.mp4"
        spec = {
            "width": 720,
            "height": 1280,
            "fps": 30,
            "transition": "fade",
            "transition_sec": 0.25,
            "bgm_preset": "healing_piano",
            "director_style": "shinkai_poetic",
            "scenes": [
                {"path": str(img_paths[0]), "subtitle": "第一镜", "duration_sec": 1.6},
                {"path": str(img_paths[1]), "subtitle": "第二镜", "duration_sec": 1.6},
                {"path": str(img_paths[2]), "subtitle": "第三镜", "duration_sec": 1.6},
                {"path": str(img_paths[3]), "subtitle": "第四镜", "duration_sec": 1.6},
            ],
        }
        res = fast_edit_cli.render_fast_edit(spec, str(out_mp4))
        self.assertTrue(res.get("ok"), f"fast_edit 并行渲染失败：{res}")
        info = inspect_media.inspect_video(str(out_mp4))
        self.assertTrue(info["ok"] and info["has_valid_audio"])
        self.assertEqual(info["pix_fmt"], "yuv420p")

        # 抽取 4 个分镜中心时刻并校验平均亮度严格递增，证明并发未打乱分镜顺序
        sampled_lumas = []
        for idx, ts in enumerate((0.6, 2.0, 3.4, 4.9)):
            fr = self.tmp_dir / f"check_{idx}.png"
            subprocess.run(
                [
                    inspect_media.FFMPEG_EXE, "-y", "-loglevel", "error",
                    "-ss", f"{ts:.2f}", "-i", str(out_mp4), "-frames:v", "1", str(fr),
                ],
                check=True,
            )
            with Image.open(fr) as im:
                # 仅取画幅中央避开 letterbox 黑边与底部字幕
                box = im.crop((180, 320, 540, 820)).convert("L")
                sampled_lumas.append(float(ImageStat.Stat(box).mean[0]))

        self.assertLess(sampled_lumas[0], sampled_lumas[1], f"分镜顺序错乱：{sampled_lumas}")
        self.assertLess(sampled_lumas[1], sampled_lumas[2], f"分镜顺序错乱：{sampled_lumas}")
        self.assertLess(sampled_lumas[2], sampled_lumas[3], f"分镜顺序错乱：{sampled_lumas}")

    def test_06_vibe_cinema_batch_ipc_async_tv_yuv420p_and_qa_parallel(self) -> None:
        """端到端校验微批 IPC + 异步队列 + 硬件编码标准 yuv420p 输出与并发质检接触表。"""
        wav_path = self.tmp_dir / "tone_2s.wav"
        subprocess.run(
            [
                inspect_media.FFMPEG_EXE, "-y", "-loglevel", "error",
                "-f", "lavfi",
                "-i", "aevalsrc=0.25*sin(2*PI*261.63*t)+0.20*sin(2*PI*329.63*t)+0.18*sin(2*PI*392.00*t):s=44100:d=2.2",
                str(wav_path),
            ],
            check=True,
        )
        out_mp4 = self.tmp_dir / "vc_v63.mp4"
        poster_png = self.tmp_dir / "vc_poster.png"
        vc = vibe_cinema_studio.render_vibe_cinema_mv(
            output_mp4=out_mp4,
            song_title="雪夜微风",
            artist="独立测试",
            audio_path=wav_path,
            engine="hd2d_pixel_story",
            palette="snow_pavilion",
            director_style="shinkai_poetic",
            duration_sec=2.0,
            fps=30,
            poster_png=poster_png,
            artisan_restraint=True,
        )
        self.assertTrue(out_mp4.is_file() and poster_png.is_file())
        info = inspect_media.inspect_video(str(out_mp4))
        self.assertTrue(info["ok"] and info["has_valid_audio"])
        self.assertEqual(info["pix_fmt"], "yuv420p", f"新渲染视频未强制输出标准 tv-range yuv420p：{info}")
        self.assertEqual(info["video_codec"], "h264")
        self.assertEqual((info["width"], info["height"]), (1920, 1080))

        # 入包必须零重编码直通 fast_remux
        rc, pkg = prepare_publish_package.prepare_package(
            video_path=str(out_mp4),
            output_dir=str(self.tmp_dir / "pkg_vc"),
            cover_source=str(poster_png),
        )
        self.assertEqual(rc, 0)
        self.assertEqual(pkg.get("transcode_mode"), "fast_remux")

        # 并发质检必须产出五幕接触表与试听样片
        qa = quality_audit.audit_video_package(
            video_path=str(out_mp4),
            out_dir=str(self.tmp_dir / "qa_vc"),
            cover_4x3_path=pkg["cover_4x3_path"],
            cover_3x4_path=pkg["cover_3x4_path"],
            generate_artifacts=True,
        )
        self.assertTrue(qa["ok"])
        self.assertTrue(Path(qa["contact_sheet_path"]).is_file())
        self.assertTrue(Path(qa["audio_preview_path"]).is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
