/**
 * 《跳楼机》（LBI利比）原生 16:9 电影横屏（640×360 -> 1920×1080）高密动作像素微电影
 *
 * 数据驱动实验策略：ab_short_25s_instant_hook (28.0s 完整副歌高潮精华 + 0.0s 零慢热强视觉开场)
 * 彻底告别方块大头贴与单一平视平移，全程电影级 16:9 大场景纵深 + 高能物理肢体动作：
 *
 *  Shot 1 (0.00~3.60s) : 【0.0s 核弹钩子】16:9 赛博浪漫游乐园全景，中央霓虹跳楼机通电弹射狂飙升空！
 *  Shot 2 (3.60~7.05s) : 【失重狂坠】云巅明月 0.4s 失重悬停 -> 闪电心碎松手 -> 垂直 90° 自由落体砸落！
 *  Shot 3 (7.05~10.70s): 【16:9 三联斜切动态胶片窗】左烟花转圈 / 中雨街甩手转身 / 右熄灯旋转木马喘息！
 *  Shot 4 (10.70~17.30s):【封神气象奇观】盛夏晴空骤切「左晴天 × 右雨季」发光气象结界，男孩冲刺撞壁激起水波！
 *  Shot 5 (17.30~23.90s):【巨型摩天轮雨夜镜面】16:9 旋转摩天轮倒影，女孩停步回眸，两人间点亮心跳心电图光波！
 *  Shot 6 (23.90~28.00s):【二刷无缝循环尾声】心电图重燃金粉星灯，跳楼机再次通电冲向星空，无缝衔接第 0.0s！
 */

export const SCENE_META = {
  name: "tiao_lou_ji_16x9_cinema",
  song: "跳楼机",
  artist: "LBI利比",
  aspectRatio: "16:9",
  supportsWidescreen: true,
  version: "1.0-16x9-instant-hook",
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
const easeInCubic = (x) => {
  const t = clamp(x, 0, 1);
  return t * t * t;
};
const easeOutBack = (x) => {
  const t = clamp(x, 0, 1) - 1;
  return 1 + 2.70158 * t * t * t + 1.70158 * t * t;
};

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
  for (let guard = 0; guard < 1200; guard++) {
    ctx.fillRect(ax, ay, thick, thick);
    if (ax === bx && ay === by) break;
    const e2 = 2 * err;
    if (e2 > -dy) { err -= dy; ax += sx; }
    if (e2 < dx) { err += dx; ay += sy; }
  }
}

function drawGrad(ctx, y0, y1, topHex, midHex, botHex, x0 = 0, w = PW) {
  const total = Math.max(1, y1 - y0);
  for (let y = y0; y < y1; y += 3) {
    const f = (y - y0) / total;
    const col = f < 0.5 ? lerpHex(topHex, midHex, f * 2.0) : lerpHex(midHex, botHex, (f - 0.5) * 2.0);
    px(ctx, x0, y, w, 4, col);
  }
}

function drawBubble(ctx, cx, topY, kind, pop, t) {
  if (!kind || pop <= 0.05) return;
  const sc = easeOutBack(clamp(pop, 0, 1));
  const bob = Math.round(Math.sin(t * 5.5) * 1.5);
  const x = Math.round(cx);
  const y = Math.round(topY - 7 * sc + bob);
  const w = 22;
  const h = 15;
  const lx = x - 11;
  const ty = y - h;
  px(ctx, lx + 1, ty - 1, w - 2, h + 2, "#111625");
  px(ctx, lx - 1, ty + 1, w + 2, h - 2, "#111625");
  px(ctx, lx, ty, w, h, "#cfc3b2");
  px(ctx, lx + 1, ty + 1, w - 2, h - 3, "#dcd2c2");
  px(ctx, x - 2, ty + h, 4, 2, "#111625");
  px(ctx, x - 1, ty + h, 2, 2, "#cfc3b2");

  const icx = x;
  const icy = ty + 7;
  if (kind === "heart") {
    px(ctx, icx - 4, icy - 2, 3, 3, "#e11d48");
    px(ctx, icx + 1, icy - 2, 3, 3, "#e11d48");
    px(ctx, icx - 3, icy, 7, 3, "#e11d48");
    px(ctx, icx - 1, icy + 3, 3, 1, "#e11d48");
  } else if (kind === "broken") {
    px(ctx, icx - 5, icy - 2, 4, 5, "#475569");
    px(ctx, icx + 1, icy - 2, 4, 5, "#475569");
    px(ctx, icx - 1, icy - 3, 2, 7, "#dcd2c2");
  } else if (kind === "exclaim") {
    px(ctx, icx - 1, icy - 4, 2, 6, "#e11d48");
    px(ctx, icx - 1, icy + 3, 2, 2, "#e11d48");
  } else if (kind === "sparkle") {
    px(ctx, icx, icy - 4, 2, 8, "#d97706");
    px(ctx, icx - 4, icy - 1, 10, 2, "#d97706");
  }
}

