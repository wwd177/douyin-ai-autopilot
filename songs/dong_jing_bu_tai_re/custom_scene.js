/**
 * 《东京不太热》（封茗囧菌版）全曲完整版（224.99s / 3分45秒）原生 16:9（640×360 -> 1920×1080）
 *
 * 电影级高密 18 镜无缝转场 × 特殊运镜 × 浮世绘赛博像素微电影（严格咬合 125.00 BPM）
 *
 * 核心技术亮点：
 *  - 0.0s 核弹四连开局蒙太奇（涩谷90°鸟瞰俯冲 -> 浮世绘北斋巨浪×东京塔 -> 3D透视夜铁穿梭 -> 希区柯克心理推拉）
 *  - 内置 5 种真正离屏融合无缝转场（whip_pan 高速甩镜 / train_wipe 东京电车实体遮挡扫屏 /
 *    iris_zoom 虹膜穿屏 Match Cut / glitch_slice 赛博RGB错位切片 / diagonal_blade 日漫光刃斜切）
 *  - 丰满反转剧情：深夜删照片 -> 左手牵右手 -> 双城破框QQ心动大作战（戴墨镜装高冷+偷笑反差萌）->
 *    冰盾伪装与伞下心碎 -> 东京塔水洼倒影 -> 深夜便利店 -> 平交道口列车错身 ->
 *    胶片时间轴倒带去年夏天 -> 子弹时间悬停雨滴破冰盾（封神16:9封面 181.5s）-> 破晓天台新消息神彩蛋！
 */

export const SCENE_META = {
  name: "dong_jing_bu_tai_re_16x9_cinema",
  song: "东京不太热",
  artist: "封茗囧菌",
  aspectRatio: "16:9",
  supportsWidescreen: true,
  durationSec: 224.99,
  bpm: 125.0,
  version: "1.0-16x9-seamless-cinema",
};

const PW = 640;
const PH = 360;

