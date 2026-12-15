/**
 * Douyin Autopilot Studio — 电影级离屏无缝物理转场与视觉原语标准库 (cinema_transitions.js)
 *
 * 沉淀自《跳楼机》《中间人》《东京不太热》三部 16:9 像素微电影实战：
 *  1. 6 种真正双缓冲物理无缝转场（whip_pan / train_wipe / iris_zoom / glitch_slice / diagonal_blade / dissolve_glow）；
 *  2. 彻底根治 rgb() 嵌套导致的渐变变黑问题（parseColorToRgb + 返回 #rrggbb 的安全 lerpHex 与 drawGrad）；
 *  3. 通用时间轴调度器 renderTimelineWithTransitions，一行代码驱动任意多镜长片无缝衔接；
 *  4. 0.0s 电影级开局钩子运镜辅助（aerial_dive / hitchcock_vertigo / bullet_time）。
 *
 * 任意单曲 custom_scene.js 均可通过如下方式直接导入复用：
 *   import {
 *     lerpHex, drawGrad, px, pxCircle, pxLine,
 *     drawSeamlessTransition, renderTimelineWithTransitions, applyOpeningHookCamera
 *   } from "/vendor/cinema_transitions.js";
 */

export const TRANSITION_TYPES = Object.freeze([
  "whip_pan",
  "train_wipe",
  "iris_zoom",
  "glitch_slice",
  "diagonal_blade",
  "dissolve_glow",
  "none",
]);

export const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
export const lerp = (a, b, t) => a + (b - a) * t;

export function smoothstep(a, b, x) {
  const t = clamp((x - a) / Math.max(1e-6, b - a), 0, 1);
  return t * t * (3 - 2 * t);
}

export function easeOutCubic(x) {
  return 1 - Math.pow(1 - clamp(x, 0, 1), 3);
}

export function easeInOutCubic(x) {
  const t = clamp(x, 0, 1);
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

/**
 * 兼容解析 #rrggbb / #rgb / rgb(r,g,b) / rgba(r,g,b,a)，绝不返回 NaN。
 */
export function parseColorToRgb(color) {
  const raw = String(color || "#000000").trim();
  if (raw.startsWith("#")) {
    let hex = raw.slice(1);
    if (hex.length === 3) {
      hex = hex[0] + hex[0] + hex[1] + hex[1] + hex[2] + hex[2];
    }
    const n = parseInt(hex.slice(0, 6), 16);
    if (Number.isFinite(n)) {
      return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
    }
  }
  const m = raw.match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)/i);
  if (m) {
    return [
      clamp(Math.round(Number(m[1])), 0, 255),
      clamp(Math.round(Number(m[2])), 0, 255),
      clamp(Math.round(Number(m[3])), 0, 255),
    ];
  }
  return [12, 18, 34];
}

function _toHex2(n) {
  return clamp(Math.round(n), 0, 255).toString(16).padStart(2, "0");
}

/**
 * 安全颜色插值：兼容 #hex 与 rgb(...) 输入，始终输出标准 #rrggbb 十六进制，支持任意多层嵌套。
 */
export function lerpHex(colorA, colorB, t) {
  const u = clamp(t, 0, 1);
  const [r1, g1, b1] = parseColorToRgb(colorA);
  const [r2, g2, b2] = parseColorToRgb(colorB);
  const r = lerp(r1, r2, u);
  const g = lerp(g1, g2, u);
  const b = lerp(b1, b2, u);
  return `#${_toHex2(r)}${_toHex2(g)}${_toHex2(b)}`;
}

export function px(ctx, x, y, w, h, color) {
  ctx.fillStyle = color;
  ctx.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
}

export function pxCircle(ctx, cx, cy, r, color) {
  ctx.fillStyle = color;
  const x0 = Math.round(cx);
  const y0 = Math.round(cy);
  const ri = Math.round(r);
  if (ri <= 0) return;
  const r2 = ri * ri;
  for (let dy = -ri; dy <= ri; dy++) {
    const dx = Math.floor(Math.sqrt(Math.max(0, r2 - dy * dy)));
    ctx.fillRect(x0 - dx, y0 + dy, dx * 2 + 1, 1);
  }
}

