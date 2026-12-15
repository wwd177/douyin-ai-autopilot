#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
真实播放数据复盘与创作实验闭环模块 (analytics_feedback.py)

解决“只管单向日更发片、忽略真实播放/跳出/完播数据”的开环盲区：
1. 接收线上创作者中心抓取的作品真实数据（play / like / comment / share / collect / finish_rate / bounce_2s_rate），
   幂等持久化到 data/works_metrics_history.json 并保留多日追踪快照；
2. 过滤未曝光或审核中作品，基于真实数据阈值生成冷峻诊断与可直接喂给渲染引擎的
   `next_experiment` 策略（开场 0s 强钩子、25s vs 60s 时长 A/B 实验、跨平台分发建议）。
"""

import datetime
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEFAULT_METRICS_PATH = PROJECT_ROOT / "data" / "works_metrics_history.json"


def parse_metric_int(val: Any) -> Optional[int]:
    """将抖音后台指标值（如 '-', '168', '1.2w', '1,230'）解析为整数，缺失返回 None。"""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return int(round(val))
    s = str(val).strip().lower().replace(",", "")
    if not s or s in ("-", "--", "null", "none", "n/a"):
        return None
    m = re.match(r"^([0-9]+(?:\.[0-9]+)?)\s*(w|万|k)?$", s)
    if not m:
        return None
    num = float(m.group(1))
    unit = m.group(2) or ""
    if unit in ("w", "万"):
        num *= 10000.0
    elif unit == "k":
        num *= 1000.0
    return int(round(num))


def parse_metric_pct(val: Any) -> Optional[float]:
    """将百分比字符串（如 '60.49%', '7.69%', '0%', '-'）解析为 0~100 浮点，缺失返回 None。"""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return round(float(val), 2)
    s = str(val).strip().replace("%", "").replace(",", "")
    if not s or s in ("-", "--", "null", "none", "n/a"):
        return None
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def _normalize_publish_time(publish_time: str) -> str:
    """将常见中文/ISO 发布时间归一化为精确到分钟的 YYYY-MM-DD HH:MM，消除格式差异。"""
    s = str(publish_time or "").strip()
    if not s:
        return ""
    m = re.search(r"(\d{4})\D+(\d{1,2})\D+(\d{1,2})\D+(\d{1,2}):(\d{1,2})", s)
    if m:
        y, mo, d, hh, mm = (int(g) for g in m.groups())
        return f"{y:04d}-{mo:02d}-{d:02d} {hh:02d}:{mm:02d}"
    return s


def _normalize_title_core(title: str) -> str:
    """提取标题核心前缀（去 #标签、去标点空白、取前 10 字），根治审核中/已发布同作品重复记账。"""
    head = str(title or "").split("#", 1)[0].strip()
    core = re.sub(r"[\s·•\-—_:：,，。!！?？《》\"'“”‘’()（）\[\]【】]+", "", head).lower()
    return core[:10] if core else str(title or "").strip()[:10].lower()


def _work_fingerprint(title: str, publish_time: str) -> str:
    # 归一化发布分钟 + 核心标题前 10 字符生成稳定去重键（同一作品审核中 vs 已发布拼接正文命中同一键）
    key = f"{_normalize_publish_time(publish_time)}|{_normalize_title_core(title)}"
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def _extract_tags_from_title(title: str) -> List[str]:
    return re.findall(r"#([^\s#]{1,24})", str(title or ""))


def load_metrics_history(history_path: Path = DEFAULT_METRICS_PATH) -> Dict[str, Any]:
    fp = Path(history_path)
    if not fp.is_file():
        return {"updated_at": "", "works": []}
    try:
        data = json.loads(fp.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict) and isinstance(data.get("works"), list):
            return data
    except Exception:
        pass
    return {"updated_at": "", "works": []}


def save_metrics_history(data: Dict[str, Any], history_path: Path = DEFAULT_METRICS_PATH) -> Path:
    fp = Path(history_path)
    fp.parent.mkdir(parents=True, exist_ok=True)
    tmp = fp.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(fp)
    return fp


