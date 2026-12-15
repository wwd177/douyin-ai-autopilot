/**
 * Douyin Autopilot Studio — 触感材质、大表情面部特写与第一人称 POV 原语库 (tactile_surfaces.js)
 *
 * 沉淀自抖音 9 部 5.8k～125.4 万赞代码 MV 实图拉片的核心视觉武器：
 *  1. 显式 16-bit 棋盘格网点渐变 (drawDitherGrad) — 预缓存 Bayer Pattern，零性能损耗；
 *  2. 4 套离线程序化纸纹/肌理叠层 (applyPaperGrainOverlay: kraft / crayon / dot_notebook / watercolor)；
 *  3. 手工剪纸纯白轮廓 + 立体软投影包装器 (drawPaperCutout)；
 *  4. 4~6fps 手绘粗黑煮线微颤 (drawBoiledPath / wobbleOffset)；
 *  5. 占屏 60%~70% 破防面部大特写 (drawPortraitCloseup，支持含泪微笑高光泪滴、明黄雨伞与 4 流派渲染)；
 *  6. 0.0s 黄金开局第一人称桌面俯拍 POV (drawHandsPOV，木桌网点台灯 + 折纸星双手 + 星星罐 + 拍立得合照)。
 *
 * 任意单曲 custom_scene.js 均可直接导入：
 *   import {
 *     drawDitherGrad, applyPaperGrainOverlay, drawPaperCutout,
 *     drawBoiledPath, drawPortraitCloseup, drawHandsPOV
 *   } from "/vendor/tactile_surfaces.js";
 */

import { clamp, lerp, lerpHex, parseColorToRgb, px, pxCircle } from "./cinema_transitions.js";

// 确定性伪随机哈希（相同种子跨帧严格稳定，支持 4fps 煮线步进）
export function hash2d(a, b) {
  const s = Math.sin(a * 127.1 + b * 311.7) * 43758.5453123;
  return s - Math.floor(s);
}

export function wobbleOffset(seed, t = 0, fps = 5, amp = 1.6) {
  const step = Math.floor(Math.max(0, t) * Math.max(1, fps));
  const dx = (hash2d(seed * 1.7 + step * 13.3, 1.9) - 0.5) * 2.0 * amp;
  const dy = (hash2d(seed * 2.3 + step * 17.1, 7.3) - 0.5) * 2.0 * amp;
  return [dx, dy];
}

// ---------------------------------------------------------------------------
// 1. 显式 16-bit 棋盘格 / 4x4 Bayer 网点渐变 (预缓存 Pattern，极速渲染)
// ---------------------------------------------------------------------------
const BAYER_4X4 = [
  [0, 8, 2, 10],
  [12, 4, 14, 6],
  [3, 11, 1, 9],
  [15, 7, 13, 5],
];

const _ditherTileCache = new Map();
function _getDitherPattern(ctx, colorHex, level, dotScale) {
  const lv = clamp(Math.round(level), 1, 15);
  const sc = Math.max(1, Math.round(dotScale || 2));
  const key = `${colorHex}|${lv}|${sc}`;
  let tile = _ditherTileCache.get(key);
  if (!tile) {
    tile = document.createElement("canvas");
    tile.width = 4 * sc;
    tile.height = 4 * sc;
    const tctx = tile.getContext("2d");
    tctx.fillStyle = colorHex;
    for (let y = 0; y < 4; y++) {
      for (let x = 0; x < 4; x++) {
        if (BAYER_4X4[y][x] < lv) {
          tctx.fillRect(x * sc, y * sc, sc, sc);
        }
      }
    }
    if (_ditherTileCache.size > 512) _ditherTileCache.clear();
    _ditherTileCache.set(key, tile);
  }
  return ctx.createPattern(tile, "repeat");
}

/**
 * 经典 16-bit 显式棋盘网点渐变（对标百万赞像素风的复古网点空气感，替代平滑塑料渐变）。
 */