// ---------------------------------------------------------------------------
// 高精抗过曝像素小人精灵（适配 640×360 16:9 宽银幕全身比例，最高亮度 <= 0.80 绝不泛白！）
// ---------------------------------------------------------------------------
function drawActor(ctx, x, footY, opts) {
  const {
    role = "boy",       // "boy" | "girl"
    facing = 1,
    pose = "idle",      // idle|walk|run|sprint|sit_ride|fall_reach|fall_drift|hit_wall|kneel_gasp|spin_hug|wave|turn_look
    t = 0,
    blush = false,
    smile = false,
    sad = false,
    crying = false,
    bubble = null,
    bubblePop = 0,
    alpha = 1.0,
    scale = 1.0,
    lean = 0.0,
    windUp = 0.0,       // >0 强气流向上吹起头发与衣摆（跳楼机坠落核心物理表现！）
  } = opts || {};

  ctx.save();
  ctx.globalAlpha = clamp(alpha, 0, 1);
  ctx.translate(Math.round(x), Math.round(footY));
  if (lean) ctx.rotate(lean);
  if (scale !== 1.0) ctx.scale(scale, scale);

  const isGirl = role === "girl";
  const breath = Math.round(Math.sin(t * 3.8 + (isGirl ? 1.1 : 0)) * 0.7);
  const blink = (Math.floor(t * 0.75 + (isGirl ? 2 : 0)) % 5 === 0) && ((t * 0.75) % 1 < 0.13);
  const wind = Math.sin(t * 5.0) * 2.4 + (pose === "sprint" ? 5.0 : 1.5);

  // 抗 Bloom 泛白摩登都市夜游穿搭（男：黑青飞行夹克+青蓝卫衣帽衫；女：藕粉短风衣+深蓝百褶裙+飘逸长马尾）
  const outline = "#101422";
  const hairCol = isGirl ? "#36201c" : "#151d2e";
  const hairHi  = isGirl ? "#7a4c3e" : "#3f5375";
  const skin    = "#dfb498";
  const jacket  = isGirl ? "#c48a94" : "#22324d";
  const jShade  = isGirl ? "#9e6873" : "#162136";
  const shirt   = isGirl ? "#cfc8c0" : "#b8c7d9";
  const accent  = isGirl ? "#e11d48" : "#38bdf8";
  const bottom  = isGirl ? "#1e2e54" : "#192030";
  const shoe    = isGirl ? "#3d2321" : "#283142";

  if (pose !== "fall_reach" && pose !== "fall_drift" && pose !== "sit_ride") {
    px(ctx, -11, -2, 22, 4, "rgba(2,6,23,0.48)");
  }

  let bodyY = -32 + breath;
  let headY = -51 + breath;

  // 1. 腿部动作
  if (pose === "sit_ride") {
    // 坐在跳楼机高空座椅上双腿自然前垂微晃
    bodyY = -26 + breath;
    headY = -45 + breath;
    const kick = Math.round(Math.sin(t * 9 + (isGirl ? 1.5 : 0)) * 2);
    px(ctx, -7, -9, 5, 11 + kick, bottom);
    px(ctx, 2, -9, 5, 11 - kick, bottom);
    px(ctx, -8, 1 + kick, 6, 3, shoe);
    px(ctx, 2, 1 - kick, 6, 3, shoe);
  } else if (pose === "kneel_gasp") {
    bodyY = -20 + breath * 1.4;
    headY = -38 + breath * 1.4;
    px(ctx, -10, -9, 9, 8, bottom);
    px(ctx, 1, -7, 9, 7, bottom);
    px(ctx, -11, -3, 7, 3, shoe);
  } else if (pose === "fall_reach" || pose === "fall_drift") {
    // 失重高空踢腾四肢！
    const flail = Math.round(Math.sin(t * 16.0) * 5);
    bodyY = -34;
    headY = -53;
    pxLine(ctx, -4, -14, -10 - flail, -2, isGirl ? skin : bottom, 4);
    pxLine(ctx, 4, -14, 10 + flail, -4, isGirl ? skin : bottom, 4);
    if (isGirl) {
      px(ctx, -12, bodyY + 12, 24, 9, bottom);
    }
  } else {
    const hz = pose === "sprint" ? 18.0 : (pose === "run" ? 14.0 : 8.5);
    const amp = pose === "sprint" ? 8 : (pose === "run" ? 6 : (pose === "walk" ? 3.5 : 0));
    const stride = amp > 0 ? Math.round(Math.sin(t * hz) * amp) : 0;
    const bounce = amp >= 6 ? -Math.abs(Math.round(Math.sin(t * hz) * 2.5)) : 0;
    bodyY += bounce;
    headY += bounce;
    if (isGirl) {
      px(ctx, -11, bodyY + 12, 22, 11, outline);
      px(ctx, -10, bodyY + 13, 20, 9, bottom);
      const l1 = Math.round(-5 - stride * 0.5);
      const l2 = Math.round(2 + stride * 0.5);
      px(ctx, l1, -11, 4, 8, skin);
      px(ctx, l2, -11, 4, 8, skin);
      px(ctx, l1 - 1, -3, 6, 3, shoe);
      px(ctx, l2 - 1, -3, 6, 3, shoe);
    } else {
      const l1 = Math.round(-6 - stride * 0.6);
      const l2 = Math.round(2 + stride * 0.6);
      px(ctx, l1 - 1, -15, 6, 13, outline);
      px(ctx, l2 - 1, -15, 6, 13, outline);
      px(ctx, l1, -14, 4, 11, bottom);
      px(ctx, l2, -14, 4, 11, "#121826");
      px(ctx, l1 - 1, -3, 6, 3, shoe);
      px(ctx, l2 - 1, -3, 6, 3, shoe);
    }
  }

  // 飘动围巾丝带（仅女孩佩戴顺滑连贯的暗红围巾，从后颈自然扬出，绝不出现断层浮空色块）
  if (isGirl) {
    const tailLen = 9 + Math.round(wind * 0.7);
    const tailDx = -facing * (6 + tailLen);
    const tailDy = bodyY + 5 - Math.round(windUp * 14) + Math.round(Math.sin(t * 9.5) * 2.0);
    pxLine(ctx, -facing * 5, bodyY + 2, tailDx, tailDy, "#be123c", 3);
    px(ctx, -facing * 7, bodyY + 1, 4, 3, "#e11d48");
  }

  // 2. 躯干服装
  px(ctx, -9, bodyY - 1, 18, 17, outline);
  px(ctx, -10, bodyY + 1, 20, 14, outline);
  px(ctx, -9, bodyY + 1, 18, 14, jacket);
  px(ctx, -9, bodyY + 1, 3, 14, jShade);
  px(ctx, 6, bodyY + 1, 3, 14, jShade);
  px(ctx, -3, bodyY, 6, 13, shirt);
  px(ctx, -2, bodyY + 2, 4, 5, accent);

  // 3. 高能手臂动作
  if (pose === "sit_ride") {
    // 握紧安全压杆或伸手牵身旁伴侣
    pxLine(ctx, -7, bodyY + 5, -12, bodyY + 10, jacket, 3);
    pxLine(ctx, 7, bodyY + 5, 13, bodyY + 10, jacket, 3);
    px(ctx, facing * 12, bodyY + 9, 4, 3, skin);
  } else if (pose === "fall_reach") {
    // 向下拼命伸长双臂试图抓住对方！
    pxLine(ctx, facing * 6, bodyY + 4, facing * 18, bodyY + 16, outline, 5);
    pxLine(ctx, facing * 6, bodyY + 4, facing * 18, bodyY + 16, jacket, 3);
    px(ctx, facing * 17, bodyY + 15, 4, 4, skin);
    pxLine(ctx, -facing * 6, bodyY + 4, -facing * 14, bodyY - 10, jacket, 3);
  } else if (pose === "fall_drift") {
    // 失重仰面向上伸手飘远
    pxLine(ctx, -facing * 6, bodyY + 4, -facing * 16, bodyY - 12, outline, 5);
    pxLine(ctx, -facing * 6, bodyY + 4, -facing * 16, bodyY - 12, jacket, 3);
    px(ctx, -facing * 17, bodyY - 14, 4, 4, skin);
  } else if (pose === "hit_wall") {
    // 伸手紧贴无形雨幕玻璃墙（手臂从肩部平滑延展至墙面，动作舒展深情）
    pxLine(ctx, facing * 6, bodyY + 4, facing * 17, bodyY - 2, outline, 5);
    pxLine(ctx, facing * 6, bodyY + 4, facing * 17, bodyY - 2, jacket, 3);
    px(ctx, facing * 16 - (facing < 0 ? 3 : 0), bodyY - 5, 4, 5, skin);
    // 另一只手微垂贴身
    px(ctx, -facing * 8, bodyY + 4, 3, 10, jShade);
    px(ctx, -facing * 8, bodyY + 13, 3, 2, skin);
  } else if (pose === "kneel_gasp") {
    // 捂住胸口大口喘息
    pxLine(ctx, -7, bodyY + 5, -1, bodyY + 9, jacket, 3);
    pxLine(ctx, 7, bodyY + 5, 1, bodyY + 9, jacket, 3);
    px(ctx, -2, bodyY + 8, 4, 3, skin);
  } else if (pose === "spin_hug") {
    pxLine(ctx, facing * 5, bodyY + 4, facing * 14, bodyY + 6, jacket, 3);
    px(ctx, facing * 13, bodyY + 5, 3, 3, skin);
  } else if (pose === "wave") {
    // 向外侧舒展轻快挥手，绝不遮挡脸颊！
    const wv = Math.round(Math.sin(t * 9) * 3);
    pxLine(ctx, facing * 7, bodyY + 4, facing * 17 + wv, bodyY - 6, outline, 5);
    pxLine(ctx, facing * 7, bodyY + 4, facing * 17 + wv, bodyY - 6, jacket, 3);
    px(ctx, facing * 17 + wv - (facing < 0 ? 3 : 0), bodyY - 8, 4, 4, skin);
    px(ctx, -facing * 9, bodyY + 3, 3, 11, jacket);
    px(ctx, -facing * 9, bodyY + 13, 3, 2, skin);
  } else if (pose === "run" || pose === "sprint") {
    const sw = Math.round(Math.sin(t * (pose === "sprint" ? 18 : 14)) * 8);
    pxLine(ctx, -6, bodyY + 4, -9 - sw, bodyY + 12, jacket, 3);
    pxLine(ctx, 6, bodyY + 4, 9 + sw, bodyY + 12, jacket, 3);
  } else {
    px(ctx, -11, bodyY + 2, 3, 12, jacket);
    px(ctx, 8, bodyY + 2, 3, 12, jacket);
    px(ctx, -11, bodyY + 13, 3, 2, skin);
    px(ctx, 8, bodyY + 13, 3, 2, skin);
  }

  // 4. 圆润日式像素头 + 受气流 windUp 物理吹扬的飘逸马尾
  if (isGirl) {
    const pRoot = -facing * 8;
    const sway = Math.round(Math.sin(t * 6.0) * 2.5 + wind * 0.7);
    const pEndY = headY + 19 - Math.round(windUp * 24);
    pxLine(ctx, pRoot, headY + 6, pRoot - facing * (10 + sway), pEndY, outline, 6);
    pxLine(ctx, pRoot, headY + 6, pRoot - facing * (10 + sway), pEndY, hairCol, 4);
    px(ctx, pRoot - facing - 1, headY + 4, 3, 3, "#e11d48");
    px(ctx, -10, headY + 9, 20, 11, outline);
    px(ctx, -9, headY + 10, 18, 9, hairCol);
  }
  px(ctx, -8, headY - 2, 16, 20, outline);
  px(ctx, -10, headY, 20, 17, outline);
  px(ctx, -11, headY + 3, 22, 12, outline);
  px(ctx, -8, headY + 4, 16, 13, skin);
  px(ctx, -9, headY + 6, 18, 9, skin);
  px(ctx, -8, headY - 1, 16, 6, hairCol);
  px(ctx, -10, headY + 1, 20, 6, hairCol);
  px(ctx, -10, headY + 5, 3, isGirl ? 11 : 7, hairCol);
  px(ctx, 7, headY + 5, 3, isGirl ? 11 : 7, hairCol);
  px(ctx, -6, headY + 5, 3, 3, hairCol);
  px(ctx, 0, headY + 5, 3, 3, hairCol);
  px(ctx, 4, headY + 5, 3, 3, hairCol);
  px(ctx, -6, headY + 1, 5, 2, hairHi);
  px(ctx, 1, headY + 1, 5, 2, hairHi);

  const eyeOff = facing * 2;
  if (blink) {
    px(ctx, -5 + eyeOff, headY + 11, 3, 1, "#101422");
    px(ctx, 2 + eyeOff, headY + 11, 3, 1, "#101422");
  } else {
    px(ctx, -5 + eyeOff, headY + 9, 3, 4, "#101422");
    px(ctx, 2 + eyeOff, headY + 9, 3, 4, "#101422");
    px(ctx, -5 + eyeOff, headY + 9, 1, 1, "#cbd5e1");
    px(ctx, 2 + eyeOff, headY + 9, 1, 1, "#cbd5e1");
  }
  if (blush) {
    px(ctx, -7 + eyeOff, headY + 13, 3, 2, "rgba(225,29,72,0.45)");
    px(ctx, 4 + eyeOff, headY + 13, 3, 2, "rgba(225,29,72,0.45)");
  }
  if (smile) px(ctx, -1 + eyeOff, headY + 15, 3, 1, "#8c4d3b");
  if (sad) px(ctx, -1 + eyeOff, headY + 16, 3, 1, "#6b3a2c");
  if (crying) {
    const ty = Math.floor(t * 14) % 6;
    px(ctx, 2 + eyeOff, headY + 13 + ty, 2, 3, "#38bdf8");
  }

  ctx.restore();
  if (bubble && bubblePop > 0.05) {
    drawBubble(ctx, x, footY + (headY - 8) * scale, bubble, bubblePop, t);
  }
}

