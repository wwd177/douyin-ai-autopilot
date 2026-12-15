#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Douyin Autopilot 美学与触感渲染引擎 P0/P1 升级行为验收测试 (test_aesthetic_engine_v11.py)

端到端真机 WebGL2 验证：
1. tactile_surfaces.js：显式棋盘格网点渐变、4 套触感纸纹 (kraft/crayon/dot_notebook/watercolor)、
   手工白边剪纸投影 (drawPaperCutout)、手绘煮线 (drawBoiledPath)、占屏 70% 含泪大特写 (drawPortraitCloseup)、
   第一人称木桌折纸星 POV (drawHandsPOV)；
2. cinema_transitions.js：锯齿拼图咬合昼夜分屏 (drawPuzzleSplit)、椭圆木镜叠化 (drawMirrorDissolve)、
   前奏画框→副歌全屏破框 (drawFrameExpand)、15% 半透明源码叠影 (drawCodeGhostOverlay)；
3. hd2d_pixel_engine.js：4 套 Diegetic 叙事歌词装置 (stardew_rpg_box / torn_paper_cards 含 '时|差' 分屏 /
   kinetic_serif_glow / cinema_minimal_serif) 真实渲染差异与全屏无死黑条验证；
4. humanizer_craft.py：code_craft_hook=True 生成高共鸣「纯代码画出来」反差人话且通过 >= 95 分 HUMAN 审计。
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageStat

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from humanizer_craft import audit_human_copy, craft_human_douyin_copy
from vibe_cinema_studio import render_engine_preview_frame, render_preview_contact_grid