export function drawDitherGrad(ctx, y0, y1, cTop, cMid, cBot, x0 = 0, w = null, opts = {}) {
  const W = w != null ? w : (ctx.canvas ? ctx.canvas.width : 640);
  const dotScale = Math.max(1, Math.round(opts.dotScale || 2));
  const stops = [
    lerpHex(cTop, cTop, 0),
    lerpHex(cTop, cMid, 0.5),
    lerpHex(cMid, cMid, 0),
    lerpHex(cMid, cBot, 0.5),
    lerpHex(cBot, cBot, 0),
  ];
  const span = Math.max(1, y1 - y0);
  const segCount = stops.length - 1;
  const segH = span / segCount;

  for (let s = 0; s < segCount; s++) {
    const sy0 = Math.floor(y0 + s * segH);
    const sy1 = Math.ceil(y0 + (s + 1) * segH);
    const sh = Math.max(1, sy1 - sy0);
    // 先铺底色，再在过渡带叠加 3 阶显式棋盘网点带
    px(ctx, x0, sy0, W, sh, stops[s]);
    const bandLevels = [4, 8, 12];
    const ditherTop = sy0 + Math.floor(sh * 0.25);
    const ditherSpan = Math.max(3, sy1 - ditherTop);
    const bh = Math.ceil(ditherSpan / bandLevels.length);
    for (let b = 0; b < bandLevels.length; b++) {
      const by = ditherTop + Math.floor((b * ditherSpan) / bandLevels.length);
      const pat = _getDitherPattern(ctx, stops[s + 1], bandLevels[b], dotScale);
      if (pat) {
        ctx.save();
        ctx.fillStyle = pat;
        ctx.fillRect(Math.round(x0), by, Math.round(W), bh + 1);
        ctx.restore();
      }
    }
  }
}

/**
 * 径向显式网点光晕（适用于桌面暖台灯、雪夜路灯、窗光散射）。
 */
export function drawDitherHalo(ctx, cx, cy, radius, colorHex, opts = {}) {
  const dotScale = Math.max(1, Math.round(opts.dotScale || 2));
  const rings = opts.rings || [
    { r: 1.0, lv: 3 },
    { r: 0.76, lv: 6 },
    { r: 0.52, lv: 10 },
    { r: 0.30, lv: 14 },
  ];
  const hex = lerpHex(colorHex, colorHex, 0);
  for (const ring of rings) {
    const pat = _getDitherPattern(ctx, hex, ring.lv, dotScale);
    if (!pat) continue;
    ctx.save();
    ctx.beginPath();
    ctx.arc(Math.round(cx), Math.round(cy), Math.max(2, radius * ring.r), 0, Math.PI * 2);
    ctx.closePath();
    ctx.fillStyle = pat;
    ctx.fill();
    ctx.restore();
  }
}

