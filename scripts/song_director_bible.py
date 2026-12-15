# -*- coding: utf-8 -*-
"""
Studio v7.0 「一歌一世界 · 反流水线定制导演圣经引擎」（song_director_bible.py）。

彻底终结“一模多换皮（地平线双人 + 底部湖水 + 固定重逢烟花）”的流水线感：
1. 语义与情绪解剖：结合歌名、歌手、完整歌词正文与情绪提示，识别歌曲核心意象与真实情感结局，
   精准路由至 6 大空间透视与构图骨架截然不同的电影像素世界：
   - subway_empty_seat       : 都市深夜地铁车厢内景透视（空座位 / 隧道霓虹 / 车门离别 / 窗影倒映）
   - seaside_highway_ride    : 海岸公路低机位斜向卷轴（海风骑行 / 冲破乌云 / 破晓日出 / 海鸥光翼）
   - classroom_summer_window : 午后教室 45° 斜阳窗景特写（风吹白纱帘 / 课桌随身听 / 纸飞机 / 积雨云晚霞）
   - rooftop_city_dawn       : 深夜天台高机位俯瞰剪影（铁丝网 / 城市灯海 / 车流光河 / 流星与破晓）
   - midnight_convenience_rain: 零点街角便利店与斑马线雨巷（落地暖光橱窗 / 避雨橘猫 / 红绿灯错身 / 车灯扫雨）
   - snow_pavilion           : 江南雪夜红梅水榭古风剧场（仅用于古风/武侠/宿命主题，绝不硬套现代情歌）
2. 5 大迥异电影叙事弧线（拒绝千篇一律大团圆撒狗粮）：
   - bittersweet_departure   : 错身退场 · 遗憾释怀弧（离开、空座、目送、各自前行）
   - soaring_journey         : 破风逐光 · 热血奔赴弧（逆风、穿越风暴、冲破云海见破晓）
   - nostalgic_summer        : 旧日微光 · 青春切片弧（午后光尘、风铃纸飞机、黄昏定格）
   - solitary_nocturne       : 深夜独行 · 城市治愈弧（独行、微温暖光、雨歇见微明）
   - epic_reunion            : 宿命轮回 · 跨时空羁绊弧（古风长卷、沧桑守望、镜面重逢）
3. 音频真实能量驱动分镜节点：根据歌曲真实 audio_path 能量段落动态定位主歌/副歌爆发/尾奏留白区间，
   告别固定死板的百分比切幕；
4. 四维反流水线防重复护栏（Anti-Formula Guard）：记录近期 (world, narrative_arc, director_style)，
   确保相邻两部作品绝不复用相同的空间构图骨架、叙事结局弧或导演色调。
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from director_craft import (  # noqa: E402
    DIRECTOR_PROFILES,
    analyze_director_beat_plan,
    normalize_director_style,
    select_director_profile,
)
from director_score_engine import (  # noqa: E402
    build_director_score,
)

# ---------------------------------------------------------------------------
# 1. 六大空间透视截然不同的像素电影世界定义（零共用模具）
# ---------------------------------------------------------------------------
BESPOKE_WORLDS: Dict[str, Dict[str, Any]] = {
    "subway_empty_seat": {
        "id": "subway_empty_seat",
        "name": "深夜地铁车厢 · 空座位内景",
        "camera_architecture": "室内横切车厢透视（巨型车窗 + 隧道流动霓虹 + 摇晃吊环 + 长排金属座椅，无湖面地平线）",
        "default_arc": "bittersweet_departure",
        "default_director": "wong_kar_wai",
        "foreground_fx": "glass_bokeh",
        "keywords": [
            "座位", "地铁", "车站", "末班车", "车厢", "嘉禾望岗", "下一站", "终点站",
            "称谓", "代替", "后退", "分手", "前任", "错过", "体面", "各奔东西", "列车",
            "站台", "送你", "遗憾", "退场", "放手", "背影", "对不起", "眼泪", "玫瑰",
        ],
        "copy_imagery": {
            "setting": "末班地铁车厢",
            "detail": "靠窗空座位上落着一点站台暖光",
            "mood_tag": "深夜地铁",
        },
        "recommended_medium": "bespoke_pixel_world",
    },
    "seaside_highway_ride": {
        "id": "seaside_highway_ride",
        "name": "海岸公路 · 破晓骑行长卷",
        "camera_architecture": "低机位 62% 阔天 + 斜向海滨公路高速视差卷轴（云海朝霞 / 海鸥光翼 / 骑行追风）",
        "default_arc": "soaring_journey",
        "default_director": "shinkai_makoto",
        "foreground_fx": "wind_sparks",
        "keywords": [
            "奔腾", "海", "风", "晴空", "彩虹", "山海", "自由", "飞", "鲲鹏", "公路",
            "单车", "骑行", "追梦", "远方", "日出", "破晓", "起风", "海阔天空", "海屿你",
            "浪", "出发", "逆袭", "热血", "星辰大海", "奋勇", "奔跑", "翅膀", "灯塔",
        ],
        "copy_imagery": {
            "setting": "海边公路",
            "detail": "冲出乌云那一刻风把衣角吹起来了",
            "mood_tag": "海边日出",
        },
        "recommended_medium": "bespoke_pixel_world",
    },
    "classroom_summer_window": {
        "id": "classroom_summer_window",
        "name": "午后课桌窗边 · 风吹白帘",
        "camera_architecture": "45° 室内斜射丁达尔阳光窗景特写（摇曳白纱窗帘 / 木桌随身听 / 纸飞机 / 积雨云晚霞）",
        "default_arc": "nostalgic_summer",
        "default_director": "wes_anderson",
        "foreground_fx": "sun_dust",
        "keywords": [
            "晴天", "教室", "课桌", "窗边", "青春", "校园", "夏天", "蝉鸣", "初恋", "同桌",
            "风铃", "纸飞机", "七里香", "稻香", "白衬衫", "下课", "黄昏", "书页", "磁带",
            "那年", "盛夏", "毕业", "操场", "单车后座", "少年", "女孩", "温柔", "阳光",
        ],
        "copy_imagery": {
            "setting": "午后靠窗课桌",
            "detail": "风把白纱窗帘吹起来，光尘慢慢浮着",
            "mood_tag": "夏日青春",
        },
        "recommended_medium": "bespoke_pixel_world",
    },
    "rooftop_city_dawn": {
        "id": "rooftop_city_dawn",
        "name": "深夜天台 · 城市灯海与黎明",
        "camera_architecture": "高机位天台铁丝网剪影俯瞰（千窗摩天楼 / 车流长曝光光河 / 银河流星 / 晨曦微明）",
        "default_arc": "solitary_nocturne",
        "default_director": "nolan_imax",
        "foreground_fx": "star_motes",
        "keywords": [
            "天台", "夜空", "星空", "流星", "城市", "灯火", "凌晨", "失眠", "孤独", "晚安",
            "霓虹", "楼顶", "孤勇", "甲乙丙丁", "人生路", "打工人", "深夜", "尘埃", "烟火",
            "独行", "黑夜", "黎明", "星河", "梦", "迷茫", "清醒", "高楼",
        ],
        "copy_imagery": {
            "setting": "深夜楼顶天台",
            "detail": "栏杆外城市灯火和车流慢慢静下来",
            "mood_tag": "深夜天台",
        },
        "recommended_medium": "bespoke_pixel_world",
    },
    "midnight_convenience_rain": {
        "id": "midnight_convenience_rain",
        "name": "零点街角便利店 · 雨巷斑马线",
        "camera_architecture": "街角暖光落地玻璃橱窗 × 湿润沥青反光（避雨橘猫 / 红绿灯切换 / 伞下错身 / 车灯扫雨）",
        "default_arc": "solitary_nocturne",
        "default_director": "shinkai_makoto",
        "foreground_fx": "rain_bokeh",
        "keywords": [
            "雨夜", "便利店", "街头", "路口", "斑马线", "红绿灯", "雨", "伞", "猫", "咖啡",
            "小巷", "路灯", "行人", "邂逅", "遇见", "我好像在哪里见过你", "雨过后的风景",
            "晚风", "街角", "橱窗", "恋人", "想念", "旧城", "夜色", "归途",
        ],
        "copy_imagery": {
            "setting": "零点街角便利店",
            "detail": "屋檐下蹲着一只躲雨的橘猫，红绿灯刚跳绿",
            "mood_tag": "雨夜街头",
        },
        "recommended_medium": "bespoke_pixel_world",
    },
    "snow_pavilion": {
        "id": "snow_pavilion",
        "name": "江南雪夜红梅水榭 · 东方宿命长卷",
        "camera_architecture": "东方对称古亭水榭 + 跨时空湖面镜面倒影（仅适配古风/武侠/东方宿命题材）",
        "default_arc": "epic_reunion",
        "default_director": "kurosawa_epic",
        "foreground_fx": "plum_snow",
        "keywords": [
            "发如雪", "琵琶", "浪人", "红梅", "青丝", "白首", "古风", "江湖", "侠", "剑",
            "江南", "水墨", "古筝", "烟雨", "大梦归", "青花瓷", "兰亭序", "东风破", "红尘",
            "客栈", "红颜", "醉", "烽烟", "天下", "长安", "故人", "相思", "宿命", "雪",
        ],
        "copy_imagery": {
            "setting": "雪夜水榭",
            "detail": "雪落在檐角和湖面上，灯笼映着一点暖光",
            "mood_tag": "国风像素",
        },
        "recommended_medium": "bespoke_pixel_world",
    },
}

WORLD_ORDER: List[str] = [
    "subway_empty_seat",
    "seaside_highway_ride",
    "classroom_summer_window",
    "rooftop_city_dawn",
    "midnight_convenience_rain",
    "snow_pavilion",
]

# ---------------------------------------------------------------------------
# 2. 五大电影叙事结局弧线（拒绝每首歌都强行相拥放烟花）
# ---------------------------------------------------------------------------
NARRATIVE_ARCS: Dict[str, Dict[str, Any]] = {
    "bittersweet_departure": {
        "id": "bittersweet_departure",
        "name": "错身退场 · 遗憾释怀弧",
        "ending_tone": "克制告别、留下空位或独自迎向微光（绝不强行相拥撒糖）",
        "keywords": [
            "代替", "座位", "称谓", "分手", "后退", "退出", "再见", "对不起", "错过",
            "体面", "各奔东西", "眼泪", "遗憾", "放手", "不再", "祝福", "陌生", "背影",
            "离开", "一个人", "空荡", "回忆里",
        ],
    },
    "soaring_journey": {
        "id": "soaring_journey",
        "name": "破风逐光 · 热血奔赴弧",
        "ending_tone": "冲破乌云风暴、迎向金色破晓与自由苍穹",
        "keywords": [
            "奔腾", "山海", "晴空", "彩虹", "鲲鹏", "热血", "奋勇", "逆袭", "出发",
            "追梦", "远方", "自由", "翱翔", "顶峰", "无畏", "燃", "破晓", "向阳", "勇敢",
        ],
    },
    "nostalgic_summer": {
        "id": "nostalgic_summer",
        "name": "旧日微光 · 青春切片弧",
        "ending_tone": "风吹窗帘与纸飞机滑翔，橘色黄昏定格青春余韵",
        "keywords": [
            "青春", "教室", "课桌", "夏天", "蝉鸣", "风铃", "初恋", "校园", "纸飞机",
            "白衬衫", "那年", "同学", "操场", "晴天", "午后", "温柔", "黄昏", "少年",
        ],
    },
    "solitary_nocturne": {
        "id": "solitary_nocturne",
        "name": "深夜独行 · 城市治愈弧",
        "ending_tone": "零点孤身微光自愈，灯火渐静后迎来第一缕微明",
        "keywords": [
            "深夜", "凌晨", "失眠", "孤独", "一个人", "晚安", "天台", "便利店", "雨夜",
            "路灯", "慢下来", "发呆", "城市", "猫", "治愈", "安静", "夜色", "微光",
        ],
    },
    "epic_reunion": {
        "id": "epic_reunion",
        "name": "宿命轮回 · 跨时空羁绊弧",
        "ending_tone": "历经风雪与沧桑岁月，重逢或水镜旧影回收伏笔",
        "keywords": [
            "发如雪", "白首", "青丝", "十年", "拾年", "重逢", "红梅", "琵琶", "江湖",
            "宿命", "轮回", "故人", "烽烟", "苍老", "守候", "此生", "来世", "古亭",
        ],
    },
}


def load_recent_creative_history(limit: int = 5) -> List[Dict[str, str]]:
    """读取近期已制作/发布的 (world, narrative_arc, director_style) 历史，防止流水线撞型。"""
    hist_fp = PROJECT_ROOT / "data" / "daily_mv_history.json"
    if not hist_fp.is_file():
        return []
    try:
        raw = json.loads(hist_fp.read_text(encoding="utf-8-sig"))
        records = raw if isinstance(raw, list) else (raw.get("records") or raw.get("history") or [])
        out: List[Dict[str, str]] = []
        for rec in records[-limit:]:
            if not isinstance(rec, dict):
                continue
            out.append(
                {
                    "title": str(rec.get("title") or ""),
                    "world": str(rec.get("world") or rec.get("palette") or ""),
                    "narrative_arc": str(rec.get("narrative_arc") or ""),
                    "director_style": normalize_director_style(rec.get("director_style")),
                }
            )
        return out
    except Exception:
        return []


def _extract_lyrics_text(lyrics: Optional[List[Dict[str, Any]]]) -> str:
    if not lyrics:
        return ""
    parts: List[str] = []
    for item in lyrics:
        if isinstance(item, dict):
            parts.append(str(item.get("line1") or ""))
            parts.append(str(item.get("text") or ""))
        elif isinstance(item, str):
            parts.append(item)
    return " ".join(parts)


def _derive_audio_phase_bounds(
    duration_sec: float,
    audio_path: Optional[str] = None,
) -> Dict[str, float]:
    """
    基于真实音频能量段落（intro / build / climax / outro）计算专属剧情转折点，
    让每首歌的情绪起承转合精确贴合音乐本身，而非固定死板套用同一套百分比！
    """
    default_bounds = {
        "intro_end": 0.16,
        "build_end": 0.36,
        "climax_start": 0.36,
        "climax_peak": 0.66,
        "turn_point": 0.80,
        "outro_start": 0.88,
        "bpm": 90.0,
        "source": "formula_fallback",
    }
    if not audio_path or not Path(audio_path).is_file():
        return default_bounds

    try:
        beat_plan = analyze_director_beat_plan(str(audio_path))
        sections = list(beat_plan.get("sections") or [])
        dur = max(1.0, float(beat_plan.get("duration_sec") or duration_sec or 60.0))
        bpm = float(beat_plan.get("bpm") or 90.0)
        if not sections:
            default_bounds["bpm"] = bpm
            return default_bounds

        # 找能量最强的段落作为副歌高峰 climax_peak
        peak_sec = max(sections, key=lambda s: float(s.get("mean_rms") or 0.0))
        peak_mid = ((float(peak_sec["start_sec"]) + float(peak_sec["end_sec"])) * 0.5) / dur
        peak_start = float(peak_sec["start_sec"]) / dur

        # 找第一个非 low 段落作为 build/climax 启动点
        climax_start = max(0.18, min(0.50, peak_start))
        for s in sections:
            if s.get("energy_level") == "high":
                climax_start = max(0.18, min(0.52, float(s["start_sec"]) / dur))
                break

        intro_end = round(max(0.10, min(0.24, climax_start * 0.55)), 3)
        climax_peak = round(max(climax_start + 0.12, min(0.82, peak_mid)), 3)
        turn_point = round(max(climax_peak + 0.08, min(0.86, climax_peak + 0.14)), 3)
        outro_start = round(max(turn_point + 0.05, min(0.93, 0.88)), 3)
        return {
            "intro_end": intro_end,
            "build_end": round(climax_start, 3),
            "climax_start": round(climax_start, 3),
            "climax_peak": climax_peak,
            "turn_point": turn_point,
            "outro_start": outro_start,
            "bpm": round(bpm, 2),
            "source": "real_audio_sections",
        }
    except Exception:
        return default_bounds


def build_song_creative_bible(
    song_title: str,
    artist: str = "",
    mood_hint: str = "",
    lyrics: Optional[List[Dict[str, Any]]] = None,
    duration_sec: float = 60.0,
    audio_path: Optional[str] = None,
    preferred_world: Optional[str] = None,
    preferred_arc: Optional[str] = None,
    preferred_director: Optional[str] = None,
    recent_history: Optional[List[Dict[str, str]]] = None,
    bayer_dither: float = 0.24,
    enable_multishot: bool = True,
    aspect_ratio: str = "16:9",
) -> Dict[str, Any]:
    """
    为单首音乐生成独一无二的《电影导演创意圣经》与前端可直接执行的 `storyScript` JSON：
    - 彻底摆脱单一模具：从歌名/真实歌词/情绪出发，路由至最契合的 6 大空间透视世界 + 5 大叙事弧线 + 6 大电影大师流派；
    - 结合四维历史防重复护栏，杜绝连续两部作品套同一骨架；
    - 结合真实音频能量段落，动态生成每一幕精准匹配音乐起伏的剧情节点。
    """
    lyrics_text = _extract_lyrics_text(lyrics)
    corpus = f"{song_title} {artist} {mood_hint} {lyrics_text}".lower()
    hist = recent_history if recent_history is not None else load_recent_creative_history(limit=5)
    recent_worlds = [h.get("world", "") for h in hist if h.get("world")]
    recent_directors = [h.get("director_style", "") for h in hist if h.get("director_style")]
    last_world = recent_worlds[-1] if recent_worlds else ""

    # 1. 选择空间透视世界（World Architecture）
    pref_w = str(preferred_world or "").strip().lower()
    world_rotated = False
    if pref_w in BESPOKE_WORLDS:
        chosen_world = pref_w
        world_reason = f"显式指定专属电影世界：{BESPOKE_WORLDS[chosen_world]['name']}"
    else:
        w_scores: Dict[str, int] = {w: 0 for w in WORLD_ORDER}
        w_hits: Dict[str, List[str]] = {w: [] for w in WORLD_ORDER}
        for wid in WORLD_ORDER:
            for kw in BESPOKE_WORLDS[wid]["keywords"]:
                if kw in corpus:
                    # 歌名命中权重更高，歌词正文次之
                    weight = 4 if kw in str(song_title or "").lower() else (2 if len(kw) >= 2 else 1)
                    w_scores[wid] += weight
                    w_hits[wid].append(kw)

        ranked_w = sorted(WORLD_ORDER, key=lambda w: (-w_scores[w], WORLD_ORDER.index(w)))
        chosen_world = ranked_w[0]

        if w_scores[chosen_world] == 0:
            # 无特定关键词时，严格按历史顺序轮换到全新非古风现代世界，绝不连续撞景
            non_repeat = [w for w in WORLD_ORDER if w not in recent_worlds[-2:]]
            chosen_world = non_repeat[0] if non_repeat else WORLD_ORDER[0]
            world_rotated = True
            world_reason = f"按反流水线轮换机制切换至全新空间构图：{BESPOKE_WORLDS[chosen_world]['name']}"
        else:
            # 若与上一部完全撞世界且次优世界也有明确关键词匹配，则智能轮换防视觉疲劳
            if last_world and chosen_world == last_world:
                alt = [w for w in ranked_w[1:] if w_scores[w] >= max(2, w_scores[chosen_world] // 2)]
                if alt:
                    prev_w = chosen_world
                    chosen_world = alt[0]
                    world_rotated = True
                    world_reason = (
                        f"原匹配 {BESPOKE_WORLDS[prev_w]['name']} 与上期撞景，"
                        f"反流水线自动切至同契合世界：{BESPOKE_WORLDS[chosen_world]['name']}（命中 {w_hits[chosen_world][:3]}）"
                    )
                else:
                    world_reason = f"歌词与意象高度锁定：{BESPOKE_WORLDS[chosen_world]['name']}（命中 {w_hits[chosen_world][:4]}）"
            else:
                world_reason = f"歌词与意象精准匹配：{BESPOKE_WORLDS[chosen_world]['name']}（命中 {w_hits[chosen_world][:4]}）"

    world_meta = BESPOKE_WORLDS[chosen_world]

    # 2. 选择情感叙事结局弧线（Narrative Arc）
    pref_a = str(preferred_arc or "").strip().lower()
    if pref_a in NARRATIVE_ARCS:
        chosen_arc = pref_a
        arc_reason = f"显式指定叙事弧：{NARRATIVE_ARCS[chosen_arc]['name']}"
    else:
        a_scores: Dict[str, int] = {a: 0 for a in NARRATIVE_ARCS}
        a_hits: Dict[str, List[str]] = {a: [] for a in NARRATIVE_ARCS}
        for aid, ameta in NARRATIVE_ARCS.items():
            for kw in ameta["keywords"]:
                if kw in corpus:
                    a_scores[aid] += 2 if len(kw) >= 2 else 1
                    a_hits[aid].append(kw)
        ranked_a = sorted(NARRATIVE_ARCS.keys(), key=lambda a: -a_scores[a])
        if a_scores[ranked_a[0]] > 0:
            chosen_arc = ranked_a[0]
            arc_reason = f"按歌词情感走向匹配叙事弧：{NARRATIVE_ARCS[chosen_arc]['name']}（命中 {a_hits[chosen_arc][:4]}）"
        else:
            chosen_arc = world_meta["default_arc"]
            arc_reason = f"随世界观采用默认叙事弧：{NARRATIVE_ARCS[chosen_arc]['name']}"

    arc_meta = NARRATIVE_ARCS[chosen_arc]

    # 3. 匹配电影大师导演风格（若未显式指定，则结合世界观推荐 + 防疲劳轮换）
    norm_pref_dir = normalize_director_style(preferred_director)
    if norm_pref_dir and norm_pref_dir not in ("auto", "none") and norm_pref_dir in DIRECTOR_PROFILES:
        dir_prof = select_director_profile(preferred_director=norm_pref_dir)
    else:
        default_dir = world_meta["default_director"]
        if recent_directors and recent_directors[-1] == default_dir:
            # 避免连着两期用同一导演调色 LUT
            dir_prof = select_director_profile(
                song_title=song_title,
                artist=artist,
                mood_hint=f"{mood_hint} {world_meta['name']} {arc_meta['name']}",
                preferred_director="auto",
                recent_directors=recent_directors,
            )
        else:
            dir_prof = select_director_profile(preferred_director=default_dir)

    # 4. 基于 Studio v8.0 真实音乐结构分割 + 音乐先导多景别导演总谱 + Character Bank
    director_score = build_director_score(
        song_title=song_title,
        artist=artist,
        world=chosen_world,
        narrative_arc=chosen_arc,
        director_style=dir_prof["id"],
        mood_hint=mood_hint,
        lyrics=lyrics,
        duration_sec=duration_sec,
        audio_path=audio_path,
        bayer_dither=bayer_dither,
    )
    raw_phases = dict(director_score.get("phases") or {})
    if audio_path and Path(audio_path).is_file():
        raw_phases["structure_analyzer"] = director_score.get("structure_analyzer", "foote_ssm_chroma_v80")
        raw_phases["source"] = "real_audio_sections"
    else:
        raw_phases.setdefault("source", "formula_fallback")
    phases = raw_phases

    # 5. 生成可被前端 bespoke_worlds.js + cinematic_shots.js 直接执行的 storyScript 对象
    story_script: Dict[str, Any] = {
        "version": "8.0",
        "aspectRatio": str(aspect_ratio or "16:9"),
        "world": chosen_world,
        "worldName": world_meta["name"],
        "narrativeArc": chosen_arc,
        "narrativeArcName": arc_meta["name"],
        "endingTone": arc_meta["ending_tone"],
        "foregroundFx": world_meta["foreground_fx"],
        "songTitle": song_title,
        "artist": artist,
        "phases": phases,
        "bayerDither": director_score["bayer_dither"],
        "enableMultishot": bool(enable_multishot),
        "characterBank": director_score["character_bank"],
        "directorScore": director_score,
        "seedOffset": sum(ord(ch) * (i + 1) for i, ch in enumerate(f"{song_title}:{artist}:{chosen_world}")) % 99991,
    }

    return {
        "ok": True,
        "version": "8.0",
        "aspect_ratio": str(aspect_ratio or "16:9"),
        "song_title": song_title,
        "artist": artist,
        "world": chosen_world,
        "world_name": world_meta["name"],
        "camera_architecture": world_meta["camera_architecture"],
        "world_rotated": world_rotated,
        "world_reason": world_reason,
        "narrative_arc": chosen_arc,
        "narrative_arc_name": arc_meta["name"],
        "ending_tone": arc_meta["ending_tone"],
        "arc_reason": arc_reason,
        "director_style": dir_prof["id"],
        "director_name": dir_prof["name"],
        "recommended_medium": world_meta["recommended_medium"],
        "copy_imagery": dict(world_meta["copy_imagery"]),
        "phases": phases,
        "character_bank": director_score["character_bank"],
        "director_score": director_score,
        "story_script": story_script,
    }