// ---------------------------------------------------------------------------
// 游乐园 16:9 宏大背景组件：旋转发光摩天轮 / 霓虹跳楼机铁塔 / 像素烟花 / 动感速度线
// ---------------------------------------------------------------------------
function drawFerrisWheel(ctx, cx, cy, r, t, power = 1.0) {
  // 金属支架
  pxLine(ctx, cx, cy, cx - r * 0.55, cy + r * 1.15, "#1e293b", 4);
  pxLine(ctx, cx, cy, cx + r * 0.55, cy + r * 1.15, "#1e293b", 4);
  pxLine(ctx, cx - r * 0.35, cy + r * 0.72, cx + r * 0.35, cy + r * 0.72, "#334155", 2);

  // 霓虹外环与辐条
  ctx.save();
  ctx.strokeStyle = power > 0.5 ? "rgba(56,189,248,0.78)" : "rgba(51,65,85,0.65)";
  ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
  ctx.strokeStyle = power > 0.5 ? "rgba(244,114,182,0.55)" : "rgba(30,41,59,0.5)";
  ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.arc(cx, cy, r * 0.68, 0, Math.PI * 2); ctx.stroke();

  const cabins = 12;
  const cabCols = ["#38bdf8", "#f472b6", "#facc15", "#a78bfa"];
  for (let i = 0; i < cabins; i++) {
    const a = t * 0.32 + (i / cabins) * Math.PI * 2;
    const gx = cx + Math.cos(a) * r;
    const gy = cy + Math.sin(a) * r;
    ctx.strokeStyle = "rgba(148,163,184,0.28)";
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(gx, gy); ctx.stroke();
    // 彩色发光轿厢
    const col = power > 0.3 ? cabCols[i % 4] : "#334155";
    px(ctx, gx - 5, gy - 2, 10, 9, "#0f172a");
    px(ctx, gx - 4, gy - 1, 8, 7, col);
    if (power > 0.5) px(ctx, gx - 2, gy + 1, 4, 3, "rgba(255,255,255,0.45)");
  }
  pxCircle(ctx, cx, cy, 8, "#0f172a");
  pxCircle(ctx, cx, cy, 5, power > 0.5 ? "#facc15" : "#475569");
  ctx.restore();
}

function drawDropTower(ctx, tx, topY, botY, t, audio, lit = 1.0) {
  // 高耸直插云霄的霓虹跳楼机桁架铁塔
  px(ctx, tx - 14, topY, 28, botY - topY, "#111827");
  px(ctx, tx - 12, topY, 3, botY - topY, "#334155");
  px(ctx, tx + 9, topY, 3, botY - topY, "#334155");
  // 交叉钢梁与逐级点亮的霓虹灯条！
  for (let y = topY + 8; y < botY; y += 16) {
    pxLine(ctx, tx - 11, y, tx + 10, y + 14, "#1f2937", 2);
    pxLine(ctx, tx + 10, y, tx - 11, y + 14, "#1f2937", 2);
    if (lit > 0.2) {
      const wave = 0.5 + 0.5 * Math.sin(y * 0.08 - t * 10.0);
      const col = wave > 0.5 ? "#38bdf8" : "#f43f5e";
      px(ctx, tx - 15, y, 2, 8, col);
      px(ctx, tx + 13, y, 2, 8, col);
    }
  }
  // 塔顶霓虹皇冠信号塔
  px(ctx, tx - 18, topY - 6, 36, 8, "#1e293b");
  if (lit > 0.2) {
    px(ctx, tx - 16, topY - 4, 32, 3, "#facc15");
    pxCircle(ctx, tx, topY - 12, 4 + Math.round(audio.kick * 2), "#f43f5e");
  }
}