// ---------------------------------------------------------------------------
// 2. 4 套离线程序化触感纸纹/肌理层 (零外部图片，按尺寸单次缓存)
// ---------------------------------------------------------------------------
const _grainCache = new Map();
function _buildPaperGrainCanvas(style, W, H) {
  const key = `${style}|${W}|${H}`;
  let c = _grainCache.get(key);
  if (c) return c;

  c = document.createElement("canvas");
  c.width = W;
  c.height = H;
  const g = c.getContext("2d");

  if (style === "dot_notebook") {
    // 温暖米白点阵手账纸（对标 87.8 万赞《麦恩莉》留白质感）
    g.fillStyle = "#f4efe1";
    g.fillRect(0, 0, W, H);
    const step = Math.max(10, Math.round(W / 44));
    g.fillStyle = "rgba(148, 134, 108, 0.34)";
    for (let y = step; y < H; y += step) {
      for (let x = step; x < W; x += step) {
        g.fillRect(x, y, 2, 2);
      }
    }
    // 叠加轻微纸纤维颗粒
    for (let i = 0; i < 900; i++) {
      const rx = Math.floor(hash2d(i, 11.1) * W);
      const ry = Math.floor(hash2d(i, 23.7) * H);
      g.fillStyle = i % 2 === 0 ? "rgba(120,104,80,0.06)" : "rgba(255,252,244,0.12)";
      g.fillRect(rx, ry, 2, 1);
    }
  } else if (style === "kraft") {
    // 温暖牛皮纸与纤维颗粒（对标 52.2 万赞手工剪纸底纹）
    const img = g.createImageData(W, H);
    const d = img.data;
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        const idx = (y * W + x) * 4;
        const n = hash2d(x * 0.85, y * 0.85);
        const fiber = Math.sin(y * 0.22 + hash2d(x * 0.1, y * 0.05) * 3.0) * 10;
        const v = clamp(Math.round(132 + (n - 0.5) * 78 + fiber), 0, 255);
        d[idx] = clamp(v + 12, 0, 255);
        d[idx + 1] = clamp(v + 5, 0, 255);
        d[idx + 2] = clamp(v - 10, 0, 255);
        d[idx + 3] = 255;
      }
    }
    g.putImageData(img, 0, 0);
  } else if (style === "crayon") {
    // 彩色蜡笔/油画棒粗糙颗粒纸纹（对标 27.6 万赞手绘绘本）
    const img = g.createImageData(W, H);
    const d = img.data;
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        const idx = (y * W + x) * 4;
        const coarse = hash2d(Math.floor(x / 2), Math.floor(y / 2));
        const fine = hash2d(x * 1.3, y * 1.3);
        const v = clamp(Math.round(126 + (coarse - 0.5) * 115 + (fine - 0.5) * 45), 0, 255);
        d[idx] = clamp(v + 8, 0, 255);
        d[idx + 1] = clamp(v + 2, 0, 255);
        d[idx + 2] = clamp(v - 6, 0, 255);
        d[idx + 3] = 255;
      }
    }
    g.putImageData(img, 0, 0);
  } else {
    // watercolor：水彩冷压棉纸柔和斑驳晕染
    g.fillStyle = "#888888";
    g.fillRect(0, 0, W, H);
    for (let i = 0; i < 42; i++) {
      const bx = hash2d(i, 3.1) * W;
      const by = hash2d(i, 8.7) * H;
      const br = (0.08 + hash2d(i, 15.2) * 0.22) * W;
      const gr = g.createRadialGradient(bx, by, 1, bx, by, br);
      const tone = i % 2 === 0 ? "rgba(225,232,245,0.16)" : "rgba(55,68,95,0.14)";
      gr.addColorStop(0, tone);
      gr.addColorStop(1, "rgba(136,136,136,0)");
      g.fillStyle = gr;
      g.beginPath();
      g.arc(bx, by, br, 0, Math.PI * 2);
      g.fill();
    }
    for (let i = 0; i < 1600; i++) {
      const rx = Math.floor(hash2d(i, 41.3) * W);
      const ry = Math.floor(hash2d(i, 57.9) * H);
      g.fillStyle = i % 2 === 0 ? "rgba(255,255,255,0.14)" : "rgba(20,28,48,0.14)";
      g.fillRect(rx, ry, 2, 2);
    }
  }

  if (_grainCache.size > 16) _grainCache.clear();
  _grainCache.set(key, c);
  return c;
}

/**
 * 为当前画布叠加触感纸纹层。
 * @param {CanvasRenderingContext2D} ctx
 * @param {object} opts { style: "kraft"|"crayon"|"dot_notebook"|"watercolor", alpha?: number, composite?: string }
 */
export function applyPaperGrainOverlay(ctx, opts = {}) {
  const W = ctx.canvas ? ctx.canvas.width : 640;
  const H = ctx.canvas ? ctx.canvas.height : 360;
  const style = opts.style || "kraft";
  const tile = _buildPaperGrainCanvas(style, W, H);
  ctx.save();
  if (style === "dot_notebook" && opts.asBackground) {
    ctx.globalAlpha = opts.alpha != null ? opts.alpha : 1.0;
    ctx.drawImage(tile, 0, 0);
  } else {
    ctx.globalCompositeOperation = opts.composite || "overlay";
    ctx.globalAlpha = opts.alpha != null ? opts.alpha : (style === "crayon" ? 0.22 : 0.14);
    ctx.drawImage(tile, 0, 0);
  }
  ctx.restore();
}

// ---------------------------------------------------------------------------
// 3. 手工剪纸纯白描边 + 软投影包装器 (drawPaperCutout)
// ---------------------------------------------------------------------------
let _cutBuf = null;
let _silBuf = null;
function _ensureCutBuffers(W, H) {
  if (!_cutBuf) _cutBuf = document.createElement("canvas");
  if (!_silBuf) _silBuf = document.createElement("canvas");
  if (_cutBuf.width !== W || _cutBuf.height !== H) {
    _cutBuf.width = W;
    _cutBuf.height = H;
  }
  if (_silBuf.width !== W || _silBuf.height !== H) {
    _silBuf.width = W;
    _silBuf.height = H;
  }
  return [_cutBuf, _silBuf];
}

/**
 * 任意绘制函数外包一层“手工剪纸白边 + 立体软投影”，零外部贴图做出《纸片马里奥》级剪纸拼贴质感。
 */
