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
  };
}