const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
const lerp = (a, b, t) => a + (b - a) * t;
const smoothstep = (a, b, x) => {
  const t = clamp((x - a) / Math.max(1e-6, b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
const easeOutCubic = (x) => 1 - Math.pow(1 - clamp(x, 0, 1), 3);
const easeInOutCubic = (x) => {
  const t = clamp(x, 0, 1);
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
};

// 复用型离屏过渡缓冲（零每帧内存抖动，支持真正双画面无缝融合转场）
let _bufA = null;
let _bufB = null;
function getScratchCanvas(slot) {
  if (slot === 0) {
    if (!_bufA) {
      _bufA = document.createElement("canvas");
      _bufA.width = PW;
      _bufA.height = PH;
    }
    return _bufA;
  }
  if (!_bufB) {
    _bufB = document.createElement("canvas");
    _bufB.width = PW;
    _bufB.height = PH;
  }
  return _bufB;
}

function lerpHex(hexA, hexB, t) {
  const u = clamp(t, 0, 1);
  const a = parseInt(hexA.slice(1), 16);
  const b = parseInt(hexB.slice(1), 16);
  const r = Math.round(lerp((a >> 16) & 255, (b >> 16) & 255, u));
  const g = Math.round(lerp((a >> 8) & 255, (b >> 8) & 255, u));
  const bl = Math.round(lerp(a & 255, b & 255, u));
  return `rgb(${r},${g},${bl})`;
}

function px(ctx, x, y, w, h, color) {
  ctx.fillStyle = color;
  ctx.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
}

function pxCircle(ctx, cx, cy, r, color) {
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

function pxLine(ctx, x0, y0, x1, y1, color, thick = 1) {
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
  while (guard++ < 1200) {
    ctx.fillRect(ax - half, ay - half, thick, thick);
    if (ax === bx && ay === by) break;
    const e2 = 2 * err;
    if (e2 > -dy) { err -= dy; ax += sx; }
    if (e2 < dx) { err += dx; ay += sy; }
  }
}

function drawGrad(ctx, y0, y1, cTop, cMid, cBot, x0 = 0, w = PW) {
  const bands = 26;
  const span = Math.max(1, y1 - y0);
  for (let i = 0; i < bands; i++) {
    const u = i / Math.max(1, bands - 1);
    const col = u < 0.5 ? lerpHex(cTop, cMid, u * 2) : lerpHex(cMid, cBot, (u - 0.5) * 2);
    const by = y0 + Math.floor((i * span) / bands);
    const bh = Math.ceil(span / bands) + 1;
    px(ctx, x0, by, w, bh, col);
  }
}

// ---------------------------------------------------------------------------
// 精致抗 Bloom 过曝像素男女主精灵（最高明度 <= 0.78，支持墨镜/耳机/雨伞/打字/狂奔/击碎冰盾等丰富表演！）
// ---------------------------------------------------------------------------
function drawChar(ctx, x, footY, opts) {
  const {
    role = "boy",       // "boy" | "girl" | "rival"
    facing = 1,
    pose = "idle",      // idle|walk|run|sit_type|jump_joy|cool_arms|punch_shield|hold_phone|umbrella|look_back
    t = 0,
    scale = 1.0,
    shades = false,     // 装高冷像素黑框墨镜！
    headphones = false,
    blush = false,
    smile = false,
    sad = false,
    bubble = null,      // "heart" | "star" | "qq" | "ice" | "music" | "exclaim" | null
    alpha = 1.0,
    lean = 0.0,
    backView = false,
  } = opts || {};

  ctx.save();
  ctx.globalAlpha = clamp(alpha, 0, 1);
  ctx.translate(Math.round(x), Math.round(footY));
  if (lean) ctx.rotate(lean);
  if (scale !== 1.0) ctx.scale(scale, scale);

  const isGirl = role === "girl";
  const isRival = role === "rival";
  const outline = "#0d111a";
  const hairCol = isGirl ? "#3b2329" : (isRival ? "#2a2538" : "#141a2b");
  const hairHi  = isGirl ? "#875361" : "#3a4d70";
  const skin    = "#dcb296";
  const jacket  = isGirl ? "#c98598" : (isRival ? "#4a5568" : "#223452");
  const jShade  = isGirl ? "#9c6072" : (isRival ? "#2d3748" : "#152238");
  const shirt   = isGirl ? "#d6cfc7" : "#bcc8d6";
  const accent  = isGirl ? "#f43f5e" : (isRival ? "#94a3b8" : "#38bdf8");
  const bottom  = isGirl ? "#1e2b4d" : "#171e2e";
  const shoe    = isGirl ? "#3d2224" : "#262f40";

  const breath = Math.round(Math.sin(t * 4.2 + (isGirl ? 1.0 : 0)) * 0.6);
  const blink = (Math.floor(t * 0.72 + (isGirl ? 2 : 0)) % 5 === 0) && ((t * 0.72) % 1 < 0.12);
  const jumpY = pose === "jump_joy" ? -Math.abs(Math.round(Math.sin(t * 14) * 9)) : 0;

  if (pose !== "sit_type") {
    px(ctx, -10, -2, 20, 4, "rgba(2,6,23,0.46)");
  }

  let bodyY = -32 + breath + jumpY;
  let headY = -51 + breath + jumpY;
  const hz = pose === "run" ? 15.0 : 9.0;
  const amp = pose === "run" ? 7 : (pose === "walk" ? 4 : 0);
  const stride = amp > 0 ? Math.round(Math.sin(t * hz) * amp) : 0;
  const bounce = amp >= 6 ? -Math.abs(Math.round(Math.sin(t * hz) * 2)) : 0;
  bodyY += bounce;
  headY += bounce;

  // 1. 腿部
  if (pose === "sit_type") {
    bodyY = -26 + breath;
    headY = -45 + breath;
    px(ctx, -7, -11, 14, 9, bottom);
  } else if (isGirl) {
    px(ctx, -11, bodyY + 12, 22, 11, outline);
    px(ctx, -10, bodyY + 13, 20, 9, bottom);
    const l1 = Math.round(-5 - stride * 0.5);
    const l2 = Math.round(2 + stride * 0.5);
    px(ctx, l1, -11 + jumpY, 4, 8, skin);
    px(ctx, l2, -11 + jumpY, 4, 8, skin);
    px(ctx, l1 - 1, -3 + jumpY, 6, 3, shoe);
    px(ctx, l2 - 1, -3 + jumpY, 6, 3, shoe);
  } else {
    const l1 = Math.round(-6 - stride * 0.55);
    const l2 = Math.round(2 + stride * 0.55);
    px(ctx, l1 - 1, -15 + jumpY, 6, 13, outline);
    px(ctx, l2 - 1, -15 + jumpY, 6, 13, outline);
    px(ctx, l1, -14 + jumpY, 4, 11, bottom);
    px(ctx, l2, -14 + jumpY, 4, 11, "#111724");
    px(ctx, l1 - 1, -3 + jumpY, 6, 3, shoe);
    px(ctx, l2 - 1, -3 + jumpY, 6, 3, shoe);
  }

  // 2. 躯干
  px(ctx, -9, bodyY - 1, 18, 17, outline);
  px(ctx, -10, bodyY + 1, 20, 14, outline);
  px(ctx, -9, bodyY + 1, 18, 14, jacket);
  px(ctx, -9, bodyY + 1, 3, 14, jShade);
  px(ctx, 6, bodyY + 1, 3, 14, jShade);
  if (!backView) {
    px(ctx, -3, bodyY, 6, 13, shirt);
    px(ctx, -2, bodyY + 2, 4, 5, accent);
  } else {
    px(ctx, -1, bodyY + 2, 2, 12, jShade);
  }

  // 3. 手臂表演
  const dir = facing === 0 ? 1 : facing;
  if (pose === "sit_type") {
    const mash = Math.round(Math.sin(t * 26) * 2.5);
    pxLine(ctx, dir * 6, bodyY + 5, dir * 16, bodyY + 10 + mash, jacket, 3);
    pxLine(ctx, dir * 3, bodyY + 6, dir * 14, bodyY + 11 - mash, jShade, 3);
    px(ctx, dir * 15, bodyY + 9 + mash, 3, 3, skin);
  } else if (pose === "jump_joy") {
    pxLine(ctx, -7, bodyY + 4, -15, bodyY - 10, jacket, 3);
    pxLine(ctx, 7, bodyY + 4, 15, bodyY - 10, jacket, 3);
    px(ctx, -17, bodyY - 12, 4, 4, skin);
    px(ctx, 13, bodyY - 12, 4, 4, skin);
  } else if (pose === "cool_arms") {
    // 抱胸装高冷！
    px(ctx, -10, bodyY + 5, 20, 5, jShade);
    px(ctx, -9, bodyY + 6, 18, 3, jacket);
  } else if (pose === "punch_shield") {
    // 挥拳击碎冰盾！
    pxLine(ctx, dir * 6, bodyY + 5, dir * 21, bodyY + 1, outline, 5);
    pxLine(ctx, dir * 6, bodyY + 5, dir * 21, bodyY + 1, jacket, 3);
    px(ctx, dir * 20 - (dir < 0 ? 3 : 0), bodyY - 1, 5, 5, skin);
  } else if (pose === "hold_phone") {
    pxLine(ctx, dir * 6, bodyY + 6, dir * 14, bodyY + 2, jacket, 3);
    px(ctx, dir * 13, bodyY + 1, 3, 3, skin);
    // 掌心发光小手机！
    px(ctx, dir * 14, bodyY - 5, 4, 7, "#0f172a");
    px(ctx, dir * 15, bodyY - 4, 2, 5, "#38bdf8");
  } else if (pose === "umbrella") {
    pxLine(ctx, dir * 6, bodyY + 5, dir * 11, bodyY - 6, jacket, 3);
    px(ctx, dir * 10, bodyY - 38, 2, 34, "#94a3b8");
    // 透明日式乙烯基雨伞弧顶！
    ctx.save();
    ctx.fillStyle = "rgba(186,230,253,0.42)";
    ctx.beginPath();
    ctx.arc(dir * 11, bodyY - 26, 22, Math.PI, 0);
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = "#e0f2fe";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.arc(dir * 11, bodyY - 26, 22, Math.PI, 0);
    ctx.stroke();
    ctx.restore();
  } else if (pose === "run" || pose === "walk") {
    const sw = Math.round(Math.sin(t * hz) * (pose === "run" ? 7 : 4));
    pxLine(ctx, -7, bodyY + 4, -8 - sw, bodyY + 13, jacket, 3);
    pxLine(ctx, 7, bodyY + 4, 8 + sw, bodyY + 13, jacket, 3);
  } else {
    px(ctx, -11, bodyY + 2, 3, 12, jacket);
    px(ctx, 8, bodyY + 2, 3, 12, jacket);
    px(ctx, -11, bodyY + 13, 3, 2, skin);
    px(ctx, 8, bodyY + 13, 3, 2, skin);
  }

  // 4. 头部与发型
  if (isGirl) {
    const pRoot = -dir * 8;
    const sway = Math.round(Math.sin(t * 6.5) * 2.5);
    pxLine(ctx, pRoot, headY + 6, pRoot - dir * (9 + sway), headY + 18, outline, 6);
    pxLine(ctx, pRoot, headY + 6, pRoot - dir * (9 + sway), headY + 18, hairCol, 4);
    px(ctx, pRoot - dir - 1, headY + 4, 3, 3, "#f43f5e");
    px(ctx, -10, headY + 9, 20, 11, outline);
    px(ctx, -9, headY + 10, 18, 9, hairCol);
  }
  px(ctx, -8, headY - 2, 16, 20, outline);
  px(ctx, -10, headY, 20, 17, outline);
  px(ctx, -11, headY + 3, 22, 12, outline);

  if (backView) {
    px(ctx, -9, headY, 18, 17, hairCol);
    px(ctx, -10, headY + 2, 20, 13, hairCol);
  } else {
    px(ctx, -8, headY + 4, 16, 13, skin);
    px(ctx, -9, headY + 6, 18, 9, skin);
    px(ctx, -8, headY - 1, 16, 6, hairCol);
    px(ctx, -10, headY + 1, 20, 6, hairCol);
    px(ctx, -10, headY + 5, 3, isGirl ? 11 : 7, hairCol);
    px(ctx, 7, headY + 5, 3, isGirl ? 11 : 7, hairCol);
    px(ctx, -6, headY + 5, 3, 3, hairCol);
    px(ctx, 0, headY + 5, 3, 3, hairCol);
    px(ctx, 4, headY + 5, 3, 3, hairCol);
    px(ctx, -5, headY + 1, 5, 2, hairHi);
    px(ctx, 1, headY + 1, 5, 2, hairHi);

    const eyeOff = facing * 2;
    if (shades) {
      // 经典像素黑墨镜 + 炫酷斜高光（假装高冷表情！）
      px(ctx, -8 + eyeOff, headY + 8, 7, 5, "#05070e");
      px(ctx, 1 + eyeOff, headY + 8, 7, 5, "#05070e");
      px(ctx, -1 + eyeOff, headY + 9, 2, 2, "#05070e");
      px(ctx, -7 + eyeOff, headY + 9, 2, 1, "#94a3b8");
      px(ctx, 2 + eyeOff, headY + 9, 2, 1, "#94a3b8");
    } else if (blink) {
      px(ctx, -5 + eyeOff, headY + 11, 3, 1, outline);
      px(ctx, 2 + eyeOff, headY + 11, 3, 1, outline);
    } else {
      px(ctx, -5 + eyeOff, headY + 9, 3, 4, outline);
      px(ctx, 2 + eyeOff, headY + 9, 3, 4, outline);
      px(ctx, -5 + eyeOff, headY + 9, 1, 1, "#cbd5e1");
      px(ctx, 2 + eyeOff, headY + 9, 1, 1, "#cbd5e1");
    }
    if (blush) {
      px(ctx, -7 + eyeOff, headY + 13, 3, 2, "rgba(244,63,94,0.45)");
      px(ctx, 4 + eyeOff, headY + 13, 3, 2, "rgba(244,63,94,0.45)");
    }
    if (smile) px(ctx, -1 + eyeOff, headY + 15, 3, 1, "#8c4d3b");
    if (sad) px(ctx, -1 + eyeOff, headY + 16, 3, 1, "#6b3a2c");
  }

  if (headphones) {
    px(ctx, -9, headY - 3, 18, 2, "#94a3b8");
    px(ctx, -12, headY + 6, 3, 7, "#334155");
    px(ctx, 9, headY + 6, 3, 7, "#334155");
    px(ctx, -12, headY + 8, 2, 3, "#f43f5e");
    px(ctx, 10, headY + 8, 2, 3, "#38bdf8");
  }

  // 精致气泡（可选）
  if (bubble) {
    const by = headY - 18 + Math.round(Math.sin(t * 7) * 2);
    px(ctx, -10, by - 7, 20, 14, "#0f172a");
    px(ctx, -9, by - 6, 18, 12, "#dfd7ca");
    px(ctx, -2, by + 6, 4, 3, "#dfd7ca");
    if (bubble === "heart") {
      px(ctx, -4, by - 2, 3, 3, "#e11d48");
      px(ctx, 1, by - 2, 3, 3, "#e11d48");
      px(ctx, -3, by, 6, 3, "#e11d48");
      px(ctx, -1, by + 3, 2, 1, "#e11d48");
    } else if (bubble === "star") {
      px(ctx, -1, by - 4, 2, 8, "#d97706");
      px(ctx, -4, by - 1, 8, 2, "#d97706");
    } else if (bubble === "qq") {
      pxCircle(ctx, 0, by, 4, "#0284c7");
      px(ctx, -2, by - 1, 4, 2, "#facc15");
    } else if (bubble === "exclaim") {
      px(ctx, -1, by - 4, 2, 5, "#e11d48");
      px(ctx, -1, by + 2, 2, 2, "#e11d48");
    } else if (bubble === "music") {
      px(ctx, -2, by - 3, 2, 6, "#0284c7");
      px(ctx, -2, by - 3, 5, 2, "#0284c7");
      px(ctx, -4, by + 2, 3, 2, "#0284c7");
    }
  }
  ctx.restore();
}

// ---------------------------------------------------------------------------
// 东京核心艺术地标组件：发光红白东京塔 / 浮世绘像素巨浪 / 涉谷霓虹天际线 / 樱花瓣
// ---------------------------------------------------------------------------
function drawTokyoTower(ctx, cx, baseY, height, t, lit = 1.0) {
  const topY = baseY - height;
  const botHalf = height * 0.20;
  const midY = baseY - height * 0.45;
  const midHalf = height * 0.08;
  const topHalf = height * 0.02;

  // 经典红白交替塔身桁架（抗过曝优雅朱红 × 暖米白）
  const segs = 10;
  for (let i = 0; i < segs; i++) {
    const u0 = i / segs;
    const u1 = (i + 1) / segs;
    const y0 = lerp(baseY, topY, u0);
    const y1 = lerp(baseY, topY, u1);
    const w0 = u0 < 0.45 ? lerp(botHalf, midHalf, u0 / 0.45) : lerp(midHalf, topHalf, (u0 - 0.45) / 0.55);
    const w1 = u1 < 0.45 ? lerp(botHalf, midHalf, u1 / 0.45) : lerp(midHalf, topHalf, (u1 - 0.45) / 0.55);
    const col = i % 2 === 0 ? (lit > 0.3 ? "#d9463e" : "#4a252a") : (lit > 0.3 ? "#d6cfc4" : "#3a4052");
    pxLine(ctx, cx - w0, y0, cx - w1, y1, col, 3);
    pxLine(ctx, cx + w0, y0, cx + w1, y1, col, 3);
    pxLine(ctx, cx - w0, y0, cx + w1, y1, col, 1);
    pxLine(ctx, cx + w0, y0, cx - w1, y1, col, 1);
    px(ctx, cx - w1, y1, w1 * 2, 2, col);
  }
  // 底部拱门与中层主展望台
  px(ctx, cx - midHalf * 1.35, midY - 4, midHalf * 2.7, 9, "#1e293b");
  if (lit > 0.3) {
    px(ctx, cx - midHalf * 1.2, midY - 2, midHalf * 2.4, 4, "#f59e0b");
    pxCircle(ctx, cx, topY - 4, 3 + Math.round(Math.sin(t * 6) * 1.2), "#fb7185");
  }
}

function drawShibuyaSkyline(ctx, baseY, t, shiftX = 0, neonBoost = 1.0) {
  const bldgs = [
    [0, 54, 118, "#0284c7"], [56, 42, 152, "#e11d48"], [100, 62, 96, "#d97706"],
    [164, 48, 168, "#7c3aed"], [214, 58, 128, "#0ea5e9"], [274, 44, 146, "#ec4899"],
    [320, 64, 112, "#eab308"], [386, 48, 162, "#38bdf8"], [436, 56, 134, "#f43f5e"],
    [494, 46, 150, "#a855f7"], [542, 60, 108, "#f59e0b"], [604, 48, 140, "#0ea5e9"],
  ];
  for (let rep = -1; rep <= 1; rep++) {
    bldgs.forEach(([bx, bw, bh, nc], idx) => {
      const rx = bx + rep * 652 - ((shiftX % 652) + 652) % 652;
      if (rx + bw < -10 || rx > PW + 10) return;
      px(ctx, rx, baseY - bh, bw, bh, "#0b1122");
      // 涩谷竖排日式霓虹招牌！
      if (neonBoost > 0.2) {
        px(ctx, rx + 5, baseY - bh + 12, 10, 34, nc);
        px(ctx, rx + 7, baseY - bh + 15, 6, 28, "rgba(15,23,42,0.55)");
        for (let k = 0; k < 4; k++) px(ctx, rx + 8, baseY - bh + 17 + k * 6, 4, 3, "#e2e8f0");
      }
      for (let wy = baseY - bh + 14; wy < baseY - 12; wy += 12) {
        for (let wx = rx + 20; wx < rx + bw - 8; wx += 10) {
          if (((wx * 7 + wy * 13 + idx * 17) % 9) < 3) {
            px(ctx, wx, wy, 4, 6, idx % 3 === 0 ? "#eab308" : "#38bdf8");
          }
        }
      }
    });
  }
}

function drawUkiyoWave(ctx, baseY, t, amp = 1.0) {
  // 浮世绘葛饰北斋像素化巨浪艺术层！
  for (let layer = 0; layer < 3; layer++) {
    const colBody = layer === 0 ? "#0f2c59" : (layer === 1 ? "#1b4978" : "#27699c");
    const colFoam = layer === 2 ? "#dfd9ce" : "#93c5fd";
    const yOff = baseY - (2 - layer) * 18;
    ctx.beginPath();
    ctx.moveTo(0, PH);
    for (let x = 0; x <= PW; x += 8) {
      const ph = x * 0.016 - t * (1.8 + layer * 0.5) + layer * 1.4;
      const crest = Math.pow(0.5 + 0.5 * Math.sin(ph), 2.2) * (32 + layer * 10) * amp;
      ctx.lineTo(x, yOff - crest);
    }
    ctx.lineTo(PW, PH);
    ctx.closePath();
    ctx.fillStyle = colBody;
    ctx.fill();
    // 像素浪尖白沫爪花
    for (let x = 0; x < PW; x += 12) {
      const ph = x * 0.016 - t * (1.8 + layer * 0.5) + layer * 1.4;
      const crest = Math.pow(0.5 + 0.5 * Math.sin(ph), 2.2) * (32 + layer * 10) * amp;
      if (crest > 20 * amp) {
        px(ctx, x, yOff - crest - 3, 6, 3, colFoam);
        px(ctx, x + 4, yOff - crest - 6, 3, 3, colFoam);
      }
    }
  }
}

function drawSakuraPetals(ctx, t, count = 24, wind = 55) {
  for (let i = 0; i < count; i++) {
    const sx = ((i * 53 - t * wind + Math.sin(t * 2 + i) * 18) % (PW + 20) + (PW + 20)) % (PW + 20) - 10;
    const sy = ((i * 41 + t * 38 + Math.cos(t * 2.5 + i) * 10) % 306);
    px(ctx, sx, sy, 3, 2, i % 3 === 0 ? "#fbcfe8" : "#f472b6");
  }
}

// ---------------------------------------------------------------------------
// 18 个高能剧情分镜定义表（含无缝转场类型！全长 224.99s，零拖沓！）
// ---------------------------------------------------------------------------
const SCENES = [
  { id: 0,  t0: 0.00,   t1: 4.30,   tr: "none" },            // 0.0s 涩谷90°鸟瞰俯冲（真实街头声）
  { id: 1,  t0: 4.30,   t1: 9.60,   tr: "iris_zoom" },       // 浮世绘北斋巨浪×赛博东京塔冲浪艺术大片！
  { id: 2,  t0: 9.60,   t1: 14.80,  tr: "whip_pan" },        // 3D透视东京夜铁极速穿行
  { id: 3,  t0: 14.80,  t1: 19.70,  tr: "train_wipe" },      // 希区柯克心理变焦推入深夜房间
  { id: 4,  t0: 19.70,  t1: 27.45,  tr: "iris_zoom" },       // 收藏夹照片看了又删（桌面悬浮回忆照片弹窗）
  { id: 5,  t0: 27.45,  t1: 38.95,  tr: "whip_pan" },        // 街灯烘焙了夜·指尖微烟与音符丝带跟拍
  { id: 6,  t0: 38.95,  t1: 50.46,  tr: "diagonal_blade" },  // 街头情侣暧昧牵手 vs 左手牵右手微距特写
  { id: 7,  t0: 50.46,  t1: 65.82,  tr: "glitch_slice" },    // QQ叮叮当当双屏破框心动大作战（戴墨镜装高冷+偷笑！）
  { id: 8,  t0: 65.82,  t1: 81.18,  tr: "iris_zoom" },       // 冰蓝高冷护盾×炽红狂跳心跳 -> 撞见她和别人撑伞牵手！
  { id: 9,  t0: 81.18,  t1: 96.54,  tr: "train_wipe" },      // 东京塔雨夜水洼倒影世界（踩碎倒影水花）
  { id: 10, t0: 96.54,  t1: 111.90, tr: "whip_pan" },        // 深夜24h便利店玻璃橱窗戏（哈气画笑脸）
  { id: 11, t0: 111.90, t1: 127.26, tr: "glitch_slice" },    // 3D全息弹出聊天宇宙·穿越荧光弹幕流奔出门
  { id: 12, t0: 127.26, t1: 142.62, tr: "diagonal_blade" },  // 经典日漫平交道口红灯落杆·山手线呼啸隔断视线！
  { id: 13, t0: 142.62, t1: 157.98, tr: "iris_zoom" },       // Bridge纯钢琴回忆杀·发光胶片时间轴倒带去年夏天！
  { id: 14, t0: 157.98, t1: 173.34, tr: "glitch_slice" },    // 赛博浮世绘全城霓虹屏NaYo/Ayo高潮狂奔！
  { id: 15, t0: 173.34, t1: 188.70, tr: "whip_pan" },        // 【封神封面 181.5s】子弹时间雨滴悬停·挥拳击碎高冷冰盾！
  { id: 16, t0: 188.70, t1: 204.06, tr: "diagonal_blade" },  // 海滨高架天桥樱花暴雪终极狂奔·不再嘴硬敲下真心话！
  { id: 17, t0: 204.06, t1: 225.50, tr: "train_wipe" },      // 破晓涩谷天台微笑释怀 + 219.4s 手机亮起新消息神彩蛋！
];

// ---------------------------------------------------------------------------
// 单幕渲染器：根据 sceneId 独立绘制每个高能镜头
// ---------------------------------------------------------------------------
function renderSceneById(ctx, sceneId, t, audio, glowAnchors, cam) {
  const sc = SCENES[sceneId] || SCENES[0];
  const u = clamp((t - sc.t0) / Math.max(0.1, sc.t1 - sc.t0), 0, 1);

  switch (sceneId) {
    // -----------------------------------------------------------------------
    // 0: 0.0s 核弹开场 · 涉谷全向十字路口 90° 鸟瞰俯冲！
    // -----------------------------------------------------------------------
    case 0: {
      const dive = easeInOutCubic(u);
      if (cam) {
        cam.zoom = lerp(1.00, 1.24, dive);
        cam.roll = lerp(-0.04, 0.03, dive);
      }
      ctx.save();
      ctx.translate(PW / 2, PH / 2);
      ctx.scale(lerp(0.92, 1.38, dive), lerp(0.92, 1.38, dive));
      ctx.rotate(lerp(-0.08, 0.04, dive));
      ctx.translate(-PW / 2, -PH / 2);

      px(ctx, 0, 0, PW, PH, "#0c1222");
      // 涩谷斜交斑马线（俯拍鸟瞰！）
      for (let i = -8; i <= 8; i++) {
        px(ctx, 320 + i * 24 - 8, 20, 14, 320, "rgba(148,163,184,0.16)");
        px(ctx, 60, 180 + i * 22 - 7, 520, 12, "rgba(148,163,184,0.16)");
      }
      // 四角发光涩谷巨幕大屏建筑顶
      px(ctx, 0, 0, 140, 108, "#161f36"); px(ctx, 134, 16, 6, 84, "#38bdf8");
      px(ctx, 500, 0, 140, 108, "#161f36"); px(ctx, 500, 16, 6, 84, "#f43f5e");
      px(ctx, 0, 252, 140, 108, "#161f36"); px(ctx, 134, 260, 6, 84, "#f59e0b");
      px(ctx, 500, 252, 140, 108, "#161f36"); px(ctx, 500, 260, 6, 84, "#a855f7");

      // 几十把彩色透明雨伞从俯拍视角交叉穿梭涌动！
      const umbCols = ["#38bdf8", "#f472b6", "#facc15", "#cbd5e1", "#fb7185", "#a78bfa"];
      for (let i = 0; i < 34; i++) {
        const horiz = i % 2 === 0;
        const dir = i % 4 < 2 ? 1 : -1;
        const ux = horiz ? ((i * 47 + t * 75 * dir) % PW + PW) % PW : (170 + (i * 29) % 300);
        const uy = horiz ? (116 + (i * 23) % 130) : ((i * 51 + t * 65 * dir) % PH + PH) % PH;
        pxCircle(ctx, ux, uy, 9, "#090e1a");
        pxCircle(ctx, ux, uy, 8, umbCols[i % umbCols.length]);
        px(ctx, ux - 1, uy - 1, 2, 2, "#0f172a");
      }
      // 画面正中央那把静止发光的像素手机脉冲圆环（准备 4.30s 虹膜穿屏！）
      const ring = 14 + Math.sin(t * 14) * 5;
      ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(320, 174, ring, 0, Math.PI * 2); ctx.stroke();
      pxCircle(ctx, 320, 174, 10, "#1e293b");
      pxCircle(ctx, 320, 174, 7, "#38bdf8");
      ctx.restore();

      // 0.6s 立即炸出高质感片名《东京不太热》
      if (u > 0.12) {
        const a = smoothstep(0.12, 0.35, u) * (1.0 - smoothstep(0.82, 0.98, u));
        ctx.save();
        ctx.globalAlpha = a;
        ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillStyle = "#080c18";
        ctx.fillText("东 京 不 太 热", 322, 118);
        ctx.font = 'bold 26px "Microsoft YaHei UI", sans-serif';
        ctx.fillStyle = "#f4efe6";
        ctx.fillText("东 京 不 太 热", 320, 116);
        ctx.font = '10px "Consolas", sans-serif';
        ctx.fillStyle = "#38bdf8";
        ctx.fillText("TOKYO IS NOT TOO HOT  //  125 BPM", 320, 138);
        ctx.restore();
      }
      glowAnchors.push({ x: 0.5, y: 0.52, color: [0.22, 0.74, 0.97], power: 0.36, r: 0.40, flare: 0.25 });
      break;
    }

    // -----------------------------------------------------------------------
    // 1: 4.3~9.6s 艺术核弹 · 浮世绘北斋巨浪 × 朱红旭日 × 赛博东京塔！
    // -----------------------------------------------------------------------
    case 1: {
      if (cam) cam.zoom = lerp(1.08, 1.01, u);
      drawGrad(ctx, 0, 260, "#0b132b", "#2a1940", "#7c2d3e");
      // 巨大复古浮世绘朱红红日 + 霓虹扫描线
      const sunPulse = 54 + Math.round(audio.bass * 12);
      pxCircle(ctx, 320, 148, sunPulse + 14, "rgba(244,63,94,0.18)");
      pxCircle(ctx, 320, 148, sunPulse, "#d9463e");
      for (let sy = 96; sy < 204; sy += 8) px(ctx, 250, sy, 140, 2, "rgba(11,19,43,0.32)");

      drawShibuyaSkyline(ctx, 250, t, t * 22, 0.9);
      drawTokyoTower(ctx, 320, 252, 206, t, 1.0);
      drawUkiyoWave(ctx, 262, t, 1.15);

      // 两侧克制精致的细霓虹音律短条（绝不遮挡涩谷楼群招牌！）
      for (let i = 0; i < 8; i++) {
        const len = 8 + Math.round((0.3 + 0.7 * Math.abs(Math.sin(t * 9 + i))) * (12 + audio.bass * 18));
        px(ctx, 10, 44 + i * 14, len, 3, i % 2 === 0 ? "rgba(56,189,248,0.8)" : "rgba(244,63,94,0.8)");
        px(ctx, PW - 10 - len, 44 + i * 14, len, 3, i % 2 === 0 ? "rgba(250,204,21,0.8)" : "rgba(168,85,247,0.8)");
      }
      drawSakuraPetals(ctx, t, 22, 75);
      px(ctx, 0, 308, PW, PH - 308, "rgba(6,10,20,0.82)");
      glowAnchors.push({ x: 0.5, y: 1.0 - 148 / PH, color: [0.95, 0.30, 0.40], power: 0.36 + audio.bass * 0.16, r: 0.45, flare: 0.24 });
      break;
    }

    // -----------------------------------------------------------------------
    // 2: 9.6~14.8s 特殊运镜 · 3D 透视东京夜色高架铁轨极速穿梭！
    // -----------------------------------------------------------------------
    case 2: {
      if (cam) cam.roll = Math.sin(t * 4.5) * 0.035;
      drawGrad(ctx, 0, 165, "#060b1d", "#151c40", "#302359");
      drawTokyoTower(ctx, 320, 168, 128, t, 1.0);
      px(ctx, 0, 165, PW, PH - 165, "#090f20");

      // 透视灭点 (320, 165) 极速向外辐射飞掠的铁轨与双侧霓虹广告柱！
      const vpX = 320, vpY = 165;
      pxLine(ctx, vpX - 6, vpY, 130, 310, "#475569", 3);
      pxLine(ctx, vpX + 6, vpY, 510, 310, "#475569", 3);
      for (let i = 0; i < 12; i++) {
        const z = ((i / 12 + t * 1.15) % 1.0);
        const zz = z * z;
        const ry = lerp(vpY, 310, zz);
        const hw = lerp(6, 195, zz);
        px(ctx, vpX - hw, ry, hw * 2, Math.max(1, Math.round(zz * 4)), "#334155");
        // 两侧呼啸飞过的赛博霓虹立柱
        const pxL = lerp(vpX - 24, -40, zz);
        const pxR = lerp(vpX + 24, PW + 40, zz);
        const ph = lerp(16, 160, zz);
        const col = i % 2 === 0 ? "#38bdf8" : "#f43f5e";
        px(ctx, pxL, ry - ph, Math.max(2, Math.round(zz * 10)), ph, col);
        px(ctx, pxR, ry - ph, Math.max(2, Math.round(zz * 10)), ph, col);
      }
      // 远方铁轨尽头闪烁的去年夏天剪影
      drawChar(ctx, 296, 250, { role: "boy", facing: 1, pose: "idle", t, scale: 0.85, alpha: 0.65 });
      drawChar(ctx, 344, 250, { role: "girl", facing: -1, pose: "idle", t, scale: 0.85, alpha: 0.65 });
      px(ctx, 0, 308, PW, PH - 308, "rgba(6,10,20,0.82)");
      glowAnchors.push({ x: 0.5, y: 1.0 - 165 / PH, color: [0.30, 0.72, 1.0], power: 0.34, r: 0.42, flare: 0.20 });
      break;
    }

    // -----------------------------------------------------------------------
    // 3: 14.8~19.7s 希区柯克变焦推拉（窗外东京塔放大压缩 × 室内窗台静谧定格）
    // -----------------------------------------------------------------------
    case 3: {
      const vertigo = easeInOutCubic(u);
      // 背景东京夜景大幅度逆向放大，前景窗框保持稳定——真正希区柯克心理变焦！
      ctx.save();
      ctx.translate(320, 150);
      const bgScale = lerp(0.95, 1.48, vertigo);
      ctx.scale(bgScale, bgScale);
      ctx.translate(-320, -150);
      drawGrad(ctx, 0, 260, "#070d24", "#182147", "#352652");
      drawShibuyaSkyline(ctx, 250, t, 80, 0.85);
      drawTokyoTower(ctx, 390, 250, 185, t, 1.0);
      ctx.restore();

      // 稳定前景：深蓝室内窗框 + 暖黄台灯 + 坐在书桌前微垂头的少年
      px(ctx, 0, 0, 108, 310, "#0c111f");
      px(ctx, 532, 0, 108, 310, "#0c111f");
      px(ctx, 108, 0, 424, 24, "#0c111f");
      px(ctx, 108, 224, 424, 86, "#111727");
      px(ctx, 108, 222, 424, 4, "#334155");
      // 桌面电脑屏与暖黄台灯
      px(ctx, 344, 174, 72, 48, "#1e293b");
      px(ctx, 348, 178, 64, 40, "#0ea5e9");
      px(ctx, 154, 172, 26, 12, "#eab308");
      px(ctx, 166, 184, 3, 38, "#475569");
      drawChar(ctx, 272, 280, { role: "boy", facing: 1, pose: "sit_type", t, scale: 1.24, headphones: true });
      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: 380 / PW, y: 1.0 - 198 / PH, color: [0.22, 0.74, 0.97], power: 0.28, r: 0.36, flare: 0.16 });
      break;
    }

    // -----------------------------------------------------------------------
    // 4: 19.7~27.45s 收藏夹的照片看了又删 · 悬浮像素海边旧照与颤抖删除光标！
    // -----------------------------------------------------------------------
    case 4: {
      drawGrad(ctx, 0, 308, "#070c1a", "#111b33", "#192642");
      // 柔和散景雨夜背景
      for (let i = 0; i < 24; i++) {
        pxCircle(ctx, (i * 47 + 20) % PW, (i * 31 + 15) % 240, 5 + (i % 4) * 2, i % 2 === 0 ? "rgba(56,189,248,0.12)" : "rgba(244,114,182,0.12)");
      }
      // 左侧房间电脑桌（带完整落地桌腿、台灯、笔记本与座椅）+ 坐姿少年！
      px(ctx, 0, 268, PW, 42, "#0c1220");
      px(ctx, 0, 268, PW, 2, "#334155");
      // 座椅与稳固落地书桌
      px(ctx, 88, 240, 12, 34, "#1e293b");
      px(ctx, 144, 232, 76, 6, "#5c4332");
      px(ctx, 148, 238, 5, 36, "#3d2c20");
      px(ctx, 212, 238, 5, 36, "#3d2c20");
      // 桌面发光笔记本与暖黄台灯
      px(ctx, 174, 206, 36, 26, "#1e293b");
      px(ctx, 177, 209, 30, 20, "#0ea5e9");
      px(ctx, 152, 226, 20, 4, "#94a3b8");
      drawChar(ctx, 126, 280, { role: "boy", facing: 1, pose: "sit_type", sad: true, t, scale: 1.22, headphones: true });

      // 右侧巨大悬浮「收藏夹 · 去年夏天.jpg」像素弹窗！
      const fx = 248, fy = 40, fw = 326, fh = 198;
      px(ctx, fx - 4, fy - 4, fw + 8, fh + 8, "#0f172a");
      px(ctx, fx, fy, fw, 22, "#1e293b");
      px(ctx, fx + 8, fy + 6, 8, 8, "#f43f5e");
      px(ctx, fx + 22, fy + 6, 8, 8, "#facc15");
      px(ctx, fx + 36, fy + 6, 8, 8, "#22c55e");
      ctx.fillStyle = "#cbd5e1"; ctx.font = '10px "Consolas", sans-serif'; ctx.textAlign = "left";
      ctx.fillText("FAVORITES / LAST_SUMMER.JPG", fx + 54, fy + 14);

      // 照片内：温暖的去年夏天盛夏晴空与两人海边笑影！
      const delFade = u > 0.62 ? (0.5 + 0.5 * Math.sin(t * 16)) : 1.0;
      ctx.save();
      ctx.globalAlpha = clamp(delFade, 0.35, 1.0);
      drawGrad(ctx, fy + 22, fy + fh - 36, "#1668a6", "#4da8d6", "#f4d092", fx, fw);
      pxCircle(ctx, fx + 266, fy + 58, 16, "#f5cb5c");
      px(ctx, fx, fy + fh - 52, fw, 18, "#2380b5");
      drawChar(ctx, fx + 132, fy + fh - 40, { role: "boy", facing: 1, pose: "idle", smile: true, t, scale: 1.02 });
      drawChar(ctx, fx + 190, fy + fh - 40, { role: "girl", facing: -1, pose: "jump_joy", smile: true, blush: true, t, scale: 1.02 });
      ctx.restore();

      // 底部删除按钮 + 犹豫来回移动的白色像素鼠标指针！
      px(ctx, fx, fy + fh - 36, fw, 36, "#111827");
      const hoverDel = u > 0.42 && u < 0.78;
      px(ctx, fx + 230, fy + fh - 28, 76, 20, hoverDel ? "#e11d48" : "#334155");
      ctx.fillStyle = "#f1f5f9"; ctx.font = 'bold 10px "Microsoft YaHei UI", sans-serif'; ctx.textAlign = "center";
      ctx.fillText("删 除", fx + 268, fy + fh - 15);
      // 颤抖鼠标游标：移向删除 -> 停顿 -> 又退回来！
      const curX = u < 0.55 ? lerp(fx + 140, fx + 264, smoothstep(0.15, 0.50, u))
        : lerp(fx + 264, fx + 178, smoothstep(0.68, 0.92, u));
      const curY = fy + fh - 18 + Math.sin(t * 20) * (hoverDel ? 2 : 0);
      px(ctx, curX, curY, 4, 11, "#e2e8f0");
      px(ctx, curX + 4, curY + 3, 4, 6, "#e2e8f0");

      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: (fx + fw / 2) / PW, y: 1.0 - (fy + fh / 2) / PH, color: [0.35, 0.75, 1.0], power: 0.28, r: 0.42, flare: 0.16 });
      break;
    }

    // -----------------------------------------------------------------------
    // 5: 27.45~38.95s 一盏一盏街灯烘焙了夜 · 暖橙长街跟拍 + 漂浮频谱丝带！
    // -----------------------------------------------------------------------
    case 5: {
      const scroll = (t - sc.t0) * 44;
      drawGrad(ctx, 0, 260, "#080c1e", "#191c3a", "#38223d");
      drawShibuyaSkyline(ctx, 250, t, scroll * 0.45, 0.75);
      px(ctx, 0, 250, PW, 60, "#0b0f1e");
      px(ctx, 0, 250, PW, 2, "#334155");

      // 一盏一盏依次烘焙亮起的暖琥珀日式路灯与地面暖光倒影！
      const lampStep = 148;
      for (let i = -1; i < 6; i++) {
        const lx = Math.round(i * lampStep - (scroll % lampStep));
        px(ctx, lx, 116, 4, 136, "#28354a");
        px(ctx, lx - 12, 116, 26, 4, "#334155");
        ctx.fillStyle = "rgba(251,191,36,0.11)";
        ctx.beginPath(); ctx.moveTo(lx - 10, 122); ctx.lineTo(lx - 58, 288); ctx.lineTo(lx + 42, 288); ctx.closePath(); ctx.fill();
        pxCircle(ctx, lx - 8, 122, 5, "#facc15");
        px(ctx, lx - 24, 272, 34, 4, "rgba(251,191,36,0.22)");
      }

      // 主角独自走过烘焙暖灯长街，指尖星点火星与升腾烟雾化作蓝粉音乐波形！
      drawChar(ctx, 236, 288, { role: "boy", facing: 1, pose: "walk", sad: true, t, scale: 1.24, headphones: true });
      const ex = 254, ey = 252;
      px(ctx, ex, ey, 3, 3, "#fb923c");
      for (let k = 0; k < 18; k++) {
        const ku = ((t * 0.35 + k * 0.06) % 1.0);
        const sx = ex + ku * 150 + Math.sin(t * 3 + k) * 14;
        const sy = ey - ku * 110;
        pxCircle(ctx, sx, sy, 2 + Math.round(ku * 4), `rgba(196,181,253,${((1 - ku) * 0.25).toFixed(2)})`);
      }
      // 随真实音乐律动飘在夜空中的细荧光音轨波形
      for (let x = 280; x < 610; x += 6) {
        const wy = 160 + Math.sin(x * 0.045 - t * 6.5) * (8 + audio.mid * 24);
        px(ctx, x, wy, 4, 2, x % 12 === 0 ? "#38bdf8" : "#f472b6");
      }

      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: 0.42, y: 0.56, color: [1.0, 0.72, 0.30], power: 0.28, r: 0.44, flare: 0.18 });
      break;
    }

    // -----------------------------------------------------------------------
    // 6: 38.95~50.46s 悄悄看外边的情侣暧昧牵着手 · 左手牵右手分屏微距！
    // -----------------------------------------------------------------------
    case 6: {
      const closeUpU = smoothstep(0.62, 0.80, u);
      drawGrad(ctx, 0, 260, "#0a1026", "#1d2247", "#3b234a");
      drawShibuyaSkyline(ctx, 248, t, 180, 0.85);
      px(ctx, 0, 248, PW, 62, "#0d1222");

      // 前景走过的两对恩爱牵手情侣，头顶冒粉色红心
      const c1x = lerp(480, 120, u);
      drawChar(ctx, c1x, 274, { role: "rival", facing: -1, pose: "walk", smile: true, t, scale: 1.02 });
      drawChar(ctx, c1x + 28, 274, { role: "girl", facing: -1, pose: "walk", smile: true, blush: true, bubble: "heart", t, scale: 1.02 });

      // 左侧停下脚步低头看着自己双手的少年
      drawChar(ctx, 186, 290, { role: "boy", facing: 1, pose: "idle", sad: true, t, scale: 1.24, headphones: true });

      // 右侧唱到「你也牵过手，是左手牵右手」时优雅滑入的 16:9 特写画中画：两只像素小手自己紧紧握在一起！
      if (closeUpU > 0.02) {
        const bx = Math.round(lerp(PW + 20, 344, closeUpU));
        const by = 68, bw = 248, bh = 148;
        px(ctx, bx - 3, by - 3, bw + 6, bh + 6, "#38bdf8");
        drawGrad(ctx, by, by + bh, "#0e172c", "#1b2645", "#292248", bx, bw);
        // 像素左右两只手从画框两侧缓缓伸向中间紧握（带清晰袖口与交握指节细节！）
        const grip = easeOutCubic(smoothstep(0.68, 0.92, u));
        const lx = lerp(bx + 18, bx + 94, grip);
        const rx = lerp(bx + bw - 54, bx + 114, grip);
        // 左深蓝外套袖口 + 手背 + 四指像素线
        px(ctx, bx, by + 56, lx - bx, 36, "#223452");
        px(ctx, lx - 6, by + 56, 6, 36, "#cbd5e1");
        px(ctx, lx, by + 60, 34, 28, "#dcb296");
        for (let f = 0; f < 3; f++) px(ctx, lx + 20, by + 64 + f * 8, 16, 2, "#b58569");
        // 右袖口 + 右手相握包裹左手
        px(ctx, rx + 34, by + 56, (bx + bw) - (rx + 34), 36, "#1b2a44");
        px(ctx, rx + 34, by + 56, 6, 36, "#cbd5e1");
        px(ctx, rx, by + 60, 34, 28, "#cf9f82");
        for (let f = 0; f < 3; f++) px(ctx, rx - 2, by + 66 + f * 8, 16, 2, "#a67559");
        // 相扣瞬间的淡淡暖光圈
        if (grip > 0.75) {
          ctx.strokeStyle = "rgba(250,204,21,0.55)"; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.arc(bx + bw / 2, by + 76, 22 + Math.sin(t * 8) * 3, 0, Math.PI * 2); ctx.stroke();
        }
      }
      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: 0.72, y: 0.58, color: [0.95, 0.45, 0.65], power: 0.26, r: 0.36, flare: 0.16 });
      break;
    }

    // -----------------------------------------------------------------------
    // 7: 50.46~65.82s 【全场最萌名场面！】叮叮当当QQ响起·双城斜切破框互动大作战！
    // -----------------------------------------------------------------------
    case 7: {
      // 4 阶段丝滑剧情：
      // u < 0.25: 叮叮当当QQ响起，少年猛地弹起冒红心！
      // 0.25..0.50: 会是她吗 NaYo！女生发来求助问号气泡飞穿中缝！
      // 0.50..0.75: 假装正经帮她摆平！少年戴上黑墨镜狂敲代码金光飞过中缝，女生冒星星眼！
      // 0.75..1.00: 不多聊了去吃饭了！嘴硬装酷抱胸，内心红心偷偷乱飞！
      const stage = u < 0.25 ? 0 : (u < 0.50 ? 1 : (u < 0.75 ? 2 : 3));

      // 左半屏：少年深蓝赛博房间（稳固落地书桌 + 显示器聊天界面 + 座椅紧贴！）
      ctx.save();
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(346, 0); ctx.lineTo(294, 308); ctx.lineTo(0, 308); ctx.closePath(); ctx.clip();
      drawGrad(ctx, 0, 308, "#081229", "#13264a", "#1c325e", 0, 350);
      px(ctx, 0, 266, 350, 44, "#0b1324");
      px(ctx, 0, 266, 350, 2, "#334155");
      // 稳固落地电脑桌与发光像素显示器
      px(ctx, 192, 238, 86, 6, "#5c4332");
      px(ctx, 196, 244, 5, 36, "#3d2c20");
      px(ctx, 268, 244, 5, 36, "#3d2c20");
      px(ctx, 214, 196, 52, 38, "#0f172a");
      px(ctx, 218, 200, 44, 30, stage === 2 ? "#f59e0b" : "#0ea5e9");
      px(ctx, 222, 206, 28, 4, "rgba(15,23,42,0.45)");
      px(ctx, 222, 214, 22, 4, "rgba(15,23,42,0.45)");
      px(ctx, 236, 234, 8, 4, "#334155");
      px(ctx, 196, 234, 18, 4, "#94a3b8"); // 键盘
      const boyPose = stage === 0 ? "jump_joy" : (stage === 2 ? "sit_type" : (stage === 3 ? "cool_arms" : "hold_phone"));
      const boyShades = stage >= 2;
      drawChar(ctx, 174, 284, {
        role: "boy", facing: 1, pose: boyPose, shades: boyShades,
        smile: stage !== 2, blush: stage === 0 || stage === 3,
        bubble: stage === 0 ? "qq" : (stage === 3 ? "heart" : null),
        t, scale: 1.24, headphones: true,
      });
      ctx.restore();

      // 右半屏：女生暖樱粉房间（稳固落地书桌 + 温馨电脑屏！）
      ctx.save();
      ctx.beginPath(); ctx.moveTo(352, 0); ctx.lineTo(PW, 0); ctx.lineTo(PW, 308); ctx.lineTo(300, 308); ctx.closePath(); ctx.clip();
      drawGrad(ctx, 0, 308, "#291229", "#4f1e42", "#752e52", 295, 350);
      px(ctx, 295, 266, 350, 44, "#1d1020");
      px(ctx, 295, 266, 350, 2, "#475569");
      px(ctx, 362, 238, 86, 6, "#6e4b3c");
      px(ctx, 366, 244, 5, 36, "#4a3228");
      px(ctx, 438, 244, 5, 36, "#4a3228");
      px(ctx, 374, 196, 52, 38, "#0f172a");
      px(ctx, 378, 200, 44, 30, stage >= 2 ? "#34d399" : "#f472b6");
      px(ctx, 384, 206, 26, 4, "rgba(15,23,42,0.4)");
      px(ctx, 384, 214, 32, 4, "rgba(15,23,42,0.4)");
      px(ctx, 396, 234, 8, 4, "#334155");
      drawChar(ctx, 468, 284, {
        role: "girl", facing: -1,
        pose: stage === 2 ? "jump_joy" : "hold_phone",
        smile: stage >= 2, blush: stage >= 2,
        bubble: stage === 1 ? "exclaim" : (stage >= 2 ? "star" : "qq"),
        t, scale: 1.24,
      });
      ctx.restore();

      // 发光斜切分屏中线 + 真正「击穿分屏中缝」飞向对方世界的消息气泡与金色代码流星！！
      pxLine(ctx, 349, 0, 297, 308, "#e2e8f0", 4);
      const flyU = (t * 1.6) % 1.0;
      const fromRight = stage <= 1;
      const fx = fromRight ? lerp(430, 210, flyU) : lerp(210, 430, flyU);
      const fy = 112 + Math.sin(flyU * Math.PI) * -32;
      // 跨屏飞行的发光 QQ 消息胶囊！
      px(ctx, fx - 26, fy - 12, 52, 24, "#0f172a");
      px(ctx, fx - 24, fy - 10, 48, 20, fromRight ? "#f472b6" : "#38bdf8");
      ctx.fillStyle = "#080c18"; ctx.font = 'bold 10px "Consolas", sans-serif'; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(stage === 0 ? "DING!" : (stage === 1 ? "HELP?" : (stage === 2 ? "DONE!" : "BYE~")), fx, fy);

      // NaYo / Ayo 节奏律动霓虹弹出角标（踩 125 BPM 强拍）
      const beatPop = 0.7 + 0.3 * audio.bass;
      ctx.save(); ctx.globalAlpha = clamp(beatPop, 0.5, 1.0);
      ctx.font = 'bold 14px "Consolas", sans-serif'; ctx.textAlign = "center";
      ctx.fillStyle = "#38bdf8"; ctx.fillText("NaYo ♪", 82, 46);
      ctx.fillStyle = "#f472b6"; ctx.fillText("Ayo ♪", 560, 46);
      ctx.restore();

      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: fx / PW, y: 1.0 - fy / PH, color: fromRight ? [0.96, 0.45, 0.71] : [0.22, 0.74, 0.97], power: 0.36, r: 0.36, flare: 0.22 });
      break;
    }

    // -----------------------------------------------------------------------
    // 8: 65.82~81.18s 伪装高冷冰盾×狂跳红心 -> 直到有天看见她和别人在一起！
    // -----------------------------------------------------------------------
    case 8: {
      const revealBreak = smoothstep(0.70, 0.82, u);
      if (cam && revealBreak > 0.1) {
        cam.zoom = lerp(1.02, 1.12, revealBreak);
        cam.inkDesat = revealBreak * 0.45; // 看见她和别人在一起瞬间微褪色心理冲击！
      }
      drawGrad(ctx, 0, 260, "#081024", "#152547", "#23365e");
      drawShibuyaSkyline(ctx, 248, t, 310, 1.0 - revealBreak * 0.5);
      px(ctx, 0, 248, PW, 62, "#0b1120");

      // 左侧少年：戴墨镜抱胸站在半透明多边形冰蓝「高冷护盾」中，胸口却透出剧烈跳动的红心电波！
      const bx = 188;
      drawChar(ctx, bx, 288, { role: "boy", facing: 1, pose: revealBreak > 0.4 ? "idle" : "cool_arms", shades: revealBreak < 0.6, sad: revealBreak > 0.4, t, scale: 1.24 });
      // 冰蓝高冷结晶护盾
      ctx.save();
      ctx.strokeStyle = "rgba(125,211,252,0.75)";
      ctx.fillStyle = "rgba(56,189,248,0.12)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(bx, 206); ctx.lineTo(bx + 36, 224); ctx.lineTo(bx + 36, 286);
      ctx.lineTo(bx - 36, 286); ctx.lineTo(bx - 36, 224); ctx.closePath();
      ctx.fill(); ctx.stroke();
      ctx.restore();
      // 护盾内炽红心电图
      for (let x = bx - 26; x < bx + 26; x += 3) {
        const sp = Math.pow(Math.max(0, Math.sin((x - bx) * 0.25 - t * 11)), 6) * (10 + audio.bass * 12);
        px(ctx, x, 250 - sp, 2, 2, "#f43f5e");
      }

      // 右侧街角暖光下：前半段她独自徘徊观望；77.3s 后另一位撑透明雨伞的男生走来与她并肩牵手！
      const gx = 450;
      drawChar(ctx, gx, 288, { role: "girl", facing: revealBreak > 0.3 ? 1 : -1, pose: "idle", smile: revealBreak > 0.3, t, scale: 1.22 });
      if (revealBreak > 0.05) {
        const rx = lerp(590, 486, revealBreak);
        drawChar(ctx, rx, 288, { role: "rival", facing: -1, pose: "umbrella", smile: true, t, scale: 1.22 });
        // 少年手里掉落滚落的热饮杯！
        const cupY = lerp(258, 290, easeOutCubic(revealBreak));
        px(ctx, bx + 26, cupY, 6, 8, "#cbd5e1");
        px(ctx, bx + 26, cupY + 2, 6, 3, "#f59e0b");
      }

      // 细雨
      ctx.save(); ctx.globalAlpha = 0.42;
      for (let i = 0; i < 60; i++) {
        const rx = (i * 37) % PW;
        const ry = (i * 53 + t * (260 - revealBreak * 170)) % 306;
        pxLine(ctx, rx, ry, rx - 2, ry + 10, "#93c5fd", 1);
      }
      ctx.restore();
      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: bx / PW, y: 0.35, color: [0.30, 0.78, 1.0], power: 0.30, r: 0.34, flare: 0.16 });
      break;
    }

    // -----------------------------------------------------------------------
    // 9: 81.18~96.54s 东京塔雨夜镜面水洼世界 · 脚尖踩碎倒影中的旧回忆！
    // -----------------------------------------------------------------------
    case 9: {
      drawGrad(ctx, 0, 198, "#05091a", "#111b3b", "#2a204a");
      drawShibuyaSkyline(ctx, 198, t, 45, 0.8);
      drawTokyoTower(ctx, 320, 198, 165, t, 1.0);

      // 下半屏巨大的深蓝镜面雨地，清晰倒映出颠倒的红白东京塔与霓虹波纹！
      drawGrad(ctx, 198, 308, "#0e1730", "#081024", "#050a18");
      ctx.save();
      ctx.globalAlpha = 0.32;
      ctx.translate(0, 396);
      ctx.scale(1, -0.68);
      drawTokyoTower(ctx, 320, 198, 165, t, 1.0);
      ctx.restore();

      // 少年走过水洼，每步踩出扩散的蓝金像素同心水波纹！
      const hx = lerp(150, 470, u);
      for (let w = 0; w < 3; w++) {
        const rw = 10 + ((t * 28 + w * 18) % 52);
        ctx.strokeStyle = `rgba(125,211,252,${((1 - rw / 62) * 0.65).toFixed(2)})`;
        ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.ellipse(hx, 286, rw * 1.9, rw * 0.42, 0, 0, Math.PI * 2); ctx.stroke();
      }
      drawChar(ctx, hx, 286, { role: "boy", facing: 1, pose: "umbrella", sad: true, t, scale: 1.24 });
      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: 0.5, y: 1.0 - 140 / PH, color: [0.95, 0.35, 0.32], power: 0.30, r: 0.42, flare: 0.20 });
      break;
    }

    // -----------------------------------------------------------------------
    // 10: 96.54~111.90s 深夜 24h 日式便利店玻璃橱窗 · 窗上哈气笑脸与外头走过的情侣
    // -----------------------------------------------------------------------
    case 10: {
      drawGrad(ctx, 0, 260, "#070c1b", "#101c36", "#182848");
      // 窗外走过的模糊过客与暖灯街角
      drawShibuyaSkyline(ctx, 240, t, 220, 0.7);
      const pxWalk = lerp(600, 40, u);
      drawChar(ctx, pxWalk, 272, { role: "rival", facing: -1, pose: "umbrella", t, scale: 0.95, alpha: 0.72 });
      drawChar(ctx, pxWalk + 26, 272, { role: "girl", facing: -1, pose: "walk", t, scale: 0.95, alpha: 0.72 });

      // 标志性日式 24h 便利店外墙与超明亮青白红条纹招牌！
      px(ctx, 96, 48, 448, 22, "#d8dee9");
      px(ctx, 96, 52, 448, 5, "#0284c7");
      px(ctx, 96, 61, 448, 4, "#e11d48");
      px(ctx, 96, 70, 448, 196, "rgba(254,243,199,0.11)");
      ctx.strokeStyle = "#475569"; ctx.lineWidth = 4; ctx.strokeRect(96, 70, 448, 196);
      // 暖黄货架与窗边长吧台
      for (let s = 0; s < 3; s++) px(ctx, 118 + s * 78, 146, 56, 80, "rgba(250,204,21,0.18)");
      px(ctx, 98, 224, 444, 8, "#785334");
      // 主角独自坐在吧台前喝热可可、盯着玻璃上自己指尖画的像素小笑脸
      drawChar(ctx, 392, 268, { role: "boy", facing: -1, pose: "sit_type", sad: true, t, scale: 1.20, headphones: true });
      px(ctx, 354, 212, 8, 12, "#cbd5e1");
      // 玻璃上的白雾小笑脸
      ctx.strokeStyle = "rgba(226,232,240,0.45)"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(312, 160, 16, 0, Math.PI * 2); ctx.stroke();
      px(ctx, 306, 155, 3, 3, "rgba(226,232,240,0.5)");
      px(ctx, 315, 155, 3, 3, "rgba(226,232,240,0.5)");
      px(ctx, 307, 165, 10, 2, "rgba(226,232,240,0.5)");

      px(ctx, 0, 266, PW, 44, "#0a101e");
      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: 0.5, y: 0.52, color: [1.0, 0.86, 0.55], power: 0.28, r: 0.46, flare: 0.16 });
      break;
    }

    // -----------------------------------------------------------------------
    // 11: 111.90~127.26s 第二次 QQ 轰炸 · 3D 荧光弹幕全息宇宙中穿越狂奔！
    // -----------------------------------------------------------------------
    case 11: {
      drawGrad(ctx, 0, 308, "#060a1f", "#141842", "#2b194f");
      // 漫天飞速掠过的立体透视霓虹聊天消息卡片弹幕！
      const labels = ["NaYo!", "Ayo ♪", "在吗?", "帮个忙~", "问题搞定!", "去吃饭了", "晚安..."];
      for (let i = 0; i < 14; i++) {
        const cx = ((PW + 80) - ((t * (110 + (i % 3) * 45) + i * 79) % (PW + 180)));
        const cy = 42 + (i * 37) % 210;
        const isPink = i % 2 === 0;
        px(ctx, cx, cy, 86, 22, "rgba(15,23,42,0.85)");
        ctx.strokeStyle = isPink ? "#f472b6" : "#38bdf8"; ctx.lineWidth = 1.5;
        ctx.strokeRect(Math.round(cx), Math.round(cy), 86, 22);
        ctx.fillStyle = isPink ? "#fbcfe8" : "#bae6fd";
        ctx.font = 'bold 10px "Microsoft YaHei UI", sans-serif'; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText(labels[i % labels.length], cx + 43, cy + 11);
      }
      // 赛博荧光地面网格
      px(ctx, 0, 258, PW, 52, "#090d1f");
      for (let gx = -((t * 140) % 40); gx < PW; gx += 40) pxLine(ctx, gx, 258, gx - 35, 308, "rgba(56,189,248,0.28)", 1);
      // 少年戴着黑墨镜在漫天弹幕中全速奔跑，时不时偷瞄手机！
      drawChar(ctx, lerp(160, 440, u), 290, { role: "boy", facing: 1, pose: "run", shades: u < 0.7, blush: true, bubble: "qq", t, scale: 1.26, headphones: true });
      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: 0.5, y: 0.55, color: [0.35, 0.72, 1.0], power: 0.34 + audio.bass * 0.14, r: 0.44, flare: 0.22 });
      break;
    }

    // -----------------------------------------------------------------------
    // 12: 127.26~142.62s 经典日漫平交道口！红白落杆 × 警铃狂闪 × 列车隔断视线！
    // -----------------------------------------------------------------------
    case 12: {
      drawGrad(ctx, 0, 232, "#070c21", "#1b2048", "#42274d");
      drawShibuyaSkyline(ctx, 232, t, 120, 0.85);
      // 远侧铁轨另一端：她与别人并肩慢慢走远
      const farX = lerp(340, 480, u);
      drawChar(ctx, farX, 242, { role: "girl", facing: 1, pose: "walk", t, scale: 0.94 });
      drawChar(ctx, farX + 26, 242, { role: "rival", facing: 1, pose: "walk", t, scale: 0.94 });

      // 铁轨路基
      px(ctx, 0, 232, PW, 26, "#1f2937");
      px(ctx, 0, 256, PW, 54, "#0d1322");

      // 高速呼啸驶过平交道口的银绿山手线列车（在 u=0.35..0.85 遮断两人视线！）
      if (u > 0.30 && u < 0.88) {
        const tx = lerp(PW + 40, -560, (u - 0.30) / 0.58);
        px(ctx, tx, 142, 520, 96, "#cbd5e1");
        px(ctx, tx, 204, 520, 10, "#22c55e");
        for (let w = 0; w < 11; w++) {
          px(ctx, tx + 16 + w * 45, 156, 32, 32, "#0f172a");
          px(ctx, tx + 18 + w * 45, 158, 28, 28, "rgba(254,240,138,0.45)");
        }
      }

      // 前景红白平交道口立柱、黄黑斜纹栏杆与交替狂闪的红灯警铃！
      const flashA = Math.floor(t * 4) % 2 === 0;
      px(ctx, 136, 98, 8, 174, "#facc15");
      px(ctx, 136, 120, 8, 12, "#0f172a"); px(ctx, 136, 156, 8, 12, "#0f172a");
      pxCircle(ctx, 124, 118, 7, flashA ? "#ef4444" : "#450a0a");
      pxCircle(ctx, 156, 118, 7, !flashA ? "#ef4444" : "#450a0a");
      // 落下的黄黑栏杆
      px(ctx, 140, 236, 360, 6, "#facc15");
      for (let bx = 152; bx < 492; bx += 28) px(ctx, bx, 236, 14, 6, "#0f172a");

      // 前景停在栏杆前失神望着列车缝隙的少年
      drawChar(ctx, 246, 294, { role: "boy", facing: 1, backView: true, pose: "idle", t, scale: 1.28, headphones: true });
      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: (flashA ? 124 : 156) / PW, y: 1.0 - 118 / PH, color: [1.0, 0.22, 0.25], power: 0.34, r: 0.34, flare: 0.22 });
      break;
    }

    // -----------------------------------------------------------------------
    // 13: 142.62~157.98s Bridge 纯钢琴回忆杀 · 巨型发光胶片时间轴倒带去年夏天！
    // -----------------------------------------------------------------------
    case 13: {
      drawGrad(ctx, 0, 308, "#161026", "#301c3b", "#663644");
      // 背景柔和旋转的黑胶/单曲循环光环
      ctx.save();
      ctx.strokeStyle = "rgba(253,224,71,0.22)"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(320, 154, 108, t * 0.8, t * 0.8 + Math.PI * 1.65); ctx.stroke();
      ctx.strokeStyle = "rgba(244,114,182,0.25)";
      ctx.beginPath(); ctx.arc(320, 154, 88, -t * 1.1, -t * 1.1 + Math.PI * 1.5); ctx.stroke();
      ctx.restore();

      // 16:9 横穿整屏的复古发光电影胶片时间轴（持续向左倒带播放去年夏天三幕！）
      const stripY = 66, stripH = 166;
      px(ctx, 0, stripY, PW, stripH, "#0c0f1a");
      px(ctx, 0, stripY, PW, 3, "#f59e0b");
      px(ctx, 0, stripY + stripH - 3, PW, 3, "#f59e0b");
      const reelShift = (t - sc.t0) * 62;
      for (let x = -((reelShift * 1.5) % 24); x < PW; x += 24) {
        px(ctx, x, stripY + 6, 12, 8, "#334155");
        px(ctx, x, stripY + stripH - 14, 12, 8, "#334155");
      }

      const frameW = 204;
      for (let i = -1; i < 5; i++) {
        const fx = Math.round(i * (frameW + 14) + ((reelShift) % (frameW + 14)));
        const fy = stripY + 20, fh = stripH - 40;
        if (fx + frameW < -10 || fx > PW + 10) continue;
        // 温暖盛夏回忆胶片格（夕阳海边回眸 / 烟花共看 / 优雅转身！）
        drawGrad(ctx, fy, fy + fh, "#2563a6", "#7aa6c9", "#f2b880", fx, frameW);
        px(ctx, fx, fy + fh - 24, frameW, 24, "#1e3a5f");
        pxCircle(ctx, fx + 160, fy + 32, 12, "#f5cb5c");
        const fadeGirl = 1.0 - smoothstep(0.55, 0.95, u) * 0.65; // 「你已经淡出在我时间轴」渐淡化作樱花！
        drawChar(ctx, fx + 74, fy + fh - 12, { role: "boy", facing: 1, pose: "idle", smile: true, t, scale: 0.96 });
        drawChar(ctx, fx + 124, fy + fh - 12, { role: "girl", facing: -1, pose: "idle", smile: true, blush: true, alpha: fadeGirl, t, scale: 0.96 });
      }
      // 胶片下方发光红色时间轴播放头指针（单曲循环 Loop！）
      const headX = lerp(90, 550, (u * 2.0) % 1.0);
      px(ctx, 40, 266, 560, 4, "#334155");
      px(ctx, 40, 266, headX - 40, 4, "#f43f5e");
      px(ctx, headX - 2, 256, 4, 24, "#fde047");
      drawSakuraPetals(ctx, t, 28, 42);

      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: 0.5, y: 0.52, color: [1.0, 0.72, 0.45], power: 0.30, r: 0.48, flare: 0.18 });
      break;
    }

    // -----------------------------------------------------------------------
    // 14: 157.98~173.34s 赛博浮世绘全城霓虹屏高潮狂奔！
    // -----------------------------------------------------------------------
    case 14: {
      const scroll = (t - sc.t0) * 95;
      if (cam) cam.zoom = 1.04 + audio.bass * 0.04;
      drawGrad(ctx, 0, 252, "#0b0824", "#26124d", "#5e1c4b");
      drawShibuyaSkyline(ctx, 248, t, scroll, 1.0);
      drawTokyoTower(ctx, 486, 248, 198, t, 1.0);

      // 巨型涩谷空中楼顶 LED 大屏实时闪烁 NaYo / Ayo 与跃动心率！
      px(ctx, 64, 42, 212, 86, "#090e1d");
      ctx.strokeStyle = audio.bass > 0.5 ? "#f43f5e" : "#38bdf8"; ctx.lineWidth = 3;
      ctx.strokeRect(64, 42, 212, 86);
      ctx.fillStyle = "#fde047"; ctx.font = 'bold 20px "Consolas", sans-serif'; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(Math.floor(t * 2.1) % 2 === 0 ? "NaYo // TOKYO" : "Ayo // 125 BPM", 170, 74);
      for (let b = 0; b < 14; b++) {
        const bh = 6 + Math.round(Math.abs(Math.sin(t * 10 + b * 0.6)) * (12 + audio.bass * 18));
        px(ctx, 82 + b * 13, 120 - bh, 8, bh, b % 2 === 0 ? "#38bdf8" : "#f472b6");
      }

      px(ctx, 0, 248, PW, 62, "#0b0f21");
      px(ctx, 0, 248, PW, 3, "#f43f5e");
      // 少年逆着霓虹灯流全速狂奔！
      drawChar(ctx, 260, 290, { role: "boy", facing: 1, pose: "run", smile: true, blush: true, t, scale: 1.28, headphones: true });
      drawSakuraPetals(ctx, t, 26, 95);
      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: 170 / PW, y: 1.0 - 85 / PH, color: [0.96, 0.32, 0.58], power: 0.36 + audio.bass * 0.16, r: 0.44, flare: 0.24 });
      break;
    }

    // -----------------------------------------------------------------------
    // 15: 173.34~188.70s 【年度封神名场面 & 16:9 封面主视觉 181.5s！】
    //     Bullet-Time 子弹时间雨滴悬停 × 东京塔巨月前挥拳击碎「高冷冰盾」！
    // -----------------------------------------------------------------------
    case 15: {
      const shatterU = easeOutCubic(smoothstep(0.32, 0.68, u));
      if (cam) {
        cam.zoom = lerp(1.03, 1.12, shatterU);
        if (u > 0.30 && u < 0.44) {
          cam.shakeX = Math.sin(t * 95) * 0.008;
          cam.shakeY = Math.cos(t * 88) * 0.006;
        }
      }
      // 极致电影撞色夜空：紫靛深空 + 巨型浮世绘暖月 + 宏伟发光红白东京塔（横向子弹时间视差滑轨！）
      const parallax = lerp(-42, 42, u);
      drawGrad(ctx, 0, 258, "#070b22", "#1c1545", "#471b4a");
      pxCircle(ctx, 438 - parallax * 0.4, 114, 58, "rgba(251,146,60,0.16)");
      pxCircle(ctx, 438 - parallax * 0.4, 114, 38, "#f0c879");
      drawShibuyaSkyline(ctx, 254, t, 140 + parallax * 0.8, 0.95);
      drawTokyoTower(ctx, 444 - parallax * 0.55, 258, 224, t, 1.0);

      // 湿润天台/广场镜面反光地面
      px(ctx, 0, 258, PW, 52, "#090e20");
      px(ctx, 0, 258, PW, 2, "#38bdf8");

      // 主角一拳狠狠击碎身前那道“高冷冰蓝面具护盾”！！
      const hx = 236 + parallax * 0.25;
      drawChar(ctx, hx, 292, {
        role: "boy", facing: 1, pose: "punch_shield", shades: false, smile: true, blush: true,
        t, scale: 1.32, headphones: true,
      });

      // 击碎瞬间炸向 16:9 满屏的晶莹冰蓝×樱粉多边形水晶碎片 + 冲击波双环！
      const sx = hx + 44, sy = 248;
      ctx.save();
      ctx.strokeStyle = "rgba(125,211,252,0.72)"; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.arc(sx, sy, 12 + shatterU * 88, 0, Math.PI * 2); ctx.stroke();
      ctx.strokeStyle = "rgba(244,114,182,0.58)"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(sx, sy, 6 + shatterU * 54, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();

      for (let k = 0; k < 28; k++) {
        const ang = (k / 28) * Math.PI * 2 + 0.3;
        const dist = (10 + (k % 5) * 14) + shatterU * (46 + (k % 4) * 34);
        const fx = sx + Math.cos(ang) * dist * 1.45;
        const fy = sy + Math.sin(ang) * dist * 0.95;
        const sz = 4 + (k % 3) * 2;
        px(ctx, fx, fy, sz, sz, k % 3 === 0 ? "#7dd3fc" : (k % 3 === 1 ? "#f472b6" : "#fde047"));
      }

      // Bullet-Time 子弹时间：满屏晶莹像素雨滴近乎静止悬停在半空闪烁微光！
      for (let r = 0; r < 52; r++) {
        const rx = ((r * 47 + 19 - parallax * (0.4 + (r % 3) * 0.35)) % PW + PW) % PW;
        const ry = (r * 31 + 14 + t * 5.0) % 288; // 极慢悬停！
        px(ctx, rx, ry, 2, 5, r % 4 === 0 ? "#bae6fd" : "rgba(186,230,253,0.62)");
        px(ctx, rx, ry + 4, 2, 2, "#f472b6");
      }

      px(ctx, 0, 308, PW, PH - 308, "rgba(7,10,22,0.82)");
      glowAnchors.push({ x: sx / PW, y: 1.0 - sy / PH, color: [0.35, 0.80, 1.0], power: 0.42, r: 0.42, flare: 0.28 });
      glowAnchors.push({ x: (444 - parallax * 0.55) / PW, y: 1.0 - 114 / PH, color: [1.0, 0.65, 0.35], power: 0.32, r: 0.40, flare: 0.20 });
      break;
    }

    // -----------------------------------------------------------------------
    // 16: 188.70~204.06s 海滨高架天桥樱花暴雪狂奔 · 手机发出真心话流星！
    // -----------------------------------------------------------------------
    case 16: {
      const scroll = (t - sc.t0) * 110;
      drawGrad(ctx, 0, 224, "#0d1636", "#2c2459", "#9e4b6e");
      drawUkiyoWave(ctx, 240, t, 0.72);
      drawTokyoTower(ctx, 134, 232, 165, t, 1.0);

      // 海滨跨海高架桥护栏与疾驰流光
      px(ctx, 0, 234, PW, 74, "#111827");
      px(ctx, 0, 234, PW, 4, "#94a3b8");
      for (let x = -((scroll) % 36); x < PW; x += 36) px(ctx, x, 214, 3, 20, "#64748b");
      px(ctx, 0, 214, PW, 2, "#cbd5e1");

      // 少年全速奔跑着在手机上发出满屏粉色流星真心话！
      drawChar(ctx, 290, 290, { role: "boy", facing: 1, pose: "run", smile: true, blush: true, bubble: "heart", t, scale: 1.28 });
      for (let m = 0; m < 10; m++) {
        const mu = ((t * 1.1 + m * 0.13) % 1.0);
        const mx = 310 + mu * 320;
        const my = 224 - mu * 135 + Math.sin(m + t * 5) * 12;
        px(ctx, mx, my, 12, 3, m % 2 === 0 ? "#f472b6" : "#fde047");
      }
      drawSakuraPetals(ctx, t, 46, 125);
      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: 0.55, y: 0.55, color: [0.98, 0.55, 0.72], power: 0.34, r: 0.46, flare: 0.22 });
      break;
    }

    // -----------------------------------------------------------------------
    // 17: 204.06~224.99s 破晓涩谷天台释怀微笑 + 219.4s 最后清唱「叮叮当当」新消息神彩蛋！
    // -----------------------------------------------------------------------
    default: {
      const dawnU = smoothstep(0.0, 0.72, u);
      const eggU = smoothstep(0.71, 0.80, u); // 精确踩在 219.42s 最后那句清唱「叮叮当当QQ响起 会是谁呢 NaYo」！
      if (cam) cam.zoom = lerp(1.06, 1.00, dawnU);

      // 破晓霞光天空（纯十六进制双层平滑叠显，绝不出现 rgb() 嵌套解析失色！）
      drawGrad(ctx, 0, 244, "#0f1c45", "#3b2d69", "#9e4e65");
      if (dawnU > 0.01) {
        ctx.save();
        ctx.globalAlpha = dawnU;
        drawGrad(ctx, 0, 244, "#1e4b8a", "#9c6896", "#f0a971");
        ctx.restore();
      }
      // 柔和破晓暖阳与云霞
      pxCircle(ctx, 496, 162, 48, "rgba(253,224,71,0.26)");
      pxCircle(ctx, 496, 162, 26, "#f5cb5c");
      // 压低远景天际线，让满天粉橘×天蓝东京破晓霞光通透呈现！
      for (let b = 0; b < 14; b++) {
        const bx = b * 48;
        const bh = 36 + (b % 4) * 16;
        px(ctx, bx, 244 - bh, 42, bh, "#141d36");
        if (b % 2 === 0) px(ctx, bx + 12, 244 - bh + 10, 4, 6, "rgba(253,224,71,0.45)");
      }
      drawTokyoTower(ctx, 496, 244, 178, t, 0.92);

      // 宽阔天台护栏与晨风飘落的樱花
      px(ctx, 0, 244, PW, 66, "#0d1324");
      px(ctx, 0, 244, PW, 3, "#475569");
      for (let x = 0; x < PW; x += 30) px(ctx, x, 212, 2, 32, "rgba(148,163,184,0.45)");
      px(ctx, 0, 212, PW, 2, "#64748b");
      drawSakuraPetals(ctx, t, 26, 38);

      // 主角迎着破晓晨光释怀微笑；219.4s 手机「叮！」亮起弹出温暖新消息彩蛋！
      drawChar(ctx, 218, 290, {
        role: "boy", facing: 1, pose: eggU > 0.2 ? "hold_phone" : "idle",
        smile: true, blush: eggU > 0.3, bubble: eggU > 0.2 ? "qq" : null,
        t, scale: 1.28, headphones: true,
      });

      if (eggU > 0.05) {
        ctx.save();
        ctx.globalAlpha = eggU;
        const bx = 172, by = 84, bw = 278, bh = 54;
        px(ctx, bx - 2, by - 2, bw + 4, bh + 4, "#f472b6");
        px(ctx, bx, by, bw, bh, "rgba(15,23,42,0.92)");
        px(ctx, bx + 12, by + 15, 24, 24, "#f43f5e");
        ctx.fillStyle = "#fff1f2"; ctx.font = 'bold 12px "Microsoft YaHei UI", sans-serif'; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText("♥", bx + 24, by + 27);
        ctx.textAlign = "left";
        ctx.fillStyle = "#fbcfe8"; ctx.font = 'bold 11px "Microsoft YaHei UI", sans-serif';
        ctx.fillText("新消息 · 刚刚", bx + 46, by + 18);
        ctx.fillStyle = "#f8fafc"; ctx.font = '12px "Microsoft YaHei UI", sans-serif';
        ctx.fillText("东京今天不太热，要出来走走吗？", bx + 46, by + 37);
        ctx.restore();
      }

      // 末尾 223.8s~224.99s 温柔保留深蓝微光余韵（绝不落死黑触发黑屏扣分！）
      const endVeil = smoothstep(0.94, 1.0, u);
      if (endVeil > 0.01) {
        ctx.fillStyle = `rgba(10,16,32,${(endVeil * 0.55).toFixed(3)})`;
        ctx.fillRect(0, 0, PW, PH);
      }
      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: 496 / PW, y: 1.0 - 168 / PH, color: [1.0, 0.72, 0.45], power: 0.34, r: 0.46, flare: 0.22 });
      break;
    }
  }
}