export function drawPaperCutout(ctx, drawShapeFn, opts = {}) {
  const W = ctx.canvas ? ctx.canvas.width : 640;
  const H = ctx.canvas ? ctx.canvas.height : 360;
  const borderWidth = opts.borderWidth != null ? opts.borderWidth : 3.2;
  const borderColor = opts.borderColor || "#f8f6f0";
  const shadowColor = opts.shadowColor || "rgba(30, 41, 59, 0.28)";
  const shadowBlur = opts.shadowBlur != null ? opts.shadowBlur : 7;
  const shadowOffsetX = opts.shadowOffsetX != null ? opts.shadowOffsetX : 2;
  const shadowOffsetY = opts.shadowOffsetY != null ? opts.shadowOffsetY : 4;

  const [cutC, silC] = _ensureCutBuffers(W, H);
  const cctx = cutC.getContext("2d");
  const sctx = silC.getContext("2d");
  cctx.clearRect(0, 0, W, H);
  sctx.clearRect(0, 0, W, H);

  drawShapeFn(cctx);

  // 用纯白（或暖米白）制作实心剪影用于外扩剪纸边
  sctx.save();
  sctx.drawImage(cutC, 0, 0);
  sctx.globalCompositeOperation = "source-in";
  sctx.fillStyle = borderColor;
  sctx.fillRect(0, 0, W, H);
  sctx.restore();

  // 第一遍：带立体阴影画外扩白边底
  ctx.save();
  ctx.shadowColor = shadowColor;
  ctx.shadowBlur = shadowBlur;
  ctx.shadowOffsetX = shadowOffsetX;
  ctx.shadowOffsetY = shadowOffsetY;
  const dirs = 12;
  for (let i = 0; i < dirs; i++) {
    const ang = (i / dirs) * Math.PI * 2;
    ctx.drawImage(silC, Math.cos(ang) * borderWidth, Math.sin(ang) * borderWidth);
  }
  ctx.restore();

  // 第二遍：无阴影加实白边并覆盖清晰本体
  ctx.save();
  for (let i = 0; i < dirs; i++) {
    const ang = (i / dirs) * Math.PI * 2;
    ctx.drawImage(silC, Math.cos(ang) * borderWidth, Math.sin(ang) * borderWidth);
  }
  ctx.drawImage(cutC, 0, 0);
  ctx.restore();
}

// ---------------------------------------------------------------------------
// 4. 4~6fps 手绘粗黑煮线微颤 (Line Boil)
// ---------------------------------------------------------------------------
export function drawBoiledPath(ctx, points, opts = {}) {
  if (!Array.isArray(points) || points.length < 2) return;
  const t = Number(opts.t || 0);
  const fps = Number(opts.fps || 5);
  const amp = Number(opts.amp != null ? opts.amp : 1.3);
  const seed = Number(opts.seed || 1);
  const close = Boolean(opts.close);

  ctx.save();
  ctx.beginPath();
  for (let i = 0; i < points.length; i++) {
    const [dx, dy] = wobbleOffset(seed * 31 + i * 7, t, fps, amp);
    const px0 = points[i][0] + dx;
    const py0 = points[i][1] + dy;
    if (i === 0) ctx.moveTo(px0, py0);
    else ctx.lineTo(px0, py0);
  }
  if (close) ctx.closePath();
  if (opts.fill) {
    ctx.fillStyle = opts.fill;
    ctx.fill();
  }
  if (opts.stroke !== false) {
    ctx.strokeStyle = opts.stroke || "#1e1b24";
    ctx.lineWidth = opts.lineWidth != null ? opts.lineWidth : 3.2;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.stroke();
  }
  ctx.restore();
}