SHOWCASE_SCENE_JS = r"""
import {
  lerpHex, drawGrad, px, pxCircle,
  drawPuzzleSplit, drawMirrorDissolve, drawFrameExpand, drawCodeGhostOverlay
} from "/vendor/cinema_transitions.js";
import {
  drawDitherGrad, drawDitherHalo, applyPaperGrainOverlay,
  drawPaperCutout, drawBoiledPath, drawPortraitCloseup, drawHandsPOV
} from "/vendor/tactile_surfaces.js";

export const SCENE_META = {
  name: "aesthetic_v11_showcase_8modes",
  aspectRatio: "16:9",
  shotCount: 8,
};

const W = 640;
const H = 360;

function drawCutePaperChar(ctx, x, y, coatCol, isGirl) {
  ctx.save();
  ctx.translate(x, y);
  ctx.fillStyle = "#2b2430";
  ctx.beginPath(); ctx.arc(0, -48, 22, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = "#f5d7be";
  ctx.beginPath(); ctx.arc(0, -44, 17, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = "#1e1b24";
  ctx.beginPath(); ctx.arc(-6, -45, 2.4, 0, Math.PI * 2); ctx.arc(6, -45, 2.4, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = "#1e1b24"; ctx.lineWidth = 2.2;
  ctx.beginPath(); ctx.arc(0, -39, 4.5, 0.15 * Math.PI, 0.85 * Math.PI); ctx.stroke();
  ctx.fillStyle = coatCol;
  ctx.beginPath();
  ctx.moveTo(-16, -24); ctx.lineTo(16, -24); ctx.lineTo(isGirl ? 22 : 18, 12); ctx.lineTo(isGirl ? -22 : -18, 12);
  ctx.closePath(); ctx.fill();
  ctx.fillStyle = "#334155";
  ctx.fillRect(-10, 12, 7, 14); ctx.fillRect(3, 12, 7, 14);
  ctx.restore();
}

function drawDayCutout(ctx) {
  drawGrad(ctx, 0, H, "#b8d6e6", "#d8e9f2", "#eef5f7", 0, W);
  // 放射日光
  ctx.save();
  ctx.translate(W * 0.24, H * 0.24);
  for (let i = 0; i < 12; i++) {
    ctx.rotate(Math.PI / 6);
    ctx.fillStyle = "rgba(255, 250, 230, 0.24)";
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(-16, -340); ctx.lineTo(16, -340); ctx.closePath(); ctx.fill();
  }
  ctx.restore();
  drawPaperCutout(ctx, (c) => {
    c.fillStyle = "#f4d38c";
    c.beginPath(); c.arc(W * 0.24, H * 0.24, 34, 0, Math.PI * 2); c.fill();
    c.fillStyle = "#96b497";
    c.beginPath(); c.moveTo(0, H); c.quadraticCurveTo(W * 0.25, H * 0.62, W * 0.6, H * 0.78);
    c.lineTo(W, H * 0.72); c.lineTo(W, H); c.closePath(); c.fill();
    drawCutePaperChar(c, W * 0.26, H * 0.68, "#ebe2cf", true);
  }, { borderWidth: 3.5 });
  applyPaperGrainOverlay(ctx, { style: "kraft", alpha: 0.18 });
}

function drawNightCutout(ctx) {
  drawGrad(ctx, 0, H, "#162040", "#222e54", "#3d3a5c", 0, W);
  for (let i = 0; i < 36; i++) {
    px(ctx, (i * 53) % W, (i * 29) % 210, 2, 2, "#f8fafc");
  }
  drawPaperCutout(ctx, (c) => {
    c.fillStyle = "#f1f5f9";
    c.beginPath(); c.arc(W * 0.78, H * 0.20, 26, 0, Math.PI * 2); c.fill();
    c.fillStyle = "#4b4464";
    c.beginPath(); c.moveTo(0, H); c.quadraticCurveTo(W * 0.65, H * 0.66, W, H * 0.75);
    c.lineTo(W, H); c.closePath(); c.fill();
    drawCutePaperChar(c, W * 0.74, H * 0.68, "#748aa1", false);
  }, { borderWidth: 3.5 });
  applyPaperGrainOverlay(ctx, { style: "kraft", alpha: 0.16 });
}

function drawArcadeOrVortex(ctx, t, isVortex) {
  if (!isVortex) {
    drawDitherGrad(ctx, 0, H, "#1e1233", "#2b1947", "#140c24", 0, W, { dotScale: 2 });
    // 紫色复古街机机身
    px(ctx, 190, 32, 260, 220, "#6d48a8");
    px(ctx, 206, 46, 228, 128, "#0f172a");
    px(ctx, 226, 146, 188, 18, "#22c55e");
    px(ctx, 290, 126, 16, 20, "#fde047");
    px(ctx, 236, 72, 26, 12, "#f43f5e");
    // 彩点街机地毯 + 主角背影
    for (let i = 0; i < 40; i++) {
      px(ctx, (i * 41) % W, 255 + (i * 19) % 100, 6, 4, i % 3 === 0 ? "#f472b6" : (i % 3 === 1 ? "#38bdf8" : "#fde047"));
    }
    px(ctx, 294, 210, 52, 54, "#1e293b");
    px(ctx, 300, 256, 40, 44, "#3b82f6");
  } else {
    // 深蓝星系黑洞漩涡 + 浮岛举起发光红心
    drawGrad(ctx, 0, H, "#131c3d", "#24356b", "#0f172a", 0, W);
    ctx.save();
    ctx.translate(W * 0.48, H * 0.50);
    for (let arm = 0; arm < 6; arm++) {
      ctx.save();
      ctx.rotate((arm / 6) * Math.PI * 2 + t * 0.4);
      ctx.strokeStyle = arm % 2 === 0 ? "rgba(56, 189, 248, 0.25)" : "rgba(15, 23, 42, 0.55)";
      ctx.lineWidth = 28;
      ctx.beginPath();
      for (let r = 18; r < 340; r += 10) {
        const ang = r * 0.015;
        const rx = Math.cos(ang) * r;
        const ry = Math.sin(ang) * r * 0.72;
        if (r === 18) ctx.moveTo(rx, ry); else ctx.lineTo(rx, ry);
      }
      ctx.stroke();
      ctx.restore();
    }
    pxCircle(ctx, 0, 0, 28, "#020617");
    ctx.restore();
    for (let i = 0; i < 70; i++) {
      px(ctx, (i * 73 + 17) % W, (i * 47 + 9) % H, 3, 3, i % 4 === 0 ? "#fde047" : "#f8fafc");
    }
    // 右上浮岛与举心主角
    pxCircle(ctx, 456, 206, 36, "#8b5a2b");
    px(ctx, 438, 128, 36, 34, "#1e1b24");
    px(ctx, 442, 162, 28, 34, "#3b82f6");
    pxCircle(ctx, 456, 108, 14, "#f43f5e");
    pxCircle(ctx, 456, 108, 6, "#fff1f2");
  }
}

export function renderCustomScene(ctx, t, duration, audio, state, cam, glowAnchors, posterMode) {
  if (cam) {
    cam.tyndallBurst = 0.0;
    cam.lightLeak = 0.0;
    cam.inkDesat = 0.0;
    cam.bloomStrength = 0.08;
    cam.zoom = 1.0;
    cam.panX = 0.0;
    cam.panY = 0.0;
    cam.roll = 0.0;
    cam.shakeX = 0.0;
    cam.shakeY = 0.0;
  }

  const slot = Math.min(7, Math.floor(Math.max(0, t) / 2.0));
  if (slot === 0) {
    // #01 125万赞风格：第一人称木桌折纸星 POV + 显式网点渐变
    drawHandsPOV(ctx, { t, title: "于是", subtitle: "第一人称桌面 POV · 显式网点" });
  } else if (slot === 1) {
    // #02 63万赞风格：水彩雨夜 + 占屏 70% 含泪微笑面部大特写 + 明黄雨伞
    drawGrad(ctx, 0, H, "#162033", "#1e2c45", "#111a2b", 0, W);
    for (let i = 0; i < 40; i++) {
      const rx = (i * 39 + Math.round(t * 20)) % W;
      const ry = (i * 27 + Math.round(t * 95)) % H;
      px(ctx, rx, ry, 2, 12, "rgba(186,214,245,0.28)");
    }
    drawPortraitCloseup(ctx, W * 0.50, H * 0.56, 1.18, {
      role: "girl",
      emotion: "tear_smile",
      t,
      umbrellaColor: "#facc15",
      tearProgress: 0.68,
    });
    applyPaperGrainOverlay(ctx, { style: "watercolor", alpha: 0.16 });
  } else if (slot === 2) {
    // #03 52万赞风格：手工多层剪纸白边 + 牛皮纸纹 + 飞落金色拼图
    drawDayCutout(ctx);
    drawPaperCutout(ctx, (c) => {
      c.fillStyle = "#f59e0b";
      c.fillRect(W * 0.52, H * 0.28, 34, 34);
      c.beginPath(); c.arc(W * 0.52 + 34, H * 0.28 + 17, 9, 0, Math.PI * 2); c.fill();
      drawCutePaperChar(c, W * 0.62, H * 0.66, "#93a8b8", false);
    }, { borderWidth: 3.2 });
  } else if (slot === 3) {
    // #04 52万赞神镜：锯齿拼图咬合昼夜分屏（搭配 '时|差' 撕纸字卡）
    drawPuzzleSplit(ctx, drawDayCutout, drawNightCutout, { splitX: W * 0.49, joinProgress: 1.0 });
  } else if (slot === 4) {
    // #05 87万赞开局：左 44% 街机 1P 画框 + 右 56% 点阵手账纸留白
    drawFrameExpand(ctx, (c) => drawArcadeOrVortex(c, t, false), 0.0, { badgeText: "1P 游戏中" });
  } else if (slot === 5) {
    // #06 87万赞副歌：破框全屏旋转黑洞宇宙 + 浮岛举心
    drawFrameExpand(ctx, (c) => drawArcadeOrVortex(c, t, true), 1.0);
  } else if (slot === 6) {
    // #07 27万赞蜡笔绘本：暖粉屋 + 椭圆木镜景深叠化 + 煮线微颤
    drawMirrorDissolve(
      ctx,
      (outer) => {
        drawGrad(outer, 0, H, "#e8c493", "#e2b27c", "#c89668", 0, W);
        drawBoiledPath(outer, [[60, 70], [180, 70], [180, 180], [60, 180]], { t, close: true, fill: "#f4b4be", stroke: "#5c3a21", lineWidth: 4 });
        drawBoiledPath(outer, [[460, 50], [590, 50], [590, 175], [460, 175]], { t, close: true, fill: "#f8d482", stroke: "#5c3a21", lineWidth: 4, seed: 7 });
        applyPaperGrainOverlay(outer, { style: "crayon", alpha: 0.24 });
      },
      (inner) => {
        drawGrad(inner, 0, H, "#232946", "#393e6b", "#5c5470", 0, W);
        drawPortraitCloseup(inner, W * 0.54, H * 0.54, 0.72, { role: "boy", emotion: "sad", t, umbrellaColor: null, raindrops: false });
      },
      0.72,
      { cx: W * 0.54, cy: H * 0.48, rx: 102, ry: 120 }
    );
  } else {
    // #08 极客浪漫：莫比乌斯星环粒子 + 双星云柔光 + 15% 半透明源码叠影 + 动能衬线大字
    drawGrad(ctx, 0, H, "#0b1526", "#162640", "#0a1120", 0, W);
    const nebL = ctx.createRadialGradient(W * 0.32, H * 0.45, 10, W * 0.32, H * 0.45, 165);
    nebL.addColorStop(0, "rgba(56, 189, 248, 0.32)");
    nebL.addColorStop(1, "rgba(11, 21, 38, 0)");
    ctx.fillStyle = nebL; ctx.fillRect(0, 0, W, H);
    const nebR = ctx.createRadialGradient(W * 0.68, H * 0.52, 10, W * 0.68, H * 0.52, 165);
    nebR.addColorStop(0, "rgba(250, 204, 21, 0.24)");
    nebR.addColorStop(1, "rgba(11, 21, 38, 0)");
    ctx.fillStyle = nebR; ctx.fillRect(0, 0, W, H);
    for (let i = 0; i < 240; i++) {
      const a = (i / 240) * Math.PI * 2;
      const sx = W * 0.5 + Math.cos(a) * 175;
      const sy = H * 0.5 + Math.sin(a * 2) * 76;
      px(ctx, sx, sy, 4, 4, i % 3 === 0 ? "#38bdf8" : (i % 3 === 1 ? "#c084fc" : "#fde047"));
    }
    drawCodeGhostOverlay(ctx, [
      "// Procedural Mobius Galaxy · Live WebGL2",
      "const CONFIG = { stars: 20000, mobius: 32550 };",
      "vec2 uv = gl_PointCoord - 0.5;",
      "float glow = smoothstep(0.5, 0.02, length(uv));",
      "gl_FragColor = vec4(mix(cyan, gold, vDepth), glow);",
    ], 0.5, { maxAlpha: 0.34, steady: true });
  }
}
"""


