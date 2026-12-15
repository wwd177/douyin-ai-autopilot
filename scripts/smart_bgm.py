# -*- coding: utf-8 -*-
"""
全自动热歌寻源 + DSP 副歌高潮定位与母带混音引擎（v3.0 · smart_bgm.py）。

核心能力：
1. 三级全自动音源寻优：
   - Tier 1：本地 BGM 智能缓存索引（data/bgm_cache/index.json）及项目/用户音乐目录秒级命中；
   - Tier 2：抖音创作者中心同源官方曲库自动搜索、版本智能评分，并用双拦截器（曲库搜索 JSON play_url 直链 + 试听 audio/* 媒体流捕获）自动落盘缓存正版原曲；
2. 纯 numpy 专业 DSP 副歌高潮自动定位（find_best_chorus_window）：
   - 对超过目标时长的长曲，提取人声核心频段（280Hz–3600Hz）STFT 能量 + 频谱通量瞬态包络（Spectral Flux Onset）；
   - 滑动目标时长窗口定位副歌最燃高潮段，并向前回退对齐至乐句呼吸波谷后的首拍（绝不半字硬切）；
   - 自动估算 BPM 与强拍时间戳序列；
3. 母带级裁切与响度标准化（cut_and_master_bgm）：
   - 施加首尾丝滑 afade + loudnorm (-14 LUFS 抖音黄金响度)，并通过 Musicality Gate 校验确为真音乐。
"""

import datetime
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from inspect_media import FFMPEG_EXE, FFPROBE_EXE, analyze_audio_musicality  # noqa: E402

BGM_CACHE_DIR = PROJECT_ROOT / "data" / "bgm_cache"
BGM_INDEX_FILE = BGM_CACHE_DIR / "index.json"
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}


def _norm_query(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().lower())


def _safe_slug(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff_-]+", "_", str(text or "track")).strip("_")
    return (cleaned[:36] or "track")