def normalize_work_metrics(raw_metrics: Dict[str, Any]) -> Dict[str, Any]:
    m = raw_metrics or {}
    return {
        "play": parse_metric_int(m.get("play")),
        "like": parse_metric_int(m.get("like")),
        "comment": parse_metric_int(m.get("comment")),
        "share": parse_metric_int(m.get("share")),
        "collect": parse_metric_int(m.get("collect")),
        "followers": parse_metric_int(m.get("followers")),
        "finish_rate_pct": parse_metric_pct(m.get("finish_rate") if "finish_rate" in m else m.get("finish_rate_pct")),
        "bounce_2s_rate_pct": parse_metric_pct(m.get("bounce_2s_rate") if "bounce_2s_rate" in m else m.get("bounce_2s_rate_pct")),
    }


def _merge_work_records(existing: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
    """合并同一作品的重复记录，优先保留有真实播放数据的已发布状态并去重时间序列快照。"""
    ex_play = (existing.get("latest_metrics") or {}).get("play")
    in_play = (incoming.get("latest_metrics") or {}).get("play")
    ex_score = (10 if ex_play is not None else 0) + (2 if existing.get("review_state") == "已发布" else 0)
    in_score = (10 if in_play is not None else 0) + (2 if incoming.get("review_state") == "已发布" else 0)
    primary, secondary = (incoming, existing) if in_score >= ex_score else (existing, incoming)
    merged = dict(primary)
    if not merged.get("duration_sec") and secondary.get("duration_sec"):
        merged["duration_sec"] = secondary.get("duration_sec")
    if not merged.get("aspect_ratio") and secondary.get("aspect_ratio"):
        merged["aspect_ratio"] = secondary.get("aspect_ratio")
    if not merged.get("tags") and secondary.get("tags"):
        merged["tags"] = secondary.get("tags")
    snap_by_ts: Dict[str, Dict[str, Any]] = {}
    for sn in list(secondary.get("snapshots") or []) + list(primary.get("snapshots") or []):
        if isinstance(sn, dict) and sn.get("observed_at"):
            ts_k = str(sn["observed_at"])
            prev_sn = snap_by_ts.get(ts_k)
            if prev_sn is None or (sn.get("play") is not None and prev_sn.get("play") is None):
                snap_by_ts[ts_k] = sn
    merged["snapshots"] = [snap_by_ts[k] for k in sorted(snap_by_ts.keys())][-30:]
    return merged


def ingest_creator_works(
    works: List[Dict[str, Any]],
    history_path: Path = DEFAULT_METRICS_PATH,
    observed_at: Optional[str] = None,
    platform: str = "douyin",
) -> Dict[str, Any]:
    """
    将创作者后台抓取的作品列表幂等合并写入历史台账，自动折叠历史重复记录并保留时间序列快照。
    """
    now_str = observed_at or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    store = load_metrics_history(history_path)
    by_id: Dict[str, Dict[str, Any]] = {}
    for item in store.get("works", []):
        if not isinstance(item, dict) or not item.get("title"):
            continue
        norm_wid = _work_fingerprint(str(item.get("title") or ""), str(item.get("publish_time") or ""))
        rec_copy = dict(item)
        rec_copy["work_id"] = norm_wid
        if norm_wid in by_id:
            by_id[norm_wid] = _merge_work_records(by_id[norm_wid], rec_copy)
        else:
            by_id[norm_wid] = rec_copy

    added = 0
    updated = 0
    for w in works or []:
        if not isinstance(w, dict):
            continue
        title = str(w.get("title") or "").strip()
        pub_time = str(w.get("publish_time") or "").strip()
        if not title:
            continue
        wid = str(w.get("work_id") or _work_fingerprint(title, pub_time))
        norm_m = normalize_work_metrics(w.get("metrics") or w)
        is_private = bool(w.get("is_private")) or ("仅自己" in str(w.get("visibility") or "")) or ("私密" in str(w.get("visibility") or ""))
        visibility = str(w.get("visibility") or ("仅自己可见" if is_private else "公开"))
        review_state = str(w.get("review_state") or "已发布")

        snap = {"observed_at": now_str, **norm_m}
        if wid not in by_id:
            by_id[wid] = {
                "work_id": wid,
                "platform": platform,
                "title": title,
                "publish_time": pub_time,
                "visibility": visibility,
                "is_private": is_private,
                "review_state": review_state,
                "duration_sec": w.get("duration_sec"),
                "aspect_ratio": w.get("aspect_ratio") or "",
                "tags": _extract_tags_from_title(title),
                "latest_metrics": norm_m,
                "snapshots": [snap],
            }
            added += 1
        else:
            rec = by_id[wid]
            if len(title) >= len(str(rec.get("title") or "")):
                rec["title"] = title
            rec["visibility"] = visibility
            rec["is_private"] = is_private
            rec["review_state"] = review_state
            # 若新抓到的数据为 None（如仍审核中）而旧记录已有真实播放，避免空数据覆盖有效数据
            if norm_m.get("play") is not None or (rec.get("latest_metrics") or {}).get("play") is None:
                rec["latest_metrics"] = norm_m
            if w.get("duration_sec"):
                rec["duration_sec"] = w.get("duration_sec")
            if w.get("aspect_ratio"):
                rec["aspect_ratio"] = w.get("aspect_ratio")
            snaps = list(rec.get("snapshots") or [])
            if snaps and snaps[-1].get("observed_at") == now_str:
                snaps[-1] = snap
            else:
                snaps.append(snap)
            rec["snapshots"] = snaps[-30:]
            updated += 1

    # 按规范化发布时间倒序排列
    ordered = sorted(
        by_id.values(),
        key=lambda x: _normalize_publish_time(str(x.get("publish_time") or "")),
        reverse=True,
    )
    store = {"updated_at": now_str, "works": ordered}
    save_metrics_history(store, history_path)
    report = analyze_works_feedback(ordered)
    return {
        "ok": True,
        "history_path": str(Path(history_path).resolve()),
        "added": added,
        "updated": updated,
        "total_works": len(ordered),
        "report": report,
    }


def analyze_works_feedback(
    works: List[Dict[str, Any]],
    recent_limit: int = 7,
) -> Dict[str, Any]:
    """
    基于真实曝光公开作品的播放、2s 跳出率、完播率与赞播比，输出客观复盘诊断与下期可执行创作实验参数。
    """
    public_works = [w for w in (works or []) if isinstance(w, dict) and not w.get("is_private")]
    evaluated: List[Dict[str, Any]] = []
    pending: List[Dict[str, Any]] = []

    for w in public_works:
        m = w.get("latest_metrics") or normalize_work_metrics(w.get("metrics") or w)
        play = m.get("play")
        if play is not None and play > 0:
            evaluated.append({"work": w, "metrics": m})
        else:
            pending.append({"title": w.get("title", "")[:32], "publish_time": w.get("publish_time", ""), "review_state": w.get("review_state", "")})

    recent = evaluated[:max(1, int(recent_limit))]
    if not recent:
        return {
            "ok": True,
            "status": "cold_start",
            "evaluated_count": 0,
            "pending_count": len(pending),
            "pending_works": pending[:5],
            "kpis": {},
            "diagnostics": [
                "当前尚无已产生有效播放的公开作品数据，进入冷启动对照阶段：建议首轮先用 30s 强钩子版本试水，并在 24 小时后复盘 2s 跳出率与完播率。"
            ],
            "next_experiment": {
                "experiment_id": "cold_start_30s_instant_hook",
                "recommended_duration_sec": 30.0,
                "aspect_ratio": "16:9",
                "hook_strategy": "instant_0s_action_hook",
                "title_delay_sec": 0.0,
                "enable_ab_short_test": True,
                "multi_platform_priority": ["bilibili", "douyin", "xiaohongshu"],
            },
        }

    plays = [x["metrics"]["play"] for x in recent if x["metrics"].get("play") is not None]
    likes = [x["metrics"].get("like") or 0 for x in recent]
    collects = [x["metrics"].get("collect") or 0 for x in recent]
    comments = [x["metrics"].get("comment") or 0 for x in recent]
    shares = [x["metrics"].get("share") or 0 for x in recent]
    bounces = [x["metrics"]["bounce_2s_rate_pct"] for x in recent if x["metrics"].get("bounce_2s_rate_pct") is not None]
    finishes = [x["metrics"]["finish_rate_pct"] for x in recent if x["metrics"].get("finish_rate_pct") is not None]

    avg_play = round(sum(plays) / len(plays), 1)
    max_play = max(plays)
    total_play = sum(plays)
    total_like = sum(likes)
    total_collect = sum(collects)
    total_comment = sum(comments)
    total_share = sum(shares)
    like_rate_pct = round((total_like / max(1, total_play)) * 100.0, 2)
    engagement_rate_pct = round(
        ((total_like + total_collect * 2 + total_comment * 2 + total_share * 3) / max(1, total_play)) * 100.0,
        2,
    )
    avg_bounce = round(sum(bounces) / len(bounces), 2) if bounces else None
    latest_bounce = bounces[0] if bounces else None
    avg_finish = round(sum(finishes) / len(finishes), 2) if finishes else None
    latest_finish = finishes[0] if finishes else None

    # 识别 16:9 中长全曲高互动胜出信号（抖音 90s+/3min+ 中长视频进入独立统计池，
    # 往往以赞播比 >= 5%、收藏/分享驱动推流，而不适用短视频完播率门槛）
    long_form_winners: List[Dict[str, Any]] = []
    for x in recent:
        w = x["work"]
        m = x["metrics"]
        p_cnt = int(m.get("play") or 0)
        l_cnt = int(m.get("like") or 0)
        c_cnt = int(m.get("collect") or 0)
        cm_cnt = int(m.get("comment") or 0)
        sh_cnt = int(m.get("share") or 0)
        w_dur = float(w.get("duration_sec") or 0.0)
        is_long_form = w_dur >= 90.0 or (
            m.get("finish_rate_pct") is None
            and m.get("bounce_2s_rate_pct") is None
            and (c_cnt > 0 or sh_cnt > 0)
        )
        w_like_rate = (l_cnt / max(1, p_cnt)) * 100.0
        w_eng_rate = ((l_cnt + c_cnt * 2 + cm_cnt * 2 + sh_cnt * 3) / max(1, p_cnt)) * 100.0
        if is_long_form and p_cnt >= 100 and (w_like_rate >= 5.0 or w_eng_rate >= 8.0):
            long_form_winners.append(
                {
                    "title": str(w.get("title") or "")[:36],
                    "play": p_cnt,
                    "like": l_cnt,
                    "collect": c_cnt,
                    "comment": cm_cnt,
                    "share": sh_cnt,
                    "like_rate_pct": round(w_like_rate, 2),
                    "engagement_rate_pct": round(w_eng_rate, 2),
                    "duration_sec": w_dur or None,
                }
            )

    kpis = {
        "evaluated_count": len(recent),
        "avg_play": avg_play,
        "max_play": max_play,
        "total_like": total_like,
        "total_collect": total_collect,
        "total_comment": total_comment,
        "total_share": total_share,
        "like_rate_pct": like_rate_pct,
        "engagement_rate_pct": engagement_rate_pct,
        "avg_bounce_2s_pct": avg_bounce,
        "latest_bounce_2s_pct": latest_bounce,
        "avg_finish_rate_pct": avg_finish,
        "latest_finish_rate_pct": latest_finish,
        "long_form_winner_count": len(long_form_winners),
    }

    diagnostics: List[str] = []
    hook_strategy = "standard_cinematic"
    title_delay_sec = 0.8
    recommended_duration_sec = 45.0
    experiment_id = "baseline_16x9_story"
    enable_ab_short_test = False
    winner_signal = False

    # 1. 前 2 秒跳出率诊断（抖音核心生杀线：>45% 为高危流失）
    if (avg_bounce is not None and avg_bounce > 45.0) or (latest_bounce is not None and latest_bounce > 45.0):
        hook_strategy = "instant_0s_action_hook"
        title_delay_sec = 0.0
        diagnostics.append(
            f"前 2 秒跳出率偏高（均值 {avg_bounce}% / 最新 {latest_bounce}% > 45% 警戒线）："
            "必须砍掉 1.5s 慢热空镜，从第 0.0s 直接切入副歌高潮人声与最强人物特写动作。"
        )
    elif avg_bounce is not None and avg_bounce > 35.0:
        hook_strategy = "instant_0s_action_hook"
        title_delay_sec = 0.2
        diagnostics.append(
            f"前 2 秒跳出率中等偏高（均值 {avg_bounce}% / 最新 {latest_bounce}%）："
            "开场仍需强化首帧构图冲击与动作变化，尽量压至 30% 以下。"
        )
    elif avg_bounce is not None:
        diagnostics.append(f"前 2 秒留存表现健康（跳出率均值 {avg_bounce}% <= 35%），可延续当前开场强视觉钩子。")

    # 2. 区分 16:9 中长全曲高互动范式 vs 短视频完播率 A/B 实验策略
    if long_form_winners:
        top_lf = long_form_winners[0]
        recommended_duration_sec = 180.0
        experiment_id = "full_song_16x9_seamless_hook"
        hook_strategy = "instant_0s_montage_hook"
        title_delay_sec = 0.0
        enable_ab_short_test = False
        winner_signal = True
        diagnostics.append(
            f"16:9 全曲中长视频跑出高互动验证（《{top_lf['title']}》：{top_lf['play']} 播放 / "
            f"{top_lf['like']} 赞({top_lf['like_rate_pct']}%) / {top_lf['collect']} 藏 / "
            f"{top_lf['share']} 分享，综合互动率 {top_lf['engagement_rate_pct']}%）："
            "继续深耕「原生 16:9 全曲完整表达 + 0.0s 高能蒙太奇开局 + 物理无缝转场」，无需降级回短切片。"
        )
    elif avg_finish is not None and avg_finish < 15.0:
        recommended_duration_sec = 25.0
        enable_ab_short_test = True
        experiment_id = "ab_short_25s_instant_hook"
        diagnostics.append(
            f"完播率显著偏低（均值 {avg_finish}% / 最新 {latest_finish}% < 15%）："
            "停止无脑输出 60s 长片，下一期优先执行 25s 高密副歌高潮切片 A/B 实验，先打通完播推流池。"
        )
    elif latest_finish is not None and latest_finish >= 25.0 and (latest_bounce is None or latest_bounce <= 35.0):
        recommended_duration_sec = 38.0
        experiment_id = "scale_winner_38s_16x9"
        winner_signal = True
        diagnostics.append(
            f"最新作品已跑出正向留存（完播率 {latest_finish}%，跳出率 {latest_bounce}%）："
            "可适度扩展至 38s 完整故事弧线并复用当前高能分镜节奏。"
        )
    else:
        recommended_duration_sec = 32.0
        experiment_id = "compact_32s_high_density"
        diagnostics.append(
            f"当前完播率处于过渡区间（均值 {avg_finish}%），建议控时在 32s 内并保持每 2.5s 一次机位或动作切换。"
        )

    # 3. 流量池与 16:9 跨平台解耦提醒
    if avg_play < 200:
        diagnostics.append(
            f"近期平均播放量仅 {avg_play}（处于冷启动基础流量池）："
            "16:9 横屏天然契合 B 站与视频号，建议同步导出多平台交付包一鱼多吃，避免单押抖音网页端单一推荐池。"
        )

    status = "winner" if winner_signal else ("needs_hook_and_duration_fix" if enable_ab_short_test else "iterating")
    return {
        "ok": True,
        "status": status,
        "evaluated_count": len(recent),
        "pending_count": len(pending),
        "pending_works": pending[:5],
        "kpis": kpis,
        "long_form_insights": long_form_winners,
        "diagnostics": diagnostics,
        "next_experiment": {
            "experiment_id": experiment_id,
            "recommended_duration_sec": recommended_duration_sec,
            "aspect_ratio": "16:9",
            "hook_strategy": hook_strategy,
            "title_delay_sec": title_delay_sec,
            "enable_ab_short_test": enable_ab_short_test,
            "winner_signal": winner_signal,
            "multi_platform_priority": ["bilibili", "douyin", "xiaohongshu"],
        },
        "recent_works_summary": [
            {
                "title": x["work"].get("title", "")[:36],
                "publish_time": x["work"].get("publish_time", ""),
                "play": x["metrics"].get("play"),
                "like": x["metrics"].get("like"),
                "collect": x["metrics"].get("collect"),
                "comment": x["metrics"].get("comment"),
                "share": x["metrics"].get("share"),
                "bounce_2s_rate_pct": x["metrics"].get("bounce_2s_rate_pct"),
                "finish_rate_pct": x["metrics"].get("finish_rate_pct"),
            }
            for x in recent
        ],
    }


def get_feedback_report(history_path: Path = DEFAULT_METRICS_PATH, recent_limit: int = 7) -> Dict[str, Any]:
    store = load_metrics_history(history_path)
    report = analyze_works_feedback(store.get("works") or [], recent_limit=recent_limit)
    report["updated_at"] = store.get("updated_at") or ""
    report["history_path"] = str(Path(history_path).resolve())
    return report
