#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Douyin Autopilot Studio v6.2 真人创作者去 AI 味（Anti-AI-Slop）与视频留白美学真实行为测试套件。

验证内容：
1. 全局技能 human-creator-craft 及参考规范就绪；
2. audit_human_copy 精准拦截机器味工程黑话/版本号/营销自夸/×串烧/剧透说明书（判 ROBOTIC）；
3. craft_human_douyin_copy 5 套真人独立创作者语感全部稳定 ≥95 分 HUMAN，零机器味、零剧透、默认纯净封面；
4. WebGL2 真机对比渲染 artisan_restraint=True（真人留白电影版）vs artisan_restraint=False（旧模板版），
   实证底部声波条与黑框胶囊已真实移除、开场 1.5s 静雪留白与关键帧无字凝视生效；
5. 原生 MCP `dy_humanize_copy`、`autopilot_cli.py humanize-copy`、`doctor` 与 `sidecar.json` 全绿。
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import humanizer_craft  # noqa: E402
import studio_ops  # noqa: E402
from vibe_cinema_studio import render_engine_preview_frame  # noqa: E402

PYTHON_EXE = sys.executable


class TestHumanCreatorV62(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dy_v62_human_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_01_skill_installed_and_robotic_copy_blocked(self) -> None:
        """验证全局技能安装就绪，且真实机器味文案会被精准识破并拦截为 ROBOTIC。"""
        sdir = humanizer_craft.SKILL_HUMAN_CREATOR_MD.parent
        self.assertTrue(humanizer_craft.SKILL_HUMAN_CREATOR_MD.is_file())
        self.assertTrue((sdir / "references" / "anti-ai-copy-rules.md").is_file())
        self.assertTrue((sdir / "references" / "visual-breathing-ma.md").is_file())

        bad = humanizer_craft.audit_human_copy(
            title="60秒大师导演版《发如雪》：甩镜×希区柯克变焦×跨时空倒影",
            caption_body="接入大师级电影运镜与转场技能重制！78.27 BPM三频段精准卡拍+R4稳像护栏，融合希区柯克心理变焦、13-tap高速甩镜与最后10秒岸上白首×水中少年跨时空倒影。",
            hashtags=["发如雪", "周杰伦", "vibecoding", "电影运镜", "代码艺术"],
            cover_title="发如雪·拾年",
            cover_subtitle="v6.1 大师导演剪辑版 · 60s微电影",
        )
        self.assertFalse(bad["is_human_like"])
        self.assertEqual(bad["verdict"], "ROBOTIC")
        self.assertLess(bad["human_score"], 40)
        cats = {it["category"] for it in bad["issues"]}
        self.assertIn("tech_jargon_leak", cats)
        self.assertIn("hype_self_praise", cats)
        self.assertIn("spoiler_manual", cats)
        self.assertIn("symbol_spam", cats)
        self.assertIn("robotic_cover_badge", cats)

        # 清洗封面文字应自动剔除版本号和机器副标
        ct, cs = humanizer_craft.sanitize_cover_text("发如雪·拾年", "v6.1 大师导演剪辑版 · 60s微电影")
        self.assertEqual(ct, "发如雪·拾年")
        self.assertEqual(cs, "")

    def test_02_all_five_human_personas_craft_clean_copy(self) -> None:
        """验证 5 套真人独立创作者语感在三大场景下生成的文案全部 ≥95 分 HUMAN。"""
        for theme in ("snow_pavilion", "rain_station", "sunset_seaside"):
            for persona in humanizer_craft.PERSONA_ORDER:
                res = humanizer_craft.craft_human_douyin_copy(
                    song_title="发如雪",
                    artist="周杰伦",
                    theme=theme,
                    persona=persona,
                )
                self.assertTrue(res["ok"])
                self.assertEqual(res["cover_style"], "none")
                self.assertEqual(res["cover_subtitle"], "")
                self.assertLessEqual(len(res["hashtags"]), 4)
                self.assertTrue(res["audit"]["is_human_like"], f"{theme}/{persona} 未达标: {res['audit']}")
                self.assertGreaterEqual(res["audit"]["human_score"], 95)

    def test_03_webgl2_artisan_restraint_removes_template_overlays(self) -> None:
        """真机 WebGL2 对比留白模式 vs 旧模板模式，验证声波条、报幕框与黑框胶囊已真实去除。"""
        lyrics = [{"start": 50.0, "end": 58.0, "line1": "狼牙月 伊人憔悴"}]
        p_artisan = self.tmp / "artisan_on.png"
        p_legacy = self.tmp / "artisan_off.png"

        # 采帧 frame=1610 (53.67s, Act7 actU≈0.20)：旧版顶部正显示章节报幕、底部有声波条与黑框胶囊；
        # 真人留白模式则顶部无报幕、底部无声波条且在跨时空倒影初现瞬间主动停字留白！
        r_on = render_engine_preview_frame(
            output_png=p_artisan,
            engine="hd2d_pixel_story",
            palette="snow_pavilion",
            song_title="发如雪",
            artist="周杰伦",
            frame_idx=1610,
            duration_sec=60.0,
            lyrics=lyrics,
            artisan_restraint=True,
        )
        r_off = render_engine_preview_frame(
            output_png=p_legacy,
            engine="hd2d_pixel_story",
            palette="snow_pavilion",
            song_title="发如雪",
            artist="周杰伦",
            frame_idx=1610,
            duration_sec=60.0,
            lyrics=lyrics,
            artisan_restraint=False,
        )
        self.assertTrue(r_on["ok"] and r_off["ok"])
        self.assertTrue(r_on["webgl_info"]["artisanRestraint"])
        self.assertFalse(r_off["webgl_info"]["artisanRestraint"])
        self.assertEqual(r_on["webgl_info"]["directorVersion"], "6.2")

        with Image.open(p_artisan) as im_on, Image.open(p_legacy) as im_off:
            a_on = np.asarray(im_on.convert("RGB"), dtype=np.float32)
            a_off = np.asarray(im_off.convert("RGB"), dtype=np.float32)
            h, w = a_on.shape[:2]
            cx = w // 2
            # 顶部章节报幕区（居中 y: 165..230）与底部声波/胶囊区（自适应 16:9 1080p 与 9:16 1920p）
            top_diff = float(np.mean(np.abs(a_on[165:230, cx - 280:cx + 280] - a_off[165:230, cx - 280:cx + 280])))
            bot_y0 = int(round(h * 0.82))
            bot_y1 = int(round(h * 0.96))
            bot_diff = float(np.mean(np.abs(a_on[bot_y0:bot_y1, cx - 360:cx + 360] - a_off[bot_y0:bot_y1, cx - 360:cx + 360])))
            self.assertGreater(top_diff, 1.5, f"顶部报幕去模板差异不足: {top_diff:.2f}")
            self.assertGreater(bot_diff, 4.0, f"底部声波条与胶囊去模板差异不足: {bot_diff:.2f}")

    def test_04_mcp_dy_humanize_copy_cli_doctor_and_sidecar(self) -> None:
        """验证原生 MCP dy_humanize_copy、CLI humanize-copy、doctor 体检与 sidecar.json 全绿。"""
        reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "dy_humanize_copy",
                    "arguments": {
                        "mode": "craft",
                        "song_title": "发如雪",
                        "artist": "周杰伦",
                        "theme": "snow_pavilion",
                        "persona": "poetic_restraint",
                    },
                },
            },
        ]
        proc = subprocess.run(
            [PYTHON_EXE, str(SCRIPTS_DIR / "mcp_server.py")],
            input="\n".join(json.dumps(r) for r in reqs) + "\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip()]
        payload = json.loads(lines[1]["result"]["content"][0]["text"])
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["audit"]["verdict"], "HUMAN")
        self.assertGreaterEqual(payload["audit"]["human_score"], 95)

        # CLI audit 测试
        cli_p = subprocess.run(
            [
                PYTHON_EXE,
                str(SCRIPTS_DIR / "autopilot_cli.py"),
                "humanize-copy",
                "--mode",
                "audit",
                "--title",
                "雪下了十年，水里还是那年的人",
                "--caption",
                "总觉得这首歌，就该配一场下不完的红梅雪。",
                "--tags",
                "发如雪,周杰伦,像素动画",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
        )
        self.assertEqual(cli_p.returncode, 0, cli_p.stderr)
        cli_res = json.loads(cli_p.stdout)
        self.assertEqual(cli_res["verdict"], "HUMAN")
        self.assertEqual(cli_res["human_score"], 100)

        # doctor 健康分 100 且包含 human_creator_craft
        doc = studio_ops.run_autopilot_doctor(auto_fix=False, check_auth=False)
        self.assertEqual(doc["health_score"], 100)
        dep_map = {d["id"]: d for d in doc["dependencies"]}
        self.assertIn("human_creator_craft", dep_map)
        self.assertTrue(dep_map["human_creator_craft"]["ok"])

        # sidecar.json 校验
        from runtime_env import SIDECAR_DAILY_MV_JSON
        sc_fp = SIDECAR_DAILY_MV_JSON
        if sc_fp.is_file():
            sc_data = json.loads(sc_fp.read_text(encoding="utf-8"))
            self.assertIn("humanize-copy", sc_data["args"][-1])
            self.assertIn("mcp(douyin-autopilot_douyin-autopilot/dy_humanize_copy)", sc_data["agent_permissions"]["access_grants"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
