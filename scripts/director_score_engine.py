#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Studio v8.0 — 音乐先导多景别导演总谱、Character Bank 与单曲作品集引擎 (director_score_engine.py)

深度借鉴 GitHub 标杆项目：
- multimodal-art-projection/AutoMV：Character Bank 锁定跨镜头角色服装与外观一致性；
- huangserva/musical-mv-storyboard & tjsdyy/MusVideoPrompt：以音乐结构为唯一主时间轴生成
  可机器校验的 director_score.json 合同总谱（多景别交替、高潮窗口校验、微距特写镜头排布）；
- damdavid/music-video-maker：基于歌词具象词汇挑选每首歌专属意象道具与微距特写；
- plasmo310/remotion-mv-studio：沉淀 songs/<slug>/ 单曲作品集目录，支持独立配置与特写插件持久化。
"""

import datetime
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
SONGS_PORTFOLIO_DIR = PROJECT_ROOT / "songs"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from music_structure_analyzer import (  # noqa: E402
    align_lyrics_to_structure,
    analyze_music_structure,
)

# ---------------------------------------------------------------------------
# 1. 八套独立高精像素微距特写 / 歌词专属意象镜头库（与前端 cinematic_shots.js 一一映射）
# ---------------------------------------------------------------------------
LYRIC_CLOSEUP_CATALOG: Dict[str, Dict[str, Any]] = {
    "closeup_train_ticket": {
        "id": "closeup_train_ticket",
        "name": "遗落地铁票与霓虹窗影 · 微距特写",
        "default_worlds": ["subway_empty_seat"],
        "keywords": ["座位", "车票", "地铁", "车站", "末班车", "下车", "站台", "告别", "代替", "后退", "车厢", "列车"],
    },
    "closeup_rain_window": {
        "id": "closeup_rain_window",
        "name": "雨滴滑落车窗与焦外霓虹 · 微距特写",
        "default_worlds": ["subway_empty_seat", "midnight_convenience_rain"],
        "keywords": ["雨", "泪", "眼泪", "玻璃", "窗", "哭", "湿", "想念", "寂寞", "晚安", "雾", "下雨"],
    },
    "closeup_cassette_letter": {
        "id": "closeup_cassette_letter",
        "name": "旋转磁带随身听与手写旧信 · 微距特写",
        "default_worlds": ["classroom_summer_window"],
        "keywords": ["磁带", "信", "日记", "青春", "课桌", "同桌", "旧歌", "回忆", "那年", "书页", "晴天", "校园", "照片"],
    },
    "closeup_guitar_strings": {
        "id": "closeup_guitar_strings",
        "name": "暖光琴弦微震声波 · 微距特写",
        "default_worlds": ["snow_pavilion", "classroom_summer_window"],
        "keywords": ["吉他", "琵琶", "古筝", "琴", "弦", "旋律", "唱歌", "民谣", "歌", "音符", "发如雪", "弹"],
    },
    "closeup_ferris_wheel": {
        "id": "closeup_ferris_wheel",
        "name": "夜空发光摩天轮与流星 · 仰拍特写",
        "default_worlds": ["rooftop_city_dawn", "seaside_highway_ride"],
        "keywords": ["摩天轮", "烟花", "游乐场", "星空", "流星", "浪漫", "旋转", "夜空", "梦", "许愿", "星河"],
    },
    "closeup_coffee_steam": {
        "id": "closeup_coffee_steam",
        "name": "天台热咖啡白气与城市焦外灯斑 · 微距特写",
        "default_worlds": ["rooftop_city_dawn"],
        "keywords": ["咖啡", "茶", "凌晨", "失眠", "天台", "孤独", "一个人", "深夜", "清醒", "发呆", "城市", "灯火"],
    },
    "closeup_umbrella_puddle": {
        "id": "closeup_umbrella_puddle",
        "name": "雨伞滴水入霓虹水洼涟漪 · 俯拍微距",
        "default_worlds": ["midnight_convenience_rain"],
        "keywords": ["伞", "斑马线", "红绿灯", "便利店", "猫", "路口", "街角", "雨夜", "小巷", "归途", "路灯"],
    },
    "closeup_paper_plane_sky": {
        "id": "closeup_paper_plane_sky",
        "name": "纸飞机掠过盛夏云海与破晓天光 · 仰拍特写",
        "default_worlds": ["seaside_highway_ride", "classroom_summer_window"],
        "keywords": ["纸飞机", "风", "海", "自由", "奔腾", "山海", "晴空", "日出", "破晓", "飞", "翅膀", "单车", "远方", "起风"],
    },
}

CLOSEUP_IDS: Tuple[str, ...] = tuple(LYRIC_CLOSEUP_CATALOG.keys())

# ---------------------------------------------------------------------------
# 2. Character Bank（角色设定银行：锁定单曲跨镜头外貌与服装色彩）
# ---------------------------------------------------------------------------
_CHARACTER_PALETTES: List[Dict[str, Any]] = [
    {
        "archetype": "midnight_commuter",
        "lead": {
            "coat": "#1e293b",
            "coatHi": "#334155",
            "scarf": "#38bdf8",
            "hair": "#090d16",
            "skin": "#fde2cc",
            "longHair": False,
            "umbrella": "#38bdf8",
        },
        "companion": {
            "coat": "#7c2d12",
            "coatHi": "#9a3412",
            "scarf": "#fde68a",
            "hair": "#1c1917",
            "skin": "#fde2cc",
            "longHair": True,
            "umbrella": "#fb7185",
        },
        "accentColor": "#38bdf8",
    },
    {
        "archetype": "dawn_cyclist",
        "lead": {
            "coat": "#f8fafc",
            "coatHi": "#e2e8f0",
            "scarf": "#fb7185",
            "hair": "#0f172a",
            "skin": "#fde2cc",
            "longHair": False,
            "umbrella": "#fef08a",
        },
        "companion": {
            "coat": "#1d4ed8",
            "coatHi": "#3b82f6",
            "scarf": "#fef08a",
            "hair": "#1e1b4b",
            "skin": "#fde2cc",
            "longHair": True,
            "umbrella": "#bae6fd",
        },
        "accentColor": "#fb7185",
    },
    {
        "archetype": "summer_student",
        "lead": {
            "coat": "#f1f5f9",
            "coatHi": "#ffffff",
            "scarf": "#f59e0b",
            "hair": "#1c1917",
            "skin": "#fde2cc",
            "longHair": False,
            "umbrella": "#93c5fd",
        },
        "companion": {
            "coat": "#312e81",
            "coatHi": "#4338ca",
            "scarf": "#fda4af",
            "hair": "#0f172a",
            "skin": "#fde2cc",
            "longHair": True,
            "umbrella": "#fecdd3",
        },
        "accentColor": "#f59e0b",
    },
    {
        "archetype": "rooftop_dreamer",
        "lead": {
            "coat": "#0f172a",
            "coatHi": "#1e293b",
            "scarf": "#fbbf24",
            "hair": "#090d16",
            "skin": "#fde2cc",
            "longHair": False,
            "umbrella": "#60a5fa",
        },
        "companion": {
            "coat": "#4c1d95",
            "coatHi": "#6d28d9",
            "scarf": "#f9a8d4",
            "hair": "#090d16",
            "skin": "#fde2cc",
            "longHair": True,
            "umbrella": "#c4b5fd",
        },
        "accentColor": "#fbbf24",
    },
    {
        "archetype": "amber_alley_walker",
        "lead": {
            "coat": "#172554",
            "coatHi": "#1e3a8a",
            "scarf": "#f97316",
            "hair": "#090d16",
            "skin": "#fde2cc",
            "longHair": False,
            "umbrella": "#7dd3fc",
        },
        "companion": {
            "coat": "#881337",
            "coatHi": "#be123c",
            "scarf": "#fde68a",
            "hair": "#1c1917",
            "skin": "#fde2cc",
            "longHair": True,
            "umbrella": "#fb7185",
        },
        "accentColor": "#f97316",
    },
]

_WORLD_DEFAULT_CHAR = {
    "subway_empty_seat": 0,
    "seaside_highway_ride": 1,
    "classroom_summer_window": 2,
    "rooftop_city_dawn": 3,
    "midnight_convenience_rain": 4,
    "snow_pavilion": 0,
}


def build_character_bank(
    song_title: str,
    artist: str = "",
    world: str = "subway_empty_seat",
    narrative_arc: str = "bittersweet_departure",
    mood_hint: str = "",
) -> Dict[str, Any]:
    """为单首歌锁定专属主角/伴侣 Character Bank，跨所有切镜和微距特写保持外貌与围巾配色一致。"""
    sig = f"{song_title}|{artist}|{world}|{narrative_arc}"
    h = int(hashlib.sha256(sig.encode("utf-8")).hexdigest()[:8], 16)
    base_idx = _WORLD_DEFAULT_CHAR.get(world, h % len(_CHARACTER_PALETTES))
    tpl = _CHARACTER_PALETTES[base_idx]
    # 根据歌曲指纹微调围巾与高光饰色，确保同世界下两首不同歌的主角细节仍不撞衫
    scarf_variants = ["#38bdf8", "#fb7185", "#fbbf24", "#34d399", "#f97316", "#c084fc"]
    lead = dict(tpl["lead"])
    companion = dict(tpl["companion"])
    if h % 3 != 0:
        lead["scarf"] = scarf_variants[h % len(scarf_variants)]
    lead["signatureId"] = f"char_{h:08x}"
    return {
        "song_signature": f"{song_title} - {artist}".strip(" -"),
        "archetype": tpl["archetype"],
        "accentColor": lead["scarf"],
        "lead": lead,
        "companion": companion,
        "solo_focus": narrative_arc in ("solitary_nocturne", "soaring_journey"),
    }


def select_lyric_closeups(
    song_title: str,
    artist: str = "",
    mood_hint: str = "",
    lyrics_text: str = "",
    world: str = "subway_empty_seat",
) -> Tuple[str, str, List[str]]:
    """根据歌词具象意象挑选 2 套互不相同的微距特写镜头（主意象特写 + 情绪回声特写）。"""
    corpus = f"{song_title} {artist} {mood_hint} {lyrics_text}".lower()
    scores: Dict[str, int] = {cid: 0 for cid in CLOSEUP_IDS}
    hits_map: Dict[str, List[str]] = {cid: [] for cid in CLOSEUP_IDS}

    for cid, meta in LYRIC_CLOSEUP_CATALOG.items():
        if world in meta["default_worlds"]:
            scores[cid] += 2
        for kw in meta["keywords"]:
            if kw in corpus:
                w = 4 if kw in str(song_title or "").lower() else (2 if len(kw) >= 2 else 1)
                scores[cid] += w
                hits_map[cid].append(kw)

    ranked = sorted(CLOSEUP_IDS, key=lambda c: (-scores[c], CLOSEUP_IDS.index(c)))
    primary = ranked[0]
    secondary = ranked[1] if len(ranked) > 1 else ranked[0]
    matched_kws = list(dict.fromkeys(hits_map[primary] + hits_map[secondary]))[:6]
    return primary, secondary, matched_kws


def build_director_score(
    song_title: str,
    artist: str = "",
    world: str = "subway_empty_seat",
    narrative_arc: str = "bittersweet_departure",
    director_style: str = "shinkai_makoto",
    mood_hint: str = "",
    lyrics: Optional[List[Dict[str, Any]]] = None,
    duration_sec: float = 60.0,
    audio_path: Optional[str] = None,
    bayer_dither: float = 0.24,
) -> Dict[str, Any]:
    """
    构建 Studio v8.0 音乐先导多景别导演总谱 (director_score.json)：
    - 以音乐真实结构分段为主时间轴；
    - 在单曲内编排 5~6 个景别严格交替的电影镜头（远景 -> 中景 -> 歌词专属微距特写1 -> 高潮全景 -> 情绪特写2 -> 尾声留白）；
    - 锁定 Character Bank 与 Bayer 4×4 独立游戏像素着色参数。
    """
    lyrics_text = " ".join(
        str(item.get("line1") or item.get("text") or "")
        for item in (lyrics or [])
        if isinstance(item, dict)
    )
    structure = analyze_music_structure(audio_path=audio_path, duration_sec=duration_sec)
    real_dur = float(structure["duration_sec"])
    segs = list(structure["segments"])
    char_bank = build_character_bank(
        song_title=song_title,
        artist=artist,
        world=world,
        narrative_arc=narrative_arc,
        mood_hint=mood_hint,
    )
    primary_cu, secondary_cu, cu_hits = select_lyric_closeups(
        song_title=song_title,
        artist=artist,
        mood_hint=mood_hint,
        lyrics_text=lyrics_text,
        world=world,
    )

    # 若分段数过少（如短测试音频仅 3 段），直接映射到 [establishing, prop_closeup, climax_panoramic]
    shots: List[Dict[str, Any]] = []
    used_closeups = 0
    prev_shot_type = ""

    # 景别到电影构图参数映射表
    SHOT_PRESETS: Dict[str, Dict[str, Any]] = {
        "establishing": {
            "label": "建立远景 · 空间定调",
            "render_mode": "world",
            "zoom_from": 1.00,
            "zoom_to": 1.07,
            "pan_x": 0.0,
            "pan_y": 0.015,
            "transition_in": "fade_in",
        },
        "medium_story": {
            "label": "叙事中景 · 人物互动",
            "render_mode": "world",
            "zoom_from": 1.08,
            "zoom_to": 1.18,
            "pan_x": -0.025,
            "pan_y": -0.018,
            "transition_in": "dissolve",
        },
        "prop_closeup": {
            "label": "歌词意象 · 微距特写",
            "render_mode": "closeup",
            "zoom_from": 1.02,
            "zoom_to": 1.12,
            "pan_x": 0.0,
            "pan_y": 0.0,
            "transition_in": "breath_black",
        },
        "climax_panoramic": {
            "label": "副歌高潮 · 全景释放",
            "render_mode": "world",
            "zoom_from": 1.16,
            "zoom_to": 1.04,
            "pan_x": 0.022,
            "pan_y": -0.010,
            "transition_in": "light_leak",
        },
        "emotional_closeup": {
            "label": "情绪回声 · 意象特写",
            "render_mode": "closeup",
            "zoom_from": 1.04,
            "zoom_to": 1.14,
            "pan_x": 0.0,
            "pan_y": 0.0,
            "transition_in": "dissolve",
        },
        "pillow_outro": {
            "label": "尾声留白 · 电影余韵",
            "render_mode": "world",
            "zoom_from": 1.09,
            "zoom_to": 1.00,
            "pan_x": 0.0,
            "pan_y": 0.018,
            "transition_in": "light_leak",
        },
    }

    n_seg = len(segs)
    for i, seg in enumerate(segs):
        lbl = str(seg.get("label") or "verse")
        # 根据音乐功能段落精确决策电影景别，并严格保证相邻镜头不撞景别！
        if i == 0:
            stype = "establishing"
        elif i == n_seg - 1 and n_seg >= 4:
            stype = "pillow_outro"
        elif lbl == "chorus":
            stype = "climax_panoramic"
        elif lbl == "pre_chorus":
            stype = "prop_closeup"
        elif lbl == "bridge":
            stype = "emotional_closeup"
        elif n_seg == 3 and i == 1:
            stype = "prop_closeup"
        elif n_seg == 3 and i == 2:
            stype = "climax_panoramic"
        else:
            stype = "medium_story"

        # 反连续重复景别防呆规则
        if stype == prev_shot_type:
            stype = "prop_closeup" if stype != "prop_closeup" else "medium_story"

        preset = SHOT_PRESETS[stype]
        closeup_id = ""
        if preset["render_mode"] == "closeup":
            closeup_id = primary_cu if used_closeups == 0 else secondary_cu
            used_closeups += 1

        shots.append(
            {
                "shot_index": i + 1,
                "section_label": lbl,
                "energy_level": seg.get("energy_level", "mid"),
                "shot_type": stype,
                "shot_label": preset["label"],
                "render_mode": preset["render_mode"],
                "closeup_id": closeup_id,
                "closeup_name": LYRIC_CLOSEUP_CATALOG[closeup_id]["name"] if closeup_id else "",
                "start_sec": seg["start_sec"],
                "end_sec": seg["end_sec"],
                "start_ratio": seg["start_ratio"],
                "end_ratio": seg["end_ratio"],
                "zoom_from": preset["zoom_from"],
                "zoom_to": preset["zoom_to"],
                "pan_x": preset["pan_x"],
                "pan_y": preset["pan_y"],
                "transition_in": preset["transition_in"] if i > 0 else "fade_in",
            }
        )
        prev_shot_type = stype

    # 强制保底：确保总谱至少含 1 个微距特写（防止极端音频结构全部判为 verse/chorus）
    if not any(s["render_mode"] == "closeup" for s in shots) and len(shots) >= 3:
        target_i = 1 if shots[1]["shot_type"] != "climax_panoramic" else 2
        if target_i < len(shots):
            p = SHOT_PRESETS["prop_closeup"]
            shots[target_i].update(
                {
                    "shot_type": "prop_closeup",
                    "shot_label": p["label"],
                    "render_mode": "closeup",
                    "closeup_id": primary_cu,
                    "closeup_name": LYRIC_CLOSEUP_CATALOG[primary_cu]["name"],
                    "zoom_from": p["zoom_from"],
                    "zoom_to": p["zoom_to"],
                    "transition_in": p["transition_in"],
                }
            )

    score = {
        "schema_version": "8.0",
        "song_title": song_title,
        "artist": artist,
        "world": world,
        "narrative_arc": narrative_arc,
        "director_style": director_style,
        "duration_sec": round(real_dur, 3),
        "bpm": structure["bpm"],
        "structure_analyzer": structure["analyzer"],
        "climax_window": structure["climax_window"],
        "phases": structure["phases"],
        "bayer_dither": round(max(0.0, min(0.65, float(bayer_dither))), 3),
        "character_bank": char_bank,
        "selected_closeups": {
            "primary": primary_cu,
            "primary_name": LYRIC_CLOSEUP_CATALOG[primary_cu]["name"],
            "secondary": secondary_cu,
            "secondary_name": LYRIC_CLOSEUP_CATALOG[secondary_cu]["name"],
            "matched_keywords": cu_hits,
        },
        "shot_count": len(shots),
        "shots": shots,
    }
    score["validation"] = validate_director_score(score)
    return score


def validate_director_score(score: Dict[str, Any]) -> Dict[str, Any]:
    """
    音乐先导导演总谱硬合同校验（借鉴 huangserva/musical-mv-storyboard）：
    核验无缝时间轴、多景别交替不连撞、含微距意象特写、含高潮窗口与 Character Bank 完整。
    """
    issues: List[str] = []
    shots = list(score.get("shots") or [])
    dur = float(score.get("duration_sec") or 0.0)

    if len(shots) < 3:
        issues.append(f"镜头数量过少 ({len(shots)} < 3)，无法构成多景别电影剪辑")
    if dur <= 0.5:
        issues.append(f"总时长非法 ({dur}s)")

    prev_end = 0.0
    prev_type = ""
    has_closeup = False
    has_climax = False
    for idx, sh in enumerate(shots):
        st = float(sh.get("start_sec") or 0.0)
        ed = float(sh.get("end_sec") or 0.0)
        if idx == 0 and abs(st) > 0.15:
            issues.append(f"首镜头起点未从 0s 开始 ({st}s)")
        if idx > 0 and abs(st - prev_end) > 0.25:
            issues.append(f"第 {idx+1} 镜头与前镜存在时间裂缝或重叠 ({prev_end}s -> {st}s)")
        if ed <= st + 0.1:
            issues.append(f"第 {idx+1} 镜头时长非法 ({st}s -> {ed}s)")
        stype = str(sh.get("shot_type") or "")
        if prev_type and stype == prev_type:
            issues.append(f"第 {idx} 与第 {idx+1} 镜头连续重复景别 ({stype})")
        if sh.get("render_mode") == "closeup" and sh.get("closeup_id") in LYRIC_CLOSEUP_CATALOG:
            has_closeup = True
        if stype == "climax_panoramic" or sh.get("section_label") == "chorus":
            has_climax = True
        prev_end = ed
        prev_type = stype

    if shots and abs(prev_end - dur) > 0.35:
        issues.append(f"末镜头终点 ({prev_end}s) 未覆盖总时长 ({dur}s)")
    if not has_closeup:
        issues.append("总谱缺少独立微距意象特写镜头 (prop_closeup / emotional_closeup)")
    if not has_climax:
        issues.append("总谱缺少副歌高潮全景镜头 (climax_panoramic)")
    if not ((score.get("character_bank") or {}).get("lead") or {}).get("coat"):
        issues.append("Character Bank 缺失主角外貌定义")

    return {
        "ok": len(issues) == 0,
        "verdict": "PASS" if not issues else "FAIL",
        "shot_count": len(shots),
        "has_closeup": has_closeup,
        "has_climax": has_climax,
        "issues": issues,
    }


def _slugify_song(song_title: str, artist: str = "") -> str:
    raw = f"{song_title}_{artist}".strip("_")
    ascii_part = re.sub(r"[^A-Za-z0-9]+", "_", raw).strip("_").lower()
    h = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:6]
    if ascii_part:
        return f"{ascii_part[:28]}_{h}"
    return f"song_{h}"


def save_song_portfolio(
    song_title: str,
    artist: str,
    director_score: Dict[str, Any],
    song_bible: Optional[Dict[str, Any]] = None,
    lyrics: Optional[List[Dict[str, Any]]] = None,
    custom_scene_js: Optional[Path] = None,
    portfolio_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    借鉴 plasmo310/remotion-mv-studio 的「共享引擎 + 单曲独立目录」架构：
    将单曲的 director_score.json、character_bank.json、lyrics_aligned.json 归档到 songs/<slug>/ 作品集目录。
    """
    root = Path(portfolio_root).resolve() if portfolio_root else SONGS_PORTFOLIO_DIR
    slug = _slugify_song(song_title, artist)
    song_dir = root / slug
    song_dir.mkdir(parents=True, exist_ok=True)

    score_fp = song_dir / "director_score.json"
    char_fp = song_dir / "character_bank.json"
    meta_fp = song_dir / "song_manifest.json"
    lyrics_fp = song_dir / "lyrics_aligned.json"

    score_fp.write_text(json.dumps(director_score, ensure_ascii=False, indent=2), encoding="utf-8")
    char_fp.write_text(json.dumps(director_score.get("character_bank") or {}, ensure_ascii=False, indent=2), encoding="utf-8")
    if lyrics is not None:
        lyrics_fp.write_text(json.dumps(lyrics, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest = {
        "schema_version": "8.0",
        "slug": slug,
        "song_title": song_title,
        "artist": artist,
        "world": director_score.get("world"),
        "narrative_arc": director_score.get("narrative_arc"),
        "director_style": director_score.get("director_style"),
        "shot_count": director_score.get("shot_count"),
        "selected_closeups": director_score.get("selected_closeups"),
        "bayer_dither": director_score.get("bayer_dither"),
        "custom_scene_js": str(custom_scene_js) if custom_scene_js else "",
        "has_song_bible": bool(song_bible),
        "updated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    meta_fp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "slug": slug,
        "song_dir": str(song_dir),
        "director_score_path": str(score_fp),
        "character_bank_path": str(char_fp),
        "manifest_path": str(meta_fp),
    }


def list_song_portfolios(portfolio_root: Optional[Path] = None) -> Dict[str, Any]:
    root = Path(portfolio_root).resolve() if portfolio_root else SONGS_PORTFOLIO_DIR
    items: List[Dict[str, Any]] = []
    if root.is_dir():
        for child in sorted(root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            mf = child / "song_manifest.json"
            if child.is_dir() and mf.is_file():
                try:
                    data = json.loads(mf.read_text(encoding="utf-8-sig"))
                    data["song_dir"] = str(child)
                    items.append(data)
                except Exception:
                    pass
    return {"ok": True, "count": len(items), "songs_dir": str(root), "songs": items}


def _cli() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Studio v8.0 音乐先导多景别导演总谱与单曲作品集工具")
    parser.add_argument("--song-title", required=True)
    parser.add_argument("--artist", default="")
    parser.add_argument("--world", default="subway_empty_seat")
    parser.add_argument("--narrative-arc", default="bittersweet_departure")
    parser.add_argument("--director-style", default="shinkai_makoto")
    parser.add_argument("--mood-hint", default="")
    parser.add_argument("--audio", default="")
    parser.add_argument("--duration", type=float, default=60.0)
    parser.add_argument("--bayer-dither", type=float, default=0.24)
    parser.add_argument("--save-portfolio", action="store_true")
    args = parser.parse_args()

    score = build_director_score(
        song_title=args.song_title,
        artist=args.artist,
        world=args.world,
        narrative_arc=args.narrative_arc,
        director_style=args.director_style,
        mood_hint=args.mood_hint,
        duration_sec=args.duration,
        audio_path=args.audio or None,
        bayer_dither=args.bayer_dither,
    )
    out: Dict[str, Any] = {"ok": True, "director_score": score}
    if args.save_portfolio:
        out["portfolio"] = save_song_portfolio(
            song_title=args.song_title,
            artist=args.artist,
            director_score=score,
        )
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
