# -*- coding: utf-8 -*-
"""
douyin-ai-autopilot 确定性真实行为测试套件。
严格覆盖：
1. 无音轨与全静音双拦截（失败路径）；
2. 超体积自动码率压制并保持有效音轨（边界路径）；
3. 横屏 16:9 与竖屏 9:16 双封面 4:3 / 3:4 精准比例裁切及 browser_sandbox/uploads 原子暂存；
4. HTML5 Canvas 确定性逐帧渲染引擎（1080x1920 含 WebAudio 合成立体声）。

本测试全程在 tests/.tmp 本地目录执行，绝不向真实抖音账号发起任何发布请求。
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
from runtime_env import FFMPEG_EXE, PYTHON_EXE  # noqa: E402

INSPECT_SCRIPT = str(PROJECT_ROOT / "scripts" / "inspect_media.py")
PACKAGE_SCRIPT = str(PROJECT_ROOT / "scripts" / "prepare_publish_package.py")
RENDER_PS1 = str(PROJECT_ROOT / "scripts" / "render_html_canvas_video.ps1")
TEMPLATE_DIR = PROJECT_ROOT / "templates"
TMP_ROOT = PROJECT_ROOT / "tests" / ".tmp"


def run_cmd(cmd, expect_ok=True):
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if expect_ok and proc.returncode != 0:
        raise AssertionError(
            f"命令执行失败（exit={proc.returncode}）:\nCMD: {cmd}\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
        )
    return proc


def run_json_script(cmd, expected_exit=0):
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.returncode == expected_exit, (
        f"退出码不符：期望 {expected_exit}，实际 {proc.returncode}\n"
        f"CMD: {cmd}\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    )
    data = json.loads(proc.stdout.strip())
    return data


def test_1_silent_and_no_audio_rejection():
    print("[TEST 1] 无音轨 & 全静音双拦截门禁测试...")
    work = TMP_ROOT / "t1_silence"
    work.mkdir(parents=True, exist_ok=True)

    no_audio_mp4 = work / "no_audio.mp4"
    anull_mp4 = work / "all_silent.mp4"

    # 生成 3 秒 1080x1920 纯无声视频
    run_cmd(
        [
            FFMPEG_EXE,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=1080x1920:rate=30:duration=3",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(no_audio_mp4),
        ]
    )

    # 生成 3 秒 1080x1920 含空静音轨道（anullsrc）视频
    run_cmd(
        [
            FFMPEG_EXE,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=1080x1920:rate=30:duration=3",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-shortest",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(anull_mp4),
        ]
    )

    info_no = run_json_script([PYTHON_EXE, INSPECT_SCRIPT, "--video", str(no_audio_mp4)], 0)
    assert info_no["has_audio_stream"] is False, f"期望无音频流，实际：{info_no}"
    assert info_no["has_valid_audio"] is False, f"期望无有效音频，实际：{info_no}"

    info_null = run_json_script([PYTHON_EXE, INSPECT_SCRIPT, "--video", str(anull_mp4)], 0)
    assert info_null["has_audio_stream"] is True, f"期望检测到静音音频流，实际：{info_null}"
    assert info_null["has_valid_audio"] is False, f"全静音必须判为无有效音频，实际：{info_null}"

    pkg_no = run_json_script(
        [
            PYTHON_EXE,
            PACKAGE_SCRIPT,
            "--video",
            str(no_audio_mp4),
            "--output-dir",
            str(work / "pkg_no"),
        ],
        expected_exit=2,
    )
    assert pkg_no["error_code"] == "SILENT_OR_NO_AUDIO_REJECTED", f"错误码不符：{pkg_no}"

    pkg_null = run_json_script(
        [
            PYTHON_EXE,
            PACKAGE_SCRIPT,
            "--video",
            str(anull_mp4),
            "--output-dir",
            str(work / "pkg_null"),
        ],
        expected_exit=2,
    )
    assert pkg_null["error_code"] == "SILENT_OR_NO_AUDIO_REJECTED", f"错误码不符：{pkg_null}"
    print("  -> PASS（无音轨与全静音均被准确拦截，exit=2 / SILENT_OR_NO_AUDIO_REJECTED）")


def test_2_oversize_compression_with_valid_audio():
    print("[TEST 2] 超体积自动码率压制与音频保真测试...")
    work = TMP_ROOT / "t2_compress"
    work.mkdir(parents=True, exist_ok=True)
    heavy_mp4 = work / "heavy_1080p.mp4"

    # 生成含 -14 dB 和弦音轨且高码率（>0.5 MiB）的 3 秒 1920x1080 视频
    run_cmd(
        [
            FFMPEG_EXE,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=1920x1080:rate=30:duration=3",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=44100:duration=3",
            "-filter:a",
            "volume=-14dB",
            "-c:v",
            "libx264",
            "-crf",
            "10",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(heavy_mp4),
        ]
    )
    src_info = run_json_script([PYTHON_EXE, INSPECT_SCRIPT, "--video", str(heavy_mp4)], 0)
    assert src_info["size_mib"] > 0.25, f"测试源片需大于 0.25 MiB 才能触发压制，实际：{src_info['size_mib']}"
    assert src_info["has_valid_audio"] is True, f"测试源片必须含有效音频：{src_info}"

    pkg = run_json_script(
        [
            PYTHON_EXE,
            PACKAGE_SCRIPT,
            "--video",
            str(heavy_mp4),
            "--output-dir",
            str(work / "pkg"),
            "--max-size-mib",
            "0.25",
        ],
        expected_exit=0,
    )
    assert pkg["ok"] is True, f"打包应成功：{pkg}"
    assert pkg["transcode_mode"] in ("reencode", "reencode_second_pass"), f"应走压制分支：{pkg}"
    assert pkg["video_size_mib"] <= 0.25, f"压制后超出 0.25 MiB 上限：{pkg['video_size_mib']}"
    assert pkg["has_valid_audio"] is True, f"压制后音频丢失：{pkg}"

    recheck = run_json_script([PYTHON_EXE, INSPECT_SCRIPT, "--video", pkg["video_path"]], 0)
    assert recheck["has_valid_audio"] is True, f"复测应保持有效音频：{recheck}"
    assert recheck["size_mib"] <= 0.25, f"复测体积超限：{recheck['size_mib']}"
    print(
        f"  -> PASS（原片 {src_info['size_mib']:.3f} MiB -> 压制后 {pkg['video_size_mib']:.3f} MiB，"
        f"模式={pkg['transcode_mode']}，平均响度={pkg['mean_volume_db']} dB）"
    )
    return heavy_mp4


def _make_gradient_cover(path: Path, width: int, height: int):
    img = Image.new("RGB", (width, height), (20, 28, 64))
    draw = ImageDraw.Draw(img)
    for y in range(0, height, 8):
        r = int(40 + 180 * (y / max(1, height)))
        g = int(120 + 90 * (1 - y / max(1, height)))
        b = 210
        draw.rectangle([0, y, width, y + 8], fill=(r, g, b))
    img.save(path, format="PNG")


def test_3_dual_cover_aspect_ratios_and_sandbox_staging(voiced_mp4: Path):
    print("[TEST 3] 横屏 16:9 / 竖屏 9:16 双封面精准裁切与沙箱暂存测试...")
    work = TMP_ROOT / "t3_covers"
    work.mkdir(parents=True, exist_ok=True)

    for label, (w, h) in [("landscape_16x9", (1920, 1080)), ("portrait_9x16", (1080, 1920))]:
        src_img = work / f"src_{label}.png"
        _make_gradient_cover(src_img, w, h)

        mock_artifact = work / f"artifact_{label}"
        uploads_dir = mock_artifact / "browser_sandbox" / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        # 故意预置一个旧文件，验证暂存前会被清空
        stale_file = uploads_dir / "stale_old_file.txt"
        stale_file.write_text("stale", encoding="utf-8")

        pkg = run_json_script(
            [
                PYTHON_EXE,
                PACKAGE_SCRIPT,
                "--video",
                str(voiced_mp4),
                "--output-dir",
                str(work / f"pkg_{label}"),
                "--cover-source",
                str(src_img),
                "--artifact-dir",
                str(mock_artifact),
            ],
            expected_exit=0,
        )
        assert pkg["ok"] is True

        with Image.open(pkg["cover_4x3_path"]) as c43:
            w43, h43 = c43.size
            assert abs((w43 / h43) - (4.0 / 3.0)) < 0.01, f"{label} 4:3 比例偏差过大：{w43}x{h43}"
            assert min(w43, h43) >= 720, f"{label} 4:3 短边不足 720：{w43}x{h43}"

        with Image.open(pkg["cover_3x4_path"]) as c34:
            w34, h34 = c34.size
            assert abs((w34 / h34) - (3.0 / 4.0)) < 0.01, f"{label} 3:4 比例偏差过大：{w34}x{h34}"
            assert min(w34, h34) >= 720, f"{label} 3:4 短边不足 720：{w34}x{h34}"

        staged_names = sorted([p.name for p in uploads_dir.iterdir()])
        expected_names = sorted(["douyin_upload_final.mp4", "cover_4x3.jpg", "cover_3x4.jpg"])
        assert staged_names == expected_names, f"uploads 目录内容不符：{staged_names} vs {expected_names}"
        for name in expected_names:
            assert (uploads_dir / name).stat().st_size > 0, f"暂存文件为空：{name}"

        print(f"  -> {label}: 4:3={w43}x{h43}, 3:4={w34}x{h34}, uploads={staged_names} OK")
    print("  -> PASS")


def test_4_html_canvas_deterministic_renderer():
    print("[TEST 4] HTML5 Canvas 确定性逐帧渲染引擎测试（45帧 / 30fps / 1080x1920）...")
    work = TMP_ROOT / "t4_render"
    work.mkdir(parents=True, exist_ok=True)
    out_mp4 = work / "rendered_sample.mp4"
    out_cover = work / "rendered_cover.png"

    run_cmd(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            RENDER_PS1,
            "-ProjectDir",
            str(TEMPLATE_DIR),
            "-EntryHtml",
            "render_protocol_example.html",
            "-OutputMp4",
            str(out_mp4),
            "-CoverOutPath",
            str(out_cover),
            "-TotalFrames",
            "45",
            "-Fps",
            "30",
            "-Width",
            "1080",
            "-Height",
            "1920",
        ]
    )

    info = run_json_script([PYTHON_EXE, INSPECT_SCRIPT, "--video", str(out_mp4)], 0)
    assert info["width"] == 1080 and info["height"] == 1920, f"分辨率不符：{info}"
    assert 1.3 <= info["duration_sec"] <= 1.8, f"时长异常：{info['duration_sec']}"
    assert info["has_valid_audio"] is True, f"渲染产物应包含合成有效音频：{info}"
    assert out_cover.is_file() and out_cover.stat().st_size > 1024, "封面关键帧未成功导出"
    with Image.open(out_cover) as cim:
        assert cim.size == (1080, 1920), f"封面帧分辨率异常：{cim.size}"
    print(
        f"  -> PASS（1080x1920, {info['duration_sec']}s, {info['size_mib']} MiB, "
        f"mean={info['mean_volume_db']} dB）"
    )


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if TMP_ROOT.exists():
        shutil.rmtree(TMP_ROOT, ignore_errors=True)
    TMP_ROOT.mkdir(parents=True, exist_ok=True)

    try:
        test_1_silent_and_no_audio_rejection()
        voiced_mp4 = test_2_oversize_compression_with_valid_audio()
        test_3_dual_cover_aspect_ratios_and_sandbox_staging(voiced_mp4)
        test_4_html_canvas_deterministic_renderer()
        print("\nALL 4 BEHAVIORAL TESTS PASSED!")
    finally:
        # 测试结束后清理临时文件，保持仓库整洁
        shutil.rmtree(TMP_ROOT, ignore_errors=True)


if __name__ == "__main__":
    main()