// ---------------------------------------------------------------------------
// 5. 破防大表情面部特写 (占屏 60%~70%，对标 63.7 万赞《我不难过》01:29 名场面)
// ---------------------------------------------------------------------------
export function drawPortraitCloseup(ctx, cx, cy, scale = 1.0, opts = {}) {
  const {
    role = "girl",              // "girl" | "boy"
    emotion = "tear_smile",     // "tear_smile" | "sad" | "gentle_smile" | "surprise"
    t = 0,
    umbrellaColor = "#facc15",  // 传入 null 则不画前景雨伞
    hairClipColor = "#fbbf24",
    hairColor = null,
    skinColor = "#f5d7be",
    shirtColor = "#efe6d8",
    outlineColor = "#1a1720",
    boilFps = 5,
    tearProgress = null,        // [0,1] 可显式指定泪滴滑落位置，留空按 t 循环
    raindrops = true,
  } = opts || {};

  const isGirl = role === "girl";
  const hairCol = hairColor || (isGirl ? "#47332d" : "#242a3d");
  const blink = (Math.floor(t * 0.55) % 6 === 0) && ((t * 0.55) % 1 < 0.11);
  const [jx, jy] = wobbleOffset(42, t, boilFps, 0.9);
  const breathY = Math.sin(t * 2.4) * 2.2;

  ctx.save();
  ctx.translate(cx + jx, cy + jy + breathY);
  ctx.scale(scale, scale);

  // 背景柔和同心水彩光晕（烘托人物面部情绪焦点）
  const halo = ctx.createRadialGradient(0, -10, 20, 0, -10, 175);
  halo.addColorStop(0, "rgba(186, 210, 245, 0.16)");
  halo.addColorStop(0.55, "rgba(120, 150, 196, 0.08)");
  halo.addColorStop(1, "rgba(15, 23, 42, 0)");
  ctx.fillStyle = halo;
  ctx.beginPath();
  ctx.arc(0, -10, 175, 0, Math.PI * 2);
  ctx.fill();

  // 1. 肩颈与校服衣领
  ctx.lineWidth = 4.6;
  ctx.strokeStyle = outlineColor;
  ctx.lineJoin = "round";
  ctx.lineCap = "round";

  ctx.fillStyle = shirtColor;
  ctx.beginPath();
  ctx.moveTo(-76, 138);
  ctx.quadraticCurveTo(-72, 82, -24, 72);
  ctx.lineTo(24, 72);
  ctx.quadraticCurveTo(72, 82, 76, 138);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // 颈部与柔和颈影
  ctx.fillStyle = skinColor;
  ctx.beginPath();
  ctx.roundRect(-16, 48, 32, 34, 10);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = "rgba(156, 110, 88, 0.28)";
  ctx.fillRect(-13, 52, 26, 10);

  // 2. 后发剪影（包裹圆润绘本大头）
  ctx.fillStyle = hairCol;
  ctx.beginPath();
  if (isGirl) {
    ctx.moveTo(-98, 52);
    ctx.quadraticCurveTo(-112, -18, -88, -82);
    ctx.quadraticCurveTo(-50, -132, 0, -132);
    ctx.quadraticCurveTo(50, -132, 88, -82);
    ctx.quadraticCurveTo(112, -18, 98, 52);
    ctx.quadraticCurveTo(64, 68, 0, 62);
    ctx.quadraticCurveTo(-64, 68, -98, 52);
  } else {
    ctx.arc(0, -32, 92, Math.PI, 0);
    ctx.lineTo(88, 22);
    ctx.lineTo(-88, 22);
  }
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // 3. 大圆脸轮廓（大面积高可读性肤色）
  ctx.fillStyle = skinColor;
  ctx.beginPath();
  ctx.ellipse(0, -10, 78, 72, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // 4. 柔和腮红
  ctx.fillStyle = "rgba(244, 143, 148, 0.34)";
  ctx.beginPath();
  ctx.ellipse(-44, 14, 15, 8, 0, 0, Math.PI * 2);
  ctx.ellipse(44, 14, 15, 8, 0, 0, Math.PI * 2);
  ctx.fill();

  // 5. 前发刘海 + 暖黄发夹
  ctx.fillStyle = hairCol;
  ctx.beginPath();
  ctx.moveTo(-80, -32);
  ctx.quadraticCurveTo(-74, -108, 0, -110);
  ctx.quadraticCurveTo(74, -108, 80, -32);
  ctx.quadraticCurveTo(52, -38, 34, -56);
  ctx.quadraticCurveTo(16, -34, -4, -54);
  ctx.quadraticCurveTo(-28, -32, -48, -52);
  ctx.quadraticCurveTo(-64, -36, -80, -32);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  if (isGirl && hairClipColor) {
    ctx.fillStyle = hairClipColor;
    ctx.beginPath();
    ctx.roundRect(22, -64, 24, 9, 4);
    ctx.fill();
    ctx.lineWidth = 2.8;
    ctx.stroke();
    ctx.lineWidth = 4.6;
  }

  // 6. 眉毛（传达委屈/勉强微笑的关键！）
  ctx.lineWidth = 3.6;
  ctx.strokeStyle = "#3b2c27";
  if (emotion === "tear_smile" || emotion === "sad") {
    // 八字微蹙委屈眉
    ctx.beginPath();
    ctx.moveTo(-48, -28);
    ctx.quadraticCurveTo(-34, -34, -22, -38);
    ctx.moveTo(48, -28);
    ctx.quadraticCurveTo(34, -34, 22, -38);
    ctx.stroke();
  } else {
    ctx.beginPath();
    ctx.moveTo(-46, -34);
    ctx.quadraticCurveTo(-34, -40, -22, -34);
    ctx.moveTo(22, -34);
    ctx.quadraticCurveTo(34, -40, 46, -34);
    ctx.stroke();
  }

  // 7. 眼睛 + 湿润反光高光
  ctx.fillStyle = outlineColor;
  ctx.strokeStyle = outlineColor;
  if (blink) {
    ctx.lineWidth = 4.0;
    ctx.beginPath();
    ctx.moveTo(-42, -6); ctx.quadraticCurveTo(-32, 0, -22, -6);
    ctx.moveTo(22, -6); ctx.quadraticCurveTo(32, 0, 42, -6);
    ctx.stroke();
  } else {
    for (const ex of [-32, 32]) {
      ctx.beginPath();
      ctx.ellipse(ex, -6, 7.5, 9.5, 0, 0, Math.PI * 2);
      ctx.fill();
      // 湿润眼神双高光
      ctx.fillStyle = "#ffffff";
      ctx.beginPath();
      ctx.arc(ex - 2.5, -10, 2.6, 0, Math.PI * 2);
      ctx.fill();
      if (emotion === "tear_smile" || emotion === "sad") {
        ctx.fillStyle = "rgba(224, 242, 254, 0.85)";
        ctx.beginPath();
        ctx.arc(ex + 2.2, 0.5, 1.8, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.fillStyle = outlineColor;
    }
  }

  // 8. 嘴部表情（“我不难过”的含泪强撑微笑最具杀伤力！）
  ctx.lineWidth = 4.2;
  ctx.strokeStyle = outlineColor;
  ctx.beginPath();
  if (emotion === "tear_smile" || emotion === "gentle_smile") {
    ctx.moveTo(-12, 22);
    ctx.quadraticCurveTo(0, 34, 12, 22);
  } else if (emotion === "sad") {
    ctx.moveTo(-12, 30);
    ctx.quadraticCurveTo(0, 22, 12, 30);
  } else {
    ctx.arc(0, 26, 6, 0, Math.PI * 2);
  }
  ctx.stroke();

  // 9. 带纯白高光与泪痕的滑落泪滴（破防点睛！）
  if (emotion === "tear_smile" || emotion === "sad") {
    const tp = tearProgress != null ? clamp(tearProgress, 0, 1) : ((t * 0.42) % 1);
    const tearY = lerp(6, 52, tp);
    // 细微湿润泪痕
    ctx.strokeStyle = "rgba(186, 230, 253, 0.52)";
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.moveTo(-32, 4);
    ctx.lineTo(-32, tearY - 6);
    ctx.stroke();

    // 饱满水滴本体 + 高光点
    ctx.fillStyle = "rgba(186, 230, 253, 0.90)";
    ctx.strokeStyle = outlineColor;
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    ctx.moveTo(-32, tearY - 12);
    ctx.quadraticCurveTo(-24, tearY + 2, -32, tearY + 7);
    ctx.quadraticCurveTo(-40, tearY + 2, -32, tearY - 12);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = "#ffffff";
    ctx.beginPath();
    ctx.arc(-34.2, tearY - 1, 2.0, 0, Math.PI * 2);
    ctx.fill();
  }

  // 10. 前景明黄雨伞一角 + 举伞手与伞骨（90% 灰蓝中 10% 明黄视觉锚点！）
  if (umbrellaColor) {
    // 伞杆
    ctx.strokeStyle = "#5c3a21";
    ctx.lineWidth = 5.5;
    ctx.beginPath();
    ctx.moveTo(64, -142);
    ctx.lineTo(74, 82);
    ctx.quadraticCurveTo(76, 102, 58, 98);
    ctx.stroke();
    ctx.strokeStyle = outlineColor;
    ctx.lineWidth = 2.0;
    ctx.stroke();

    // 握伞圆手
    ctx.fillStyle = skinColor;
    ctx.strokeStyle = outlineColor;
    ctx.lineWidth = 4.0;
    ctx.beginPath();
    ctx.arc(73, 62, 13, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // 顶部入画的一角明黄雨伞
    ctx.fillStyle = umbrellaColor;
    ctx.strokeStyle = outlineColor;
    ctx.lineWidth = 4.5;
    ctx.beginPath();
    ctx.moveTo(-128, -148);
    ctx.quadraticCurveTo(-60, -172, 118, -142);
    ctx.quadraticCurveTo(60, -124, 18, -138);
    ctx.quadraticCurveTo(-36, -118, -82, -138);
    ctx.quadraticCurveTo(-108, -124, -128, -148);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }

  // 11. 前景高光下落水滴
  if (raindrops) {
    const drops = [
      [-92, -35], [58, -88], [108, -42], [-108, 42],
    ];
    for (let i = 0; i < drops.length; i++) {
      const dy = ((t * 58 + i * 37) % 140) - 70;
      const dx = drops[i][0];
      const ry = drops[i][1] + dy;
      ctx.fillStyle = "rgba(224, 242, 254, 0.82)";
      ctx.beginPath();
      ctx.moveTo(dx, ry - 9);
      ctx.quadraticCurveTo(dx + 5, ry + 1, dx, ry + 5);
      ctx.quadraticCurveTo(dx - 5, ry + 1, dx, ry - 9);
      ctx.fill();
    }
  }

  ctx.restore();
}

// ---------------------------------------------------------------------------
// 6. 125.4 万赞封神开局：第一人称俯拍木桌折纸星 POV (drawHandsPOV)
// ---------------------------------------------------------------------------
export function drawHandsPOV(ctx, opts = {}) {
  const W = ctx.canvas ? ctx.canvas.width : 640;
  const H = ctx.canvas ? ctx.canvas.height : 360;
  const {
    t = 0,
    title = "",
    subtitle = "",
    starColors = ["#fda4af", "#fde047", "#93c5fd", "#c4b5fd"],
    dotScale = 2,
  } = opts || {};

  // 1. 暖棕木纹桌面 + 显式网点渐暗（绝非塑料单色）
  drawDitherGrad(ctx, 0, H, "#4a3324", "#5c3f2c", "#3b261b", 0, W, { dotScale });
  // 水平木纹板缝
  for (let y = 26; y < H; y += 32) {
    px(ctx, 0, y, W, 2, "rgba(28, 16, 10, 0.35)");
    px(ctx, 0, y + 2, W, 1, "rgba(180, 140, 100, 0.12)");
  }

  // 2. 右上温暖台灯光晕（显式棋盘网点径向渐变！）
  drawDitherHalo(ctx, W * 0.72, H * 0.38, Math.round(W * 0.24), "#f5d08a", {
    dotScale,
    rings: [
      { r: 1.0, lv: 2 },
      { r: 0.75, lv: 5 },
      { r: 0.50, lv: 9 },
    ],
  });

  // 右上复古台灯灯罩边缘
  pxCircle(ctx, W * 0.85, H * 0.14, 34, "#1e1b24");
  pxCircle(ctx, W * 0.85, H * 0.14, 30, "#c85a68");
  pxCircle(ctx, W * 0.83, H * 0.19, 20, "#f5d08a");

  // 3. 装满折纸星星的像素玻璃碗
  const bx = Math.round(W * 0.67);
  const by = Math.round(H * 0.36);
  pxCircle(ctx, bx + 4, by + 6, 40, "rgba(15, 10, 8, 0.35)");
  pxCircle(ctx, bx, by, 40, "#334155");
  pxCircle(ctx, bx, by, 37, "#cbd5e1");
  pxCircle(ctx, bx, by, 32, "#64748b");
  pxCircle(ctx, bx, by, 28, "#8fa4b8");
  // 碗里缤纷折纸星星
  const bowlStars = [
    [-12, -8, 0], [8, -10, 1], [-4, 4, 2], [12, 6, 3], [-14, 10, 1], [2, -14, 0], [16, -2, 2],
  ];
  for (const [sx, sy, ci] of bowlStars) {
    const col = starColors[ci % starColors.length];
    px(ctx, bx + sx - 4, by + sy - 2, 8, 4, col);
    px(ctx, bx + sx - 2, by + sy - 4, 4, 8, col);
    px(ctx, bx + sx - 1, by + sy - 1, 2, 2, "#fffbeb");
  }

  // 4. 桌角双人拍立得像素合影（瞬间拉起故事感与恋爱情节锚点！）
  const px0 = Math.round(W * 0.75);
  const py0 = Math.round(H * 0.42);
  ctx.save();
  ctx.translate(px0, py0);
  ctx.rotate(0.06);
  px(ctx, 4, 6, 86, 104, "rgba(15, 10, 8, 0.38)");
  px(ctx, -2, -2, 90, 108, "#1e1b24");
  px(ctx, 0, 0, 86, 104, "#f4f1ea");
  px(ctx, 8, 8, 70, 72, "#7dd3fc");
  px(ctx, 8, 54, 70, 26, "#4ade80");
  // 合影里的两个呆萌大头小人
  px(ctx, 18, 36, 20, 18, "#1e293b"); // 男生头
  px(ctx, 20, 40, 16, 12, "#f5d7be");
  px(ctx, 23, 44, 3, 3, "#0f172a"); px(ctx, 30, 44, 3, 3, "#0f172a");
  px(ctx, 20, 54, 16, 18, "#3b82f6");
  px(ctx, 46, 36, 20, 18, "#451a03"); // 女生头
  px(ctx, 48, 40, 16, 12, "#f5d7be");
  px(ctx, 51, 44, 3, 3, "#0f172a"); px(ctx, 58, 44, 3, 3, "#0f172a");
  px(ctx, 48, 54, 16, 18, "#fb7185");
  ctx.restore();

  // 5. 桌上散落的彩纸条与几颗星星
  const stripY = Math.round(H * 0.72);
  px(ctx, W * 0.34, stripY, 64, 6, "#fda4af");
  px(ctx, W * 0.36, stripY + 9, 54, 6, "#93c5fd");
  px(ctx, W * 0.62, stripY - 4, 10, 10, "#fde047");

  // 6. 底部伸入的第一人称折纸星双手（随时间轻柔折叠律动！）
  const foldAnim = Math.sin(t * 4.5) * 4;
  const handMidX = Math.round(W * 0.50);
  const handTopY = Math.round(H * 0.53 + Math.sin(t * 2.2) * 3);

  // 左臂与右臂（莫兰迪灰蓝袖子 + 粗黑像素边）
  drawBoiledPath(
    ctx,
    [[handMidX - 68, H + 10], [handMidX - 24, handTopY + 12], [handMidX - 4, handTopY + 18], [handMidX - 36, H + 10]],
    { t, fps: 4, amp: 0.7, close: true, fill: "#607d9e", stroke: "#1e1b24", lineWidth: 3.5, seed: 11 }
  );
  drawBoiledPath(
    ctx,
    [[handMidX + 68, H + 10], [handMidX + 24, handTopY + 12], [handMidX + 4, handTopY + 18], [handMidX + 36, H + 10]],
    { t, fps: 4, amp: 0.7, close: true, fill: "#607d9e", stroke: "#1e1b24", lineWidth: 3.5, seed: 19 }
  );

  // 正在折叠中的发光粉色纸星星
  px(ctx, handMidX - 10, handTopY - 8, 20, 14, "#fda4af");
  px(ctx, handMidX - 6, handTopY - 12, 12, 22, "#fb7185");
  // 双手圆手掌
  pxCircle(ctx, handMidX - 16 + foldAnim * 0.35, handTopY + 8, 13, "#1e1b24");
  pxCircle(ctx, handMidX - 16 + foldAnim * 0.35, handTopY + 8, 10, "#f5d7be");
  pxCircle(ctx, handMidX + 16 - foldAnim * 0.35, handTopY + 8, 13, "#1e1b24");
  pxCircle(ctx, handMidX + 16 - foldAnim * 0.35, handTopY + 8, 10, "#f5d7be");

  // 7. 左侧极简大号白底黑边片名（对标 125.4 万赞「于是」醒目开局！）
  if (title) {
    ctx.save();
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    const tx = Math.round(W * 0.09);
    const ty = Math.round(H * 0.34);
    ctx.font = '900 58px "Microsoft YaHei UI", "SimHei", sans-serif';
    ctx.lineWidth = 8;
    ctx.lineJoin = "round";
    ctx.strokeStyle = "#1e1b24";
    ctx.strokeText(title, tx, ty);
    ctx.fillStyle = "#fffdf5";
    ctx.fillText(title, tx, ty);
    if (subtitle) {
      ctx.font = '600 15px "Microsoft YaHei UI", sans-serif';
      ctx.fillStyle = "#fde68a";
      ctx.fillText(subtitle, tx + 4, ty + 44);
    }
    ctx.restore();
  }
}

if (typeof window !== "undefined") {
  window.TactileSurfaces = {
    hash2d,
    wobbleOffset,
    drawDitherGrad,
    drawDitherHalo,
    applyPaperGrainOverlay,
    drawPaperCutout,
    drawBoiledPath,
    drawPortraitCloseup,
    drawHandsPOV,
  };
}