def _probe_audio_duration(audio_path: Path) -> float:
    if not audio_path.is_file() or not os.path.isfile(FFPROBE_EXE):
        return 0.0
    proc = subprocess.run(
        [
            FFPROBE_EXE,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    if proc.returncode != 0:
        return 0.0
    try:
        return round(float((proc.stdout or "").strip()), 3)
    except ValueError:
        return 0.0


def _load_cache_index() -> Dict[str, Any]:
    BGM_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if not BGM_INDEX_FILE.is_file():
        return {"tracks": []}
    try:
        data = json.loads(BGM_INDEX_FILE.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict) and isinstance(data.get("tracks"), list):
            return data
    except Exception:
        pass
    return {"tracks": []}


def _save_cache_index(data: Dict[str, Any]) -> None:
    BGM_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = BGM_INDEX_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(BGM_INDEX_FILE)


def register_cached_track(
    audio_path: Path,
    query: str,
    title: str = "",
    author: str = "",
    source: str = "local",
    user_count: int = 0,
    climax_start_sec: Optional[float] = None,
) -> Dict[str, Any]:
    """将已验证的真音乐文件登记到本地曲库索引，供后续 0.05s 秒命中。"""
    resolved = audio_path.resolve()
    dur = _probe_audio_duration(resolved)
    mus = analyze_audio_musicality(str(resolved))
    item = {
        "query": _norm_query(query),
        "title": title or resolved.stem,
        "author": author or "",
        "path": str(resolved),
        "duration_sec": dur,
        "source": source,
        "user_count": int(user_count or 0),
        "climax_start_sec": climax_start_sec,
        "tonal_score": mus.get("tonal_score"),
        "is_noise_only": bool(mus.get("is_noise_only", False)),
        "cached_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    idx = _load_cache_index()
    tracks = [
        t for t in idx["tracks"]
        if str(t.get("path") or "").lower() != str(resolved).lower()
    ]
    tracks.insert(0, item)
    idx["tracks"] = tracks[:200]
    _save_cache_index(idx)
    return item


def search_local_bgm_cache(query: str, min_duration_sec: float = 8.0) -> Optional[Dict[str, Any]]:
    """Tier 1：检索本地曲库缓存索引、项目 assets/bgm 目录与用户 Music 目录。"""
    q = _norm_query(query)
    if not q:
        return None
    tokens = [tok for tok in re.split(r"[\s_\-·&]+", q) if len(tok) >= 1]
    primary = tokens[0] if tokens else q

    # 1. 先查索引
    idx = _load_cache_index()
    best_item = None
    best_score = 0
    for item in idx.get("tracks", []):
        p = Path(str(item.get("path") or ""))
        if not p.is_file():
            continue
        dur = float(item.get("duration_sec") or 0.0)
        if dur < min_duration_sec:
            continue
        if item.get("is_noise_only"):
            continue
        hay = _norm_query(f"{item.get('query', '')} {item.get('title', '')} {item.get('author', '')} {p.stem}")
        score = 0
        if q == _norm_query(item.get("query", "")):
            score += 100
        if primary and primary in hay:
            score += 45
        for tok in tokens[1:]:
            if tok in hay:
                score += 20
        if score > best_score:
            best_score = score
            best_item = item
    if best_item and best_score >= 45:
        return dict(best_item)

    # 2. 扫描本地常见曲库文件夹（不扫描系统或敏感目录）
    scan_dirs = [
        BGM_CACHE_DIR,
        PROJECT_ROOT / "assets" / "bgm",
        Path.home() / "Music",
    ]
    for root in scan_dirs:
        if not root.is_dir():
            continue
        try:
            for child in root.iterdir():
                if not child.is_file() or child.suffix.lower() not in AUDIO_EXTS:
                    continue
                stem_l = child.stem.lower()
                if primary and primary in stem_l:
                    dur = _probe_audio_duration(child)
                    if dur >= min_duration_sec:
                        mus = analyze_audio_musicality(str(child))
                        if not mus.get("is_noise_only"):
                            return register_cached_track(child, query=query, title=child.stem, source="local_scan")
        except OSError:
            continue
    return None


def score_music_candidate(
    title: str,
    author: str,
    duration_sec: float,
    user_count: int,
    query: str,
    target_duration_sec: float = 24.0,
    prefer_full_song: bool = False,
) -> float:
    """对抖音曲库搜索结果进行专业打分，过滤伴奏/鬼畜并优选高热度原唱版本（支持全曲完整版偏好）。"""
    q = _norm_query(query)
    tokens = [tok for tok in re.split(r"[\s_\-·&]+", q) if tok]
    t_l = _norm_query(title)
    a_l = _norm_query(author)
    combined = f"{t_l} {a_l}"

    score = 0.0
    if tokens and tokens[0] in t_l:
        score += 45.0
    for tok in tokens[1:]:
        if tok in combined:
            score += 25.0

    # 过滤不希望的变调/伴奏版（除非用户显式要求）
    for bad in ("伴奏", "纯音乐", "无和声", "dj", "慢摇", "0.8x", "1.2x", "1.3x", "升调", "降调", "skr", "live"):
        if bad in combined and bad not in q:
            score -= 28.0

    # 热度加权（对数平滑，18.5 万人使用 >> 几十人使用）
    if user_count > 0:
        score += min(38.0, math.log10(user_count + 10) * 8.0)

    # 时长适配：全曲模式优先 120s~360s 完整版原唱；短片模式优先契合高潮切片或完整版
    if prefer_full_song:
        if duration_sec >= 120.0:
            score += 36.0 + min(12.0, (duration_sec - 120.0) / 30.0)
        elif duration_sec >= 75.0:
            score += 12.0
        else:
            score -= 42.0
    else:
        if duration_sec < max(10.0, target_duration_sec * 0.55):
            score -= 40.0
        elif target_duration_sec - 2.0 <= duration_sec <= target_duration_sec + 14.0:
            score += 24.0  # 官方已剪好的热门高潮切片！
        elif duration_sec >= target_duration_sec:
            score += 14.0  # 完整版/长剪辑版，可由 DSP 精裁高潮

    return round(score, 2)


def _extract_music_items_from_json(payload: Any, out: List[Dict[str, Any]]) -> None:
    """递归从抖音创作者中心曲库搜索 JSON 中提取曲目与音频直链。"""
    if isinstance(payload, list):
        for elem in payload:
            _extract_music_items_from_json(elem, out)
        return
    if not isinstance(payload, dict):
        return

    # 常见抖音音乐对象结构：同时拥有 title/name 与 play_url/playUrl 或 audio_url
    title = payload.get("title") or payload.get("music_name") or payload.get("name")
    play_url_obj = payload.get("play_url") or payload.get("playUrl") or payload.get("audio_url")
    urls: List[str] = []
    if isinstance(play_url_obj, str) and play_url_obj.startswith("http"):
        urls.append(play_url_obj)
    elif isinstance(play_url_obj, dict):
        for k in ("url_list", "urlList", "uri"):
            val = play_url_obj.get(k)
            if isinstance(val, list):
                urls.extend([u for u in val if isinstance(u, str) and u.startswith("http")])
            elif isinstance(val, str) and val.startswith("http"):
                urls.append(val)

    if title and urls:
        author = str(payload.get("author") or payload.get("owner_nickname") or payload.get("singer") or "")
        raw_dur = payload.get("duration") or payload.get("audition_duration") or 0
        try:
            dur = float(raw_dur)
            if dur > 1000:
                dur = dur / 1000.0
        except (TypeError, ValueError):
            dur = 0.0
        try:
            ucnt = int(payload.get("user_count") or payload.get("use_count") or 0)
        except (TypeError, ValueError):
            ucnt = 0
        climax = None
        for ck in ("climax_start", "chorus_start", "audition_start", "preview_start_time"):
            if payload.get(ck) is not None:
                try:
                    cv = float(payload[ck])
                    climax = cv / 1000.0 if cv > 1000 else cv
                except (TypeError, ValueError):
                    pass
        out.append(
            {
                "id": str(payload.get("id_str") or payload.get("id") or ""),
                "title": str(title).strip(),
                "author": author.strip(),
                "duration_sec": round(dur, 2),
                "user_count": ucnt,
                "urls": urls,
                "climax_start_sec": climax,
            }
        )

    for v in payload.values():
        if isinstance(v, (dict, list)):
            _extract_music_items_from_json(v, out)


def _create_tiny_probe_mp4(out_path: Path) -> Path:
    """生成 1.2 秒极小占位 MP4（~12 KB），用于在抖音上传页秒级唤出「添加音乐」官方曲库面板。"""
    cmd = [
        FFMPEG_EXE,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=c=0x101828:s=360x640:r=15:d=1.2",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:duration=1.2",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "64k",
        "-shortest",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
    if proc.returncode != 0 or not out_path.is_file():
        raise RuntimeError(f"生成曲库唤起占位视频失败：{proc.stderr.strip()}")
    return out_path


def _download_audio_url(url: str, dest: Path, referer: str = "https://creator.douyin.com/") -> bool:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Referer": referer,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = resp.read()
            if len(data) < 40 * 1024:
                return False
            dest.write_bytes(data)
            return _probe_audio_duration(dest) >= 5.0
    except Exception:
        return False


def fetch_bgm_from_douyin_creator(
    query: str,
    target_duration_sec: float = 24.0,
    headless: bool = True,
    prefer_full_song: bool = False,
) -> Dict[str, Any]:
    """
    Tier 2：通过已登录的专属创作者浏览器直连抖音发布页「添加音乐」官方曲库搜索，
    使用双拦截器（搜索 JSON play_url 直链 + 试听播放流捕获）全自动获取并缓存原曲音频。
    """
    from douyin_publisher import UPLOAD_URL, _is_login_page, open_creator_context

    q = (query or "").strip()
    if not q:
        raise ValueError("请提供歌曲检索关键词 query。")

    BGM_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    captured_items: List[Dict[str, Any]] = []
    captured_media_blobs: List[Tuple[str, bytes]] = []

    with tempfile.TemporaryDirectory(prefix="dy_bgm_probe_") as td:
        probe_mp4 = _create_tiny_probe_mp4(Path(td) / "probe.mp4")

        with open_creator_context(headless=bool(headless)) as ctx:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()

            def _on_response(resp: Any) -> None:
                try:
                    url = (resp.url or "").lower()
                    ctype = (resp.headers.get("content-type") or "").lower()
                    if resp.status not in (200, 206):
                        return
                    if "json" in ctype and ("music" in url or "audio" in url or "search" in url):
                        data = resp.json()
                        _extract_music_items_from_json(data, captured_items)
                    elif (
                        ctype.startswith("audio/")
                        or any(ext in url for ext in (".mp3", ".m4a", ".aac"))
                    ):
                        body = resp.body()
                        if len(body) >= 48 * 1024:
                            captured_media_blobs.append((url, body))
                except Exception:
                    pass

            page.on("response", _on_response)
            page.goto(UPLOAD_URL, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(1600)

            if _is_login_page(page):
                raise RuntimeError("创作者浏览器尚未登录，请先运行 auth-login 扫码绑定账号后再自动拉取抖音曲库。")

            # 喂入 1.2s 占位小视频以唤出「添加音乐」抽屉（不保存、不发布）
            file_inp = page.locator('input[type="file"]').first
            file_inp.wait_for(state="attached", timeout=15000)
            file_inp.set_input_files(str(probe_mp4))
            page.wait_for_url(re.compile(r".*/content/post/video.*"), timeout=25000)
            add_txt = page.get_by_text("添加音乐", exact=True).first
            add_txt.wait_for(state="visible", timeout=25000)
            page.wait_for_timeout(1200)
            # 抖音点击事件绑在「添加音乐」上方同级音符图标容器 [class*="icon-div"] 上
            add_icon = add_txt.locator("xpath=..").locator('[class*="icon-div"], svg').first
            if add_icon.count() > 0:
                add_icon.click(force=True)
            else:
                add_txt.click(force=True)
            page.get_by_text("选择音乐", exact=True).first.wait_for(state="visible", timeout=12000)
            page.wait_for_timeout(700)

            # 定位「选择音乐」抽屉内的音乐搜索框（避开「声音来源链接」隐藏标签页的 input）
            search_inp = page.locator(
                'input[placeholder="搜索音乐"], input[placeholder*="搜索音乐"], [class*="music-search"] input, input[placeholder*="搜索"]'
            ).first
            search_inp.wait_for(state="visible", timeout=10000)
            search_inp.click(force=True)
            search_inp.fill(q)
            search_inp.press("Enter")
            page.wait_for_timeout(2800)

            # 若拦截器 A 未拿到带 play_url 的 JSON，点击最优候选左侧封面试听触发拦截器 B
            if not captured_items:
                page.evaluate(
                    """(query) => {
                        const kw = (query || '').split(/\\s+/)[0] || '';
                        const rows = Array.from(document.querySelectorAll('div, li')).filter(el => {
                            const t = (el.innerText || '');
                            return t.includes('人使用') && t.length < 180;
                        });
                        const target = rows.find(r => kw && (r.innerText || '').includes(kw) && !(r.innerText || '').includes('伴奏')) || rows[0];
                        if (target) {
                            const playIcon = target.querySelector('img, svg, [class*="cover"], [class*="play"]') || target;
                            playIcon.click();
                        }
                    }""",
                    q,
                )
                page.wait_for_timeout(3200)

    # 优先处理拦截器 A 捕获的官方结构化曲目与直链
    if captured_items:
        # 去重并按智能评分排序
        seen_keys = set()
        ranked: List[Tuple[float, Dict[str, Any]]] = []
        for it in captured_items:
            key = (it["id"] or it["title"], it["author"], it["duration_sec"])
            if key in seen_keys:
                continue
            seen_keys.add(key)
            sc = score_music_candidate(
                title=it["title"],
                author=it["author"],
                duration_sec=it["duration_sec"],
                user_count=it["user_count"],
                query=q,
                target_duration_sec=target_duration_sec,
                prefer_full_song=prefer_full_song,
            )
            ranked.append((sc, it))
        ranked.sort(key=lambda x: x[0], reverse=True)

        for _sc, cand in ranked[:5]:
            slug = _safe_slug(f"{cand['title']}_{cand['author']}")
            digest = hashlib.sha1(f"{cand['id']}|{cand['title']}|{cand['urls'][0]}".encode("utf-8")).hexdigest()[:8]
            dest = BGM_CACHE_DIR / f"{slug}_{digest}.mp3"
            for u in cand["urls"]:
                if _download_audio_url(u, dest):
                    return register_cached_track(
                        audio_path=dest,
                        query=q,
                        title=cand["title"],
                        author=cand["author"],
                        source="douyin_creator_api",
                        user_count=cand["user_count"],
                        climax_start_sec=cand.get("climax_start_sec"),
                    )

    # 拦截器 B 兜底：写入捕获的音频响应流
    if captured_media_blobs:
        captured_media_blobs.sort(key=lambda x: len(x[1]), reverse=True)
        raw_url, blob = captured_media_blobs[0]
        ext = ".m4a" if ".m4a" in raw_url else ".mp3"
        slug = _safe_slug(q)
        digest = hashlib.sha1(blob[:4096]).hexdigest()[:8]
        dest = BGM_CACHE_DIR / f"{slug}_{digest}{ext}"
        dest.write_bytes(blob)
        if _probe_audio_duration(dest) >= 5.0:
            return register_cached_track(
                audio_path=dest,
                query=q,
                title=q,
                author="",
                source="douyin_creator_stream",
            )

    raise RuntimeError(f"未能在抖音创作者中心曲库中捕获「{q}」的音频流，请检查关键词或登录状态。")


def extract_beats_and_bpm(
    audio_path: str,
    start_sec: float = 0.0,
    duration_sec: float = 24.0,
) -> Tuple[float, List[float]]:
    """
    纯 numpy 轻量 Onset/自相关 BPM 与强拍时间戳提取器（适用于任意长度音频片段，包括 26s 官方高潮切片）。
    返回 (estimated_bpm, beat_times_relative_to_start)。
    """
    src = Path(audio_path).resolve()
    sr = 22050
    dur = max(2.0, float(duration_sec))
    st = max(0.0, float(start_sec))
    cmd = [
        FFMPEG_EXE,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{st:.3f}",
        "-t",
        f"{dur:.3f}",
        "-i",
        str(src),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(sr),
        "-f",
        "f32le",
        "pipe:1",
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=25)
    if proc.returncode != 0 or not proc.stdout:
        return 0.0, []

    samples = np.frombuffer(proc.stdout, dtype=np.float32)
    n_fft = 2048
    hop = 1102  # ≈ 50ms
    if samples.size < n_fft + hop * 16:
        return 0.0, []

    n_frames = 1 + (samples.size - n_fft) // hop
    stride = samples.strides[0]
    frames = np.lib.stride_tricks.as_strided(
        samples,
        shape=(n_frames, n_fft),
        strides=(hop * stride, stride),
    )
    window = np.hanning(n_fft).astype(np.float32)
    spec = np.abs(np.fft.rfft(frames * window[None, :], axis=1)).astype(np.float64)
    log_spec = np.log1p(spec * 10.0)
    flux = np.zeros(n_frames, dtype=np.float64)
    flux[1:] = np.mean(np.maximum(0.0, log_spec[1:] - log_spec[:-1]), axis=1)

    frame_sec = hop / float(sr)
    sf_zero = flux - np.mean(flux)
    if float(np.std(sf_zero)) < 1e-8:
        return 0.0, []

    ac = np.correlate(sf_zero, sf_zero, mode="full")[sf_zero.size - 1 :]
    lag_lo = max(1, int(round((60.0 / 150.0) / frame_sec)))
    lag_hi = min(ac.size - 1, int(round((60.0 / 70.0) / frame_sec)))
    if lag_hi <= lag_lo:
        return 0.0, []

    best_lag = lag_lo + int(np.argmax(ac[lag_lo : lag_hi + 1]))
    beat_sec = best_lag * frame_sec
    est_bpm = round(60.0 / beat_sec, 1)

    # 找到首个强拍相位偏移并吸附到局部 Onset 峰，生成最多 48 个节拍点
    first_win = max(2, min(n_frames, int(round(beat_sec / frame_sec)) + 1))
    phase_idx = int(np.argmax(flux[:first_win]))
    t_cur = phase_idx * frame_sec
    beat_times: List[float] = []
    search_rad = max(1, int(round(0.12 / frame_sec)))
    while t_cur < dur - 0.1 and len(beat_times) < 48:
        c_idx = int(round(t_cur / frame_sec))
        lo = max(0, c_idx - search_rad)
        hi = min(n_frames - 1, c_idx + search_rad)
        snapped_idx = lo + int(np.argmax(flux[lo : hi + 1])) if hi >= lo else c_idx
        t_snap = round(snapped_idx * frame_sec, 3)
        if not beat_times or t_snap - beat_times[-1] >= beat_sec * 0.55:
            beat_times.append(t_snap)
        t_cur += beat_sec

    return est_bpm, beat_times


def find_best_chorus_window(
    audio_path: str,
    target_duration_sec: float,
    hint_start_sec: Optional[float] = None,
    hint_is_explicit: bool = False,
) -> Dict[str, Any]:
    """
    纯 numpy 专业 DSP 副歌高潮自动定位与节拍提取器：
    - 若用户显式指定 hint_start_sec（hint_is_explicit=True），直接按该起点裁切并提取节拍；
    - 若原曲总长 <= target_duration_sec + 4.0s（如 26s 官方高潮切片），从 0.0s 起唱完整铺满并提取节拍；
    - 若曲库元数据附带 climax_start_sec 且切后剩余时长 >= target_duration_sec，优先采纳官方高潮点并提取节拍；
    - 否则计算 280Hz–3600Hz 人声旋律频带 STFT 能量与 Spectral Flux 瞬态，
      滑动窗口找出能量最高最饱满的副歌高潮段，并向前回退吸附至乐句换气气口首拍。
    """
    src = Path(audio_path).resolve()
    total_dur = _probe_audio_duration(src)
    target = max(3.0, float(target_duration_sec))
    if total_dur <= 0:
        raise RuntimeError(f"无法探测音频时长：{src}")

    if hint_is_explicit and hint_start_sec is not None and 0.0 <= float(hint_start_sec) <= max(0.0, total_dur - 1.0):
        st = round(float(hint_start_sec), 3)
        seg_dur = round(min(target, total_dur - st), 3)
        bpm, beats = extract_beats_and_bpm(str(src), start_sec=st, duration_sec=seg_dur)
        return {
            "start_sec": st,
            "duration_sec": seg_dur,
            "total_duration_sec": total_dur,
            "mode": "explicit_start",
            "estimated_bpm": bpm,
            "beat_times": beats,
        }

    # 若本身已是官方剪辑好的短高潮片段（例如 26s 对应 24s 视频，或 26s 循环铺满 60s 微电影）
    if total_dur <= target + 4.0:
        seg_dur = round(min(target, total_dur), 3)
        bpm, beats = extract_beats_and_bpm(str(src), start_sec=0.0, duration_sec=seg_dur)
        is_looped = total_dur > 0.5 and target > total_dur + 0.2
        if is_looped and beats:
            tiled_beats: List[float] = []
            loops = int(math.ceil(target / total_dur)) + 1
            for lp in range(loops):
                off = lp * total_dur
                for bt in beats:
                    if off + bt < target and len(tiled_beats) < 96:
                        tiled_beats.append(round(off + bt, 3))
            beats = tiled_beats
        return {
            "start_sec": 0.0,
            "duration_sec": round(target, 3) if is_looped else seg_dur,
            "total_duration_sec": total_dur,
            "mode": "looped_track" if is_looped else "official_chorus_clip_direct",
            "estimated_bpm": bpm,
            "beat_times": beats,
        }

    if hint_start_sec is not None and 0.0 <= float(hint_start_sec) <= max(0.0, total_dur - target):
        st = round(float(hint_start_sec), 3)
        seg_dur = round(min(target, total_dur - st), 3)
        bpm, beats = extract_beats_and_bpm(str(src), start_sec=st, duration_sec=seg_dur)
        return {
            "start_sec": st,
            "duration_sec": seg_dur,
            "total_duration_sec": total_dur,
            "mode": "metadata_chorus_hint",
            "estimated_bpm": bpm,
            "beat_times": beats,
        }

    sr = 22050
    cmd = [
        FFMPEG_EXE,
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(sr),
        "-f",
        "f32le",
        "pipe:1",
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=30)
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(f"解码音频失败：{src}")

    samples = np.frombuffer(proc.stdout, dtype=np.float32)
    n_fft = 2048
    hop = 1102  # ≈ 50ms 帧步长
    if samples.size < n_fft + hop * 10:
        return {
            "start_sec": 0.0,
            "duration_sec": round(min(target, total_dur), 3),
            "total_duration_sec": total_dur,
            "mode": "short_fallback",
            "estimated_bpm": 0.0,
            "beat_times": [],
        }

    n_frames = 1 + (samples.size - n_fft) // hop
    stride = samples.strides[0]
    frames = np.lib.stride_tricks.as_strided(
        samples,
        shape=(n_frames, n_fft),
        strides=(hop * stride, stride),
    )
    window = np.hanning(n_fft).astype(np.float32)
    spec = np.abs(np.fft.rfft(frames * window[None, :], axis=1)).astype(np.float64)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)

    # 人声与主旋律核心频段（280Hz–3600Hz）能量 + 全频 RMS 能量
    vocal_mask = (freqs >= 280.0) & (freqs <= 3600.0)
    vocal_e = np.sqrt(np.mean(spec[:, vocal_mask] ** 2, axis=1) + 1e-12)
    rms_e = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1) + 1e-12)

    # 半波整流频谱通量（Spectral Flux Onset 包络）
    log_spec = np.log1p(spec * 10.0)
    flux = np.zeros(n_frames, dtype=np.float64)
    flux[1:] = np.mean(np.maximum(0.0, log_spec[1:] - log_spec[:-1]), axis=1)

    # 归一化三路特征，构造副歌显著度曲线
    def _norm(arr: np.ndarray) -> np.ndarray:
        p95 = float(np.percentile(arr, 95)) + 1e-9
        return np.clip(arr / p95, 0.0, 1.5)

    salience = 0.55 * _norm(vocal_e) + 0.30 * _norm(rms_e) + 0.15 * _norm(flux)
    frame_sec = hop / float(sr)
    win_frames = max(1, int(round(target / frame_sec)))

    if win_frames >= n_frames:
        est_b, b_times = extract_beats_and_bpm(str(src), start_sec=0.0, duration_sec=max(1.0, total_dur))
        if b_times and total_dur > 0.5 and target > total_dur + 0.2:
            tiled_beats: List[float] = []
            loops = int(math.ceil(target / total_dur)) + 1
            for lp in range(loops):
                off = lp * total_dur
                for bt in b_times:
                    if off + bt < target and len(tiled_beats) < 96:
                        tiled_beats.append(round(off + bt, 3))
            b_times = tiled_beats
        return {
            "start_sec": 0.0,
            "duration_sec": round(target, 3),
            "total_duration_sec": total_dur,
            "mode": "looped_track" if target > total_dur + 0.2 else "full_track",
            "estimated_bpm": est_b,
            "beat_times": b_times,
        }

    # 滑动窗口求均值（使用前缀和 O(N) 秒算）
    csum = np.concatenate([[0.0], np.cumsum(salience)])
    win_scores = (csum[win_frames:] - csum[:-win_frames]) / float(win_frames)

    # 避开首部 8% 空白前奏与尾部 6% 衰减区
    min_idx = min(int(n_frames * 0.08), max(0, len(win_scores) - 1))
    max_idx = max(min_idx + 1, min(len(win_scores), n_frames - win_frames - int(n_frames * 0.04)))
    search_slice = win_scores[min_idx:max_idx]
    best_rel = int(np.argmax(search_slice))
    peak_idx = min_idx + best_rel

    # 乐句呼吸气口对齐：在 [peak - 1.6s, peak + 0.5s] 寻找局部能量低谷后的首拍瞬态
    back_lo = max(0, peak_idx - int(round(1.6 / frame_sec)))
    back_hi = min(len(win_scores) - 1, peak_idx + int(round(0.5 / frame_sec)))
    if back_hi > back_lo + 4:
        local_rms = rms_e[back_lo : back_hi + 1]
        valley_idx = back_lo + int(np.argmin(local_rms))
        # 从低谷向前找第一个强 Onset，再提前 0.18s 留自然起音呼吸
        post_hi = min(n_frames - 1, valley_idx + int(round(1.2 / frame_sec)))
        if post_hi > valley_idx + 1:
            onset_offset = int(np.argmax(flux[valley_idx : post_hi + 1]))
            snapped_idx = max(0, valley_idx + onset_offset - int(round(0.18 / frame_sec)))
        else:
            snapped_idx = valley_idx
        # 防止偏离高潮窗口太远导致能量骤降
        if win_scores[min(snapped_idx, len(win_scores) - 1)] >= win_scores[peak_idx] * 0.88:
            peak_idx = snapped_idx

    start_sec = round(peak_idx * frame_sec, 3)

    # 基于截取段 Onset 自相关估算 BPM（70–150 BPM）
    seg_flux = flux[peak_idx : min(n_frames, peak_idx + win_frames)]
    est_bpm = 0.0
    beat_times: List[float] = []
    if seg_flux.size > 40:
        sf_zero = seg_flux - np.mean(seg_flux)
        ac = np.correlate(sf_zero, sf_zero, mode="full")[sf_zero.size - 1 :]
        lag_lo = max(1, int(round((60.0 / 150.0) / frame_sec)))
        lag_hi = min(ac.size - 1, int(round((60.0 / 70.0) / frame_sec)))
        if lag_hi > lag_lo:
            best_lag = lag_lo + int(np.argmax(ac[lag_lo : lag_hi + 1]))
            beat_sec = best_lag * frame_sec
            est_bpm = round(60.0 / beat_sec, 1)
            # 提取最多 24 个强拍时间戳（相对片段起点）
            t_cur = 0.0
            while t_cur < target and len(beat_times) < 32:
                beat_times.append(round(t_cur, 3))
                t_cur += beat_sec

    return {
        "start_sec": start_sec,
        "duration_sec": round(min(target, total_dur - start_sec), 3),
        "total_duration_sec": total_dur,
        "mode": "dsp_chorus_climax",
        "estimated_bpm": est_bpm,
        "beat_times": beat_times,
    }


def analyze_song_beats_and_structure(
    audio_path: str,
    bucket_sec: float = 2.0,
    max_anchors: int = 12,
) -> Dict[str, Any]:
    """
    全曲 BPM、4 拍小节时长、分段人声/低音能量轮廓与段落突变锚点分析器：
    彻底取代每首歌手写临时脚本，一步产出可供全曲分镜无缝卡拍的节拍与段落坐标。
    """
    src = Path(audio_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"待分析音频不存在：{src}")
    total_dur = _probe_audio_duration(src)
    if total_dur <= 0:
        raise RuntimeError(f"无法探测音频时长：{src}")

    sr = 22050
    cmd = [
        FFMPEG_EXE,
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(sr),
        "-f",
        "f32le",
        "pipe:1",
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=60)
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(f"解码音频失败：{src}")

    samples = np.frombuffer(proc.stdout, dtype=np.float32)
    n_fft = 2048
    hop = 1102  # ≈ 50ms
    frame_sec = hop / float(sr)
    if samples.size < n_fft + hop * 16:
        return {
            "ok": True,
            "audio_path": str(src),
            "duration_sec": total_dur,
            "estimated_bpm": 0.0,
            "beat_sec": 0.0,
            "bar4_sec": 0.0,
            "beat_times": [],
            "energy_profile": [],
            "section_transitions": [],
            "peak_sec": 0.0,
        }

    n_frames = 1 + (samples.size - n_fft) // hop
    stride = samples.strides[0]
    frames = np.lib.stride_tricks.as_strided(
        samples,
        shape=(n_frames, n_fft),
        strides=(hop * stride, stride),
    )
    window = np.hanning(n_fft).astype(np.float32)
    spec = np.abs(np.fft.rfft(frames * window[None, :], axis=1)).astype(np.float64)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)

    bass_mask = (freqs >= 35.0) & (freqs < 220.0)
    vocal_mask = (freqs >= 280.0) & (freqs <= 3600.0)
    rms_e = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1) + 1e-12)
    bass_e = np.sqrt(np.mean(spec[:, bass_mask] ** 2, axis=1) + 1e-12)
    vocal_e = np.sqrt(np.mean(spec[:, vocal_mask] ** 2, axis=1) + 1e-12)

    log_spec = np.log1p(spec * 10.0)
    flux = np.zeros(n_frames, dtype=np.float64)
    flux[1:] = np.mean(np.maximum(0.0, log_spec[1:] - log_spec[:-1]), axis=1)

    # 在全曲中段能量最稳定区（15%~85%）执行自相关估算主 BPM（68~160 BPM）
    s_lo = int(n_frames * 0.12)
    s_hi = max(s_lo + 40, int(n_frames * 0.88))
    seg_flux = flux[s_lo:min(n_frames, s_hi)]
    sf_zero = seg_flux - np.mean(seg_flux)
    est_bpm = 0.0
    beat_sec = 0.0
    beat_times: List[float] = []
    if sf_zero.size > 40 and float(np.std(sf_zero)) > 1e-8:
        ac = np.correlate(sf_zero, sf_zero, mode="full")[sf_zero.size - 1 :]
        lag_lo = max(1, int(round((60.0 / 160.0) / frame_sec)))
        lag_hi = min(ac.size - 1, int(round((60.0 / 68.0) / frame_sec)))
        if lag_hi > lag_lo:
            best_lag = lag_lo + int(np.argmax(ac[lag_lo : lag_hi + 1]))
            beat_sec = best_lag * frame_sec
            est_bpm = round(60.0 / beat_sec, 2)
            # 找首拍相位并生成全曲强拍网格（最多 512 拍，覆盖 5 分钟长歌）
            first_win = max(2, min(n_frames, int(round(beat_sec / frame_sec)) + 1))
            phase_idx = int(np.argmax(flux[:first_win]))
            t_cur = phase_idx * frame_sec
            search_rad = max(1, int(round(0.10 / frame_sec)))
            while t_cur < total_dur - 0.1 and len(beat_times) < 512:
                c_idx = int(round(t_cur / frame_sec))
                lo = max(0, c_idx - search_rad)
                hi = min(n_frames - 1, c_idx + search_rad)
                snapped_idx = lo + int(np.argmax(flux[lo : hi + 1])) if hi >= lo else c_idx
                t_snap = round(snapped_idx * frame_sec, 3)
                if not beat_times or t_snap - beat_times[-1] >= beat_sec * 0.55:
                    beat_times.append(t_snap)
                t_cur += beat_sec

    # 归一化能量并按 bucket_sec 聚合能量轮廓
    def _norm_arr(arr: np.ndarray) -> np.ndarray:
        p95 = float(np.percentile(arr, 95)) + 1e-9
        return np.clip(arr / p95, 0.0, 1.4)

    n_rms = _norm_arr(rms_e)
    n_bass = _norm_arr(bass_e)
    n_vocal = _norm_arr(vocal_e)

    step_s = max(0.5, float(bucket_sec))
    frames_per_bucket = max(1, int(round(step_s / frame_sec)))
    profile: List[Dict[str, Any]] = []
    bucket_scores: List[float] = []
    for idx_b, f0 in enumerate(range(0, n_frames, frames_per_bucket)):
        f1 = min(n_frames, f0 + frames_per_bucket)
        r_v = round(float(np.mean(n_rms[f0:f1])), 3)
        b_v = round(float(np.mean(n_bass[f0:f1])), 3)
        v_v = round(float(np.mean(n_vocal[f0:f1])), 3)
        t_start = round(f0 * frame_sec, 2)
        t_end = round(min(total_dur, f1 * frame_sec), 2)
        sal = 0.50 * v_v + 0.30 * r_v + 0.20 * b_v
        bucket_scores.append(sal)
        profile.append(
            {
                "index": idx_b,
                "start_sec": t_start,
                "end_sec": t_end,
                "rms": r_v,
                "bass": b_v,
                "vocal": v_v,
                "salience": round(sal, 3),
            }
        )

    # 检测段落能量突变点（例如前奏进主歌、主歌进副歌爆发、副歌落入间奏/尾奏）
    transitions: List[Dict[str, Any]] = []
    if len(bucket_scores) >= 4:
        arr_s = np.array(bucket_scores, dtype=np.float64)
        diffs: List[Tuple[float, int, float]] = []
        for i in range(1, len(arr_s) - 1):
            prev_m = float(np.mean(arr_s[max(0, i - 2) : i]))
            next_m = float(np.mean(arr_s[i : min(len(arr_s), i + 2)]))
            delta = next_m - prev_m
            if abs(delta) >= 0.14:
                diffs.append((abs(delta), i, delta))
        diffs.sort(key=lambda x: x[0], reverse=True)
        picked_sec: List[float] = []
        min_gap_sec = max(6.0, total_dur / 18.0)
        for _mag, bi, delta in diffs:
            ts = profile[bi]["start_sec"]
            if ts < 3.0 or ts > total_dur - 4.0:
                continue
            if any(abs(ts - p) < min_gap_sec for p in picked_sec):
                continue
            picked_sec.append(ts)
            transitions.append(
                {
                    "sec": ts,
                    "direction": "rise" if delta > 0 else "drop",
                    "delta": round(delta, 3),
                    "salience_after": profile[bi]["salience"],
                }
            )
            if len(transitions) >= max(1, int(max_anchors)):
                break
        transitions.sort(key=lambda x: x["sec"])

    peak_idx = int(np.argmax(bucket_scores)) if bucket_scores else 0
    peak_sec = profile[peak_idx]["start_sec"] if profile else 0.0
    bar4_sec = round(beat_sec * 4.0, 3) if beat_sec > 0 else 0.0

    return {
        "ok": True,
        "audio_path": str(src),
        "duration_sec": total_dur,
        "estimated_bpm": est_bpm,
        "beat_sec": round(beat_sec, 4) if beat_sec > 0 else 0.0,
        "bar4_sec": bar4_sec,
        "beat_count": len(beat_times),
        "beat_times": beat_times,
        "peak_sec": peak_sec,
        "section_transitions": transitions,
        "energy_profile": profile,
    }