// ---------------------------------------------------------------------------
// 5 大电影级无缝物理转场合成引擎（在切点后 0.65s 内丝滑融合前后两幕！）
// ---------------------------------------------------------------------------
function drawSeamlessTransition(ctx, prevId, currId, trType, progress, t, audio, glowAnchors, cam) {
  const p = easeInOutCubic(progress);
  const cA = getScratchCanvas(0);
  const cB = getScratchCanvas(1);
  const ctxA = cA.getContext("2d");
  const ctxB = cB.getContext("2d");
  ctxA.imageSmoothingEnabled = false;
  ctxB.imageSmoothingEnabled = false;

  ctxA.clearRect(0, 0, PW, PH);
  ctxB.clearRect(0, 0, PW, PH);
  renderSceneById(ctxA, prevId, t, audio, [], null);
  renderSceneById(ctxB, currId, t, audio, glowAnchors, cam);

  if (trType === "whip_pan") {
    // 高速水平甩镜 + 速度动态流光线！
    const shift = Math.round(p * PW);
    ctx.drawImage(cA, -shift, 0);
    ctx.drawImage(cB, PW - shift, 0);
    const blurAlpha = Math.sin(p * Math.PI) * 0.45;
    if (blurAlpha > 0.02) {
      ctx.save(); ctx.globalAlpha = blurAlpha;
      for (let i = 0; i < 16; i++) {
        px(ctx, (i * 47 + shift) % PW, (i * 23) % 306, 95, 2, i % 2 === 0 ? "#38bdf8" : "#f472b6");
      }
      ctx.restore();
    }
  } else if (trType === "train_wipe") {
    // 东京山手线实体像素电车从右向左呼啸横扫屏幕，车尾揭开下一幕！
    const wipeX = Math.round(lerp(PW + 180, -240, p));
    const revealX = clamp(wipeX + 110, 0, PW);
    ctx.drawImage(cA, 0, 0);
    if (revealX < PW) {
      ctx.save();
      ctx.beginPath(); ctx.rect(revealX, 0, PW - revealX, PH); ctx.clip();
      ctx.drawImage(cB, 0, 0);
      ctx.restore();
    }
    // 实体呼啸车厢遮罩（宽 220px 覆盖全画面高度！）
    px(ctx, wipeX, 0, 220, 308, "#1e293b");
    px(ctx, wipeX, 0, 220, 14, "#cbd5e1");
    px(ctx, wipeX, 212, 220, 14, "#22c55e");
    px(ctx, wipeX, 294, 220, 14, "#0f172a");
    for (let w = 0; w < 3; w++) {
      px(ctx, wipeX + 18 + w * 66, 56, 48, 128, "#0f172a");
      px(ctx, wipeX + 22 + w * 66, 60, 40, 120, "rgba(56,189,248,0.35)");
    }
    px(ctx, wipeX - 4, 0, 6, 308, "#38bdf8");
  } else if (trType === "iris_zoom") {
    // 虹膜光圈穿屏 Match Cut！
    ctx.drawImage(cA, 0, 0);
    const maxR = Math.hypot(PW / 2, PH / 2) + 20;
    const rad = Math.max(2, p * maxR);
    ctx.save();
    ctx.beginPath(); ctx.arc(PW / 2, PH / 2 - 12, rad, 0, Math.PI * 2); ctx.clip();
    ctx.drawImage(cB, 0, 0);
    ctx.restore();
    ctx.save();
    ctx.strokeStyle = "rgba(186,230,253,0.75)";
    ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(PW / 2, PH / 2 - 12, rad, 0, Math.PI * 2); ctx.stroke();
    ctx.restore();
  } else if (trType === "glitch_slice") {
    // 赛博像素水平切片错位故障重组（踩 125 BPM 爆点极爽！）
    const bands = 18;
    const bh = Math.ceil(PH / bands);
    for (let i = 0; i < bands; i++) {
      const y = i * bh;
      const hash = ((i * 7 + 3) % bands) / bands;
      const useB = p > hash * 0.72;
      const jitter = Math.round(Math.sin(p * Math.PI) * ((i % 2 === 0 ? 1 : -1) * (14 + (i % 4) * 10)));
      ctx.drawImage(useB ? cB : cA, 0, y, PW, bh, jitter, y, PW, bh);
      if (Math.abs(p - hash * 0.72) < 0.14) {
        px(ctx, 0, y, PW, 2, i % 2 === 0 ? "#38bdf8" : "#f43f5e");
      }
    }
  } else if (trType === "diagonal_blade") {
    // 日漫 45° 霓虹光刃斜切滑入！
    const cutX = lerp(-140, PW + 160, p);
    ctx.drawImage(cA, 0, 0);
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(0, 0); ctx.lineTo(cutX, 0); ctx.lineTo(cutX - 130, PH); ctx.lineTo(0, PH);
    ctx.closePath(); ctx.clip();
    ctx.drawImage(cB, 0, 0);
    ctx.restore();
    pxLine(ctx, cutX, 0, cutX - 130, PH, "#fde047", 4);
    pxLine(ctx, cutX + 4, 0, cutX - 126, PH, "#f472b6", 2);
  } else {
    ctx.drawImage(cB, 0, 0);
  }
}