function drawFirework(ctx, cx, cy, cycle, colMain, colOuter) {
  const u = clamp(cycle, 0, 1);
  if (u < 0.04 || u > 0.96) return;
  const r = 8 + easeOutCubic(u) * 46;
  const alpha = u < 0.20 ? u / 0.20 : (1.0 - (u - 0.20) / 0.80);
  ctx.save();
  ctx.globalAlpha = clamp(alpha, 0, 1);
  for (let k = 0; k < 16; k++) {
    const a = (k / 16) * Math.PI * 2;
    const g = u * u * 14;
    px(ctx, cx + Math.cos(a) * r, cy + Math.sin(a) * r + g, 3, 3, colMain);
    px(ctx, cx + Math.cos(a) * r * 0.65, cy + Math.sin(a) * r * 0.65 + g * 0.5, 2, 2, colOuter);
  }
  ctx.restore();
}

function drawParkSkyline(ctx, yBase, t, lit = 1.0) {
  // 远景游乐园剪影：城堡尖塔、云霄飞车波浪轨、城市灯楼
  px(ctx, 0, yBase - 46, PW, 52, "#0b1124");
  for (let bx = 0; bx < PW; bx += 42) {
    const bh = 28 + ((bx * 37) % 44);
    px(ctx, bx, yBase - bh, 36, bh + 8, "#0f172f");
    if (lit > 0.2) {
      for (let wy = yBase - bh + 6; wy < yBase - 8; wy += 9) {
        px(ctx, bx + 6, wy, 5, 4, (bx + wy) % 3 === 0 ? "#38bdf8" : "#d99b26");
        px(ctx, bx + 20, wy, 5, 4, (bx + wy) % 2 === 0 ? "#f472b6" : "#d99b26");
      }
    }
  }
  // 右侧起伏的云霄飞车发光轨道！
  for (let x = 380; x < PW; x += 6) {
    const cy = yBase - 34 - Math.sin((x - 380) * 0.045) * 26;
    px(ctx, x, cy, 6, 3, lit > 0.3 ? "#f43f5e" : "#334155");
    if (x % 24 === 0) px(ctx, x + 2, cy + 3, 2, yBase - cy, "#1e293b");
  }
}