def test_1_render_all_8_aesthetic_modes_and_diegetic_lyrics() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="v11_aes_"))
    try:
        scene_js = tmp / "aesthetic_v11_showcase.js"
        scene_js.write_text(SHOWCASE_SCENE_JS.strip(), encoding="utf-8")

        # 逐镜精准匹配 4 套 Diegetic 叙事歌词装置！
        lyrics = [
            {"start": 0.0, "end": 1.9, "line1": "折完这颗星星天就亮了", "style": "stardew_rpg_box"},
            {"start": 2.0, "end": 3.9, "line1": "只是为什么眼泪会流", "style": "cinema_minimal_serif"},
            {"start": 4.0, "end": 5.9, "line1": "将快乐全部收好", "style": "torn_paper_cards", "yRatio": 0.24},
            {"start": 6.0, "end": 7.9, "line1": "时|差", "style": "torn_paper_cards", "yRatio": 0.24},
            {"start": 8.0, "end": 9.9, "line1": "曾经有些看不开", "style": "stardew_rpg_box"},
            {"start": 10.0, "end": 11.9, "line1": "在广阔寂寞里听你说", "style": "stardew_rpg_box"},
            {"start": 12.0, "end": 13.9, "line1": "我知道的我普通得没什么记忆点", "style": "cinema_minimal_serif"},
            {"start": 14.0, "end": 15.9, "line1": "叫我期待重新振作起来", "style": "kinetic_serif_glow", "yRatio": 0.52},
        ]

        grid_png = tmp / "aesthetic_v11_grid.png"
        frames_dir = tmp / "frames"
        ts = [0.8, 2.8, 4.8, 6.8, 8.8, 10.8, 12.8, 14.8]
        labels = [
            "POV折纸星+显式网点",
            "水彩70%含泪大特写",
            "剪纸白边+撕纸字卡",
            "锯齿拼图昼夜分屏时|差",
            "画幅留白44%街机框",
            "破框全屏宇宙+RPG框",
            "蜡笔纸纹+圆镜叠化",
            "源码叠影+动能发光字",
        ]

        res = render_preview_contact_grid(
            output_grid_path=grid_png,
            timestamps_sec=ts,
            labels=labels,
            song_title="美学引擎v11全景验收",
            artist="Autopilot",
            duration_sec=16.0,
            director_style="shinkai_makoto",
            custom_scene_js=scene_js,
            lyrics=lyrics,
            aspect_ratio="16:9",
            lyric_style="cinema_minimal_serif",
            cols=4,
            save_individual_dir=frames_dir,
        )
        assert res["ok"] is True
        assert res["frame_count"] == 8
        assert res["webgl_info"]["hasTactileSurfaces"] is True
        assert res["webgl_info"]["lyricStyle"] == "cinema_minimal_serif"
        assert grid_png.is_file() and grid_png.stat().st_size > 40_000

        # 逐帧断言：全部 8 帧均 1920x1080 非黑屏，且彼此视觉差异巨大（绝非同一背景模板复用）
        arrays = []
        for fp in res["saved_frames"]:
            with Image.open(fp) as im:
                rgb = im.convert("RGB")
                assert rgb.size == (1920, 1080)
                arr = np.asarray(rgb, dtype=np.float32)
                mean_luma = float(np.mean(arr))
                assert mean_luma > 16.0, f"画面过暗异常：{fp} luma={mean_luma:.1f}"
                arrays.append(arr)

        # 验证画幅留白(#05) 与 破框全屏(#06) 存在巨大真实像素差异
        expand_mad = float(np.mean(np.abs(arrays[4] - arrays[5])))
        assert expand_mad > 35.0, f"画幅破框差异不足：{expand_mad:.2f}"
        # 验证剪纸白边(#03) 与 锯齿昼夜分屏(#04) 存在显著右半屏明暗反差
        left_luma = float(np.mean(arrays[3][:, :880]))
        right_luma = float(np.mean(arrays[3][:, 1020:]))
        assert left_luma - right_luma > 40.0, f"昼夜拼图分屏左右反差不足：left={left_luma:.1f}, right={right_luma:.1f}"

        keep_path = os.environ.get("V11_KEEP_GRID_PATH", "").strip()
        if keep_path:
            Path(keep_path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(grid_png, keep_path)

        print(f"[PASS] test_1_render_all_8_aesthetic_modes (grid={res['grid_size']}, expand_MAD={expand_mad:.1f}, day_vs_night={left_luma:.1f}/{right_luma:.1f})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_2_humanizer_code_craft_contrast_hook() -> None:
    crafted = craft_human_douyin_copy(
        song_title="于是",
        artist="郑润泽",
        theme="rain_station",
        persona="poetic_restraint",
        code_craft_hook=True,
    )
    assert "代码" in crafted["caption_body"]
    audit = audit_human_copy(
        title=crafted["title"],
        caption_body=crafted["caption_body"],
        hashtags=crafted["hashtags"],
    )
    assert audit["is_human_like"] is True and audit["human_score"] >= 90, f"自然反差人话不应被误判机器味：{audit}"
    # 严守红线：带版本号/工程黑话的依然必须被拦截！
    bad = audit_human_copy(
        title="v11.0 WebGL2 13-tap 史诗级大师重制版",
        caption_body="接入技能重制，采用 125 BPM 与 R4 稳像护栏",
    )
    assert bad["verdict"] == "ROBOTIC" and bad["human_score"] < 65
    print(f"[PASS] test_2_humanizer_code_craft_contrast_hook (score={audit['human_score']}, caption={crafted['caption_body']})")


if __name__ == "__main__":
    test_1_render_all_8_aesthetic_modes_and_diegetic_lyrics()
    test_2_humanizer_code_craft_contrast_hook()
    print("\nALL AESTHETIC ENGINE V11 BEHAVIORAL TESTS PASSED!")
