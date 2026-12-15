# -*- coding: utf-8 -*-
"""
抖音 AI 自动创作与发布工作台 · 智能体统一总控 CLI（autopilot_cli.py）。

借鉴 dreammis/social-auto-upload (`sau`) 的 CLI-First 理念：
所有子命令输出严格 UTF-8 JSON，与桌面工作台 100% 共享 studio_ops 状态，
让 AI 智能体可通过单条确定性命令完成态势感知、入队打包、在线改稿、花字重制、
秒级免版权混音、审批门禁核验、沙箱原子暂存与发布台账回写。

退出码语义：
- 0: 成功
- 2: 业务硬门禁拦截（静音、超体积、封面不合规、标题超长等）
- 3: 需人工审批或已被标记为需修改（NEEDS_REVISION / APPROVAL_REQUIRED）
- 1: 参数或运行时异常
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from director_craft import normalize_director_style  # noqa: E402
from runtime_env import DEFAULT_ACCOUNT_NICKNAME  # noqa: E402
from studio_ops import (  # noqa: E402
    LAUNCHER_EXE,
    PROJECT_ROOT,
    analyze_audio_beats,
    analyze_song_structure,
    apply_smart_bgm_to_run,
    audit_run_quality,
    auto_publish_run,
    check_desktop_server_online,
    collect_system_check,
    create_vibe_cinema_mv_run,
    execute_creator_work_action,
    export_run_multi_platform,
    export_run_to_jianying_draft,
    fetch_full_song_bgm,
    get_analytics_feedback_report,
    get_creator_auth_status,
    get_creator_works_radar,
    get_presets_payload,
    get_run,
    get_song_portfolios,
    humanize_douyin_copy,
    import_video_as_run,
    list_runs,
    mix_run_bgm,
    plan_director_cut,
    plan_director_score,
    plan_song_creative_bible,
    record_publish_outcome,
    reframe_run_cover,
    render_vibe_preview_grid,
    run_autopilot_doctor,
    run_fast_edit_and_import,
    run_unattended_queue,
    stage_run_for_browser,
    trigger_creator_login,
    update_run_metadata,
    verify_published_run,
)


def _emit(payload: Dict[str, Any], code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False))
    return code


def cmd_status(_args: argparse.Namespace) -> int:
    sys_info = collect_system_check()
    desktop_info = check_desktop_server_online()
    runs = list_runs("all")
    counts = {
        "total": len(runs),
        "pending_review": sum(1 for r in runs if r["review_status"] == "pending_review"),
        "approved": sum(1 for r in runs if r["review_status"] == "approved"),
        "needs_revision": sum(1 for r in runs if r["review_status"] == "needs_revision"),
        "published": sum(1 for r in runs if r["review_status"] == "published"),
        "blocked": sum(1 for r in runs if r["review_status"] == "blocked"),
    }
    brief_runs = [
        {
            "run_id": r["run_id"],
            "title": r["plan"]["title"],
            "status": r["status"],
            "review_status": r["review_status"],
            "review_note": r["review_note"],
            "all_hard_gates_ok": r["checks"]["all_hard_gates_ok"],
            "schedule_at": r["schedule_at"],
            "updated_at": r["updated_at"],
        }
        for r in runs[:8]
    ]
    return _emit(
        {
            "ok": True,
            "version": "3.0",
            "all_healthy": sys_info["all_healthy"],
            "desktop_ui": desktop_info,
            "queue_counts": counts,
            "recent_runs": brief_runs,
            "presets": get_presets_payload(),
            "system_items": [
                {"id": i["id"], "ok": i["ok"], "detail": i["detail"]} for i in sys_info["items"]
            ],
        }
    )


def cmd_list(args: argparse.Namespace) -> int:
    runs = list_runs(args.filter)
    summary = [
        {
            "run_id": r["run_id"],
            "title": r["plan"]["title"],
            "status": r["status"],
            "review_status": r["review_status"],
            "review_note": r["review_note"],
            "visibility": r["visibility"],
            "schedule_at": r["schedule_at"],
            "mean_volume_db": r["media"]["mean_volume_db"],
            "video_size_mib": r["media"]["video_size_mib"],
            "all_hard_gates_ok": r["checks"]["all_hard_gates_ok"],
            "risk_warnings": r["checks"]["risk_warnings"],
            "updated_at": r["updated_at"],
        }
        for r in runs
    ]
    return _emit({"ok": True, "filter": args.filter, "count": len(summary), "runs": summary})


def cmd_show(args: argparse.Namespace) -> int:
    entry = get_run(args.run_id)
    return _emit({"ok": True, "entry": entry})


def cmd_import(args: argparse.Namespace) -> int:
    code, res = import_video_as_run(
        video_path=args.video,
        title=args.title,
        caption_body=args.caption,
        hashtags=args.tags,
        cover_source=args.cover_source,
        cover_timestamp_sec=args.cover_ts,
        overlay_style=args.cover_style,
        overlay_title=args.cover_title,
        overlay_subtitle=args.cover_subtitle,
        bgm_preset=args.bgm_preset,
        bgm_file=args.bgm_file,
        bgm_volume=args.bgm_volume,
        original_volume=args.original_volume,
        account_nickname=args.account,
        visibility=args.visibility,
        schedule_at=args.schedule_at,
        allow_silent=args.allow_silent,
        approve=args.approve,
        mode_label="CLI · 智能体快速入队",
        prefix="cli",
    )
    return _emit(res, code=code)


def cmd_update(args: argparse.Namespace) -> int:
    is_ai = None
    if args.is_ai_generated == "true":
        is_ai = True
    elif args.is_ai_generated == "false":
        is_ai = False

    res = update_run_metadata(
        run_id=args.run_id,
        title=args.title,
        caption_body=args.caption,
        hashtags=args.tags,
        visibility=args.visibility,
        account_nickname=args.account,
        schedule_at=args.schedule_at,
        is_ai_generated=is_ai,
        bgm_search_query=args.music_query,
        bgm_start_sec=args.music_start_sec,
        review_status=args.review_status,
        review_note=args.review_note,
    )
    return _emit(res)


def cmd_reframe_cover(args: argparse.Namespace) -> int:
    res = reframe_run_cover(
        run_id=args.run_id,
        timestamp_sec=args.timestamp,
        cover_source=args.cover_source,
        overlay_style=args.style,
        overlay_title=args.title,
        overlay_subtitle=args.subtitle,
    )
    return _emit(res)


def cmd_mix_bgm(args: argparse.Namespace) -> int:
    if not args.preset and not args.bgm_file and not args.bgm_query:
        return _emit({"ok": False, "error": "请至少提供 --preset、--bgm-file 或 --bgm-query 之一。"}, code=1)
    res = mix_run_bgm(
        run_id=args.run_id,
        preset_id=args.preset or "",
        bgm_file=args.bgm_file or "",
        bgm_query=args.bgm_query or "",
        bgm_volume=args.bgm_volume,
        original_volume=args.original_volume,
        fade_in_sec=args.fade_in,
        fade_out_sec=args.fade_out,
    )
    return _emit(res)


def cmd_auth_status(args: argparse.Namespace) -> int:
    res = get_creator_auth_status(expected_nickname=args.account)
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_auth_login(args: argparse.Namespace) -> int:
    res = trigger_creator_login(expected_nickname=args.account, timeout_sec=args.timeout)
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_smart_bgm(args: argparse.Namespace) -> int:
    res = apply_smart_bgm_to_run(
        run_id=args.run_id,
        query=args.query,
        start_sec=args.start_sec,
        bgm_volume=args.bgm_volume,
        original_volume=args.original_volume,
        fade_in_sec=args.fade_in,
        fade_out_sec=args.fade_out,
        allow_online_fetch=not args.offline_only,
        headless=not args.headed,
    )
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_auto_publish(args: argparse.Namespace) -> int:
    res = auto_publish_run(
        run_id=args.run_id,
        visibility=args.visibility,
        bgm_query=args.bgm_query,
        headless=bool(args.headless),
        wait_captcha_sec=args.wait_captcha,
        cleanup_previous_private_same_title=bool(args.cleanup_old_private),
        require_approved=bool(args.require_approved),
        cdp_url=(args.cdp_url or "").strip() or None,
        force_republish=bool(args.force_republish),
        run_quality_audit=bool(args.audit),
    )
    return _emit(res, code=0 if res.get("ok") else 2)


def cmd_verify_publish(args: argparse.Namespace) -> int:
    res = verify_published_run(
        run_id=args.run_id,
        cleanup_previous_private_same_title=bool(args.cleanup_old_private),
        cdp_url=(args.cdp_url or "").strip() or None,
    )
    return _emit(res, code=0 if res.get("ok") else 2)


def cmd_audit_run(args: argparse.Namespace) -> int:
    res = audit_run_quality(
        run_id=args.run_id,
        generate_artifacts=not bool(args.no_artifacts),
    )
    return _emit(res, code=0 if res.get("verdict") != "FAIL" else 2)


def cmd_creator_works(args: argparse.Namespace) -> int:
    res = get_creator_works_radar(
        limit=args.limit,
        account_nickname=args.account,
        cdp_url=(args.cdp_url or "").strip() or None,
    )
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_creator_work_action(args: argparse.Namespace) -> int:
    res = execute_creator_work_action(
        action=args.action,
        title_keyword=args.title_keyword,
        target_visibility=args.visibility,
        time_hint=args.time_hint,
        keep_newest=args.keep_newest,
        allow_delete_public=bool(args.allow_delete_public),
        account_nickname=args.account,
        cdp_url=(args.cdp_url or "").strip() or None,
    )
    return _emit(res, code=0 if res.get("ok") else 2)


def cmd_run_queue(args: argparse.Namespace) -> int:
    res = run_unattended_queue(
        max_items=args.max_items,
        dry_run=bool(args.dry_run),
        visibility=args.visibility,
        cleanup_old_private=bool(args.cleanup_old_private),
        require_approved=not bool(args.include_pending),
        run_audit=not bool(args.skip_audit),
        cdp_url=(args.cdp_url or "").strip() or None,
        headless=bool(args.headless),
    )
    return _emit(res, code=0 if res.get("ok") else 2)


def cmd_doctor(args: argparse.Namespace) -> int:
    res = run_autopilot_doctor(
        auto_fix=not bool(args.no_fix),
        check_auth=bool(args.check_auth),
        account_nickname=args.account,
    )
    return _emit(res, code=0 if res.get("all_healthy") else 1)


def cmd_stage_upload(args: argparse.Namespace) -> int:
    code, res = stage_run_for_browser(
        run_id=args.run_id,
        artifact_dir=args.artifact_dir,
        require_approved=args.require_approved,
    )
    return _emit(res, code=code)


def cmd_record_publish(args: argparse.Namespace) -> int:
    res = record_publish_outcome(
        run_id=args.run_id,
        outcome_status=args.status,
        account_verified=args.account,
        manage_screenshot_path=args.screenshot,
        open_cli_verified=args.open_cli_verified,
        reason=args.reason,
        summary=args.summary,
    )
    return _emit(res)


def cmd_open_ui(args: argparse.Namespace) -> int:
    if not LAUNCHER_EXE.is_file():
        return _emit({"ok": False, "error": f"未找到桌面启动器：{LAUNCHER_EXE}"}, code=1)
    cmd = [str(LAUNCHER_EXE), "--detach"]
    if args.run_id:
        cmd.extend(["--select-run", args.run_id])
    subprocess.Popen(cmd, cwd=str(PROJECT_ROOT))
    return _emit(
        {
            "ok": True,
            "launched": str(LAUNCHER_EXE),
            "selected_run_id": args.run_id or "",
            "desktop_status": check_desktop_server_online(),
        }
    )


def cmd_fast_edit(args: argparse.Namespace) -> int:
    spec_path = Path(args.spec).expanduser().resolve()
    spec_data = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    res = run_fast_edit_and_import(
        spec=spec_data,
        output_mp4=args.output,
        import_as_run=bool(args.import_run),
        title=args.title,
        caption_body=args.caption,
        hashtags=args.tags,
        overlay_style=args.cover_style,
        overlay_title=args.cover_title,
        overlay_subtitle=args.cover_subtitle,
        visibility=args.visibility,
        account_nickname=args.account,
    )
    return _emit(res)


def cmd_export_jianying_draft(args: argparse.Namespace) -> int:
    res = export_run_to_jianying_draft(
        run_id=args.run_id,
        draft_name=args.draft_name,
        draft_root=args.draft_root,
        launch_jianying=bool(args.launch),
    )
    return _emit(res)


def cmd_vibe_cinema(args: argparse.Namespace) -> int:
    lyrics_data = None
    if args.lyrics_json and Path(args.lyrics_json).expanduser().is_file():
        lyrics_data = json.loads(Path(args.lyrics_json).expanduser().read_text(encoding="utf-8-sig"))
    res = create_vibe_cinema_mv_run(
        song_title=args.song_title,
        artist=args.artist,
        audio_path=args.audio,
        envelope_path=args.envelope,
        engine=args.engine or None,
        palette=args.palette or None,
        mood_hint=args.mood_hint,
        duration_sec=args.duration if args.duration and args.duration > 0 else None,
        lyrics=lyrics_data,
        output_dir=args.output_dir,
        import_as_run=not bool(args.no_import),
        title=args.title,
        caption_body=args.caption,
        hashtags=args.tags if args.tags else None,
        overlay_style=args.cover_style,
        overlay_title=args.cover_title,
        overlay_subtitle=args.cover_subtitle,
        visibility=args.visibility,
        account_nickname=args.account,
        music_query=args.music_query,
        director_style=args.director_style or None,
        artisan_restraint=not bool(args.no_artisan_restraint),
        world=args.world or None,
        narrative_arc=args.narrative_arc or None,
        custom_scene_js=args.custom_scene_js or "",
        bayer_dither=float(args.bayer_dither),
        enable_multishot=not bool(args.no_multishot),
        aspect_ratio=str(args.aspect_ratio or "16:9"),
        lyric_style=str(args.lyric_style or "auto"),
    )
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_analyze_structure(args: argparse.Namespace) -> int:
    raw_lyr = None
    if args.lyrics_file and Path(args.lyrics_file).expanduser().is_file():
        raw_lyr = Path(args.lyrics_file).expanduser().read_text(encoding="utf-8-sig")
    res = analyze_song_structure(
        audio_path=args.audio,
        duration_sec=args.duration,
        raw_lyrics=raw_lyr,
    )
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_director_score(args: argparse.Namespace) -> int:
    lyrics_data = None
    if args.lyrics_json and Path(args.lyrics_json).expanduser().is_file():
        lyrics_data = json.loads(Path(args.lyrics_json).expanduser().read_text(encoding="utf-8-sig"))
    res = plan_director_score(
        song_title=args.song_title,
        artist=args.artist,
        mood_hint=args.mood_hint,
        lyrics=lyrics_data,
        duration_sec=args.duration,
        audio_path=args.audio,
        preferred_world=args.world or None,
        preferred_arc=args.narrative_arc or None,
        preferred_director=args.director_style if args.director_style != "auto" else None,
        bayer_dither=args.bayer_dither,
        save_portfolio=bool(args.save_portfolio),
    )
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_songs_list(_args: argparse.Namespace) -> int:
    return _emit(get_song_portfolios())


def cmd_song_bible(args: argparse.Namespace) -> int:
    lyrics_data = None
    if args.lyrics_json and Path(args.lyrics_json).expanduser().is_file():
        lyrics_data = json.loads(Path(args.lyrics_json).expanduser().read_text(encoding="utf-8-sig"))
    res = plan_song_creative_bible(
        song_title=args.song_title,
        artist=args.artist,
        mood_hint=args.mood_hint,
        lyrics=lyrics_data,
        duration_sec=args.duration,
        audio_path=args.audio,
        preferred_world=args.world or None,
        preferred_arc=args.narrative_arc or None,
        preferred_director=args.director_style if args.director_style != "auto" else None,
    )
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_humanize_copy(args: argparse.Namespace) -> int:
    res = humanize_douyin_copy(
        mode=args.mode,
        song_title=args.song_title,
        artist=args.artist,
        mood_hint=args.mood_hint,
        theme=args.theme,
        persona=args.persona,
        title=args.title,
        caption_body=args.caption,
        hashtags=args.tags if args.tags else None,
        cover_title=args.cover_title,
        cover_subtitle=args.cover_subtitle,
    )
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_director_plan(args: argparse.Namespace) -> int:
    scenes_data = None
    if args.scenes_json and Path(args.scenes_json).expanduser().is_file():
        scenes_data = json.loads(Path(args.scenes_json).expanduser().read_text(encoding="utf-8-sig"))
    res = plan_director_cut(
        song_title=args.song_title,
        artist=args.artist,
        mood_hint=args.mood_hint,
        director_style=args.director_style,
        duration_sec=args.duration,
        scene_count=args.scenes,
        audio_path=args.audio,
        scenes=scenes_data,
    )
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_metrics_report(args: argparse.Namespace) -> int:
    res = get_analytics_feedback_report(recent_limit=args.limit)
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_metrics_sync(args: argparse.Namespace) -> int:
    res = get_creator_works_radar(
        limit=args.limit,
        account_nickname=args.account,
        cdp_url=args.cdp_url or None,
    )
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_export_platforms(args: argparse.Namespace) -> int:
    plats = [p.strip() for p in str(args.platforms or "").split(",") if p.strip()] or None
    res = export_run_multi_platform(run_id=args.run_id, platforms=plats)
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_analyze_beats(args: argparse.Namespace) -> int:
    res = analyze_audio_beats(
        audio_path=args.audio,
        bucket_sec=args.bucket_sec,
        max_anchors=args.max_anchors,
    )
    if not args.include_profile and isinstance(res, dict):
        compact = dict(res)
        compact["energy_profile_count"] = len(compact.get("energy_profile") or [])
        compact.pop("beat_times", None)
        res = compact
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_fetch_full_bgm(args: argparse.Namespace) -> int:
    res = fetch_full_song_bgm(
        query=args.query,
        out_wav_path=args.out_wav,
        fade_in_sec=args.fade_in,
        fade_out_sec=args.fade_out,
        allow_online_fetch=not bool(args.no_online),
        headless=not bool(args.headed),
        peak_guard=not bool(args.no_peak_guard),
    )
    return _emit(res, code=0 if res.get("ok") else 1)


def cmd_preview_grid(args: argparse.Namespace) -> int:
    ts_list = [float(x.strip()) for x in str(args.timestamps or "").split(",") if x.strip()]
    lbl_list = [x.strip() for x in str(args.labels or "").split(",") if x.strip()] if args.labels else None
    lyrics_data = None
    if args.lyrics_json and Path(args.lyrics_json).is_file():
        lyrics_data = json.loads(Path(args.lyrics_json).read_text(encoding="utf-8-sig"))
    res = render_vibe_preview_grid(
        output_grid_path=args.output,
        timestamps_sec=ts_list,
        labels=lbl_list,
        song_title=args.song_title,
        artist=args.artist,
        audio_path=args.audio,
        engine=args.engine,
        palette=args.palette or None,
        director_style=args.director_style or None,
        world=args.world or None,
        narrative_arc=args.narrative_arc or None,
        custom_scene_js=args.custom_scene_js,
        lyrics=lyrics_data,
        duration_sec=args.duration,
        aspect_ratio=args.aspect_ratio,
        lyric_style=args.lyric_style,
        cols=args.cols,
        poster_png=args.poster,
        poster_timestamp_sec=args.poster_ts,
        save_individual_dir=args.frames_dir,
    )
    return _emit(res, code=0 if res.get("ok") else 1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="autopilot_cli",
        description="抖音 AI 自动创作与发布工作台 · 智能体统一操控中枢（全 JSON 输出）",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_st = sub.add_parser("status", help="查看全局环境健康、桌面端在线状态与审批队列统计")
    p_st.set_defaults(func=cmd_status)

    p_ls = sub.add_parser("list", help="列出所有运行与预检批次")
    p_ls.add_argument(
        "--filter",
        default="all",
        choices=["all", "pending", "pending_review", "approved", "needs_revision", "published", "blocked"],
        help="按审批状态筛选",
    )
    p_ls.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="查看指定批次完整详情")
    p_show.add_argument("--run-id", required=True)
    p_show.set_defaults(func=cmd_show)

    p_imp = sub.add_parser("import", help="导入本地视频（可选秒级混音与花字双封面）入队到桌面工作台")
    p_imp.add_argument("--video", required=True)
    p_imp.add_argument("--title", default="")
    p_imp.add_argument("--caption", default="")
    p_imp.add_argument("--tags", default="")
    p_imp.add_argument("--cover-source", default=None)
    p_imp.add_argument("--cover-ts", type=float, default=None)
    p_imp.add_argument("--cover-style", default="none")
    p_imp.add_argument("--cover-title", default="")
    p_imp.add_argument("--cover-subtitle", default="")
    p_imp.add_argument("--bgm-preset", default="")
    p_imp.add_argument("--bgm-file", default="")
    p_imp.add_argument("--bgm-volume", type=float, default=0.85)
    p_imp.add_argument("--original-volume", type=float, default=0.0)
    p_imp.add_argument("--account", default=DEFAULT_ACCOUNT_NICKNAME)
    p_imp.add_argument("--visibility", default="public")
    p_imp.add_argument("--schedule-at", default="")
    p_imp.add_argument("--allow-silent", action="store_true")
    p_imp.add_argument("--approve", action="store_true")
    p_imp.set_defaults(func=cmd_import)

    p_upd = sub.add_parser("update", help="在线修改批次文案、标签、定时时间、审批状态与返工批注")
    p_upd.add_argument("--run-id", required=True)
    p_upd.add_argument("--title", default=None)
    p_upd.add_argument("--caption", default=None)
    p_upd.add_argument("--tags", default=None)
    p_upd.add_argument("--visibility", default=None)
    p_upd.add_argument("--account", default=None)
    p_upd.add_argument("--schedule-at", default=None)
    p_upd.add_argument("--is-ai-generated", choices=["true", "false"], default=None)
    p_upd.add_argument("--music-query", default=None)
    p_upd.add_argument("--music-start-sec", type=float, default=None)
    p_upd.add_argument(
        "--review-status",
        choices=["pending_review", "approved", "needs_revision", "published", "blocked"],
        default=None,
    )
    p_upd.add_argument("--review-note", default=None)
    p_upd.set_defaults(func=cmd_update)

    p_cov = sub.add_parser("reframe-cover", help="按指定播放秒数或底图重制并压印爆款花字双封面")
    p_cov.add_argument("--run-id", required=True)
    p_cov.add_argument("--timestamp", type=float, default=None)
    p_cov.add_argument("--cover-source", default=None)
    p_cov.add_argument("--style", default=None, choices=["none", "cyber", "gold", "cinema", "warm"])
    p_cov.add_argument("--title", default=None)
    p_cov.add_argument("--subtitle", default=None)
    p_cov.set_defaults(func=cmd_reframe_cover)

    p_bgm = sub.add_parser("mix-bgm", help="为批次混入内置免版权曲风、本地音乐文件或智能搜热歌高潮")
    p_bgm.add_argument("--run-id", required=True)
    p_bgm.add_argument("--preset", default="", choices=["", "cyber_neon", "healing_piano", "upbeat_tech", "epic_cinematic"])
    p_bgm.add_argument("--bgm-file", default="")
    p_bgm.add_argument("--bgm-query", default="", help="v3.0 智能热歌检索关键词（自动搜歌并截取副歌高潮）")
    p_bgm.add_argument("--bgm-volume", type=float, default=0.85)
    p_bgm.add_argument("--original-volume", type=float, default=0.0)
    p_bgm.add_argument("--fade-in", type=float, default=0.4)
    p_bgm.add_argument("--fade-out", type=float, default=1.2)
    p_bgm.set_defaults(func=cmd_mix_bgm)

    p_as = sub.add_parser("auth-status", help="v3.0 检查专属创作者浏览器登录状态与昵称")
    p_as.add_argument("--account", default=DEFAULT_ACCOUNT_NICKNAME)
    p_as.set_defaults(func=cmd_auth_status)

    p_al = sub.add_parser("auth-login", help="v3.0 弹出专属创作者扫码窗口绑定账号（绑定一次永久免弹窗）")
    p_al.add_argument("--account", default=DEFAULT_ACCOUNT_NICKNAME)
    p_al.add_argument("--timeout", type=int, default=180)
    p_al.set_defaults(func=cmd_auth_login)

    p_sb = sub.add_parser("smart-bgm", help="v3.0 全自动从抖音曲库/缓存抓热歌 + DSP 副歌高潮定位 + -14 LUFS 母带混入批次")
    p_sb.add_argument("--run-id", required=True)
    p_sb.add_argument("--query", required=True, help="歌曲名与歌手，例如：浪人琵琶 胡66")
    p_sb.add_argument("--start-sec", type=float, default=None, help="可选手动指定起切秒数，留空则由 DSP 自动寻优副歌高潮")
    p_sb.add_argument("--bgm-volume", type=float, default=1.0)
    p_sb.add_argument("--original-volume", type=float, default=0.0)
    p_sb.add_argument("--fade-in", type=float, default=0.30)
    p_sb.add_argument("--fade-out", type=float, default=1.50)
    p_sb.add_argument("--offline-only", action="store_true", help="仅查本地曲库缓存不联网")
    p_sb.add_argument("--headed", action="store_true", help="联网抓曲库时显示浏览器窗口")
    p_sb.set_defaults(func=cmd_smart_bgm)

    p_ap = sub.add_parser("auto-publish", help="v3.0 端到端无人值守一键直发抖音（零上传确认弹窗 + 双重可见性断言 + 后台核验截图）")
    p_ap.add_argument("--run-id", required=True)
    p_ap.add_argument("--visibility", default=None, choices=["public", "private", "friends", "公开", "仅自己可见", "好友可见"])
    p_ap.add_argument("--bgm-query", default=None, help="可选：发布前自动先抓原曲并截取高潮混入")
    p_ap.add_argument("--headless", action="store_true", help="纯后台无头运行（默认采用可见极速窗口以便遇安全验证时随时接管）")
    p_ap.add_argument("--wait-captcha", type=int, default=120, help="遇抖音安全验证时等待人工划过的超时秒数")
    p_ap.add_argument("--cleanup-old-private", action="store_true", help="私密发布成功后自动清理列表内排在后面的同名旧私密测试稿")
    p_ap.add_argument("--require-approved", action="store_true")
    p_ap.add_argument("--cdp-url", default="", help="可选：接管已打开的真实桌面 Chrome CDP 地址（如 http://127.0.0.1:9333）")
    p_ap.add_argument("--force-republish", action="store_true", help="强制忽略同 SHA-256 成片幂等防重发护栏")
    p_ap.add_argument("--audit", action="store_true", help="发布前先跑全维成片质检门禁")
    p_ap.set_defaults(func=cmd_auto_publish)

    p_vp = sub.add_parser("verify-publish", help="用户亲自完成短信/扫码验证后，核验内容管理页、清理旧私密测试稿并回写台账")
    p_vp.add_argument("--run-id", required=True)
    p_vp.add_argument("--cleanup-old-private", action="store_true", help="自动清理列表内排在后面的同名旧私密测试稿")
    p_vp.add_argument("--cdp-url", default="", help="可选：复用可见桌面 Chrome CDP 地址")
    p_vp.set_defaults(func=cmd_verify_publish)

    p_au = sub.add_parser("audit-run", help="v4.0 对成片执行黑屏/冻帧/音乐性/响度全维质检并生成 5 幕+双封面接触表")
    p_au.add_argument("--run-id", required=True)
    p_au.add_argument("--no-artifacts", action="store_true", help="仅返回质检指标，不生成接触表和试听样片")
    p_au.set_defaults(func=cmd_audit_run)

    p_cw = sub.add_parser("creator-works", help="v4.0 极速采集抖音内容管理页全量线上作品（含私密、完播率、2秒跳出率）")
    p_cw.add_argument("--limit", type=int, default=20)
    p_cw.add_argument("--account", default=DEFAULT_ACCOUNT_NICKNAME)
    p_cw.add_argument("--cdp-url", default="")
    p_cw.set_defaults(func=cmd_creator_works)

    p_ca = sub.add_parser("creator-work-action", help="v4.0 线上作品确定性闭环操作（私密转公开 / 安全清理旧私密稿）")
    p_ca.add_argument("--action", required=True, choices=["set_visibility", "delete"])
    p_ca.add_argument("--title-keyword", required=True, help="作品标题匹配关键词（至少 2 字）")
    p_ca.add_argument("--visibility", default="public", choices=["public", "private", "friends", "公开", "仅自己可见", "好友可见"])
    p_ca.add_argument("--time-hint", default="", help="可选精确时间筛选（如 2026年12月08日 18:50）")
    p_ca.add_argument("--keep-newest", type=int, default=1, help="批量清理旧稿时保留最新的前 N 条不删（默认 1）")
    p_ca.add_argument("--allow-delete-public", action="store_true", help="危险开关：默认硬锁禁止删除公开作品")
    p_ca.add_argument("--account", default=DEFAULT_ACCOUNT_NICKNAME)
    p_ca.add_argument("--cdp-url", default="")
    p_ca.set_defaults(func=cmd_creator_work_action)

    p_rq = sub.add_parser("run-queue", help="v4.0 无人值守批量执行待发队列（自动补原唱、全维质检、防重发与优雅风控暂停）")
    p_rq.add_argument("--max-items", type=int, default=5)
    p_rq.add_argument("--dry-run", action="store_true", help="只预演质检与门禁状态，不实际发布")
    p_rq.add_argument("--visibility", default=None, choices=["public", "private", "friends", "公开", "仅自己可见", "好友可见"])
    p_rq.add_argument("--cleanup-old-private", action="store_true")
    p_rq.add_argument("--include-pending", action="store_true", help="包含待审批次（默认仅执行已批准批次）")
    p_rq.add_argument("--skip-audit", action="store_true")
    p_rq.add_argument("--cdp-url", default="")
    p_rq.add_argument("--headless", action="store_true")
    p_rq.set_defaults(func=cmd_run_queue)

    p_doc = sub.add_parser("doctor", help="v4.0 全栈环境与无人值守健康体检（自动清理僵尸无头进程与锁检测）")
    p_doc.add_argument("--no-fix", action="store_true", help="只检不修")
    p_doc.add_argument("--check-auth", action="store_true", help="同时深度校验创作者浏览器登录态")
    p_doc.add_argument("--account", default=DEFAULT_ACCOUNT_NICKNAME)
    p_doc.set_defaults(func=cmd_doctor)

    p_stg = sub.add_parser("stage-upload", help="核验硬门禁并原子暂存三份纯 ASCII 产物至 browser_sandbox/uploads")
    p_stg.add_argument("--run-id", required=True)
    p_stg.add_argument("--artifact-dir", required=True)
    p_stg.add_argument("--require-approved", action="store_true")
    p_stg.set_defaults(func=cmd_stage_upload)

    p_rec = sub.add_parser("record-publish", help="回写抖音线上发布结果到批次台账")
    p_rec.add_argument("--run-id", required=True)
    p_rec.add_argument("--status", required=True, choices=["published", "blocked", "failed"])
    p_rec.add_argument("--account", default="")
    p_rec.add_argument("--screenshot", default="")
    p_rec.add_argument("--open-cli-verified", action="store_true")
    p_rec.add_argument("--reason", default="")
    p_rec.add_argument("--summary", default="")
    p_rec.set_defaults(func=cmd_record_publish)

    p_ui = sub.add_parser("open-ui", help="拉起或聚焦桌面检查台并定位至指定批次")
    p_ui.add_argument("--run-id", default="")
    p_ui.set_defaults(func=cmd_open_ui)

    p_fe = sub.add_parser("fast-edit", help="纯 CLI FFmpeg 秒级多分镜混剪 + ASS 花字字幕 + 免版权混音")
    p_fe.add_argument("--spec", required=True, help="分镜清单 JSON 文件路径")
    p_fe.add_argument("--output", default="", help="可选输出 MP4 路径")
    p_fe.add_argument("--import-run", action="store_true", help="出片后自动打包入队到桌面工作台")
    p_fe.add_argument("--title", default="")
    p_fe.add_argument("--caption", default="")
    p_fe.add_argument("--tags", default="")
    p_fe.add_argument("--cover-style", default="none")
    p_fe.add_argument("--cover-title", default="")
    p_fe.add_argument("--cover-subtitle", default="")
    p_fe.add_argument("--visibility", default="public")
    p_fe.add_argument("--account", default=DEFAULT_ACCOUNT_NICKNAME)
    p_fe.set_defaults(func=cmd_fast_edit)

    p_jy = sub.add_parser("export-jianying-draft", help="0.1 秒将指定批次导出为剪映 11.x 原生多轨草稿")
    p_jy.add_argument("--run-id", required=True)
    p_jy.add_argument("--draft-name", default="")
    p_jy.add_argument("--draft-root", default="")
    p_jy.add_argument("--launch", action="store_true", help="生成后同步启动剪映专业版")
    p_jy.set_defaults(func=cmd_export_jianying_draft)

    p_vc = sub.add_parser(
        "vibe-cinema",
        aliases=["vibe-cinema-mv"],
        help="v6.4 HD-2D 唯美像素小人互动剧场 & 多引擎 WebGL2 渲染与双封面入队（默认 HD-2D 双人像素互动三场景自动轮换）",
    )
    p_vc.add_argument("--song-title", required=True, help="目标歌曲名")
    p_vc.add_argument("--artist", default="", help="歌手名")
    p_vc.add_argument("--audio", default="", help="原唱母带音频路径 (.wav/.mp3)")
    p_vc.add_argument("--envelope", default="", help="可选：已有 30fps audio_envelope.json")
    p_vc.add_argument(
        "--engine",
        default="",
        choices=["", "hd2d_pixel_story", "chladni_cosmic", "cyber_fisheye_3d", "vinyl_tyndall_cinema"],
    )
    p_vc.add_argument(
        "--palette",
        default="",
        choices=[
            "",
            "subway_empty_seat",
            "seaside_highway_ride",
            "classroom_summer_window",
            "rooftop_city_dawn",
            "midnight_convenience_rain",
            "snow_pavilion",
            "rain_station",
            "sunset_seaside",
            "crimson_snow",
            "nebula_cyan",
            "cyber_neon",
            "amber_vinyl",
        ],
    )
    p_vc.add_argument(
        "--world",
        default="",
        choices=[
            "",
            "subway_empty_seat",
            "seaside_highway_ride",
            "classroom_summer_window",
            "rooftop_city_dawn",
            "midnight_convenience_rain",
            "snow_pavilion",
        ],
        help="v7.0 指定专属电影空间透视世界（留空自动按歌词与情绪一歌一世界定制）",
    )
    p_vc.add_argument(
        "--narrative-arc",
        default="",
        choices=["", "bittersweet_departure", "soaring_journey", "nostalgic_summer", "solitary_nocturne", "epic_reunion"],
        help="v7.0 指定情感结局弧线（留空自动按歌词情绪匹配）",
    )
    p_vc.add_argument("--custom-scene-js", default="", help="v7.0 单曲定制 JS 场景模块路径（热插拔零复用）")
    p_vc.add_argument("--aspect-ratio", default="16:9", choices=["16:9", "9:16"], help="输出画幅比例：默认 16:9 电影横屏 (1920×1080)，兼容 9:16 (1080×1920)")
    p_vc.add_argument(
        "--lyric-style",
        default="auto",
        choices=["auto", "stardew_rpg_box", "torn_paper_cards", "kinetic_serif_glow", "cinema_minimal_serif"],
        help="Diegetic 叙事歌词装置样式（星露谷像素框 / 撕纸字卡 / 动能衬线光 / 极简电影衬线）",
    )
    p_vc.add_argument("--bayer-dither", type=float, default=0.24, help="v8.0 GPU 4x4 Bayer 有序像素抖动强度 (0.0~0.65)")
    p_vc.add_argument("--no-multishot", action="store_true", help="关闭 v8.0 多景别切镜与微距特写总谱")
    p_vc.add_argument("--mood-hint", default="", help="情绪/曲风提示词（用于自动路由）")
    p_vc.add_argument(
        "--director-style",
        default="",
        type=normalize_director_style,
        choices=["", "auto", "shinkai_makoto", "wong_kar_wai", "nolan_imax", "hitchcock_vertigo", "kurosawa_epic", "wes_anderson"],
        help="v6.1 可选：6 大电影大师导演风格（支持 shinkai_poetic 等别名自动归一化）",
    )
    p_vc.add_argument("--duration", type=float, default=0.0, help="可选截取时长（秒）")
    p_vc.add_argument("--lyrics-json", default="", help="可选逐句歌词时间轴 JSON 文件")
    p_vc.add_argument("--output-dir", default="", help="可选工程输出目录")
    p_vc.add_argument("--no-import", action="store_true", help="仅渲染成片与封面，不入队桌面工作台")
    p_vc.add_argument("--title", default="")
    p_vc.add_argument("--caption", default="")
    p_vc.add_argument("--tags", default="")
    p_vc.add_argument("--cover-style", default="none")
    p_vc.add_argument("--no-artisan-restraint", action="store_true", help="关闭真人独立作者留白美学模式")
    p_vc.add_argument("--cover-title", default="")
    p_vc.add_argument("--cover-subtitle", default="")
    p_vc.add_argument("--visibility", default="public")
    p_vc.add_argument("--account", default=DEFAULT_ACCOUNT_NICKNAME)
    p_vc.add_argument("--music-query", default="", help="可选：线上同名官方音乐卡检索词")
    p_vc.set_defaults(func=cmd_vibe_cinema)

    p_dp = sub.add_parser("director-plan", help="v6.1 大师级导演运镜/转场/三频段节拍策划与 R4 审美自检")
    p_dp.add_argument("--song-title", default="", help="歌曲名")
    p_dp.add_argument("--artist", default="", help="歌手名")
    p_dp.add_argument("--mood-hint", default="", help="情绪或曲风提示词")
    p_dp.add_argument(
        "--director-style",
        default="auto",
        type=normalize_director_style,
        choices=["auto", "shinkai_makoto", "wong_kar_wai", "nolan_imax", "hitchcock_vertigo", "kurosawa_epic", "wes_anderson"],
    )
    p_dp.add_argument("--duration", type=float, default=60.0, help="目标时长（秒）")
    p_dp.add_argument("--scenes", type=int, default=8, help="分镜数量")
    p_dp.add_argument("--audio", default="", help="可选：音频文件（启用三频段 Kick/Snare/HiHat 节拍网格分析）")
    p_dp.add_argument("--scenes-json", default="", help="可选：已有分镜列表 JSON 文件")
    p_dp.set_defaults(func=cmd_director_plan)

    p_hc = sub.add_parser("humanize-copy", help="v6.2 真人创作者去 AI 味文案审计与自然口语起草")
    p_hc.add_argument("--mode", default="craft", choices=["craft", "audit"])
    p_hc.add_argument("--song-title", default="")
    p_hc.add_argument("--artist", default="")
    p_hc.add_argument("--mood-hint", default="")
    p_hc.add_argument("--theme", default="snow_pavilion")
    p_hc.add_argument("--persona", default="auto")
    p_hc.add_argument("--title", default="")
    p_hc.add_argument("--caption", default="")
    p_hc.add_argument("--tags", default="")
    p_hc.add_argument("--cover-title", default="")
    p_hc.add_argument("--cover-subtitle", default="")
    p_hc.set_defaults(func=cmd_humanize_copy)

    p_sb = sub.add_parser("song-bible", help="v7.0 一歌一世界创意圣经规划（分析歌词/情绪/音频能量 -> 匹配专属世界观与结局弧）")
    p_sb.add_argument("--song-title", required=True, help="目标歌曲名")
    p_sb.add_argument("--artist", default="", help="歌手名")
    p_sb.add_argument("--mood-hint", default="", help="情绪或曲风提示词")
    p_sb.add_argument("--lyrics-json", default="", help="可选逐句歌词 JSON 路径")
    p_sb.add_argument("--audio", default="", help="可选原唱音频路径（动态提取真实能量转折点）")
    p_sb.add_argument("--duration", type=float, default=60.0)
    p_sb.add_argument(
        "--world",
        default="",
        choices=["", "subway_empty_seat", "seaside_highway_ride", "classroom_summer_window", "rooftop_city_dawn", "midnight_convenience_rain", "snow_pavilion"],
    )
    p_sb.add_argument(
        "--narrative-arc",
        default="",
        choices=["", "bittersweet_departure", "soaring_journey", "nostalgic_summer", "solitary_nocturne", "epic_reunion"],
    )
    p_sb.add_argument(
        "--director-style",
        default="auto",
        type=normalize_director_style,
        choices=["auto", "shinkai_makoto", "wong_kar_wai", "nolan_imax", "hitchcock_vertigo", "kurosawa_epic", "wes_anderson"],
    )
    p_sb.set_defaults(func=cmd_song_bible)

    p_as = sub.add_parser("analyze-structure", help="v8.0 真实音乐功能结构分割 (intro/verse/chorus/bridge/outro) 与歌词对齐")
    p_as.add_argument("--audio", default="", help="原唱音频路径 (.wav/.mp3)")
    p_as.add_argument("--duration", type=float, default=60.0)
    p_as.add_argument("--lyrics-file", default="", help="可选：.lrc 或纯文本歌词文件路径")
    p_as.set_defaults(func=cmd_analyze_structure)

    p_ds = sub.add_parser("director-score", help="v8.0 音乐先导多景别导演总谱 (director_score.json) 与 Character Bank 校验")
    p_ds.add_argument("--song-title", required=True)
    p_ds.add_argument("--artist", default="")
    p_ds.add_argument("--mood-hint", default="")
    p_ds.add_argument("--lyrics-json", default="")
    p_ds.add_argument("--audio", default="")
    p_ds.add_argument("--duration", type=float, default=60.0)
    p_ds.add_argument("--world", default="")
    p_ds.add_argument("--narrative-arc", default="")
    p_ds.add_argument("--director-style", default="auto", type=normalize_director_style)
    p_ds.add_argument("--bayer-dither", type=float, default=0.24)
    p_ds.add_argument("--save-portfolio", action="store_true", help="沉淀到 songs/<slug>/ 单曲作品集插件目录")
    p_ds.set_defaults(func=cmd_director_score)

    p_sl = sub.add_parser("songs-list", help="列出 songs/ 单曲作品集插件库")
    p_sl.set_defaults(func=cmd_songs_list)

    p_mr = sub.add_parser("metrics-report", help="读取真实播放数据台账并输出复盘诊断与下期实验参数")
    p_mr.add_argument("--limit", type=int, default=7, help="参与统计的近 N 条已曝光公开作品")
    p_mr.set_defaults(func=cmd_metrics_report)

    p_ms = sub.add_parser("metrics-sync", help="从创作者后台拉取最新真实播放/跳出/完播数据并回灌台账")
    p_ms.add_argument("--limit", type=int, default=15)
    p_ms.add_argument("--account", default=DEFAULT_ACCOUNT_NICKNAME)
    p_ms.add_argument("--cdp-url", default="")
    p_ms.set_defaults(func=cmd_metrics_sync)

    p_ep = sub.add_parser("export-platforms", help="导出平台无关的 16:9 多平台标准投稿包 (bilibili/douyin/xiaohongshu)")
    p_ep.add_argument("--run-id", required=True, help="目标批次 ID")
    p_ep.add_argument("--platforms", default="bilibili,douyin,xiaohongshu", help="逗号分隔的目标平台列表")
    p_ep.set_defaults(func=cmd_export_platforms)

    p_ab = sub.add_parser("analyze-beats", help="一键提取全曲精确 BPM、4 拍小节秒数、分段能量轮廓与段落突变锚点")
    p_ab.add_argument("--audio", required=True, help="音频文件路径 (.wav/.mp3/.m4a)")
    p_ab.add_argument("--bucket-sec", type=float, default=2.0, help="能量轮廓聚合步长（秒），默认 2.0")
    p_ab.add_argument("--max-anchors", type=int, default=12, help="最多输出的段落突变锚点数")
    p_ab.add_argument("--include-profile", action="store_true", help="完整输出全部 beat_times（默认精简输出）")
    p_ab.set_defaults(func=cmd_analyze_beats)

    p_fb = sub.add_parser("fetch-full-bgm", help="一键拉取/命中完整原曲并输出 -14 LUFS 防削波零截断母带 WAV")
    p_fb.add_argument("--query", required=True, help="歌曲检索词（如 '东京不太热 封茗囧菌'）")
    p_fb.add_argument("--out-wav", required=True, help="输出母带 WAV 路径")
    p_fb.add_argument("--fade-in", type=float, default=0.15)
    p_fb.add_argument("--fade-out", type=float, default=1.50)
    p_fb.add_argument("--no-online", action="store_true", help="仅查本地缓存，不联网拉取")
    p_fb.add_argument("--headed", action="store_true", help="可视化浏览器拉取模式")
    p_fb.add_argument("--no-peak-guard", action="store_true", help="关闭安全真峰值限幅护栏")
    p_fb.set_defaults(func=cmd_fetch_full_bgm)

    p_pg = sub.add_parser("preview-grid", help="单次 WebGL2 会话批量截取多时间戳高清分镜并拼出带标头审片网格")
    p_pg.add_argument("--output", required=True, help="审片网格图输出路径 (.png/.jpg)")
    p_pg.add_argument("--song-title", required=True, help="歌曲名")
    p_pg.add_argument("--artist", default="")
    p_pg.add_argument("--timestamps", required=True, help="逗号分隔的截取秒数，如 0.5,8,18,45,120,181.5")
    p_pg.add_argument("--labels", default="", help="可选：逗号分隔的镜头标签名")
    p_pg.add_argument("--audio", default="", help="可选：原唱母带路径以驱动实时频谱")
    p_pg.add_argument("--engine", default="hd2d_pixel_story")
    p_pg.add_argument("--palette", default="")
    p_pg.add_argument("--director-style", default="auto", type=normalize_director_style)
    p_pg.add_argument("--world", default="")
    p_pg.add_argument("--narrative-arc", default="")
    p_pg.add_argument("--custom-scene-js", default="", help="单曲定制 JS 场景模块路径")
    p_pg.add_argument("--lyrics-json", default="", help="可选歌词 JSON 文件路径")
    p_pg.add_argument("--duration", type=float, default=60.0)
    p_pg.add_argument("--aspect-ratio", default="16:9", choices=["16:9", "9:16"])
    p_pg.add_argument(
        "--lyric-style",
        default="auto",
        choices=["auto", "stardew_rpg_box", "torn_paper_cards", "kinetic_serif_glow", "cinema_minimal_serif"],
    )
    p_pg.add_argument("--cols", type=int, default=4)
    p_pg.add_argument("--poster", default="", help="可选顺带输出纯净封面 PNG 路径")
    p_pg.add_argument("--poster-ts", type=float, default=None, help="可选纯净封面抽取秒数")
    p_pg.add_argument("--frames-dir", default="", help="可选保存单镜高清原图的目录")
    p_pg.set_defaults(func=cmd_preview_grid)

    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = build_parser()
    args = parser.parse_args()
    try:
        return args.func(args)
    except Exception as exc:
        return _emit({"ok": False, "error": str(exc)}, code=1)


if __name__ == "__main__":
    sys.exit(main())