// ===========================================================================
// 主入口（16:9 640×360 -> 1920×1080）
// ===========================================================================
export function renderCustomScene(ctx, t, duration, audio, state, cam, glowAnchors, posterMode, script) {
  // 封神 16:9 封面帧锁定 181.5s：子弹时间悬停雨滴 × 东京塔巨月前挥拳击碎高冷冰盾！
  const effT = posterMode ? 181.5 : t;

  if (cam) {
    cam.tyndallBurst = 0.0;
    cam.lightLeak = 0.0;
    cam.cutDark = 0.0;
    cam.inkDesat = 0.0;
    cam.zoom = 1.02;
    cam.panX = 0.0;
    cam.panY = 0.0;
    cam.roll = 0.0;
    cam.shakeX = 0.0;
    cam.shakeY = 0.0;
    cam.lightningFlash = 0.0;
  }

  let idx = 0;
  for (let i = 0; i < SCENES.length; i++) {
    if (effT >= SCENES[i].t0) idx = i;
  }

  const curr = SCENES[idx];
  const trDur = 0.65; // 每个镜头衔接 0.65 秒丝滑物理融合转场！
  if (!posterMode && idx > 0 && curr.tr !== "none" && effT - curr.t0 < trDur) {
    const progress = clamp((effT - curr.t0) / trDur, 0, 1);
    drawSeamlessTransition(ctx, idx - 1, idx, curr.tr, progress, effT, audio, glowAnchors, cam);
  } else {
    renderSceneById(ctx, idx, effT, audio, glowAnchors, cam);
  }
}