def cut_and_master_bgm(
    audio_path: str,
    out_wav_path: str,
    start_sec: float,
    duration_sec: float,
    fade_in_sec: float = 0.30,
    fade_out_sec: float = 1.50,
    target_lufs: float = -14.0,
    peak_guard: bool = True,
    full_song: bool = False,
) -> Path:
    """将原曲高潮段或整首全曲母带标准化（-14 LUFS + 安全真峰值限幅护栏，彻底杜绝单遍 loudnorm 削波）。"""
    src = Path(audio_path).resolve()
    dst = Path(out_wav_path).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)

    src_dur = _probe_audio_duration(src)
    if full_song and src_dur > 0.5:
        st = 0.0
        dur = src_dur
    else:
        dur = max(1.0, float(duration_sec))
        st = max(0.0, float(start_sec))

    fi = max(0.0, min(float(fade_in_sec), dur * 0.25))
    fo = max(0.0, min(float(fade_out_sec), dur * 0.35))
    fo_st = max(0.0, dur - fo)

    filters = [
        f"loudnorm=I={target_lufs:.1f}:TP=-1.8:LRA=9",
    ]
    if peak_guard:
        # 实战验证：单遍 loudnorm 在高动态原曲中可能出现真峰值过冲；
        # alimiter 的 limit 必须为线性幅度（0.794 ≈ -2.0 dBFS），级联后稳定压制 max_volume_db <= -1.5 dB 且零削波！
        filters.append("alimiter=limit=0.794:level=false:attack=5:release=50")
    if fi > 0.01:
        filters.append(f"afade=t=in:st=0:d={fi:.3f}")
    if fo > 0.01:
        filters.append(f"afade=t=out:st={fo_st:.3f}:d={fo:.3f}")
    af_chain = ",".join(filters)

    tmp_out = dst.with_name(f".{dst.stem}_master.tmp.wav")
    need_loop = (not full_song) and src_dur > 0.0 and (st + dur) > (src_dur + 0.25)
    cmd = [
        FFMPEG_EXE,
        "-y",
        "-loglevel",
        "error",
    ]
    if need_loop:
        cmd += ["-stream_loop", "-1"]
    if st > 0.001 and not need_loop:
        cmd += ["-ss", f"{st:.3f}"]
    if not full_song:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += [
        "-i",
        str(src),
        "-vn",
        "-af",
        af_chain,
        "-ar",
        "44100",
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(tmp_out),
    ]
    timeout_sec = max(60, int(dur * 0.8) + 45)
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout_sec)
    if proc.returncode != 0 or not tmp_out.is_file():
        # 回退无 loudnorm（保留峰值保护与淡入淡出，兼容极短音频）
        fb_filters = []
        if peak_guard:
            fb_filters.append("alimiter=limit=0.794:level=false")
        if fi > 0.01:
            fb_filters.append(f"afade=t=in:st=0:d={fi:.3f}")
        if fo > 0.01:
            fb_filters.append(f"afade=t=out:st={fo_st:.3f}:d={fo:.3f}")
        simple_af = ",".join(fb_filters) or "anull"
        cmd[cmd.index(af_chain)] = simple_af
        proc2 = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout_sec)
        if proc2.returncode != 0 or not tmp_out.is_file():
            tmp_out.unlink(missing_ok=True)
            raise RuntimeError(f"母带裁切 BGM 失败：{proc2.stderr.strip() or proc.stderr.strip()}")
    tmp_out.replace(dst)
    return dst