export function pxLine(ctx, x0, y0, x1, y1, color, thick = 1) {
  ctx.fillStyle = color;
  let ax = Math.round(x0);
  let ay = Math.round(y0);
  const bx = Math.round(x1);
  const by = Math.round(y1);
  const dx = Math.abs(bx - ax);
  const dy = Math.abs(by - ay);
  const sx = ax < bx ? 1 : -1;
  const sy = ay < by ? 1 : -1;
  let err = dx - dy;
  const half = Math.floor(thick / 2);
  let guard = 0;
  while (guard++ < 1600) {
    ctx.fillRect(ax - half, ay - half, thick, thick);
    if (ax === bx && ay === by) break;
    const e2 = 2 * err;
    if (e2 > -dy) { err -= dy; ax += sx; }
    if (e2 < dx) { err += dx; ay += sy; }
  }
}

/**
 * 安全三段式像素色阶渐变（自动支持 #hex 与 rgb() 输入，杜绝失色发黑）。
 */
export function drawGrad(ctx, y0, y1, cTop, cMid, cBot, x0 = 0, w = null, bands = 26) {
  const width = w != null ? w : (ctx.canvas ? ctx.canvas.width : 640);
  const count = Math.max(2, Math.round(bands));
  const span = Math.max(1, y1 - y0);
  for (let i = 0; i < count; i++) {
    const u = i / Math.max(1, count - 1);
    const col = u < 0.5 ? lerpHex(cTop, cMid, u * 2) : lerpHex(cMid, cBot, (u - 0.5) * 2);
    const by = y0 + Math.floor((i * span) / count);
    const bh = Math.ceil(span / count) + 1;
    px(ctx, x0, by, width, bh, col);
  }
}

// 复用型离屏过渡缓冲池（按画布尺寸自适应，零 GC 抖动）
const _scratchPool = [null, null];
function _getScratchCanvas(slot, width, height) {
  let c = _scratchPool[slot];
  if (!c) {
    c = document.createElement("canvas");
    _scratchPool[slot] = c;
  }
  if (c.width !== width || c.height !== height) {
    c.width = width;
    c.height = height;
  }
  return c;
}

/**
 * 6 大电影级离屏双缓冲物理无缝转场合成引擎。
 *
 * @param {CanvasRenderingContext2D} ctx 目标主画布上下文
 * @param {(ctxA: CanvasRenderingContext2D) => void} renderPrev 绘制上一镜头回调
 * @param {(ctxB: CanvasRenderingContext2D) => void} renderCurr 绘制下一镜头回调
 * @param {string} trType whip_pan | train_wipe | iris_zoom | glitch_slice | diagonal_blade | dissolve_glow | none
 * @param {number} progress [0, 1] 转场进度
 * @param {object} opts 可选自定义参数（如 accentA / accentB / trainStripe / focusX / focusY / subtitleBandH）
 */
