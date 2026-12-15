#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
平台无关的 16:9 多平台通用交付包引擎 (multi_platform_export.py)

解除对“抖音网页端单平台”的重度耦合：
- 将底层 16:9 像素音乐动画成片与元数据解耦为标准化的跨平台交付包（exports/）；
- 一键产出面向 B 站（16:9 电影横屏绝对主场，含 1920×1080 16:9 封面、分区与 10 标签）、
  抖音（4:3 + 3:4 双封面与精炼文案）与小红书（3:4 竖封与短分段文案）的可直接投稿资产包；
- 视频文件同盘优先采用硬链接（zero-copy）避免重复占用磁盘空间，并附带 SHA-256 清单校验。
"""

import datetime
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from PIL import Image, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from inspect_media import inspect_video  # noqa: E402
from prepare_publish_package import crop_aspect  # noqa: E402

SUPPORTED_PLATFORMS = ("bilibili", "douyin", "xiaohongshu")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _link_or_copy(src: Path, dst: Path) -> str:
    """同盘优先硬链接节省空间，失败自动回退安全复制。"""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    try:
        os.link(str(src), str(dst))
        return "hardlink"
    except OSError:
        shutil.copy2(str(src), str(dst))
        return "copy"


def _clean_tags(hashtags: Any, extra: Sequence[str] = (), limit: int = 10) -> List[str]:
    raw: List[str] = []
    if isinstance(hashtags, str):
        raw = [p.strip().lstrip("#") for p in hashtags.replace(",", " ").replace("，", " ").split() if p.strip()]
    elif isinstance(hashtags, (list, tuple)):
        raw = [str(x).strip().lstrip("#") for x in hashtags if str(x).strip()]
    merged: List[str] = []
    seen = set()
    for t in [*raw, *extra]:
        s = str(t).strip().lstrip("#")
        if s and s.lower() not in seen:
            seen.add(s.lower())
            merged.append(s)
        if len(merged) >= limit:
            break
    return merged


def _build_cover_16x9(cover_source: Path, out_jpg: Path) -> List[int]:
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(cover_source) as raw:
        oriented = ImageOps.exif_transpose(raw).convert("RGB")
        im_16x9 = crop_aspect(oriented, 16, 9, min_short_edge=1080, max_long_edge=1920)
        im_16x9.save(out_jpg, format="JPEG", quality=93, subsampling=0)
        return [im_16x9.width, im_16x9.height]


def _ensure_cover_ratio(src_existing: Optional[Path], cover_source: Path, out_jpg: Path, rw: int, rh: int) -> List[int]:
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    if src_existing and src_existing.is_file():
        shutil.copy2(str(src_existing), str(out_jpg))
        with Image.open(out_jpg) as im:
            return [im.width, im.height]
    with Image.open(cover_source) as raw:
        oriented = ImageOps.exif_transpose(raw).convert("RGB")
        im_out = crop_aspect(oriented, rw, rh, min_short_edge=720, max_long_edge=1920)
        im_out.save(out_jpg, format="JPEG", quality=93, subsampling=0)
        return [im_out.width, im_out.height]


def export_multi_platform_bundle(
    video_path: Path,
    cover_source: Path,
    export_root: Path,
    title: str,
    caption_body: str,
    hashtags: Any = None,
    song_title: str = "",
    artist: str = "",
    music_query: str = "",
    existing_cover_4x3: Optional[Path] = None,
    existing_cover_3x4: Optional[Path] = None,
    platforms: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """
    从单一平台无关视频与原图生成多平台标准交付包（bilibili / douyin / xiaohongshu）。
    """
    src_video = Path(video_path).resolve()
    src_cover = Path(cover_source).resolve()
    out_root = Path(export_root).resolve()
    if not src_video.is_file():
        raise FileNotFoundError(f"源视频不存在：{src_video}")
    if not src_cover.is_file():
        raise FileNotFoundError(f"封面源图不存在：{src_cover}")

    chosen = [p.strip().lower() for p in (platforms or SUPPORTED_PLATFORMS) if str(p).strip().lower() in SUPPORTED_PLATFORMS]
    if not chosen:
        chosen = list(SUPPORTED_PLATFORMS)

    out_root.mkdir(parents=True, exist_ok=True)
    probe = inspect_video(str(src_video))
    vid_sha = _sha256_file(src_video)
    clean_title = str(title or song_title or "原创像素音乐短片").strip()
    clean_body = str(caption_body or "").strip()
    now_iso = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    platform_outputs: Dict[str, Any] = {}

    if "bilibili" in chosen:
        b_dir = out_root / "bilibili"
        b_dir.mkdir(parents=True, exist_ok=True)
        b_vid = b_dir / "video_16x9.mp4"
        link_mode = _link_or_copy(src_video, b_vid)
        b_cov = b_dir / "cover_16x9.jpg"
        b_cov_sz = _build_cover_16x9(src_cover, b_cov)
        b_tags = _clean_tags(hashtags, extra=["像素动画", "音乐MV", "原创动画", "独立创作"], limit=10)
        b_title = clean_title[:80]
        b_desc = clean_body
        if song_title:
            credit = f"\n\nBGM：{song_title}" + (f" - {artist}" if artist else "")
            if credit.strip() not in b_desc:
                b_desc = (b_desc + credit).strip()
        b_meta = {
            "platform": "bilibili",
            "title": b_title,
            "partition": "音乐 · MV",
            "alt_partition": "动画 · 短片·手书",
            "tags": b_tags,
            "description": b_desc,
            "dynamic_post": f"{b_title}\n{clean_body}".strip(),
            "video_file": str(b_vid),
            "cover_file": str(b_cov),
            "cover_size": b_cov_sz,
            "link_mode": link_mode,
        }
        (b_dir / "metadata.json").write_text(json.dumps(b_meta, ensure_ascii=False, indent=2), encoding="utf-8")
        guide = (
            f"【B 站 16:9 投稿清单】\n"
            f"标题：{b_title}\n"
            f"分区：{b_meta['partition']}（备选：{b_meta['alt_partition']}）\n"
            f"标签：{', '.join(b_tags)}\n"
            f"简介：\n{b_desc}\n\n"
            f"视频文件：{b_vid.name}\n"
            f"16:9 封面：{b_cov.name} ({b_cov_sz[0]}x{b_cov_sz[1]})\n"
        )
        (b_dir / "README_UPLOAD.txt").write_text(guide, encoding="utf-8")
        platform_outputs["bilibili"] = b_meta

    if "douyin" in chosen:
        d_dir = out_root / "douyin"
        d_dir.mkdir(parents=True, exist_ok=True)
        d_vid = d_dir / "video.mp4"
        link_mode = _link_or_copy(src_video, d_vid)
        d_c43 = d_dir / "cover_4x3.jpg"
        d_c34 = d_dir / "cover_3x4.jpg"
        sz43 = _ensure_cover_ratio(existing_cover_4x3, src_cover, d_c43, 4, 3)
        sz34 = _ensure_cover_ratio(existing_cover_3x4, src_cover, d_c34, 3, 4)
        d_tags = _clean_tags(hashtags, limit=5)
        d_meta = {
            "platform": "douyin",
            "title": clean_title[:30],
            "caption_body": clean_body,
            "hashtags": d_tags,
            "music_query": str(music_query or f"{song_title} {artist}".strip()),
            "video_file": str(d_vid),
            "cover_4x3_file": str(d_c43),
            "cover_4x3_size": sz43,
            "cover_3x4_file": str(d_c34),
            "cover_3x4_size": sz34,
            "link_mode": link_mode,
        }
        (d_dir / "metadata.json").write_text(json.dumps(d_meta, ensure_ascii=False, indent=2), encoding="utf-8")
        platform_outputs["douyin"] = d_meta

    if "xiaohongshu" in chosen:
        x_dir = out_root / "xiaohongshu"
        x_dir.mkdir(parents=True, exist_ok=True)
        x_vid = x_dir / "video.mp4"
        link_mode = _link_or_copy(src_video, x_vid)
        x_c34 = x_dir / "cover_3x4.jpg"
        sz34 = _ensure_cover_ratio(existing_cover_3x4, src_cover, x_c34, 3, 4)
        x_tags = _clean_tags(hashtags, extra=["像素画", "每日听歌"], limit=6)
        x_title = clean_title[:20]
        x_body = f"{clean_body}\n\n" + " ".join(f"#{t}" for t in x_tags)
        x_meta = {
            "platform": "xiaohongshu",
            "title": x_title,
            "note_body": x_body.strip(),
            "hashtags": x_tags,
            "video_file": str(x_vid),
            "cover_3x4_file": str(x_c34),
            "cover_3x4_size": sz34,
            "link_mode": link_mode,
        }
        (x_dir / "metadata.json").write_text(json.dumps(x_meta, ensure_ascii=False, indent=2), encoding="utf-8")
        platform_outputs["xiaohongshu"] = x_meta

    manifest = {
        "ok": True,
        "exported_at": now_iso,
        "export_root": str(out_root),
        "source_media": {
            "video_path": str(src_video),
            "video_sha256": vid_sha,
            "resolution": f"{probe.get('width', 0)}x{probe.get('height', 0)}",
            "aspect_ratio": "16:9" if (probe.get("width", 0) >= probe.get("height", 0)) else "9:16",
            "duration_sec": probe.get("duration_sec", 0.0),
            "has_valid_audio": bool(probe.get("has_valid_audio")),
        },
        "platforms": platform_outputs,
    }
    manifest_fp = out_root / "manifest.json"
    manifest_fp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_fp)
    return manifest