def resolve_and_cut_smart_bgm(
    query: str,
    target_duration_sec: float = 24.0,
    out_wav_path: str = "",
    start_sec: Optional[float] = None,
    fade_in_sec: float = 0.30,
    fade_out_sec: float = 1.50,
    allow_online_fetch: bool = True,
    headless: bool = True,
    full_song: bool = False,
    peak_guard: bool = True,
) -> Dict[str, Any]:
    """
    一站式全自动智能配乐主入口：
    查本地缓存/音乐目录 -> 未命中则直连抖音创作者曲库抓原曲 ->
    （full_song=True 零截断全曲母带 / False 则 DSP 副歌高潮定位）->
    -14 LUFS + 安全真峰值限幅护栏 -> 真音乐门禁验收。
    """
    q = (query or "").strip()
    if not q:
        raise ValueError("smart_bgm 必须提供非空歌曲关键词 query。")
    if not str(out_wav_path or "").strip():
        raise ValueError("smart_bgm 必须提供输出母带路径 out_wav_path。")

    min_dur = 60.0 if full_song else min(8.0, max(2.0, float(target_duration_sec) * 0.7))
    track = search_local_bgm_cache(q, min_duration_sec=min_dur)
    if not track:
        if not allow_online_fetch:
            raise FileNotFoundError(f"本地曲库未找到「{q}」（最小时长 {min_dur:.1f}s）且已禁用联网曲库拉取。")
        track = fetch_bgm_from_douyin_creator(
            query=q,
            target_duration_sec=180.0 if full_song else target_duration_sec,
            headless=headless,
            prefer_full_song=full_song,
        )

    src_audio = str(track["path"])
    total_dur = _probe_audio_duration(Path(src_audio))
    if full_song and total_dur > 0.5:
        eff_dur = total_dur
        beat_info = analyze_song_beats_and_structure(src_audio)
        chorus = {
            "start_sec": 0.0,
            "duration_sec": total_dur,
            "total_duration_sec": total_dur,
            "mode": "full_song_zero_trim",
            "estimated_bpm": beat_info.get("estimated_bpm") or 0.0,
            "bar4_sec": beat_info.get("bar4_sec") or 0.0,
            "beat_times": (beat_info.get("beat_times") or [])[:96],
            "section_transitions": beat_info.get("section_transitions") or [],
        }
        mastered = cut_and_master_bgm(
            audio_path=src_audio,
            out_wav_path=out_wav_path,
            start_sec=0.0,
            duration_sec=eff_dur,
            fade_in_sec=min(0.15, fade_in_sec),
            fade_out_sec=fade_out_sec,
            peak_guard=peak_guard,
            full_song=True,
        )
    else:
        hint = start_sec if start_sec is not None else track.get("climax_start_sec")
        chorus = find_best_chorus_window(
            audio_path=src_audio,
            target_duration_sec=target_duration_sec,
            hint_start_sec=hint,
            hint_is_explicit=(start_sec is not None),
        )
        mastered = cut_and_master_bgm(
            audio_path=src_audio,
            out_wav_path=out_wav_path,
            start_sec=chorus["start_sec"],
            duration_sec=target_duration_sec,
            fade_in_sec=fade_in_sec,
            fade_out_sec=fade_out_sec,
            peak_guard=peak_guard,
            full_song=False,
        )
    mus = analyze_audio_musicality(str(mastered))
    if mus.get("is_noise_only"):
        raise RuntimeError(f"获取到的音频「{track.get('title')}」未通过真音乐谐波门禁（疑似纯噪声/无旋律）。")

    return {
        "ok": True,
        "query": q,
        "full_song": bool(full_song),
        "matched_title": track.get("title") or q,
        "matched_author": track.get("author") or "",
        "source": track.get("source") or "cache",
        "source_audio_path": src_audio,
        "mastered_wav_path": str(mastered),
        "mastered_duration_sec": _probe_audio_duration(mastered),
        "chorus": chorus,
        "musicality": mus,
    }