export function drawSeamlessTransition(ctx, renderPrev, renderCurr, trType, progress, opts = {}) {
  const W = ctx.canvas ? ctx.canvas.width : 640;
  const H = ctx.canvas ? ctx.canvas.height : 360;
  const p = easeInOutCubic(clamp(progress, 0, 1));
  const accentA = opts.accentA || "#38bdf8";
  const accentB = opts.accentB || "#f472b6";
  const bladeColor = opts.bladeColor || "#fde047";
  const trainStripe = opts.trainStripe || "#22c55e";
  const subtitleBandH = opts.subtitleBandH != null ? opts.subtitleBandH : Math.round(H * 0.145);
  const stageH = Math.max(60, H - subtitleBandH);

  const cA = _getScratchCanvas(0, W, H);
  const cB = _getScratchCanvas(1, W, H);
  const ctxA = cA.getContext("2d");
  const ctxB = cB.getContext("2d");
  ctxA.imageSmoothingEnabled = false;
  ctxB.imageSmoothingEnabled = false;

  ctxA.clearRect(0, 0, W, H);
  ctxB.clearRect(0, 0, W, H);
  renderPrev(ctxA);
  renderCurr(ctxB);

  if (trType === "whip_pan") {
    const dir = opts.direction === -1 ? -1 : 1;
    const shift = Math.round(p * W) * dir;
    ctx.drawImage(cA, -shift, 0);
    ctx.drawImage(cB, dir * W - shift, 0);
    const blurAlpha = Math.sin(p * Math.PI) * 0.44;
    if (blurAlpha > 0.02) {
      ctx.save();
      ctx.globalAlpha = blurAlpha;
      for (let i = 0; i < 16; i++) {
        const sx = ((i * 47 + Math.abs(shift)) % W);
        const sy = (i * 23) % stageH;
        px(ctx, sx, sy, Math.round(W * 0.15), 2, i % 2 === 0 ? accentA : accentB);
      }
      ctx.restore();
    }
  } else if (trType === "train_wipe") {
    const carW = Math.round(W * 0.34);
    const wipeX = Math.round(lerp(W + carW * 0.75, -carW - 20, p));
    const revealX = clamp(wipeX + Math.round(carW * 0.5), 0, W);
    ctx.drawImage(cA, 0, 0);
    if (revealX < W) {
      ctx.save();
      ctx.beginPath();
      ctx.rect(revealX, 0, W - revealX, H);
      ctx.clip();
      ctx.drawImage(cB, 0, 0);
      ctx.restore();
    }
    px(ctx, wipeX, 0, carW, stageH, "#1e293b");
    px(ctx, wipeX, 0, carW, Math.max(8, Math.round(stageH * 0.045)), "#cbd5e1");
    px(ctx, wipeX, Math.round(stageH * 0.69), carW, Math.max(8, Math.round(stageH * 0.045)), trainStripe);
    px(ctx, wipeX, stageH - 14, carW, 14, "#0f172a");
    const winCount = 3;
    const winGap = Math.round(carW / winCount);
    const winW = Math.round(winGap * 0.72);
    const winH = Math.round(stageH * 0.42);
    const winY = Math.round(stageH * 0.18);
    for (let w = 0; w < winCount; w++) {
      const wx = wipeX + Math.round(winGap * 0.16) + w * winGap;
      px(ctx, wx, winY, winW, winH, "#0f172a");
      px(ctx, wx + 3, winY + 3, Math.max(4, winW - 6), Math.max(4, winH - 6), "rgba(56,189,248,0.34)");
    }
    px(ctx, wipeX - 4, 0, 5, stageH, accentA);
  } else if (trType === "iris_zoom") {
    const fx = opts.focusX != null ? opts.focusX : W * 0.5;
    const fy = opts.focusY != null ? opts.focusY : stageH * 0.5;
    const maxR = Math.hypot(Math.max(fx, W - fx), Math.max(fy, H - fy)) + 20;
    const rad = Math.max(2, p * maxR);
    ctx.drawImage(cA, 0, 0);
    ctx.save();
    ctx.beginPath();
    ctx.arc(fx, fy, rad, 0, Math.PI * 2);
    ctx.clip();
    ctx.drawImage(cB, 0, 0);
    ctx.restore();
    ctx.save();
    ctx.strokeStyle = "rgba(186,230,253,0.75)";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(fx, fy, rad, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  } else if (trType === "glitch_slice") {
    const bands = 18;
    const bh = Math.ceil(H / bands);
    for (let i = 0; i < bands; i++) {
      const y = i * bh;
      const hash = ((i * 7 + 3) % bands) / bands;
      const useB = p > hash * 0.72;
      const jitter = Math.round(Math.sin(p * Math.PI) * ((i % 2 === 0 ? 1 : -1) * (14 + (i % 4) * 10)));
      ctx.drawImage(useB ? cB : cA, 0, y, W, bh, jitter, y, W, bh);
      if (Math.abs(p - hash * 0.72) < 0.14) {
        px(ctx, 0, y, W, 2, i % 2 === 0 ? accentA : "#f43f5e");
      }
    }
  } else if (trType === "diagonal_blade") {
    const skew = Math.round(W * 0.2);
    const cutX = lerp(-skew, W + skew + 20, p);
    ctx.drawImage(cA, 0, 0);
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(cutX, 0);
    ctx.lineTo(cutX - skew, H);
    ctx.lineTo(0, H);
    ctx.closePath();
    ctx.clip();
    ctx.drawImage(cB, 0, 0);
    ctx.restore();
    pxLine(ctx, cutX, 0, cutX - skew, H, bladeColor, 4);
    pxLine(ctx, cutX + 4, 0, cutX - skew + 4, H, accentB, 2);
  } else if (trType === "dissolve_glow") {
    ctx.drawImage(cA, 0, 0);
    ctx.save();
    ctx.globalAlpha = p;
    ctx.drawImage(cB, 0, 0);
    ctx.restore();
    const glow = Math.sin(p * Math.PI) * 0.24;
    if (glow > 0.01) {
      ctx.save();
      ctx.fillStyle = `rgba(253,224,71,${glow.toFixed(3)})`;
      ctx.fillRect(0, 0, W, stageH);
      ctx.restore();
    }
  } else {
    ctx.drawImage(cB, 0, 0);
  }
}

/**
 * 通用多镜头时间轴调度器：自动定位当前镜次并在切换边界驱动物理无缝转场。
 *
 * scenes 每项约定：{ t0: number, tr?: string, trDur?: number, ... }
 */
export function renderTimelineWithTransitions(ctx, scenes, t, renderSceneById, opts = {}) {
  if (!Array.isArray(scenes) || scenes.length === 0) return -1;
  const posterMode = Boolean(opts.posterMode);
  const defaultTrDur = Number(opts.transitionSec || 0.65);

  let idx = 0;
  for (let i = 0; i < scenes.length; i++) {
    if (t >= Number(scenes[i].t0 || 0)) idx = i;
  }

  const curr = scenes[idx];
  const trType = curr.tr || "none";
  const trDur = Number(curr.trDur != null ? curr.trDur : defaultTrDur);
  const elapsed = t - Number(curr.t0 || 0);

  if (!posterMode && idx > 0 && trType !== "none" && trDur > 0.01 && elapsed >= 0 && elapsed < trDur) {
    const progress = clamp(elapsed / trDur, 0, 1);
    drawSeamlessTransition(
      ctx,
      (ctxA) => renderSceneById(ctxA, idx - 1, t, true),
      (ctxB) => renderSceneById(ctxB, idx, t, false),
      trType,
      progress,
      opts
    );
  } else {
    renderSceneById(ctx, idx, t, false);
  }
  return idx;
}

/**
 * 0.0s 强吸睛开局特殊运镜预设（彻底告别拖沓静态前奏）。
 */
export function applyOpeningHookCamera(cam, localT, style = "aerial_dive", spanSec = 4.0) {
  if (!cam) return;
  const u = clamp(localT / Math.max(0.2, spanSec), 0, 1);
  if (style === "aerial_dive") {
    cam.zoom = lerp(1.36, 1.02, easeOutCubic(u));
    cam.panY = lerp(0.06, 0.0, easeOutCubic(u));
    cam.roll = lerp(0.042, 0.0, easeOutCubic(u));
  } else if (style === "hitchcock_vertigo") {
    cam.zoom = lerp(1.04, 1.24, easeInOutCubic(u));
    cam.vertigo = Math.sin(u * Math.PI) * 0.32;
    cam.roll = Math.sin(u * Math.PI) * 0.018;
  } else if (style === "bullet_time") {
    cam.zoom = lerp(1.08, 1.22, easeOutCubic(u));
    cam.panX = Math.sin(u * Math.PI) * 0.035;
    cam.slowMoFactor = 0.25;
  }
}

/**
 * 概念分屏 1：锯齿状拼图咬合分屏（对标 52.2 万赞《把回忆拼好给你》00:39「时｜差」神镜）。
 * 左侧裁剪绘制 renderLeft，右侧裁剪绘制 renderRight，中间带真实圆耳拼图咬合线与剪纸立体阴影。
 */
export function drawPuzzleSplit(ctx, renderLeft, renderRight, opts = {}) {
  const W = ctx.canvas ? ctx.canvas.width : 640;
  const H = ctx.canvas ? ctx.canvas.height : 360;
  const splitX = opts.splitX != null ? opts.splitX : W * 0.48;
  const tabY = opts.tabY != null ? opts.tabY : H * 0.56;
  const tabR = opts.tabR != null ? opts.tabR : Math.round(H * 0.09);
  const tabDir = opts.tabDir === -1 ? -1 : 1; // +1 表示左片凸耳向右咬入右片
  const joinP = easeOutCubic(clamp(opts.joinProgress != null ? opts.joinProgress : 1.0, 0, 1));
  const gap = Math.round((1.0 - joinP) * W * 0.14);
  const borderColor = opts.borderColor || "#f8f6f0";

  const cA = _getScratchCanvas(0, W, H);
  const cB = _getScratchCanvas(1, W, H);
  const ctxA = cA.getContext("2d");
  const ctxB = cB.getContext("2d");
  ctxA.clearRect(0, 0, W, H);
  ctxB.clearRect(0, 0, W, H);
  renderLeft(ctxA);
  renderRight(ctxB);

  const buildSeamPath = (targetCtx, xOffset, useMoveTo) => {
    const sx = splitX + xOffset;
    const neckH = tabR * 0.52;
    if (useMoveTo) targetCtx.moveTo(sx, -4);
    else targetCtx.lineTo(sx, -4);
    targetCtx.lineTo(sx, tabY - neckH);
    targetCtx.bezierCurveTo(
      sx + tabDir * tabR * 0.25, tabY - neckH,
      sx + tabDir * tabR * 0.35, tabY - tabR * 1.15,
      sx + tabDir * tabR * 1.05, tabY - tabR * 0.92
    );
    targetCtx.bezierCurveTo(
      sx + tabDir * tabR * 1.62, tabY - tabR * 0.72,
      sx + tabDir * tabR * 1.62, tabY + tabR * 0.72,
      sx + tabDir * tabR * 1.05, tabY + tabR * 0.92
    );
    targetCtx.bezierCurveTo(
      sx + tabDir * tabR * 0.35, tabY + tabR * 1.15,
      sx + tabDir * tabR * 0.25, tabY + neckH,
      sx, tabY + neckH
    );
    targetCtx.lineTo(sx, H + 4);
  };

  // 先绘右侧完整画面作为基底（带平滑右移进场）
  ctx.save();
  ctx.drawImage(cB, gap, 0);
  ctx.restore();

  // 再按左片拼图轮廓裁剪绘制左侧画面 + 立体白边阴影
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(-4, -4);
  buildSeamPath(ctx, -gap, false);
  ctx.lineTo(-4, H + 4);
  ctx.closePath();
  ctx.shadowColor = "rgba(15, 23, 42, 0.42)";
  ctx.shadowBlur = 10;
  ctx.shadowOffsetX = 3;
  ctx.fillStyle = borderColor;
  ctx.fill();
  ctx.clip();
  ctx.shadowColor = "transparent";
  ctx.drawImage(cA, -gap, 0);
  ctx.restore();

  // 清晰描出拼图接缝暖白手剪边缘线
  ctx.save();
  ctx.beginPath();
  buildSeamPath(ctx, -gap, true);
  ctx.strokeStyle = borderColor;
  ctx.lineWidth = 3.2;
  ctx.lineJoin = "round";
  ctx.stroke();
  ctx.restore();
}

/**
 * 概念转场 2：手绘椭圆木镜半透明景深叠化（对标 27.6 万赞《我爱你但是我要回家》00:25）。
 */
export function drawMirrorDissolve(ctx, renderOuter, renderInner, progress = 0.5, opts = {}) {
  const W = ctx.canvas ? ctx.canvas.width : 640;
  const H = ctx.canvas ? ctx.canvas.height : 360;
  const cx = opts.cx != null ? opts.cx : W * 0.54;
  const cy = opts.cy != null ? opts.cy : H * 0.48;
  const rx = opts.rx != null ? opts.rx : Math.round(W * 0.16);
  const ry = opts.ry != null ? opts.ry : Math.round(H * 0.32);
  const frameColor = opts.frameColor || "#8b6b4a";
  const p = easeInOutCubic(clamp(progress, 0, 1));

  const cA = _getScratchCanvas(0, W, H);
  const cB = _getScratchCanvas(1, W, H);
  const ctxA = cA.getContext("2d");
  const ctxB = cB.getContext("2d");
  ctxA.clearRect(0, 0, W, H);
  ctxB.clearRect(0, 0, W, H);
  renderOuter(ctxA);
  renderInner(ctxB);

  // 外景基底
  ctx.drawImage(cA, 0, 0);

  // 镜面柔和内影与半透明时空叠化
  ctx.save();
  ctx.beginPath();
  ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
  ctx.clip();
  ctx.globalAlpha = lerp(0.45, 0.92, p);
  ctx.drawImage(cB, 0, 0);
  // 镜面斜向暖玻璃高光
  ctx.globalAlpha = 0.18;
  ctx.fillStyle = "#fffbeb";
  ctx.beginPath();
  ctx.moveTo(cx - rx * 0.7, cy - ry);
  ctx.lineTo(cx - rx * 0.25, cy - ry);
  ctx.lineTo(cx - rx * 0.95, cy + ry * 0.4);
  ctx.lineTo(cx - rx * 1.1, cy + ry * 0.1);
  ctx.closePath();
  ctx.fill();
  ctx.restore();

  // 手绘双层木质镜框
  ctx.save();
  ctx.shadowColor = "rgba(15, 23, 42, 0.35)";
  ctx.shadowBlur = 8;
  ctx.strokeStyle = "#3e2723";
  ctx.lineWidth = 9;
  ctx.beginPath();
  ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
  ctx.stroke();
  ctx.shadowColor = "transparent";
  ctx.strokeStyle = frameColor;
  ctx.lineWidth = 5;
  ctx.stroke();
  ctx.restore();
}

/**
 * 画幅呼吸破框原语（对标 87.8 万赞《麦恩莉》00:07 左 42% 复古街机框+点阵纸留白 -> 02:45 破框全屏宇宙）。
 * @param {number} progress 0.0 = 左侧小画框 + 右侧大留白，1.0 = 100% 全屏展开
 */
export function drawFrameExpand(ctx, renderScene, progress = 0.0, opts = {}) {
  const W = ctx.canvas ? ctx.canvas.width : 640;
  const H = ctx.canvas ? ctx.canvas.height : 360;
  const p = easeInOutCubic(clamp(progress, 0, 1));
  const bgColor = opts.bgColor || "#f4efe1";
  const badgeText = opts.badgeText || "";
  const frameBorder = opts.frameBorder || "#1e1b24";

  const cB = _getScratchCanvas(1, W, H);
  const ctxB = cB.getContext("2d");
  ctxB.imageSmoothingEnabled = false;
  ctxB.clearRect(0, 0, W, H);
  renderScene(ctxB);

  if (p >= 0.995) {
    ctx.drawImage(cB, 0, 0);
    return;
  }

  // 温暖点阵手账纸全屏留白底
  ctx.save();
  ctx.fillStyle = bgColor;
  ctx.fillRect(0, 0, W, H);
  const dotStep = Math.max(12, Math.round(W / 38));
  ctx.fillStyle = "rgba(148, 134, 108, 0.32)";
  for (let y = dotStep; y < H; y += dotStep) {
    for (let x = dotStep; x < W; x += dotStep) {
      ctx.fillRect(x, y, 2, 2);
    }
  }

  // 局部复古小画框随 progress 丝滑扩张到全屏 (0, 0, W, H)
  const x0 = Math.round(lerp(W * 0.035, 0, p));
  const y0 = Math.round(lerp(H * 0.055, 0, p));
  const fw = Math.round(lerp(W * 0.43, W, p));
  const fh = Math.round(lerp(H * 0.89, H, p));

  // 小画框深色立体投影与边框
  if (p < 0.95) {
    ctx.fillStyle = "rgba(30, 27, 36, 0.18)";
    ctx.fillRect(x0 + 6, y0 + 6, fw, fh);
  }
  ctx.save();
  ctx.beginPath();
  ctx.rect(x0, y0, fw, fh);
  ctx.clip();
  // 按画框比例居中截取渲染主体，扩张时无缝过渡到全幅
  const srcW = Math.round(lerp(W * 0.56, W, p));
  const srcX = Math.round((W - srcW) * 0.5);
  ctx.drawImage(cB, srcX, 0, srcW, H, x0, y0, fw, fh);
  ctx.restore();

  if (p < 0.95) {
    ctx.strokeStyle = frameBorder;
    ctx.lineWidth = Math.max(1, Math.round(lerp(5, 0, p)));
    ctx.strokeRect(x0, y0, fw, fh);
  }

  // 左上角复古游戏状态标签（如 "1P 游戏中"）
  if (badgeText && p < 0.45) {
    const ba = 1.0 - smoothstep(0.15, 0.45, p);
    ctx.globalAlpha = ba;
    ctx.font = '900 18px "Microsoft YaHei UI", monospace';
    ctx.lineWidth = 4;
    ctx.strokeStyle = "#1e1b24";
    ctx.strokeText(badgeText, x0 + 16, y0 + 28);
    ctx.fillStyle = "#fde047";
    ctx.fillText(badgeText, x0 + 16, y0 + 28);
  }
  ctx.restore();
}

/**
 * 极客浪漫源码叠影（对标 5779 赞 Three.js 宇宙高潮帧：12%~18% 轻透语法高亮核心源码浮现）。
 */
export function drawCodeGhostOverlay(ctx, codeLines, progress = 0.5, opts = {}) {
  const lines = Array.isArray(codeLines) && codeLines.length > 0 ? codeLines : [
    "const CONFIG = { starCount: 20000, galaxyParticles: 32550 };",
    "vec2 uv = gl_PointCoord - 0.5;",
    "float star = smoothstep(0.5, 0.02, length(uv));",
    "gl_FragColor = vec4(mix(uCyan, uAmber, vDepth), star * uAlpha);",
  ];
  const W = ctx.canvas ? ctx.canvas.width : 640;
  const H = ctx.canvas ? ctx.canvas.height : 360;
  const maxAlpha = opts.maxAlpha != null ? opts.maxAlpha : 0.24;
  const fade = Math.sin(clamp(progress, 0, 1) * Math.PI);
  const alpha = (opts.steady ? maxAlpha : maxAlpha * fade);
  if (alpha <= 0.01) return;

  ctx.save();
  ctx.globalAlpha = alpha;
  // 极轻编辑器半透明蒙版（保留背后星海/粒子高光）
  ctx.fillStyle = "rgba(13, 17, 28, 0.72)";
  const padX = Math.round(W * 0.07);
  const padY = Math.round(H * 0.08);
  ctx.fillRect(padX, padY, W - padX * 2, H - padY * 2);
  ctx.strokeStyle = "rgba(148, 163, 184, 0.35)";
  ctx.lineWidth = 1;
  ctx.strokeRect(padX, padY, W - padX * 2, H - padY * 2);

  const fontSize = Math.max(10, Math.round(H * 0.032));
  const lineH = Math.round(fontSize * 1.55);
  ctx.font = `500 ${fontSize}px Consolas, "Courier New", monospace`;
  ctx.textAlign = "left";
  ctx.textBaseline = "top";

  for (let i = 0; i < lines.length; i++) {
    const ly = padY + 14 + i * lineH;
    if (ly > H - padY - lineH) break;
    const raw = String(lines[i] || "");
    ctx.fillStyle = "#64748b";
    ctx.fillText(String(i + 1).padStart(2, " "), padX + 10, ly);
    const trimmed = raw.trim();
    if (trimmed.startsWith("//") || trimmed.startsWith("#")) {
      ctx.fillStyle = "#4ade80";
    } else if (/^(const|let|export|import|function|vec\d|float|uniform)\b/.test(trimmed)) {
      ctx.fillStyle = "#38bdf8";
    } else {
      ctx.fillStyle = "#e2e8f0";
    }
    ctx.fillText(raw, padX + 34, ly);
  }
  ctx.restore();
}

if (typeof window !== "undefined") {
  window.CinemaTransitions = {
    TRANSITION_TYPES,
    clamp,
    lerp,
    smoothstep,
    easeOutCubic,
    easeInOutCubic,
    parseColorToRgb,
    lerpHex,
    px,
    pxCircle,
    pxLine,
    drawGrad,
    drawSeamlessTransition,
    renderTimelineWithTransitions,
    applyOpeningHookCamera,
    drawPuzzleSplit,
    drawMirrorDissolve,
    drawFrameExpand,
    drawCodeGhostOverlay,
  };
}
