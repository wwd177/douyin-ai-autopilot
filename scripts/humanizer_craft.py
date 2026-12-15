#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Douyin Autopilot Studio v6.2 — 真人创作者去 AI 味（Anti-AI-Slop）与留白美学内核 (humanizer_craft.py)

深度借鉴 GitHub 开源项目：
- blader/humanizer & hardikpandya/stop-slop（AI 模式剥离与人声节奏）
- meikis/remove-ai-flavor-writing-skill & evoworkAI/xiaoci-skill（中文社媒去 AI 味密度门限）
- MrGeDiao/shuorenhua（中文自然口语改写）
- smixs/visual-skills（负空间 / 静默帧 / 视觉留白法则）

功能：
1. audit_human_copy：扫描标题、简介、标签与封面字中的工程参数泄露、版本号、营销自夸腔、
   剧透说明书、符号串烧与假互动结尾，输出 0-100 真人度评分与可执行整改建议；
2. craft_human_douyin_copy：按 5 种真实独立创作者语感起草极简克制、有呼吸留白且不剧透的
   抖音标题/简介/自然标签与去营销贴纸封面方案，并自动自检达标；
3. sanitize_cover_text：清洗封面文字中误入的版本号与技术说明。
"""

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from runtime_env import SKILL_HUMAN_CREATOR_MD  # noqa: E402

# ---------------------------------------------------------------------------
# 1. 六大“机器人味”检测规则集（基于 GitHub 多源中文去 AI 味规则沉淀）
# ---------------------------------------------------------------------------
_TECH_JARGON_PATTERNS: List[Tuple[str, str]] = [
    (r"\bv\d+\.\d+(?:\.\d+)?\b", "对外文案/封面暴露内部版本号（真人不会在抖音写 v6.1）"),
    (r"\b\d+(?:\.\d+)?\s*BPM\b", "暴露音频工程参数 BPM"),
    (r"\b\d+-tap\b", "暴露图形学采样核参数（如 13-tap）"),
    (r"\bR[1-9]\s*(?:稳像|防抖|护栏|冲击)?", "暴露内部审片规则代号（如 R4）"),
    (r"(?:WebGL2?|FFmpeg|LUFS|HD-?2D|360[×x]640|1080p|30fps|Three\.js|GLSL|Canvas|Shader|PURE\s*CODE)", "暴露底层渲染技术栈术语"),
    (r"(?:接入.{0,8}技能|技能重制|三频段|稳像护栏|多引擎|着色器|逐帧编译|零实拍素材|纯代码渲染|实时频谱)", "像软件发版日志而非真人创作者说话"),
]

_HYPE_SELF_PRAISE_PATTERNS: List[Tuple[str, str]] = [
    (r"(?:大师级|大师导演版|导演剪辑版|史诗级|天花板|封神|核爆|重磅|燃爆|绝美|震撼全网)", "自吹自擂式营销号形容词，削弱真实感"),
    (r"(?:赋能|闭环|抓手|全栈|一键生成|沉浸式体验|顶级质感|电影级巨制)", "AI/大厂咨询腔空洞拔高词"),
]

_SPOILER_MANUAL_PATTERNS: List[Tuple[str, str]] = [
    (r"(?:60秒\s*8幕|8幕.{0,6}(?:剧情|微电影)|一共\d+幕)", "像产品参数表，破坏观影神秘感"),
    (r"(?:最后\d+秒.{0,12}(?:倒影|彩蛋|反转)|岸上.{0,8}水中.{0,8}倒影|融合.{0,16}(?:变焦|甩镜|子弹时间))", "在简介里提前把技法和结局彩蛋剧透完了，缺乏留白"),
]

_AI_SYNTAX_PATTERNS: List[Tuple[str, str]] = [
    (r"(?:不是.{1,16}而是|不仅.{1,16}更是|与其说.{1,16}不如说)", "典型 AI 二分对仗句式壳"),
    (r"(?:总而言之|综上所述|值得注意的是|值得一提的是|首先.{1,20}其次)", "典型 AI 报告过渡与路标词"),
]

_FAKE_CTA_PATTERNS: List[Tuple[str, str]] = [
    (r"(?:建议戴耳机看到结局|看到最后有惊喜|你觉得呢[？?]?|评论区告诉我|家人们.{0,6}怎么看|点赞收藏不迷路)", "模板化假互动/命令观众腔，真人创作者更克制"),
]

HUMAN_PERSONAS: Dict[str, Dict[str, str]] = {
    "late_night_diary": {
        "id": "late_night_diary",
        "name": "深夜手作碎碎念",
        "desc": "像熬夜磨完一段像素动画后随手发的一句真实感受，轻描淡写留钩子",
    },
    "poetic_restraint": {
        "id": "poetic_restraint",
        "name": "极简克制留白",
        "desc": "短句意象、极少修饰，把想象与情绪空间留给画面和音乐",
    },
    "understated_hook": {
        "id": "understated_hook",
        "name": "轻描淡写留悬念",
        "desc": "绝不剧透彩蛋，只用很轻的一句引出最后让人愣住的瞬间",
    },
    "nostalgic_memo": {
        "id": "nostalgic_memo",
        "name": "老歌私人记忆",
        "desc": "围绕这首歌带来的个人情绪回忆起笔，有温度有共鸣",
    },
    "minimal_silence": {
        "id": "minimal_silence",
        "name": "极致留白单句",
        "desc": "独立电影导演式极简配文，惜字如金",
    },
}

PERSONA_ORDER: Tuple[str, ...] = tuple(HUMAN_PERSONAS.keys())


def _clean_song_name(song_title: str) -> str:
    s = str(song_title or "").strip()
    s = re.sub(r"[《》]", "", s)
    # 去掉类似 " · 拾年" 之后的后缀，保留歌名本体
    base = re.split(r"[·•\-—|/]", s)[0].strip()
    return base or s or "这首歌"


def sanitize_cover_text(cover_title: str = "", cover_subtitle: str = "") -> Tuple[str, str]:
    """清洗封面文字或主题词中的版本号、技术参数与营销自夸词，回归独立电影海报质感。"""
    t = str(cover_title or "").strip()
    sub = str(cover_subtitle or "").strip()

    # 清除副标题中的版本、分辨率、工程词、时长标签与大师腔
    bad_sub_regex = r"(?:v\d+\.\d+|1080p|4k|webgl\d*|bpm|13-tap|\bAI\b|大师|导演剪辑|史诗级|终极|重制|升级|60s|微电影|PURE\s*CODE|HD-?2D|跨时空倒影)"
    if sub and re.search(bad_sub_regex, sub, flags=re.IGNORECASE):
        sub = ""

    t = re.sub(r"\bv\d+(?:\.\d+)*\b", "", t, flags=re.IGNORECASE).strip()
    t = re.sub(r"(?:1080p|4k|webgl\d*|hd-?2d|bpm|13-tap)", "", t, flags=re.IGNORECASE).strip()
    t = re.sub(r"(?:史诗级|大师(?:级|导演)?(?:终极)?(?:震撼|重制|升级)?版?|终极(?:震撼|重制|升级)?版?|重制版|升级版|纯代码)", "", t).strip(" ·-—:：!！?？")
    t = re.sub(r"\s{2,}", " ", t).strip(" ·-—:：!！?？")
    return t, sub


def audit_human_copy(
    title: str,
    caption_body: str = "",
    hashtags: Optional[List[str]] = None,
    cover_title: str = "",
    cover_subtitle: str = "",
) -> Dict[str, Any]:
    """
    对抖音作品的标题、简介、标签与封面字进行“去 AI 味 / 真人感”量化审计（0-100 分）。
    """
    t = str(title or "").strip()
    c = str(caption_body or "").strip()
    ct = str(cover_title or "").strip()
    cs = str(cover_subtitle or "").strip()
    tags = [str(x).strip().lstrip("#") for x in (hashtags or []) if str(x).strip()]

    full_text = " ".join([t, c, ct, cs])
    issues: List[Dict[str, Any]] = []
    penalty = 0

    def _scan(patterns: List[Tuple[str, str]], category: str, weight: int, max_cat_penalty: int) -> None:
        nonlocal penalty
        cat_pen = 0
        for pat, reason in patterns:
            hits = re.findall(pat, full_text, flags=re.IGNORECASE)
            if hits:
                samples = sorted({h if isinstance(h, str) else h[0] for h in hits})[:3]
                ded = min(weight, max(0, max_cat_penalty - cat_pen))
                cat_pen += ded
                penalty += ded
                issues.append(
                    {
                        "category": category,
                        "matched": samples,
                        "deduction": ded,
                        "reason": reason,
                    }
                )

    _scan(_TECH_JARGON_PATTERNS, "tech_jargon_leak", 22, 50)
    _scan(_HYPE_SELF_PRAISE_PATTERNS, "hype_self_praise", 16, 36)
    _scan(_SPOILER_MANUAL_PATTERNS, "spoiler_manual", 18, 32)
    _scan(_AI_SYNTAX_PATTERNS, "ai_syntax_shells", 14, 24)
    _scan(_FAKE_CTA_PATTERNS, "fake_cta", 12, 20)

    # 符号串烧与套娃冒号检查（如 "甩镜×希区柯克变焦×跨时空倒影"）
    cross_cnt = t.count("×") + c.count("×")
    if cross_cnt >= 2:
        ded = 16
        penalty += ded
        issues.append(
            {
                "category": "symbol_spam",
                "matched": ["×" * cross_cnt],
                "deduction": ded,
                "reason": "标题/简介堆砌多个「×」关键词串烧，极易读作机器拼接",
            }
        )

    if len(t) > 22 and ("：" in t or ":" in t):
        ded = 10
        penalty += ded
        issues.append(
            {
                "category": "colon_template",
                "matched": [t[:28]],
                "deduction": ded,
                "reason": "长标题配冒号抖包袱像模板营销号，建议精简为 10–18 字自然短句",
            }
        )

    # 感叹号过密检查
    exclam_cnt = full_text.count("！") + full_text.count("!")
    if exclam_cnt >= 2:
        ded = 8
        penalty += ded
        issues.append(
            {
                "category": "exclamation_spam",
                "matched": [f"{exclam_cnt} 个感叹号"],
                "deduction": ded,
                "reason": "情绪感叹号过多显浮躁，真人独立作品更偏好句号、逗号与留白",
            }
        )

    # 简介过度写满说明文检查（超过 75 字往往像小作文/说明书）
    if len(c) > 75:
        ded = 10
        penalty += ded
        issues.append(
            {
                "category": "verbose_caption",
                "matched": [f"简介 {len(c)} 字"],
                "deduction": ded,
                "reason": "简介偏长像功能说明书，建议精简为 1–2 句有呼吸感的短碎碎念（≤45 字最佳）",
            }
        )

    # 封面副标题含版本号/营销标签检查
    if cs and re.search(r"(?:v\d+\.\d+|大师|导演|60s|微电影|PURE\s*CODE)", cs, flags=re.IGNORECASE):
        ded = 14
        penalty += ded
        issues.append(
            {
                "category": "robotic_cover_badge",
                "matched": [cs],
                "deduction": ded,
                "reason": "封面副标题含版本号或机器宣传标签，建议留空副标题或改用纯净原画封面",
            }
        )

    # 标签带有明显机器功能词检查
    robot_tags = [tg for tg in tags if tg in {"电影运镜", "代码艺术", "数字艺术", "AI动画", "AIGC"}]
    if len(robot_tags) >= 2:
        ded = 6
        penalty += ded
        issues.append(
            {
                "category": "robotic_tags",
                "matched": robot_tags,
                "deduction": ded,
                "reason": "话题偏机器术语堆砌，建议缩减为 3–4 个自然音乐/画面标签",
            }
        )

    score = max(0, min(100, 100 - penalty))
    if score >= 85:
        verdict = "HUMAN"
    elif score >= 60:
        verdict = "SLIGHT_AI"
    else:
        verdict = "ROBOTIC"

    clean_ct, clean_cs = sanitize_cover_text(ct, cs)
    return {
        "ok": True,
        "human_score": score,
        "verdict": verdict,
        "is_human_like": score >= 85,
        "issue_count": len(issues),
        "issues": issues,
        "cover_suggestion": {
            "recommended_style": "none" if not clean_ct else "cinema",
            "cover_title": clean_ct,
            "cover_subtitle": clean_cs,
        },
        "summary": (
            f"真人感评分 {score}/100 ({verdict}) | "
            + ("口语克制、无机器黑话，可直接发布" if score >= 85 else f"检出 {len(issues)} 处机器味/剧透问题，建议去 AI 味重写")
        ),
    }


def craft_human_douyin_copy(
    song_title: str,
    artist: str = "",
    mood_hint: str = "",
    theme: str = "snow_pavilion",
    persona: str = "auto",
    seed: Optional[int] = None,
    include_vibecoding_tag: bool = True,
    code_craft_hook: bool = False,
) -> Dict[str, Any]:
    """
    像真实独立动画/像素创作者一样起草极简、克制、不剧透、带呼吸留白的抖音标题、简介、话题与封面方案。
    """
    song = _clean_song_name(song_title)
    singer = str(artist or "").strip()
    th = str(theme or "snow_pavilion").strip().lower()
    text_sig = f"{song}|{singer}|{th}|{mood_hint}|{seed if seed is not None else ''}"
    h_int = int(hashlib.sha256(text_sig.encode("utf-8")).hexdigest()[:8], 16)

    chosen_persona = str(persona or "auto").strip().lower()
    if chosen_persona not in HUMAN_PERSONAS:
        chosen_persona = PERSONA_ORDER[h_int % len(PERSONA_ORDER)]

    # 按 6 大空间世界 + 2 大经典主题区分真实画面细节，绝不复用同一句式、绝不剧透彩蛋
    if th == "subway_empty_seat":
        bank: Dict[str, List[Tuple[str, str]]] = {
            "late_night_diary": [
                (f"坐末班地铁听《{song}》，顺手画了排空座位", "车门合上那两秒调了好几遍，旁边的位子还是留空着吧。"),
                (f"把《{song}》画进了深夜晃动的地铁车厢", "窗外霓虹掠过去的时候，玻璃上好像晃了一下旧影子。"),
            ],
            "poetic_restraint": [
                (f"下一站之后，旁边的位置就空了", f"耳机里循环着《{song}》，车厢灯亮得有点安静。"),
                (f"地铁穿过隧道的时候，再听一遍《{song}》", "有些体面的告别，本来就只有报站声。"),
            ],
            "understated_hook": [
                (f"画到车窗倒影那一帧，自己先停手了", f"本来只想给《{song}》画段末班车，后半段记得留意玻璃窗。"),
            ],
            "nostalgic_memo": [
                (f"总觉得《{song}》就该在深夜末班车上听", "听了很多遍，终于把那个靠窗空座位画出来了。"),
            ],
            "minimal_silence": [
                (f"{song} · 末班空座", "留一分钟安静给下班路上。"),
            ],
        }
        scene_tag = "深夜地铁"
    elif th == "seaside_highway_ride":
        bank = {
            "late_night_diary": [
                (f"听着《{song}》，画了段冲向海边的公路骑行", "冲出乌云见光那一瞬调了挺久，风吹起来真舒服。"),
                (f"把《{song}》画成了海岸公路上的破晓日出", "围巾和海鸥一起飞起来的时候，感觉整个人都轻了。"),
            ],
            "poetic_restraint": [
                (f"迎着风骑过这段公路，乌云就散了", f"这首《{song}》，越听越像一场奔向日出的出发。"),
                (f"天亮之前，把路骑向海边", f"配着《{song}》，愿你今天也有好风。"),
            ],
            "understated_hook": [
                (f"画到海面破晓那一刻，突然很想出门吹风", f"选了《{song}》最舒展的一段，慢慢看云散开吧。"),
            ],
            "nostalgic_memo": [
                (f"每次低落时听《{song}》，都想去海边公路跑一圈", "把心里的那段迎风日出，一帧帧画成了像素长卷。"),
            ],
            "minimal_silence": [
                (f"{song} · 海风破晓", "往前骑，前面有光。"),
            ],
        }
        scene_tag = "海边日出"
    elif th == "classroom_summer_window":
        bank = {
            "late_night_diary": [
                (f"听《{song}》，画了个风吹白窗帘的午后课桌", "纸飞机飞出窗外那几秒磨了好久，还是喜欢夏天的斜阳。"),
                (f"把《{song}》塞进了靠窗最后一排的黄昏里", "磁带转着，窗外云慢慢变橘色，挺像那年放学前。"),
            ],
            "poetic_restraint": [
                (f"白窗帘吹起来的时候，夏天好像没走远", f"耳机里放着《{song}》，课桌上的阳光刚好斜过来。"),
                (f"一只纸飞机，飞过了那年盛夏的窗台", f"给老歌《{song}》留一分钟午后光影。"),
            ],
            "understated_hook": [
                (f"做到黄昏照进教室那一帧，突然很想念同桌", f"给《{song}》画了段靠窗的午后，后半段云霞慢慢亮起来了。"),
            ],
            "nostalgic_memo": [
                (f"一听见《{song}》，就想起下课前吹风的窗边", "课桌、随身听和风铃，把记忆里的夏天画了一分钟。"),
            ],
            "minimal_silence": [
                (f"{song} · 靠窗午后", "风吹过白窗帘的时候。"),
            ],
        }
        scene_tag = "夏日青春"
    elif th == "rooftop_city_dawn":
        bank = {
            "late_night_diary": [
                (f"失眠听《{song}》，顺手画了个凌晨楼顶天台", "看着脚下车流慢慢变少，天边泛白那一刻其实挺治愈的。"),
                (f"把《{song}》画在了吹风的深夜天台栏杆边", "手里的热咖啡冒着一点白气，流星刚好划过楼顶。"),
            ],
            "poetic_restraint": [
                (f"城市灯火慢慢静下来，天就快亮了", f"吹着风听完这首《{song}》，今天也辛苦了。"),
                (f"铁丝网外万家灯火，风里只有这首歌", f"把《{song}》留给还没睡的凌晨。"),
            ],
            "understated_hook": [
                (f"画到天边透出一点鱼肚白，自己先松了口气", f"配着《{song}》在天台发了一分钟呆，后面有颗流星。"),
            ],
            "nostalgic_memo": [
                (f"总有一段路，是听着《{song}》自己走完的", "给每个独自吹过晚风的夜晚，留一盏亮着的天台灯。"),
            ],
            "minimal_silence": [
                (f"{song} · 凌晨天台", "晚风吹完，天就亮了。"),
            ],
        }
        scene_tag = "深夜天台"
    elif th == "midnight_convenience_rain":
        bank = {
            "late_night_diary": [
                (f"雨夜听《{song}》，画了间零点亮灯的便利店", "屋檐下蹲着躲雨的小橘猫画得最开心，还会偷偷眨眼。"),
                (f"把《{song}》画进了下雨的街角斑马线", "橱窗暖灯映在湿沥青上，红灯跳绿那一秒挺安静。"),
            ],
            "poetic_restraint": [
                (f"零点便利店还亮着灯，屋檐下有只躲雨的猫", f"撑伞听完这首《{song}》，雨好像没那么冷了。"),
                (f"红灯转绿的那几秒，有人刚好错身而过", f"街角下雨的时候，最适合放《{song}》。"),
            ],
            "understated_hook": [
                (f"画完屋檐下那只甩尾巴的橘猫，舍不得关屏幕", f"给《{song}》做了段雨夜街角，看到斑马线亮绿灯那段挺有感觉。"),
            ],
            "nostalgic_memo": [
                (f"下雨的深夜路过便利店，脑子里响起《{song}》", "一半是暖黄橱窗，一半是蓝色的雨，留给今晚的归途。"),
            ],
            "minimal_silence": [
                (f"{song} · 零点雨巷", "躲会儿雨再走吧。"),
            ],
        }
        scene_tag = "雨夜街头"
    elif th == "rain_station":
        bank: Dict[str, List[Tuple[str, str]]] = {
            "late_night_diary": [
                (f"下雨天听《{song}》，顺手画了个车站", "画完雨丝落下来那几秒，突然觉得这首歌挺安静的。"),
                (f"凌晨画完这段雨夜车站，配《{song}》刚好", "车灯过去那一瞬调了好几遍，留个晚安给今晚。"),
            ],
            "poetic_restraint": [
                (f"末班车没来，雨先下了", f"耳机里循环着《{song}》，站台空了很久。"),
                (f"雨停之前，再听一遍《{song}》", "有些告别本来就没什么声音。"),
            ],
            "understated_hook": [
                (f"做到雨停那一帧，自己先停手了", f"本来只想随便配一段《{song}》，画着画着舍不得切掉空镜。"),
            ],
            "nostalgic_memo": [
                (f"总觉得《{song}》最适合下着雨的晚班车", "听了很多年，今天终于把心里的画面画出来了一点。"),
            ],
            "minimal_silence": [
                (f"{song} · 雨夜站台", "下班路上顺手留的一分钟安静。"),
            ],
        }
        scene_tag = "像素画"
    elif th == "sunset_seaside":
        bank = {
            "late_night_diary": [
                (f"把《{song}》画成了夏天的橘子海", "天色暗下来那段改了挺久，还是喜欢安静一点的节奏。"),
            ],
            "poetic_restraint": [
                (f"灯塔亮起来的时候，海风刚好经过", f"这首《{song}》，听起来一直都有傍晚的温度。"),
            ],
            "understated_hook": [
                (f"画完这片海，突然很想去看一次日落", f"挑了《{song}》最轻的一段，剩下的留给风声吧。"),
            ],
            "nostalgic_memo": [
                (f"听见《{song}》，就想起那年傍晚的海边", "慢慢磨了一分钟像素画，留给同样喜欢这首歌的人。"),
            ],
            "minimal_silence": [
                (f"{song} · 橘子海", "愿今晚也有海风。"),
            ],
        }
        scene_tag = "像素风"
    else:
        # snow_pavilion 雪夜红梅古亭（以《发如雪》为代表的东方留白意象）
        bank = {
            "late_night_diary": [
                (f"熬到凌晨，把《{song}》画进了雪夜里", "画到桥上那段停了很久，别的先不说了，慢慢看水面吧。"),
                (f"慢慢磨了六十秒，把《{song}》画成一场雪", "没加太多花哨东西，后半段记得留意一下湖面。"),
            ],
            "poetic_restraint": [
                (f"雪下了十年，水里还是那年的人", f"总觉得《{song}》，就该配一场下不完的红梅雪。"),
                (f"有些约定，落完十场雪才算说完", f"给老歌《{song}》留了一分钟安静。"),
            ],
            "understated_hook": [
                (f"画完最后十秒，自己盯着屏幕愣了会儿", f"本来只是想给《{song}》做个像素雪夜，画到结局突然舍不得加快。"),
                (f"看到水面的时候，这首歌才算真正听懂", f"慢慢听完这首《{song}》吧，中间留了点空白。"),
            ],
            "nostalgic_memo": [
                (f"听了很多年的《{song}》，终于画出来了", "小时候听只觉得旋律好听，现在才懂里面那股漫长的安静。"),
            ],
            "minimal_silence": [
                (f"{song} · 雪夜拾年", "留一分钟安静给今晚。"),
            ],
        }
        scene_tag = "像素动画"

    candidates = bank.get(chosen_persona) or bank["poetic_restraint"]
    title, caption = candidates[h_int % len(candidates)]
    if code_craft_hook:
        # 抖音 50万~63万赞拉片实证：用克制大白话点明“非视频生成模型、每一帧都是代码画出来的”反差钩子，
        # 不暴露任何内部版本号与工程黑话，同时最大化自然转发率（总字数仍严控 <= 68 字）。
        hook_variants = (
            "没有用视频生成模型，每一帧都是写代码画出来的。",
            "不是视频模型生成的，所有画面都是一行行代码画出来的。",
        )
        hook_line = hook_variants[h_int % len(hook_variants)]
        if len(caption) + len(hook_line) <= 70:
            caption = f"{caption}{hook_line}"
        else:
            caption = hook_line

    # 3~4 个自然克制标签，绝不堆砌广告/技术词
    tags: List[str] = []
    if song and song != "这首歌":
        tags.append(song)
    if singer and singer not in tags:
        tags.append(singer)
    if scene_tag not in tags:
        tags.append(scene_tag)
    if include_vibecoding_tag and "vibecoding" not in tags:
        tags.append("vibecoding")
    tags = tags[:4]

    # 封面首选纯净无字电影原画（none），或无副标题的极简双字诗意片名
    cover_style = "none"
    cover_title = song
    cover_subtitle = ""

    audit = audit_human_copy(
        title=title,
        caption_body=caption,
        hashtags=tags,
        cover_title="",
        cover_subtitle="",
    )
    return {
        "ok": True,
        "persona": chosen_persona,
        "persona_name": HUMAN_PERSONAS[chosen_persona]["name"],
        "title": title,
        "caption_body": caption,
        "hashtags": tags,
        "cover_style": cover_style,
        "cover_title": cover_title,
        "cover_subtitle": cover_subtitle,
        "audit": audit,
    }


def _cli() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Studio v6.2 真人创作者去 AI 味审计与拟人文案工具")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_aud = sub.add_parser("audit", help="审计已有文案的真人度与机器味问题")
    p_aud.add_argument("--title", required=True)
    p_aud.add_argument("--caption", default="")
    p_aud.add_argument("--tags", default="")
    p_aud.add_argument("--cover-title", default="")
    p_aud.add_argument("--cover-subtitle", default="")

    p_cr = sub.add_parser("craft", help="生成真人创作者口语风格抖音标题、简介与极简封面方案")
    p_cr.add_argument("--song-title", required=True)
    p_cr.add_argument("--artist", default="")
    p_cr.add_argument("--mood-hint", default="")
    p_cr.add_argument("--theme", default="snow_pavilion")
    p_cr.add_argument("--persona", default="auto", choices=["auto", *PERSONA_ORDER])
    p_cr.add_argument("--seed", type=int, default=None)

    args = parser.parse_args()
    if args.cmd == "audit":
        tags = [x.strip().lstrip("#") for x in re.split(r"[\s,，#]+", args.tags) if x.strip()]
        res = audit_human_copy(
            title=args.title,
            caption_body=args.caption,
            hashtags=tags,
            cover_title=args.cover_title,
            cover_subtitle=args.cover_subtitle,
        )
    else:
        res = craft_human_douyin_copy(
            song_title=args.song_title,
            artist=args.artist,
            mood_hint=args.mood_hint,
            theme=args.theme,
            persona=args.persona,
            seed=args.seed,
        )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(_cli())