// ---------------------------------------------------------------------------
// 主入口：原生 16:9 (640×360) 《跳楼机》28s 核弹副歌 6 大特色分镜微电影
// ---------------------------------------------------------------------------
export function renderCustomScene(ctx, t, duration, audio, state, cam, glowAnchors, posterMode, script) {
  const effT = posterMode ? 15.6 : t; // 纯净封面定格在最具震撼传播力的「一半晴天一半雨季·撞击发光结界」封神名场面！

  if (cam) {
    cam.tyndallBurst = 0.0;
    cam.lightLeak = 0.0;
    cam.cutDark = 0.0;
    cam.inkDesat = 0.0;
    cam.roll = 0.0;
    cam.zoom = 1.02;
    cam.panX = 0.0;
    cam.panY = 0.0;
    if (!posterMode) {
      const cuts = [
        { at: 3.60, kind: "leak" },
        { at: 7.05, kind: "dark" },
        { at: 10.70, kind: "leak" },
        { at: 17.30, kind: "dark" },
        { at: 23.90, kind: "leak" },
      ];
      for (const c of cuts) {
        const d = Math.abs(effT - c.at);
        if (d < 0.20) {
          const w = 1.0 - d / 0.20;
          if (c.kind === "dark") cam.cutDark = Math.max(cam.cutDark, w * 0.65);
          else cam.lightLeak = Math.max(cam.lightLeak, w * 0.38);
        }
      }
    }
  }

  // =========================================================================
  // Shot 1 (0.00~3.60s): 【0.0s 核弹开场】16:9 赛博游乐园全景 · 霓虹跳楼机弹射狂飙升空！
  // =========================================================================
  if (effT < 3.60) {
    const u = clamp(effT / 3.60, 0, 1);
    const launchU = easeInCubic(smoothstep(0.08, 1.0, u));
    const camDrop = launchU * 140; // 镜头随跳楼机狂飙升空，整座游乐园向下疾驰远离！

    if (cam) {
      cam.zoom = lerp(1.00, 1.12, u);
      if (u > 0.08 && u < 0.30) {
        cam.shakeX = Math.sin(effT * 85) * 0.009;
        cam.shakeY = Math.cos(effT * 80) * 0.009;
      }
    }

    drawGrad(ctx, 0, PH, "#070b22", "#171746", "#351e54");
    // 繁星高速向下拉扯成竖向流光速度线！
    for (let i = 0; i < 65; i++) {
      const sx = (i * 53 + 17) % PW;
      const sy = ((i * 41 + effT * (80 + launchU * 420)) % (PH + 40)) - 20;
      px(ctx, sx, sy, 1, 2 + Math.round(launchU * 14), i % 3 === 0 ? "#fde68a" : "#bae6fd");
    }

    // 向下远去的游乐园宏大夜景（左巨型摩天轮 + 右云霄飞车 + 烟花）
    drawFirework(ctx, 118, 86 + camDrop * 0.5, (effT * 0.55) % 1.0, "#facc15", "#fde68a");
    drawFirework(ctx, 512, 74 + camDrop * 0.5, (effT * 0.55 + 0.45) % 1.0, "#fb7185", "#fecdd3");
    drawParkSkyline(ctx, 294 + camDrop, effT, 1.0);
    drawFerrisWheel(ctx, 134, 198 + camDrop, 66, effT, 1.0);

    // 底部湿润广场
    px(ctx, 0, 294 + camDrop, PW, 120, "#090e1c");

    // 画面正中直插云霄的跳楼机铁塔！
    drawDropTower(ctx, 320, -40, 360, effT, audio, 1.0);

    // 弹射座椅平台 + 底部喷射的青粉霓虹推进光弧！
    const carY = lerp(246, 132, launchU);
    if (launchU > 0.02) {
      pxCircle(ctx, 320, carY + 14, 24 + Math.round(audio.bass * 12), "rgba(56,189,248,0.28)");
      px(ctx, 286, carY + 10, 68, 4, "#38bdf8");
      for (let sp = 0; sp < 10; sp++) {
        px(ctx, 286 + sp * 7, carY + 14 + ((effT * 180 + sp * 11) % 34), 2, 10, sp % 2 === 0 ? "#f472b6" : "#fde047");
      }
    }
    px(ctx, 276, carY - 10, 88, 18, "#1e293b");
    px(ctx, 276, carY + 6, 88, 5, "#f43f5e");

    // 两只并肩紧握双手、兴奋大笑升空的像素小人！
    drawActor(ctx, 302, carY + 4, {
      role: "boy", facing: 1, pose: "sit_ride", smile: true, blush: true,
      windUp: launchU * 0.5, bubble: "heart", bubblePop: smoothstep(0.15, 0.35, u), t: effT, scale: 1.05,
    });
    drawActor(ctx, 338, carY + 4, {
      role: "girl", facing: -1, pose: "sit_ride", smile: true, blush: true,
      windUp: launchU * 0.5, bubble: "sparkle", bubblePop: smoothstep(0.25, 0.45, u), t: effT, scale: 1.05,
    });
    // 两人交握的小手与亮银安全压杆
    px(ctx, 316, carY - 12, 8, 4, "#dfb498");
    px(ctx, 282, carY - 8, 76, 3, "#94a3b8");

    // 底部柔和压暗托底保护 16:9 字幕清晰可读
    px(ctx, 0, 308, PW, PH - 308, "rgba(7,10,22,0.72)");
    glowAnchors.push({ x: 0.5, y: 1.0 - carY / PH, color: [0.35, 0.80, 1.0], power: 0.32 + 0.12 * audio.bass, r: 0.38, flare: 0.18 });
    return;
  }

  // =========================================================================
  // Shot 2 (3.60~7.05s): 【失重最高点 0.4s 悬停 -> 闪电心碎 -> 垂直 90° 急速坠落！】
  // =========================================================================
  if (effT < 7.05) {
    const u = clamp((effT - 3.60) / 3.45, 0, 1);
    const dropU = easeInCubic(smoothstep(0.26, 1.0, u)); // 前 0.9s 云巅失重悬停 -> 猛然垂直狂坠！
    const flash = (u > 0.20 && u < 0.30) ? (1.0 - Math.abs(u - 0.25) / 0.05) : 0.0;

    if (cam) {
      cam.roll = lerp(0.0, -0.07, dropU);
      cam.zoom = lerp(1.06, 1.16, dropU);
      if (dropU > 0.05) {
        cam.shakeX = Math.sin(effT * 90) * 0.007 * dropU;
        cam.shakeY = Math.cos(effT * 85) * 0.008 * dropU;
      }
      cam.lightningFlash = flash * 0.65;
    }

    drawGrad(ctx, 0, PH, "#06081a", "#18123b", "#3b1745");
    // 巨型冷色圆月悬于双塔之间正上方云巅（完美避开左右钢轨！）
    const moonY = 74 - dropU * 96;
    pxCircle(ctx, 320, moonY, 38, "rgba(186,230,253,0.14)");
    pxCircle(ctx, 320, moonY, 24, "#cbd5e1");
    pxCircle(ctx, 312, moonY - 5, 6, "#94a3b8");
    pxCircle(ctx, 327, moonY + 7, 4, "#94a3b8");

    // 疾速向上抽离的夜云带（强化云巅自由落体纵深）
    for (let c = 0; c < 6; c++) {
      const cx = 170 + c * 62;
      const cy = ((c * 83 - effT * (55 + dropU * 320)) % (PH + 80) + (PH + 80)) % (PH + 80) - 40;
      pxCircle(ctx, cx, cy, 24, "rgba(30,27,75,0.45)");
      pxCircle(ctx, cx + 18, cy + 4, 18, "rgba(49,46,129,0.35)");
    }

    // 密集垂直向上狂掠的速度线与失重霓虹灯流（强烈垂直坠落感！）
    for (let i = 0; i < 78; i++) {
      const lx = (i * 37 + 11) % PW;
      const spd = 70 + dropU * 680;
      const ly = ((i * 59 - effT * spd) % (PH + 60) + (PH + 60)) % (PH + 60) - 30;
      const len = 5 + Math.round(dropU * 38);
      px(ctx, lx, ly, i % 5 === 0 ? 2 : 1, len, i % 4 === 0 ? "#f43f5e" : (i % 4 === 1 ? "#38bdf8" : "rgba(226,232,240,0.45)"));
    }

    // 两侧疾速向上掠过的跳楼机塔轨框架（压迫感拉满！）
    const railShift = (effT * (40 + dropU * 520)) % 48;
    px(ctx, 130, 0, 8, PH, "#1e293b");
    px(ctx, 502, 0, 8, PH, "#1e293b");
    for (let y = -48; y < PH + 48; y += 48) {
      px(ctx, 130, y - railShift, 18, 4, "#38bdf8");
      px(ctx, 492, y - railShift, 18, 4, "#f43f5e");
    }

    // 劈裂夜空的锯齿闪电（心碎松手瞬间！）
    if (flash > 0.1) {
      pxLine(ctx, 320, 0, 304, 96, "#e0f2fe", 3);
      pxLine(ctx, 304, 96, 336, 178, "#bae6fd", 3);
      pxLine(ctx, 336, 178, 316, 280, "#7dd3fc", 2);
    }

    // 核心动作戏：男孩在上方拼命俯身向下伸手抓，女孩随狂风失重拉远滑落！
    const sep = easeOutCubic(dropU) * 76;
    const bx = 286 - sep * 0.45;
    const by = 186 - sep * 0.35;
    const gx = 354 + sep * 0.60;
    const gy = 192 + sep * 0.55;

    // 两人之间崩断飞散的红色心形光丝碎片！
    for (let p = 0; p < 12; p++) {
      const pu = p / 11;
      const sx = lerp(bx + 18, gx - 18, pu) + Math.sin(effT * 12 + p) * (4 + dropU * 16);
      const sy = lerp(by - 20, gy - 20, pu) - dropU * (p % 3) * 14;
      px(ctx, sx, sy, 3, 3, p % 2 === 0 ? "#fb7185" : "#fde047");
    }

    drawActor(ctx, bx, by, {
      role: "boy", facing: 1, pose: "fall_reach", lean: 0.28 * dropU, windUp: 0.9,
      sad: true, crying: dropU > 0.2, t: effT, scale: 1.24,
    });
    drawActor(ctx, gx, gy, {
      role: "girl", facing: -1, pose: "fall_drift", lean: -0.32 * dropU, windUp: 1.0,
      sad: true, crying: true, t: effT, scale: 1.22,
    });

    px(ctx, 0, 308, PW, PH - 308, "rgba(7,10,22,0.78)");
    glowAnchors.push({ x: 0.5, y: 0.52, color: [0.95, 0.35, 0.55], power: 0.28 + 0.15 * flash, r: 0.42, flare: 0.18 });
    return;
  }

  // =========================================================================
  // Shot 3 (7.05~10.70s): 【16:9 独有电影奇观 · 三联斜切动态胶片窗！（全全身高能戏，绝无大头贴！）】
  // =========================================================================
  if (effT < 10.70) {
    const u = clamp((effT - 7.05) / 3.65, 0, 1);
    const p2 = easeOutCubic(smoothstep(0.10, 0.34, u));
    const p3 = easeOutCubic(smoothstep(0.24, 0.48, u));

    px(ctx, 0, 0, PW, PH, "#080c18");

    // --- 左斜幅 (x: 0..236)：曾经疯狂浪漫的烟花游乐园牵手共舞！ ---
    ctx.save();
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(246, 0); ctx.lineTo(192, 310); ctx.lineTo(0, 310); ctx.closePath();
    ctx.clip();
    drawGrad(ctx, 0, 310, "#1c1240", "#61215c", "#c95344", 0, 250);
    drawFirework(ctx, 88, 82, (effT * 0.65) % 1.0, "#fde047", "#ffffff");
    drawFirework(ctx, 174, 114, (effT * 0.65 + 0.45) % 1.0, "#38bdf8", "#e0f2fe");
    px(ctx, 0, 256, 250, 60, "#11162b");
    const sway = Math.sin(effT * 4.5) * 4;
    drawActor(ctx, 78 + sway, 274, { role: "boy", facing: 1, pose: "spin_hug", smile: true, blush: true, t: effT, scale: 1.16 });
    drawActor(ctx, 128 - sway, 274, { role: "girl", facing: -1, pose: "spin_hug", smile: true, blush: true, bubble: "heart", bubblePop: 1.0, t: effT, scale: 1.16 });
    ctx.restore();

    // --- 中斜幅 (x: 192..448)：霓虹暴雨夜女孩狠心转身甩开手奔离！ ---
    if (p2 > 0.01) {
      ctx.save();
      ctx.translate(0, lerp(140, 0, p2));
      ctx.beginPath(); ctx.moveTo(254, 0); ctx.lineTo(462, 0); ctx.lineTo(408, 310); ctx.lineTo(200, 310); ctx.closePath();
      ctx.clip();
      drawGrad(ctx, 0, 310, "#060d24", "#11254d", "#1d3563", 195, 270);
      px(ctx, 195, 256, 270, 60, "#0a1020");
      for (let r = 0; r < 40; r++) {
        const rx = 200 + (r * 23) % 260;
        const ry = (r * 37 + effT * 260) % 300;
        pxLine(ctx, rx, ry, rx - 3, ry + 11, "rgba(125,211,252,0.48)", 1);
      }
      const runAway = smoothstep(0.18, 0.95, u);
      drawActor(ctx, 272, 274, { role: "boy", facing: 1, pose: "hit_wall", sad: true, crying: true, t: effT, scale: 1.16 });
      drawActor(ctx, lerp(318, 412, runAway), 274, { role: "girl", facing: 1, pose: "sprint", lean: 0.16, sad: true, crying: true, t: effT, scale: 1.16 });
      ctx.restore();
    }

    // --- 右斜幅 (x: 408..640)：熄灯尖顶旋转木马阶梯前男孩跌坐捂胸喘息 + 心跳红线！ ---
    if (p3 > 0.01) {
      ctx.save();
      ctx.translate(0, lerp(-140, 0, p3));
      ctx.beginPath(); ctx.moveTo(470, 0); ctx.lineTo(PW, 0); ctx.lineTo(PW, 310); ctx.lineTo(416, 310); ctx.closePath();
      ctx.clip();
      drawGrad(ctx, 0, 310, "#090b1a", "#171730", "#221a38", 412, 230);
      // 经典尖顶条纹熄灯旋转木马穹顶 + 旗杆 + 垂吊像素木马轮廓！
      const mcx = 548;
      ctx.fillStyle = "#1e293b";
      ctx.beginPath(); ctx.moveTo(mcx, 56); ctx.lineTo(mcx - 74, 114); ctx.lineTo(mcx + 74, 114); ctx.closePath(); ctx.fill();
      // 暗红条纹帐篷脊线 + 顶部小旗
      for (let st = -2; st <= 2; st++) {
        pxLine(ctx, mcx, 58, mcx + st * 26, 113, st % 2 === 0 ? "#4c1d3d" : "#334155", 3);
      }
      px(ctx, mcx - 1, 40, 2, 16, "#64748b");
      px(ctx, mcx + 1, 42, 10, 5, "#9f1239");
      px(ctx, mcx - 76, 113, 152, 8, "#334155");
      // 熄灯小圆灯串
      for (let b = 0; b < 9; b++) px(ctx, mcx - 66 + b * 16, 116, 3, 3, b % 3 === 0 ? "#94a3b8" : "#475569");
      // 立柱与垂吊木马轮廓
      for (let k = 0; k < 4; k++) {
        const kx = mcx - 52 + k * 35;
        px(ctx, kx, 121, 3, 134, "#1e293b");
        const hy = 186 + (k % 2) * 14;
        px(ctx, kx - 8, hy, 18, 9, "#27344c");
        px(ctx, kx + 6, hy - 7, 6, 8, "#27344c");
        px(ctx, kx - 6, hy + 9, 3, 8, "#1e293b");
        px(ctx, kx + 5, hy + 9, 3, 8, "#1e293b");
      }
      px(ctx, 412, 256, 230, 60, "#0d111f");
      // 空中剧烈起伏的红色心电图脉冲（劫后余生好难呼吸！）
      for (let x = 432; x < 626; x += 3) {
        const ph = (x - 432) * 0.085 - effT * 8.0;
        const spike = Math.pow(Math.max(0, Math.sin(ph)), 7) * 26;
        px(ctx, x, 168 - spike, 3, 2, "#f43f5e");
      }
      drawActor(ctx, 536, 276, { role: "boy", facing: -1, pose: "kneel_gasp", sad: true, crying: true, t: effT, scale: 1.22 });
      ctx.restore();
    }

    // 两道发光斜切分镜框线 + 底部干净字幕区
    pxLine(ctx, 250, 0, 196, 310, "#e2e8f0", 3);
    pxLine(ctx, 466, 0, 412, 310, "#e2e8f0", 3);
    px(ctx, 0, 308, PW, PH - 308, "#080c18");
    px(ctx, 0, 308, PW, 2, "rgba(226,232,240,0.45)");
    glowAnchors.push({ x: 0.5, y: 0.52, color: [0.95, 0.45, 0.65], power: 0.24, r: 0.45, flare: 0.14 });
    return;
  }

  // =========================================================================
  // Shot 4 (10.70~17.30s): 【年度封神 16:9 奇观】盛夏晴空骤切「左晴天 × 右雨季」发光气象结界！！
  // =========================================================================
  if (effT < 17.30) {
    const u = clamp((effT - 10.70) / 6.60, 0, 1);
    // 前半段 (10.7~13.8s, u < 0.47)：盛夏难得放晴！
    // 后半段 (13.8~17.3s, u >= 0.47)：一道蓝色暴雨结界从右侧横扫压到画面正中 x=320，将男孩死死困在雨季！
    const stormSweep = easeOutCubic(smoothstep(0.45, 0.68, u));
    const wallX = Math.round(lerp(PW + 20, 320, stormSweep));

    if (cam) {
      cam.zoom = lerp(1.01, 1.09, stormSweep);
      if (u > 0.66 && u < 0.74) {
        cam.shakeX = Math.sin(effT * 80) * 0.006; // 撞上雨幕结界瞬间微震！
      }
    }

    // --- 左侧世界（x: 0..wallX）：新海诚盛夏晴空 · 透光积雨云 + 远山 + 丁达尔光束 + 公园栅栏与飞鸽！ ---
    ctx.save();
    ctx.beginPath(); ctx.rect(0, 0, Math.max(0, wallX), PH); ctx.clip();
    drawGrad(ctx, 0, 268, "#0f568c", "#2d92c7", "#c4e4f2", 0, PW);

    // 斜洒暖金色丁达尔阳光光束
    ctx.save();
    ctx.fillStyle = "rgba(254, 240, 138, 0.08)";
    for (let ray = 0; ray < 3; ray++) {
      ctx.beginPath();
      ctx.moveTo(40 + ray * 70, 0);
      ctx.lineTo(105 + ray * 70, 0);
      ctx.lineTo(220 + ray * 75, 280);
      ctx.lineTo(145 + ray * 75, 280);
      ctx.closePath();
      ctx.fill();
    }
    ctx.restore();

    // 柔和暖阳
    pxCircle(ctx, 84, 66, 30, "rgba(253,224,71,0.22)");
    pxCircle(ctx, 84, 66, 17, "#f5cb5c");

    // 宏大层次感盛夏积雨云（淡蓝云底 + 米白中层 + 亮暖云顶，告别单调小圆团）
    const drawCumulus = (cx, cy, s) => {
      pxCircle(ctx, cx - 22 * s, cy + 12 * s, 18 * s, "#9bc2d9");
      pxCircle(ctx, cx + 24 * s, cy + 12 * s, 17 * s, "#9bc2d9");
      pxCircle(ctx, cx, cy + 14 * s, 24 * s, "#b2d1e3");
      pxCircle(ctx, cx - 18 * s, cy + 4 * s, 19 * s, "#d6dce0");
      pxCircle(ctx, cx + 18 * s, cy + 5 * s, 18 * s, "#d6dce0");
      pxCircle(ctx, cx, cy - 6 * s, 24 * s, "#e4e2da");
      pxCircle(ctx, cx - 8 * s, cy - 14 * s, 16 * s, "#ebe6d8");
    };
    drawCumulus(210, 92, 1.15);
    drawCumulus(48, 128, 0.72);
    drawCumulus(390, 86, 1.05);

    // 淡青远山剪影 + 远方晴日游乐园摩天轮微影
    ctx.fillStyle = "#5c9eb8";
    ctx.beginPath();
    ctx.moveTo(0, 246); ctx.lineTo(68, 196); ctx.lineTo(148, 228); ctx.lineTo(234, 188);
    ctx.lineTo(340, 224); ctx.lineTo(440, 192); ctx.lineTo(PW, 232); ctx.lineTo(PW, 268); ctx.lineTo(0, 268);
    ctx.closePath(); ctx.fill();

    // 白鸽振翅飞向盛夏蓝天
    for (let b = 0; b < 5; b++) {
      const bx = 54 + b * 48 + Math.sin(effT * 2 + b) * 14;
      const by = 96 + (b % 3) * 20 - u * 24;
      const w = Math.round(Math.sin(effT * 10 + b) * 3);
      pxLine(ctx, bx - 5, by + w, bx, by, "#e2e8f0", 2);
      pxLine(ctx, bx, by, bx + 5, by + w, "#e2e8f0", 2);
    }

    // 错落层次树冠（深浅双层自然起伏）+ 白色木栅栏 + 暖阳步道
    const treeSeeds = [14, 52, 86, 128, 168, 206, 250, 288, 332, 376, 420, 466];
    treeSeeds.forEach((tx, idx) => {
      const tr = 18 + (idx % 3) * 7;
      const ty = 248 - (idx % 3) * 6;
      pxCircle(ctx, tx, ty, tr, idx % 2 === 0 ? "#185c38" : "#1f7344");
      pxCircle(ctx, tx - 4, ty - 5, Math.round(tr * 0.65), "#2d8a55");
    });
    // 公园米白栏杆
    px(ctx, 0, 258, PW, 3, "#cbd5e1");
    for (let fp = 8; fp < PW; fp += 26) px(ctx, fp, 254, 3, 15, "#cbd5e1");
    px(ctx, 0, 268, PW, 44, "#4b7552");
    px(ctx, 0, 280, PW, 28, "#9c876e");
    px(ctx, 0, 280, PW, 2, "#b5a085");

    // 随暖风轻舞的蒲公英/花瓣光点
    for (let fl = 0; fl < 14; fl++) {
      const fx = (fl * 29 + effT * 24) % Math.max(40, wallX);
      const fy = 150 + ((fl * 37 + Math.sin(effT * 2.5 + fl) * 18) % 120);
      px(ctx, fx, fy, 2, 2, fl % 2 === 0 ? "#fef08a" : "#fbcfe8");
    }

    // 女孩迎着阳光轻快迈步走向远方晴空（pose 为 run/walk 干净零遮脸！）
    const girlX = lerp(290, 126, smoothstep(0.10, 0.96, u));
    drawActor(ctx, girlX, 294, {
      role: "girl", facing: -1, pose: u < 0.45 ? "walk" : "run",
      smile: true, blush: true, t: effT, scale: 1.24,
    });
    // 结界未落下前男孩在晴空下奔向女孩
    if (stormSweep < 0.05) {
      drawActor(ctx, lerp(410, 366, u / 0.45), 294, {
        role: "boy", facing: -1, pose: "run", smile: true, t: effT, scale: 1.24,
      });
    }
    ctx.restore();

    // --- 右侧世界（x: wallX..PW）：暴雨倾盆的深蓝雨季囚笼！！ ---
    if (wallX < PW) {
      ctx.save();
      ctx.beginPath(); ctx.rect(wallX, 0, PW - wallX, PH); ctx.clip();
      drawGrad(ctx, 0, 268, "#050b1c", "#0c1c3b", "#182e54", wallX, PW - wallX);

      // 远处雨雾中半熄灯的游乐园摩天轮与城市暗影（与晴天形成强烈叙事呼应！）
      drawFerrisWheel(ctx, 560, 178, 54, effT * 0.4, 0.25);
      for (let b = 0; b < 8; b++) {
        const bx = wallX + 24 + b * 40;
        const bh = 46 + (b % 3) * 22;
        px(ctx, bx, 268 - bh, 28, bh, "#091224");
        if (b % 2 === 0) px(ctx, bx + 8, 268 - bh + 12, 4, 5, "rgba(56,189,248,0.28)");
      }

      // 压顶深蓝雷云
      for (let cl = 0; cl < 9; cl++) pxCircle(ctx, wallX + cl * 44, 20 + (cl % 2) * 12, 32, "#0a1329");

      // 雨夜暖冷街灯 + 斜下冷蓝光锥
      px(ctx, 496, 134, 4, 136, "#24324a");
      px(ctx, 484, 134, 14, 3, "#334155");
      ctx.fillStyle = "rgba(125,211,252,0.08)";
      ctx.beginPath(); ctx.moveTo(486, 138); ctx.lineTo(446, 284); ctx.lineTo(526, 284); ctx.closePath(); ctx.fill();
      pxCircle(ctx, 486, 138, 4, "#bae6fd");

      // 湿漉漉深蓝雨地与积水倒影 + 雨滴水花圆环
      px(ctx, wallX, 268, PW - wallX, 44, "#081020");
      px(ctx, wallX, 280, PW - wallX, 28, "#0d1a30");
      for (let sp = 0; sp < 9; sp++) {
        const sx = wallX + 26 + sp * 34;
        const sy = 288 + (sp % 3) * 6;
        const sr = 2 + ((effT * 8 + sp * 1.7) % 5);
        ctx.strokeStyle = "rgba(125,211,252,0.34)";
        ctx.lineWidth = 1;
        ctx.beginPath(); ctx.ellipse(sx, sy, sr * 2.2, sr * 0.7, 0, 0, Math.PI * 2); ctx.stroke();
      }

      // 男孩拼命向左冲刺，狠狠停在 x=320 的无形雨幕玻璃墙前，抬掌紧贴结界（无僵硬气泡，电影感爆棚！）
      const hitU = smoothstep(0.55, 0.72, u);
      const boyX = lerp(420, wallX + 24, hitU);
      drawActor(ctx, boyX, 294, {
        role: "boy", facing: -1, pose: hitU > 0.75 ? "hit_wall" : "sprint",
        lean: hitU > 0.75 ? -0.06 : -0.18, sad: true, crying: true, t: effT, scale: 1.24,
      });

      // 右半屏倾盆斜雨丝！
      ctx.save(); ctx.globalAlpha = 0.54;
      for (let i = 0; i < 94; i++) {
        const rx = wallX + ((i * 29 - effT * 105) % (PW - wallX + 20) + (PW - wallX + 20)) % (PW - wallX + 20);
        const ry = (i * 47 + effT * 310) % 306;
        pxLine(ctx, rx, ry, rx - 3, ry + 12, "#7dd3fc", 1);
      }
      ctx.restore();
      ctx.restore();

      // 中央发光蓝金气象分界结界光幕（左侧微金暖雾 + 中线冰蓝折射 + 流动水汽光粒）
      ctx.fillStyle = "rgba(253, 224, 71, 0.14)";
      ctx.fillRect(wallX - 10, 0, 10, 308);
      ctx.fillStyle = "rgba(56, 189, 248, 0.16)";
      ctx.fillRect(wallX, 0, 10, 308);
      px(ctx, wallX - 1, 0, 2, 308, "#bae6fd");
      for (let k = 0; k < 14; k++) {
        const ky = (k * 27 + effT * 65) % 302;
        px(ctx, wallX + (k % 2 === 0 ? -3 : 2), ky, 2, 4, k % 2 === 0 ? "#fef08a" : "#7dd3fc");
      }

      if (u > 0.65) {
        const ripU = ((effT - 14.9) * 1.1) % 1.0;
        const touchY = 252;
        ctx.save();
        ctx.globalAlpha = clamp(1.0 - ripU, 0, 1) * 0.85;
        ctx.strokeStyle = "#bae6fd";
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(wallX, touchY, 8 + ripU * 52, -Math.PI * 0.5, Math.PI * 0.5); ctx.stroke();
        ctx.strokeStyle = "#fde047";
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(wallX, touchY, 5 + ripU * 34, Math.PI * 0.5, Math.PI * 1.5); ctx.stroke();
        ctx.restore();
        pxCircle(ctx, wallX, touchY, 5, "rgba(224,242,254,0.68)");
        glowAnchors.push({ x: wallX / PW, y: 1.0 - touchY / PH, color: [0.55, 0.86, 1.0], power: 0.34, r: 0.34, flare: 0.22 });
      }
    }

    px(ctx, 0, 308, PW, PH - 308, "#080c18");
    glowAnchors.push({ x: 110 / PW, y: 1.0 - 82 / PH, color: [1.0, 0.82, 0.45], power: 0.26, r: 0.36, flare: 0.20 });
    return;
  }

  // =========================================================================
  // Shot 5 (17.30~23.90s): 【16:9 雨夜巨型旋转摩天轮全景 · 回眸定格与心跳心电图光波！】
  // =========================================================================
  if (effT < 23.90) {
    const u = clamp((effT - 17.30) / 6.60, 0, 1);
    const turnU = smoothstep(0.35, 0.58, u); // 唱到「是不是我正好说中你的心」女孩猛然停步回眸！
    if (cam) {
      cam.zoom = lerp(1.01, 1.08, u);
    }

    drawGrad(ctx, 0, 260, "#060a1c", "#111b3d", "#242454");
    // 远景游乐园夜空繁星 + 横跨画面中央偏左的巨型发光摩天轮！
    for (let i = 0; i < 45; i++) px(ctx, (i * 67) % PW, (i * 29) % 160, 1, 1, "#cbd5e1");
    drawParkSkyline(ctx, 260, effT, 0.85);
    drawFerrisWheel(ctx, 320, 152, 92, effT, 1.0);

    // 广阔湿润广场地面与镜面水洼彩灯倒影
    px(ctx, 0, 260, PW, PH - 260, "#090f20");
    px(ctx, 0, 260, PW, 2, "#334155");
    for (let r = 0; r < 18; r++) {
      const rx = (r * 43 + 12) % (PW - 30);
      px(ctx, rx, 274 + (r % 3) * 10, 28, 2, r % 3 === 0 ? "rgba(56,189,248,0.24)" : (r % 3 === 1 ? "rgba(244,114,182,0.22)" : "rgba(250,204,21,0.20)"));
    }

    // 男孩从左向前迈出两步喊住她；女孩听见那句话突然停住脚步转过身来！
    const bx = lerp(176, 226, smoothstep(0.0, 0.45, u));
    const gx = lerp(420, 444, smoothstep(0.0, 0.34, u));

    // 连接两人胸口的实时音频心跳心电图光波（随真实鼓点激烈跳动！）
    for (let x = bx + 20; x < gx - 20; x += 3) {
      const f = (x - (bx + 20)) / Math.max(1, (gx - bx - 40));
      const env = Math.sin(f * Math.PI);
      const pulse = Math.pow(Math.max(0, Math.sin(f * 14 - effT * 9.0)), 5) * (18 + audio.bass * 26) * env;
      const py = 248 - pulse;
      px(ctx, x, py, 3, 2, f < 0.5 ? "#38bdf8" : "#fb7185");
      if (pulse > 12) px(ctx, x, py - 2, 2, 2, "#fef08a");
    }

    drawActor(ctx, bx, 290, {
      role: "boy", facing: 1, pose: u < 0.45 ? "walk" : "hit_wall",
      sad: turnU < 0.5, blush: turnU > 0.5, t: effT, scale: 1.24,
    });
    drawActor(ctx, gx, 290, {
      role: "girl", facing: turnU > 0.45 ? -1 : 1, pose: u < 0.34 ? "walk" : "idle",
      blush: turnU > 0.5, bubble: turnU > 0.55 ? "exclaim" : null, bubblePop: (turnU - 0.55) * 3.0, t: effT, scale: 1.24,
    });

    // 轻柔雨丝渐停
    ctx.save(); ctx.globalAlpha = 0.28 * (1.0 - turnU * 0.6);
    for (let i = 0; i < 48; i++) {
      const rx = (i * 51) % PW;
      const ry = (i * 61 + effT * 210) % 296;
      pxLine(ctx, rx, ry, rx - 2, ry + 9, "#93c5fd", 1);
    }
    ctx.restore();
    px(ctx, 0, 308, PW, PH - 308, "rgba(7,10,22,0.78)");
    glowAnchors.push({ x: 0.5, y: 1.0 - 152 / PH, color: [0.45, 0.78, 1.0], power: 0.28 + 0.12 * audio.bass, r: 0.44, flare: 0.18 });
    return;
  }

  // =========================================================================
  // Shot 6 (23.90~28.00s): 【二刷闭环收束】雨停灯暖·两人迈向彼此、烟花星灯齐升、跳楼机重燃回归星空！
  // =========================================================================
  const u = clamp((effT - 23.90) / 4.10, 0, 1);
  const meetU = easeOutCubic(smoothstep(0.0, 0.62, u));
  if (cam) {
    cam.zoom = lerp(1.08, 1.00, u);
  }

  drawGrad(ctx, 0, 260, "#070b22", "#171746", "#351e54");
  for (let i = 0; i < 55; i++) px(ctx, (i * 59) % PW, (i * 31) % 170, i % 4 === 0 ? 2 : 1, 1, "#fde68a");
  drawFirework(ctx, 148, 86, (u * 1.1) % 1.0, "#facc15", "#fde68a");
  drawFirework(ctx, 492, 78, (u * 1.1 + 0.35) % 1.0, "#fb7185", "#fecdd3");
  drawParkSkyline(ctx, 260, effT, 1.0);
  drawFerrisWheel(ctx, 134, 174, 64, effT, 1.0);
  drawDropTower(ctx, 508, 22, 262, effT, audio, 1.0);

  // 升腾的金色游乐园星灯
  for (let k = 0; k < 16; k++) {
    const lx = 180 + k * 20 + Math.sin(effT * 2.2 + k) * 14;
    const ly = 250 - ((u * 190 + k * 19) % 230);
    pxCircle(ctx, lx, ly, 3, "rgba(250,204,21,0.34)");
    px(ctx, lx - 1, ly - 1, 2, 2, "#facc15");
  }

  px(ctx, 0, 260, PW, PH - 260, "#090e1c");
  px(ctx, 0, 260, PW, 2, "#475569");

  // 两人终于跨越雨季奔向彼此，在星空摩天轮下重新牵手相拥！
  const bx = lerp(246, 302, meetU);
  const gx = lerp(394, 338, meetU);
  drawActor(ctx, bx, 290, {
    role: "boy", facing: 1, pose: meetU > 0.78 ? "spin_hug" : "run",
    smile: true, blush: true, t: effT, scale: 1.24,
  });
  drawActor(ctx, gx, 290, {
    role: "girl", facing: -1, pose: meetU > 0.78 ? "spin_hug" : "run",
    smile: true, blush: true, bubble: meetU > 0.75 ? "heart" : null, bubblePop: (meetU - 0.75) * 4.0, t: effT, scale: 1.24,
  });

  // 温柔宽银幕黑边压尾与二刷呼应高光
  px(ctx, 0, 308, PW, PH - 308, "rgba(7,10,22,0.78)");
  glowAnchors.push({ x: 0.5, y: 0.45, color: [1.0, 0.74, 0.46], power: 0.30, r: 0.44, flare: 0.20 });
}
