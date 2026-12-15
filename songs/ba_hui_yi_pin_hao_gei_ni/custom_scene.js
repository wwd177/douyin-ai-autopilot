/**
 * 《把回忆拼好给你》（王贰浪）大师级特色分镜 × 高密动作像素动画微电影 (custom_scene.js v9.0)
 *
 * 彻底告别“单一横版平视全景 + 僵硬平移”，融合迪士尼 12 动画法则（预备蓄力/弹性挤压/发丝滞后）
 * 与 9 大高吸睛电影特色分镜，每 2~3 秒触发一次强记忆点互动事件：
 *
 *  Shot 1 (0.0~5.0s)  : 【黄金3秒钩子 · 2.35:1 宽银幕近景双人大特写】面对面发丝飞扬，男孩亲手递白耳机戴到女孩耳畔，宽银幕黑边丝滑张开！
 *  Shot 2 (5.0~11.0s) : 【特色分镜 · 蓄力抛射 + 俯拍斜角航拍追焦！】男孩后仰蓄力掷出纸飞机 -> 镜头骤切俯冲追焦机位，纸飞机掠过教学楼与追跑挥手的女孩！
 *  Shot 3 (11.0~18.5s): 【动作高能 · 骤雨冲刺急刹弹伞护人】晴转雷雨女孩抱肩小跑 -> 男孩画外冲刺急刹“嘭”弹开透明雨伞溅出弧形水珠，牵手踩水花！
 *  Shot 4 (18.5~24.0s): 【爆款分镜 · 三格斜切动态漫画蒙太奇！】斜向三格同屏动效：十指紧扣大特写 / 海边单车并肩冲刺 / 女孩回眸绽放笑容！
 *  Shot 5 (24.0~32.0s): 【催泪特写 · 眼睛滑落泪珠特写 → 仰拍狂风雨伞飞翻】24s 钢琴独白先切超近眼眸流泪特写，再切低角仰拍拉手滑落、雨伞翻滚飞走、单膝跪地护花！
 *  Shot 6 (32.0~37.5s): 【视觉奇观 · 记忆胶片漩涡隧道逆风冲刺】往事碎片化作旋转星环倒流，男孩压低身姿踏光逆风狂奔蓄力！
 *  Shot 7 (37.5~44.5s): 【副歌大招 · 荷式倾角 + 踏浮空拼图凌空跃起半空相扣！】鼓点炸响，记忆拼图碎成阶梯升空，两人纵身跃起半空旋转十指相扣炸开漫天流光冲击波！
 *  Shot 8 (44.5~53.5s): 【神级名场面 · 双时空雾窗半身大特写 → 手绘双半心 → 破屏融镜！】卡“天各一方 窗外雨声不停”，隔屏在起雾玻璃上各画半颗发光心，合掌瞬间中缝碎裂融为同一星空！
 *  Shot 9 (53.5~60.0s): 【大师收尾 · 璀璨大烟花下奔向相拥 + 鹤拍缓缓拉远 + 宽银幕合拢】两人张臂紧紧相拥、漫天烟花与星灯齐升，电影黑边温柔收束！
 */

export const SCENE_META = {
  name: "ba_hui_yi_pin_hao_gei_ni_cinema_v9",
  song: "把回忆拼好给你",
  artist: "王贰浪",
  version: "9.0-cinematic-shots-action",
};

const PW = 360;
const PH = 640;

const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
const lerp = (a, b, t) => a + (b - a) * t;
const smoothstep = (a, b, x) => {
  const t = clamp((x - a) / Math.max(1e-6, b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
const easeOutBack = (x) => {
  const t = clamp(x, 0, 1) - 1;
  return 1 + 2.70158 * t * t * t + 1.70158 * t * t;
};
const easeOutCubic = (x) => 1 - Math.pow(1 - clamp(x, 0, 1), 3);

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
  for (let guard = 0; guard < 900; guard++) {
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

// ---------------------------------------------------------------------------
// 抗过曝电影宽银幕黑边（2.35:1 呼吸开合，瞬间拉升大片感！）
// ---------------------------------------------------------------------------
function drawLetterbox(ctx, barH) {
  const h = Math.round(clamp(barH, 0, 120));
  if (h <= 0) return;
  px(ctx, 0, 0, PW, h, "#05070d");
  px(ctx, 0, PH - h, PW, h, "#05070d");
  px(ctx, 0, h, PW, 1, "rgba(255,255,255,0.10)");
  px(ctx, 0, PH - h - 1, PW, 1, "rgba(255,255,255,0.10)");
}

// ---------------------------------------------------------------------------
// 抗 Bloom 情绪气泡 + 动感速度线 + 拼图块 + 多环像素烟花
// ---------------------------------------------------------------------------
function drawEmotionBubble(ctx, cx, topY, kind, pop, t) {
  if (!kind || pop <= 0.05) return;
  const sc = easeOutBack(clamp(pop, 0, 1));
  const bob = Math.round(Math.sin(t * 5.2) * 1.8);
  const x = Math.round(cx);
  const y = Math.round(topY - 9 * sc + bob);
  const w = 24;
  const h = 17;
  const lx = x - 12;
  const ty = y - h;

  px(ctx, lx + 1, ty - 1, w - 2, h + 2, "#111625");
  px(ctx, lx - 1, ty + 1, w + 2, h - 2, "#111625");
  px(ctx, lx, ty, w, h, "#cfc3b2");
  px(ctx, lx + 1, ty + 1, w - 2, h - 3, "#dcd2c2");
  px(ctx, x - 2, ty + h, 5, 2, "#111625");
  px(ctx, x - 1, ty + h, 3, 2, "#cfc3b2");

  const icx = x;
  const icy = ty + 8;
  if (kind === "heart" || kind === "double_heart") {
    const drawH = (hx, hy) => {
      px(ctx, hx - 4, hy - 2, 3, 3, "#e11d48");
      px(ctx, hx + 1, hy - 2, 3, 3, "#e11d48");
      px(ctx, hx - 3, hy, 7, 3, "#e11d48");
      px(ctx, hx - 2, hy + 2, 5, 2, "#e11d48");
      px(ctx, hx - 1, hy + 4, 3, 1, "#e11d48");
    };
    if (kind === "double_heart") { drawH(icx - 4, icy); drawH(icx + 4, icy - 1); }
    else { drawH(icx, icy); }
  } else if (kind === "music") {
    px(ctx, icx - 4, icy - 4, 8, 2, "#1d4ed8");
    px(ctx, icx - 4, icy - 4, 2, 7, "#1d4ed8");
    px(ctx, icx + 2, icy - 4, 2, 6, "#1d4ed8");
    px(ctx, icx - 6, icy + 2, 4, 3, "#2563eb");
    px(ctx, icx, icy + 1, 4, 3, "#2563eb");
  } else if (kind === "exclaim") {
    px(ctx, icx - 1, icy - 5, 3, 7, "#e11d48");
    px(ctx, icx - 1, icy + 3, 3, 2, "#e11d48");
  } else if (kind === "broken_heart") {
    px(ctx, icx - 5, icy - 2, 4, 5, "#475569");
    px(ctx, icx + 1, icy - 2, 4, 5, "#475569");
    px(ctx, icx - 1, icy - 3, 2, 7, "#dcd2c2");
    px(ctx, icx - 3, icy + 2, 2, 2, "#475569");
    px(ctx, icx + 1, icy + 2, 2, 2, "#475569");
  } else if (kind === "sparkle") {
    px(ctx, icx, icy - 5, 2, 10, "#d97706");
    px(ctx, icx - 5, icy - 1, 12, 2, "#d97706");
    px(ctx, icx - 1, icy - 2, 4, 4, "#f59e0b");
  }
}

function drawAnimeSpeedLines(ctx, cx, cy, t, alpha = 0.28, color = "#fde68a") {
  ctx.save();
  ctx.globalAlpha = clamp(alpha, 0, 1);
  for (let i = 0; i < 24; i++) {
    const a = (i / 24) * Math.PI * 2 + Math.sin(t * 7 + i) * 0.04;
    const r0 = 75 + ((i * 29 + Math.floor(t * 90)) % 60);
    const r1 = r0 + 130;
    pxLine(ctx, cx + Math.cos(a) * r0, cy + Math.sin(a) * r0, cx + Math.cos(a) * r1, cy + Math.sin(a) * r1, color, 1);
  }
  ctx.restore();
}

function drawPuzzlePiece(ctx, x, y, sz, mainCol, shadeCol, rot = 0) {
  ctx.save();
  ctx.translate(Math.round(x), Math.round(y));
  if (rot) ctx.rotate(rot);
  const s = Math.round(sz);
  const h = Math.floor(s / 2);
  px(ctx, -h - 1, -h - 1, s + 2, s + 2, "#131726");
  px(ctx, -h, -h, s, s, mainCol);
  px(ctx, -h, h - 3, s, 3, shadeCol);
  const ear = Math.max(3, Math.floor(s * 0.34));
  px(ctx, h - 1, -Math.floor(ear / 2), ear + 1, ear, mainCol);
  px(ctx, -Math.floor(ear / 2), -h - ear + 1, ear, ear, mainCol);
  px(ctx, -h + 2, -h + 2, Math.max(2, s - 6), 2, "rgba(255,255,255,0.34)");
  ctx.restore();
}

function drawPixelFirework(ctx, cx, cy, cycle, colMain, colOuter) {
  const u = clamp(cycle, 0, 1);
  if (u < 0.04 || u > 0.96) return;
  const r = 10 + easeOutCubic(u) * 62;
  const alpha = u < 0.20 ? u / 0.20 : (1.0 - (u - 0.20) / 0.80);
  ctx.save();
  ctx.globalAlpha = clamp(alpha, 0, 1);
  for (let k = 0; k < 20; k++) {
    const a = (k / 20) * Math.PI * 2;
    const grav = u * u * 22;
    px(ctx, cx + Math.cos(a) * r, cy + Math.sin(a) * r + grav, 3, 3, colMain);
    px(ctx, cx + Math.cos(a) * r * 0.68, cy + Math.sin(a) * r * 0.68 + grav * 0.6, 2, 2, colOuter);
    px(ctx, cx + Math.cos(a) * r * 0.42, cy + Math.sin(a) * r * 0.42 + grav * 0.3, 1, 1, "rgba(255,255,255,0.55)");
  }
  ctx.restore();
}

// ---------------------------------------------------------------------------
// 全动态高精像素小人精灵（支持身体前倾 lean、挤压拉伸 squash/stretch、15 种高表现力动作！）
// ---------------------------------------------------------------------------
function drawActor(ctx, x, footY, opts) {
  const {
    role = "boy",
    facing = 1,
    pose = "idle",      // idle|walk|run|sprint|jump|fly_reach|throw_windup|throw_release|shiver|umbrella_pop|hold_hand|kneel|hug|wave|draw_heart|raise_flower
    t = 0,
    blush = false,
    smile = false,
    sad = false,
    crying = false,
    surprised = false,
    bubble = null,
    bubblePop = 0,
    alpha = 1.0,
    scale = 1.0,
    lean = 0.0,         // 身体前倾/后仰弧度（冲刺/蓄力/拥抱灵魂！）
    squash = 1.0,       // 迪士尼弹性形变（<1 压扁蓄力，>1 腾空拉长）
    umbrellaOpen = 1.0, // 雨伞弹出动画进度 0..1
    drawX = 0,          // 手绘爱心时的手部相对位移
    drawY = 0,
  } = opts || {};

  ctx.save();
  ctx.globalAlpha = clamp(alpha, 0, 1);
  ctx.translate(Math.round(x), Math.round(footY));
  if (lean) ctx.rotate(lean);
  const sx = scale * (2.0 - squash);
  const sy = scale * squash;
  if (sx !== 1.0 || sy !== 1.0) ctx.scale(sx, sy);

  const isGirl = role === "girl";
  const breath = Math.round(Math.sin(t * 3.4 + (isGirl ? 1.2 : 0)) * 0.9);
  const blink = !surprised && (Math.floor(t * 0.72 + (isGirl ? 2 : 0)) % 5 === 0) && ((t * 0.72) % 1 < 0.13);
  const wind = Math.sin(t * 4.0) * 2.5 + (pose === "sprint" || pose === "fly_reach" ? 5.0 : 1.5);

  // 抗 Bloom 泛白电影质感色盘（最高亮度 <= 0.80，清晰锐利）
  const outline = "#111625";
  const hairCol = isGirl ? "#35211b" : "#182032";
  const hairMid = isGirl ? "#4f3229" : "#28354d";
  const hairHi  = isGirl ? "#784f40" : "#445878";
  const skin    = "#dfb498";
  const skinSh  = "#c99a7c";
  const jacketCol   = isGirl ? "#b89f8d" : "#25344f";
  const jacketShade = isGirl ? "#9c8372" : "#1a253a";
  const shirtCol    = isGirl ? "#cfc7be" : "#c5ced9";
  const collarCol   = isGirl ? "#1e3a6e" : "#1e3a5f";
  const ribbonCol   = isGirl ? "#d94662" : "#38bdf8";
  const ribbonSh    = isGirl ? "#a82d46" : "#0284c7";
  const bottomCol   = isGirl ? "#1e3461" : "#1b2436";
  const shoeCol     = isGirl ? "#3b231d" : "#2a3345";
  const sockCol     = "#c8cfd8";

  if (pose !== "jump" && pose !== "fly_reach") {
    px(ctx, -12, -2, 24, 4, "rgba(2,6,23,0.46)");
  }

  let bodyY = -35 + breath;
  let headY = -56 + breath;

  // 1. 腿部动态步态
  if (pose === "kneel") {
    bodyY = -22 + breath;
    headY = -42 + breath;
    px(ctx, -11, -10, 10, 9, outline);
    px(ctx, 1, -8, 10, 8, outline);
    px(ctx, -10, -9, 8, 7, bottomCol);
    px(ctx, 2, -7, 8, 6, "#141b29");
    px(ctx, -12, -3, 8, 3, shoeCol);
  } else if (pose === "jump" || pose === "fly_reach") {
    // 凌空腾跃大跨步姿态！
    bodyY = -38;
    headY = -59;
    if (isGirl) {
      px(ctx, -13, bodyY + 13, 26, 11, outline);
      px(ctx, -12, bodyY + 14, 24, 9, bottomCol);
      pxLine(ctx, -5, -14, -12, -3, skin, 4);
      pxLine(ctx, 4, -14, 11, -7, skin, 4);
      px(ctx, -15, -4, 6, 4, shoeCol);
      px(ctx, 10, -8, 6, 4, shoeCol);
    } else {
      pxLine(ctx, -5, -17, -13, -5, bottomCol, 5);
      pxLine(ctx, 4, -17, 13, -10, bottomCol, 5);
      px(ctx, -16, -6, 7, 4, shoeCol);
      px(ctx, 12, -11, 7, 4, shoeCol);
    }
  } else {
    const speedHz = pose === "sprint" ? 18.0 : (pose === "run" ? 14.0 : 8.0);
    const amp = pose === "sprint" ? 8.5 : (pose === "run" ? 6.5 : ((pose === "walk" || pose === "hold_hand" || pose === "umbrella_pop") ? 3.8 : 0));
    const stride = amp > 0 ? Math.round(Math.sin(t * speedHz) * amp) : 0;
    const bounce = amp >= 6 ? -Math.abs(Math.round(Math.sin(t * speedHz) * 3.2)) : (amp > 0 ? -Math.abs(Math.round(Math.sin(t * speedHz) * 1.2)) : 0);
    bodyY += bounce;
    headY += bounce;
    if (isGirl) {
      px(ctx, -12, bodyY + 13, 24, 12, outline);
      px(ctx, -11, bodyY + 14, 22, 10, bottomCol);
      px(ctx, -7, bodyY + 14, 2, 10, "#15264a");
      px(ctx, 0, bodyY + 14, 2, 10, "#15264a");
      px(ctx, 6, bodyY + 14, 2, 10, "#15264a");
      px(ctx, -11, bodyY + 22, 22, 1, "#94a3b8");
      const l1 = Math.round(-6 - stride * 0.55);
      const l2 = Math.round(2 + stride * 0.55);
      px(ctx, l1, -13, 4, 8, skin);
      px(ctx, l2, -13, 4, 8, skin);
      px(ctx, l1, -7, 4, 4, sockCol);
      px(ctx, l2, -7, 4, 4, sockCol);
      px(ctx, l1 - 1, -3, 6, 3, shoeCol);
      px(ctx, l2 - 1, -3, 6, 3, shoeCol);
    } else {
      const l1 = Math.round(-7 - stride * 0.65);
      const l2 = Math.round(2 + stride * 0.65);
      px(ctx, l1 - 1, -17, 7, 15, outline);
      px(ctx, l2 - 1, -17, 7, 15, outline);
      px(ctx, l1, -16, 5, 13, bottomCol);
      px(ctx, l2, -16, 5, 13, "#141b29");
      px(ctx, l1 - 1, -4, 7, 4, shoeCol);
      px(ctx, l2 - 1, -4, 7, 4, shoeCol);
      px(ctx, l1 - 1, -1, 7, 1, "#94a3b8");
      px(ctx, l2 - 1, -1, 7, 1, "#94a3b8");
    }
  }

  // 飘动围巾/领带尾（强滞后动感）
  const tailDx = -facing * (12 + Math.round(wind * 1.4));
  pxLine(ctx, -facing * 5, bodyY + 4, tailDx, bodyY + 10 + Math.round(Math.sin(t * 8.5) * 3), ribbonSh, 4);
  pxLine(ctx, -facing * 5, bodyY + 3, tailDx, bodyY + 8 + Math.round(Math.sin(t * 8.5) * 3), ribbonCol, 2);

  // 2. 上身躯干
  px(ctx, -10, bodyY - 1, 20, 19, outline);
  px(ctx, -11, bodyY + 1, 22, 16, outline);
  px(ctx, -10, bodyY + 1, 20, 16, jacketCol);
  px(ctx, -10, bodyY + 1, 4, 16, jacketShade);
  px(ctx, 6, bodyY + 1, 4, 16, jacketShade);
  px(ctx, -4, bodyY, 8, 15, shirtCol);
  px(ctx, -8, bodyY, 16, 4, collarCol);
  px(ctx, -3, bodyY + 3, 6, 4, ribbonCol);
  px(ctx, -2, bodyY + 6, 4, 5, ribbonSh);
  px(ctx, -1, bodyY + 4, 2, 5, ribbonCol);

  // 3. 高表现力手臂动作戏！
  if (pose === "throw_windup") {
    // 蓄力后仰举起纸飞机！
    pxLine(ctx, -facing * 6, bodyY + 3, -facing * 16, bodyY - 10, outline, 5);
    pxLine(ctx, -facing * 6, bodyY + 3, -facing * 16, bodyY - 10, jacketCol, 3);
    px(ctx, -facing * 17, bodyY - 12, 4, 4, skin);
    // 手中的纸飞机
    pxLine(ctx, -facing * 20, bodyY - 14, -facing * 8, bodyY - 18, "#e2e8f0", 2);
  } else if (pose === "throw_release") {
    // 挥臂用力掷出！
    pxLine(ctx, facing * 7, bodyY + 3, facing * 20, bodyY - 9, outline, 5);
    pxLine(ctx, facing * 7, bodyY + 3, facing * 20, bodyY - 9, jacketCol, 3);
    px(ctx, facing * 20, bodyY - 11, 4, 4, skin);
  } else if (pose === "shiver") {
    // 雨中抱肩护头小跑发抖
    const shv = Math.round(Math.sin(t * 28) * 1.2);
    pxLine(ctx, -8 + shv, bodyY + 4, -5 + shv, headY + 2, outline, 5);
    pxLine(ctx, 8 + shv, bodyY + 4, 5 + shv, headY + 2, outline, 5);
    pxLine(ctx, -8 + shv, bodyY + 4, -5 + shv, headY + 2, jacketCol, 3);
    pxLine(ctx, 8 + shv, bodyY + 4, 5 + shv, headY + 2, jacketCol, 3);
  } else if (pose === "umbrella_pop") {
    // 一手牵向女孩、一手猛然弹开透明雨伞！
    pxLine(ctx, 7, bodyY + 7, 16, bodyY + 12, outline, 5);
    pxLine(ctx, 7, bodyY + 7, 16, bodyY + 12, jacketCol, 3);
    px(ctx, 16, bodyY + 11, 4, 4, skin);
    pxLine(ctx, facing * 5, bodyY + 4, facing * 13, bodyY - 10, outline, 5);
    pxLine(ctx, facing * 5, bodyY + 4, facing * 13, bodyY - 10, jacketCol, 3);
    const open = easeOutBack(clamp(umbrellaOpen, 0.05, 1.0));
    const ux = facing * 17;
    const uy = headY - 9;
    const rX = Math.max(4, 35 * open);
    px(ctx, facing * 13, uy - 24, 2, 42, "#94a3b8");
    ctx.save();
    ctx.translate(ux, uy);
    ctx.scale(open, clamp(0.4 + open * 0.6, 0.4, 1.12));
    ctx.fillStyle = "rgba(125,211,252,0.32)";
    ctx.beginPath();
    ctx.arc(0, 0, 35, Math.PI, 0, false);
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = "#cbd5e1";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.arc(0, 0, 35, Math.PI, 0, false);
    ctx.stroke();
    ctx.strokeStyle = "rgba(203,213,225,0.55)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, -35); ctx.lineTo(-16, 0);
    ctx.moveTo(0, -35); ctx.lineTo(16, 0);
    ctx.moveTo(0, -35); ctx.lineTo(0, 0);
    ctx.stroke();
    ctx.restore();
    // 弹开瞬间四散飞溅的水珠弧线！
    if (umbrellaOpen > 0.15 && umbrellaOpen < 0.85) {
      for (let d = 0; d < 10; d++) {
        const ang = Math.PI + (d / 9) * Math.PI;
        const dist = 36 + umbrellaOpen * 26;
        px(ctx, ux + Math.cos(ang) * dist, uy + Math.sin(ang) * dist, 2, 2, "#bae6fd");
      }
    }
  } else if (pose === "hold_hand") {
    pxLine(ctx, -7, bodyY + 7, -16, bodyY + 12, outline, 5);
    pxLine(ctx, -7, bodyY + 7, -16, bodyY + 12, jacketCol, 3);
    px(ctx, -18, bodyY + 11, 4, 4, skin);
    px(ctx, 9, bodyY + 3, 3, 12, jacketCol);
  } else if (pose === "fly_reach") {
    // 凌空伸出双臂拼命抓住对方！
    pxLine(ctx, facing * 7, bodyY + 3, facing * 24, bodyY - 4, outline, 5);
    pxLine(ctx, facing * 7, bodyY + 3, facing * 24, bodyY - 4, jacketCol, 3);
    px(ctx, facing * 23, bodyY - 5, 5, 4, skin);
    pxLine(ctx, -facing * 7, bodyY + 5, -facing * 16, bodyY + 11, jacketCol, 3);
  } else if (pose === "draw_heart") {
    // 抬手在起雾玻璃上灵动绘制爱心轨迹！
    pxLine(ctx, facing * 7, bodyY + 4, drawX, drawY, outline, 5);
    pxLine(ctx, facing * 7, bodyY + 4, drawX, drawY, jacketCol, 3);
    px(ctx, drawX - 2, drawY - 2, 5, 5, skin);
  } else if (pose === "kneel") {
    // 单膝跪地双手护住发光折花
    pxLine(ctx, facing * 6, bodyY + 5, facing * 16, -3, outline, 5);
    pxLine(ctx, facing * 6, bodyY + 5, facing * 16, -3, jacketCol, 3);
    px(ctx, facing * 15, -5, 4, 4, skin);
  } else if (pose === "hug") {
    // 深情环抱彼此！
    pxLine(ctx, facing * 6, bodyY + 5, facing * 16, bodyY + 7, outline, 5);
    pxLine(ctx, facing * 6, bodyY + 5, facing * 16, bodyY + 7, jacketCol, 3);
    px(ctx, facing * 15, bodyY + 6, 4, 4, skin);
  } else if (pose === "wave") {
    const wv = Math.round(Math.sin(t * 11.0) * 5);
    pxLine(ctx, facing * 7, bodyY + 4, facing * 15 + wv, bodyY - 13, outline, 5);
    pxLine(ctx, facing * 7, bodyY + 4, facing * 15 + wv, bodyY - 13, jacketCol, 3);
    px(ctx, facing * 14 + wv, bodyY - 15, 4, 4, skin);
  } else if (pose === "raise_flower") {
    pxLine(ctx, facing * 6, bodyY + 4, facing * 13, bodyY - 16, outline, 5);
    pxLine(ctx, facing * 6, bodyY + 4, facing * 13, bodyY - 16, jacketCol, 3);
    px(ctx, facing * 12, bodyY - 19, 4, 4, skin);
    pxCircle(ctx, facing * 14, bodyY - 24, 6, "rgba(250,204,21,0.40)");
    px(ctx, facing * 12, bodyY - 26, 5, 5, "#facc15");
    px(ctx, facing * 13, bodyY - 25, 3, 3, "#fef9c3");
  } else if (pose === "run" || pose === "sprint") {
    const hz = pose === "sprint" ? 18.0 : 14.0;
    const armSw = Math.round(Math.sin(t * hz) * 9);
    pxLine(ctx, -7, bodyY + 5, -10 - armSw, bodyY + 13, outline, 5);
    pxLine(ctx, -7, bodyY + 5, -10 - armSw, bodyY + 13, jacketCol, 3);
    pxLine(ctx, 7, bodyY + 5, 10 + armSw, bodyY + 13, outline, 5);
    pxLine(ctx, 7, bodyY + 5, 10 + armSw, bodyY + 13, jacketCol, 3);
  } else {
    px(ctx, -13, bodyY + 2, 4, 14, outline);
    px(ctx, 9, bodyY + 2, 4, 14, outline);
    px(ctx, -12, bodyY + 3, 3, 12, jacketCol);
    px(ctx, 9, bodyY + 3, 3, 12, jacketCol);
    px(ctx, -12, bodyY + 14, 3, 3, skin);
    px(ctx, 9, bodyY + 14, 3, 3, skin);
  }

  // 4. 圆润日式动漫像素头 + 紧贴头皮动态马尾 + 丰富微表情
  if (isGirl) {
    const ponyRootX = -facing * 9;
    const swayP = Math.round(Math.sin(t * 5.2) * 3.0 + wind * 0.85);
    pxLine(ctx, ponyRootX, headY + 7, ponyRootX - facing * (10 + swayP), headY + 21, outline, 7);
    pxLine(ctx, ponyRootX, headY + 7, ponyRootX - facing * (10 + swayP), headY + 21, hairCol, 5);
    pxLine(ctx, ponyRootX - facing * 2, headY + 8, ponyRootX - facing * (8 + swayP), headY + 18, hairMid, 2);
    px(ctx, ponyRootX - facing * 1 - 1, headY + 5, 4, 4, "#e11d48");
    px(ctx, -11, headY + 10, 22, 13, outline);
    px(ctx, -10, headY + 11, 20, 11, hairCol);
  }

  px(ctx, -9, headY - 2, 18, 23, outline);
  px(ctx, -11, headY, 22, 19, outline);
  px(ctx, -12, headY + 3, 24, 14, outline);

  px(ctx, -9, headY + 5, 18, 15, skin);
  px(ctx, -10, headY + 7, 20, 11, skin);
  px(ctx, -8, headY + 18, 16, 2, skinSh);

  px(ctx, -9, headY - 1, 18, 7, hairCol);
  px(ctx, -11, headY + 1, 22, 7, hairCol);
  px(ctx, -11, headY + 6, 3, isGirl ? 13 : 8, hairCol);
  px(ctx, 8, headY + 6, 3, isGirl ? 13 : 8, hairCol);
  px(ctx, -7, headY + 6, 4, 3, hairCol);
  px(ctx, -1, headY + 6, 3, 4, hairCol);
  px(ctx, 4, headY + 6, 4, 3, hairCol);
  px(ctx, -7, headY + 1, 5, 2, hairHi);
  px(ctx, 1, headY + 1, 6, 2, hairHi);
  px(ctx, -9, headY + 3, 18, 1, hairMid);

  const eyeOff = facing * 2;
  if (blink) {
    px(ctx, -6 + eyeOff, headY + 13, 4, 1, "#111625");
    px(ctx, 2 + eyeOff, headY + 13, 4, 1, "#111625");
  } else if (smile && !surprised && !sad && pose === "hug") {
    // 闭眼温柔微笑弧线 ^_^
    px(ctx, -6 + eyeOff, headY + 12, 4, 1, "#111625");
    px(ctx, -5 + eyeOff, headY + 11, 2, 1, "#111625");
    px(ctx, 2 + eyeOff, headY + 12, 4, 1, "#111625");
    px(ctx, 3 + eyeOff, headY + 11, 2, 1, "#111625");
  } else {
    px(ctx, -6 + eyeOff, headY + 11, 3, surprised ? 5 : 4, "#111625");
    px(ctx, 3 + eyeOff, headY + 11, 3, surprised ? 5 : 4, "#111625");
    px(ctx, -6 + eyeOff, headY + 11, 1, 1, "#d1d5db");
    px(ctx, 3 + eyeOff, headY + 11, 1, 1, "#d1d5db");
  }
  if (blush) {
    px(ctx, -8 + eyeOff, headY + 15, 3, 2, "rgba(225,29,72,0.48)");
    px(ctx, 5 + eyeOff, headY + 15, 3, 2, "rgba(225,29,72,0.48)");
  }
  if (smile) {
    px(ctx, -1 + eyeOff, headY + 17, 3, 1, "#9a5d47");
  } else if (sad) {
    px(ctx, -1 + eyeOff, headY + 18, 3, 1, "#7c4736");
  } else if (surprised) {
    px(ctx, eyeOff, headY + 17, 2, 2, "#9a5d47");
  }
  if (crying) {
    const ty = (Math.floor(t * 14) % 7);
    px(ctx, 3 + eyeOff, headY + 15 + ty, 2, 3, "#38bdf8");
  }

  ctx.restore();

  if (bubble && bubblePop > 0.05) {
    const bubbleOffset = pose === "umbrella_pop" ? (headY - 46) : (headY - 10);
    drawEmotionBubble(ctx, x, footY + bubbleOffset * scale, bubble, bubblePop, t);
  }
}

// ---------------------------------------------------------------------------
// 特色超近景半身大特写角色（用于开场宽银幕递耳机 & 漫画斜格回眸，极高吸睛力！）
// ---------------------------------------------------------------------------
function drawCloseupPortrait(ctx, cx, cy, role, opts) {
  const { facing = 1, t = 0, blush = false, smile = false, crying = false, earBud = false, scale = 1.0 } = opts || {};
  ctx.save();
  ctx.translate(Math.round(cx), Math.round(cy));
  if (scale !== 1.0) ctx.scale(scale, scale);

  const isGirl = role === "girl";
  const outline = "#111625";
  const hairCol = isGirl ? "#35211b" : "#182032";
  const hairMid = isGirl ? "#4f3229" : "#28354d";
  const hairHi  = isGirl ? "#784f40" : "#445878";
  const skin    = "#dfb498";
  const skinSh  = "#c99a7c";
  const jacket  = isGirl ? "#b89f8d" : "#25344f";
  const collar  = isGirl ? "#1e3a6e" : "#1e3a5f";
  const ribbon  = isGirl ? "#d94662" : "#38bdf8";
  const wind = Math.sin(t * 4.5) * 4.0;
  const blink = (Math.floor(t * 0.75 + (isGirl ? 1 : 0)) % 4 === 0) && ((t * 0.75) % 1 < 0.14);

  // 飘动后长发（大幅度高精细动态发丝！）
  if (isGirl) {
    for (let s = 0; s < 5; s++) {
      const fx = -facing * (18 + s * 6) - facing * Math.round(wind * (0.6 + s * 0.15));
      px(ctx, fx - 6, -12 + s * 8, 16, 48, hairCol);
    }
    pxLine(ctx, -facing * 26, -18, -facing * (54 + Math.round(wind * 1.4)), 24, hairCol, 14);
    px(ctx, -facing * 28, -22, 10, 10, "#e11d48");
  }

  // 圆润斜肩与水手领/西装领大特写（告别方正盒肩！）
  px(ctx, -32, 34, 64, 56, outline);
  px(ctx, -38, 40, 76, 50, outline);
  px(ctx, -30, 36, 60, 54, jacket);
  px(ctx, -36, 42, 72, 48, jacket);
  px(ctx, -14, 38, 28, 46, "#cfc7be");
  px(ctx, -26, 38, 52, 13, collar);
  px(ctx, -10, 48, 20, 13, ribbon);
  // 脖颈与阴影
  px(ctx, -10, 24, 20, 16, skinSh);
  px(ctx, -8, 28, 16, 12, skin);

  // 超大圆润动漫脸蛋与精致刘海
  px(ctx, -28, -38, 56, 66, outline);
  px(ctx, -32, -32, 64, 54, outline);
  px(ctx, -26, -24, 52, 48, skin);
  px(ctx, -28, -18, 56, 36, skin);
  px(ctx, -20, 20, 40, 5, skinSh);

  // 顶部圆发冠 + 精细分缕刘海 + 发光发丝高光
  px(ctx, -28, -36, 56, 20, hairCol);
  px(ctx, -31, -30, 62, 18, hairCol);
  px(ctx, -31, -14, 9, isGirl ? 44 : 26, hairCol);
  px(ctx, 22, -14, 9, isGirl ? 44 : 26, hairCol);
  // 分缕随风轻摆的碎刘海
  const bangW = Math.round(Math.sin(t * 4.5) * 1.5);
  px(ctx, -22 + bangW, -16, 10, 12, hairCol);
  px(ctx, -8 + bangW, -16, 9, 15, hairCol);
  px(ctx, 6 + bangW, -16, 10, 11, hairCol);
  px(ctx, 18 + bangW, -16, 8, 13, hairCol);
  // 柔和天使光环
  px(ctx, -20, -30, 16, 4, hairHi);
  px(ctx, 4, -30, 18, 4, hairHi);
  px(ctx, -24, -23, 48, 3, hairMid);

  // 灵动动漫大眼（上下睫毛 + 深海/琥珀虹膜 + 双高光星点！）
  const eOff = facing * 5;
  const drawBigEye = (ex) => {
    if (blink) {
      px(ctx, ex - 5, 2, 11, 2, "#111625");
      return;
    }
    px(ctx, ex - 5, -5, 11, 13, "#111625");
    px(ctx, ex - 4, -2, 9, 9, isGirl ? "#4f2d24" : "#1e3a5f");
    px(ctx, ex - 3, 1, 7, 5, isGirl ? "#8c5442" : "#3b6ea5");
    px(ctx, ex - 4, -4, 3, 3, "#e2e8f0"); // 主高光
    px(ctx, ex + 2, 4, 2, 2, "#cbd5e1");  // 副高光
  };
  drawBigEye(-13 + eOff);
  drawBigEye(12 + eOff);

  if (blush) {
    px(ctx, -21 + eOff, 10, 9, 4, "rgba(225,29,72,0.42)");
    px(ctx, 12 + eOff, 10, 9, 4, "rgba(225,29,72,0.42)");
  }
  if (smile) {
    px(ctx, -4 + eOff, 16, 8, 2, "#8c4d3b");
    px(ctx, -6 + eOff, 14, 2, 2, "#8c4d3b");
    px(ctx, 4 + eOff, 14, 2, 2, "#8c4d3b");
  }
  if (crying) {
    const ty = Math.floor((t * 22) % 24);
    px(ctx, 12 + eOff, 9 + ty, 3, 7, "#38bdf8");
    px(ctx, 13 + eOff, 10 + ty, 1, 3, "#e0f2fe");
  }
  // 戴在耳畔的白色有线耳机（earInner 控制戴在内侧耳还是外侧耳）
  if (earBud) {
    const earX = (opts && opts.earInner) ? (facing * 26) : (-facing * 26);
    px(ctx, earX - 3, 2, 6, 7, "#cbd5e1");
    pxLine(ctx, earX, 9, earX + ((opts && opts.earInner) ? facing * 2 : -facing * 4), 48, "#cbd5e1", 2);
  }
  ctx.restore();
}

// ---------------------------------------------------------------------------
// 主入口：9 大特色电影分镜 × 高密动作像素动画微电影
// ---------------------------------------------------------------------------
export function renderCustomScene(ctx, t, duration, audio, state, cam, glowAnchors, posterMode, script) {
  const effT = posterMode ? 49.8 : t; // 封面定格在最封神的「双时空起雾雨窗手绘完整发光红心」高光名场面！

  // 全局运镜基线清零，由 9 大特色分镜按每一秒剧情精准驱动 zoom/roll/pan/lightLeak/cutDark！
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
        { at: 5.0, kind: "leak" },
        { at: 11.0, kind: "dark" },
        { at: 18.5, kind: "leak" },
        { at: 24.0, kind: "dark" },
        { at: 32.0, kind: "dark" },
        { at: 37.5, kind: "leak" },
        { at: 44.5, kind: "dark" },
        { at: 53.5, kind: "leak" },
      ];
      for (const c of cuts) {
        const dist = Math.abs(effT - c.at);
        if (dist < 0.24) {
          const w = 1.0 - dist / 0.24;
          if (c.kind === "dark") cam.cutDark = Math.max(cam.cutDark, w * 0.72);
          else cam.lightLeak = Math.max(cam.lightLeak, w * 0.50);
        }
      }
    }
  }

  // =========================================================================
  // Shot 1 (0.0~5.0s): 【黄金 3 秒钩子 · 2.35:1 电影宽银幕近景双人大特写递耳机！】
  // =========================================================================
  if (effT < 5.0) {
    const u = clamp(effT / 5.0, 0, 1);
    if (cam) {
      cam.zoom = lerp(1.12, 1.02, easeOutCubic(u));
    }
    // 温暖梦幻的盛夏虚化落日云海背景（浅景深焦外光斑！）
    drawGrad(ctx, 0, PH, "#0e4369", "#1d7a99", "#db7c39");
    for (let b = 0; b < 14; b++) {
      const bx = (b * 47 + effT * 12) % (PW + 60) - 30;
      const by = 110 + (b * 53) % 340;
      pxCircle(ctx, bx, by, 14 + (b % 3) * 8, "rgba(253,224,71,0.12)");
    }
    // 底部深沉暗影确保歌词字幕清晰可读
    px(ctx, 0, 520, PW, PH - 520, "#0b1120");

    // 两位主角超大半身特写面对面靠近，男孩自然屈肘抬手把耳机轻轻递到女孩内侧耳畔！
    const leanIn = smoothstep(0.08, 0.55, u);
    const putOn = smoothstep(0.32, 0.72, u);
    const bCx = lerp(102, 120, leanIn);
    const gCx = lerp(258, 240, leanIn);
    drawCloseupPortrait(ctx, bCx, 396, "boy", {
      facing: 1, t: effT, blush: putOn > 0.3, smile: true, earBud: true, earInner: true, scale: 1.24,
    });
    drawCloseupPortrait(ctx, gCx, 400, "girl", {
      facing: -1, t: effT, blush: putOn > 0.25, smile: putOn > 0.55, earBud: putOn > 0.78, earInner: true, scale: 1.24,
    });

    // 自然屈肘两段式小臂递耳机（绝非死板斜木棍！）+ 胸前垂落的柔美 U 型耳机白线
    const shoulderX = bCx + 28;
    const shoulderY = 456;
    const handX = lerp(bCx + 42, gCx - 30, putOn);
    const handY = lerp(452, 404, putOn) - Math.sin(putOn * Math.PI) * 10;
    const elbowX = (shoulderX + handX) * 0.5 + 4;
    const elbowY = Math.max(shoulderY, handY) + 12;
    pxLine(ctx, shoulderX, shoulderY, elbowX, elbowY, "#111625", 11);
    pxLine(ctx, elbowX, elbowY, handX, handY, "#111625", 10);
    pxLine(ctx, shoulderX, shoulderY, elbowX, elbowY, "#25344f", 7);
    pxLine(ctx, elbowX, elbowY, handX, handY, "#25344f", 6);
    pxCircle(ctx, handX, handY, 6, "#dfb498");
    px(ctx, handX + 1, handY - 3, 6, 6, "#cbd5e1"); // 耳机塞头
    for (let k = 0; k <= 16; k++) {
      const fu = k / 16;
      const wx = lerp(bCx + 32, handX + 3, fu);
      const wy = lerp(404, handY + 2, fu) + Math.sin(fu * Math.PI) * 44;
      px(ctx, wx, wy, 2, 2, "#cbd5e1");
    }

    // 戴上耳机瞬间飘出跃动音符与心动红心！
    if (putOn > 0.65) {
      drawEmotionBubble(ctx, 180, 326, "music", (putOn - 0.65) * 3.0, effT);
      drawEmotionBubble(ctx, gCx, 304, "heart", (putOn - 0.75) * 4.0, effT);
    }

    // 2.35:1 电影宽银幕黑边在 3.2~4.8s 丝滑拉开全屏！
    const barH = lerp(88, 0, smoothstep(0.62, 0.98, u));
    drawLetterbox(ctx, barH);
    glowAnchors.push({ x: 0.5, y: 0.58, color: [1.0, 0.78, 0.45], power: 0.28, r: 0.45, flare: 0.20 });
    return;
  }

  // =========================================================================
  // Shot 2 (5.0~11.0s): 【特色分镜 · 蓄力抛射 -> 俯冲斜角高空纸飞机航拍追焦！】
  // =========================================================================
  if (effT < 11.0) {
    const u = clamp((effT - 5.0) / 6.0, 0, 1);

    // 前 2.2s (u < 0.36)：天台男孩预备后仰蓄力 -> 用力甩手掷出纸飞机！
    if (u < 0.36) {
      const lu = u / 0.36;
      const release = smoothstep(0.55, 0.72, lu);
      if (cam) {
        cam.zoom = lerp(1.04, 1.14, release);
        cam.roll = lerp(-0.04, 0.05, release);
      }
      drawGrad(ctx, 0, 400, "#0b3d63", "#0e7490", "#d97738");
      pxCircle(ctx, 286, 232, 18, "#f5c451");
      px(ctx, 0, 396, PW, 4, "#334155");
      for (let rx = 10; rx < PW; rx += 22) px(ctx, rx, 396, 2, 56, "#475569");
      px(ctx, 0, 452, PW, PH - 452, "#1c2638");
      px(ctx, 0, 526, PW, PH - 526, "#0b1120");

      // 掷出瞬间动感漫画速度线炸开！
      if (release > 0.35) {
        drawAnimeSpeedLines(ctx, 180, 380, effT, (release - 0.35) * 0.45, "#fde68a");
      }

      drawActor(ctx, 134, 488, {
        role: "boy",
        facing: 1,
        pose: release < 0.5 ? "throw_windup" : "throw_release",
        t: effT,
        lean: release < 0.5 ? -0.14 : 0.16, // 迪士尼预备后仰 -> 前扑甩臂！
        squash: release < 0.5 ? 0.92 : 1.08,
        smile: true,
        scale: 1.38,
      });
      drawActor(ctx, 212, 488, {
        role: "girl",
        facing: 1,
        pose: release > 0.4 ? "wave" : "idle",
        t: effT,
        blush: true,
        smile: true,
        bubble: release > 0.5 ? "sparkle" : null,
        bubblePop: release,
        scale: 1.38,
      });
      if (release > 0.5) {
        const pu = (release - 0.5) * 2.0;
        const ppx = lerp(164, 348, pu);
        const ppy = lerp(418, 250, pu);
        pxLine(ctx, ppx - 14, ppy + 6, ppx + 14, ppy - 5, "#e2e8f0", 3);
        pxLine(ctx, ppx - 8, ppy + 10, ppx + 14, ppy - 5, "#94a3b8", 2);
      }
      return;
    }

    // 后 3.8s (u >= 0.36)：【神级俯冲航拍机位！】镜头锁定飞翔的纸飞机，脚下是倾斜高速掠过的盛夏校园与操场追跑的女孩！
    const fu = (u - 0.36) / 0.64;
    if (cam) {
      cam.zoom = lerp(1.02, 1.12, Math.sin(fu * Math.PI));
      cam.roll = -0.11 + Math.sin(fu * Math.PI * 2) * 0.05; // 俯冲机翼倾角！
    }
    drawGrad(ctx, 0, PH, "#0b3b60", "#196f8f", "#d97b42");

    // 脚下斜向高速后退的盛夏校园屋顶、绿树与白色跑道操场（强烈空间俯瞰透视感！）
    const groundScroll = fu * 220;
    ctx.save();
    ctx.translate(180, 390);
    ctx.rotate(-0.24);
    px(ctx, -320, -20, 640, 320, "#1d5c3a"); // 翠绿操场草坪
    // 红色塑胶跑道弧线
    px(ctx, -280 - groundScroll * 0.6, 20, 680, 44, "#9e3b33");
    px(ctx, -280 - groundScroll * 0.6, 32, 680, 2, "#cbd5e1");
    px(ctx, -280 - groundScroll * 0.6, 50, 680, 2, "#cbd5e1");
    // 远方校园教学楼屋顶方块
    px(ctx, -240 - groundScroll * 0.8, -80, 150, 64, "#334155");
    px(ctx, 40 - groundScroll * 0.8, -68, 130, 56, "#273549");
    ctx.restore();

    // 下方操场上仰头挥手全力追跑的两个人影（与纸飞机形成鲜明远近纵深！）
    const runX = lerp(90, 250, fu);
    drawActor(ctx, runX - 24, 486, { role: "boy", facing: 1, pose: "run", t: effT, lean: 0.14, smile: true, scale: 0.92 });
    drawActor(ctx, runX + 20, 492, { role: "girl", facing: 1, pose: "wave", t: effT, lean: 0.10, smile: true, scale: 0.92 });

    // 高速后退的云絮与气流白线
    for (let w = 0; w < 14; w++) {
      const wx = ((w * 67 - effT * 260) % (PW + 100) + (PW + 100)) % (PW + 100) - 50;
      const wy = 90 + (w * 41) % 340;
      px(ctx, wx, wy, 32 + (w % 3) * 14, 2, "rgba(226,232,240,0.42)");
    }

    // 画面视觉绝对主角：迎风大号 3D 立体折纸飞机（带翻滚摇摆 + 梦幻金色虚线尾迹！）
    const planeX = 186 + Math.sin(fu * Math.PI * 2) * 26;
    const planeY = 236 + Math.cos(fu * Math.PI * 2) * 22;
    const bank = Math.sin(fu * Math.PI * 2) * 0.18;
    for (let tr = 1; tr <= 12; tr++) {
      px(ctx, planeX - tr * 14, planeY + tr * 5 + Math.sin(effT * 8 + tr) * 3, 5, 2, `rgba(253,224,71,${0.55 - tr * 0.04})`);
    }
    ctx.save();
    ctx.translate(planeX, planeY);
    ctx.rotate(-0.18 + bank);
    // 左翼（亮面）
    ctx.fillStyle = "#e2e8f0";
    ctx.beginPath(); ctx.moveTo(34, 0); ctx.lineTo(-28, -20); ctx.lineTo(-16, 4); ctx.closePath(); ctx.fill();
    // 机身折痕（阴影面）
    ctx.fillStyle = "#94a3b8";
    ctx.beginPath(); ctx.moveTo(34, 0); ctx.lineTo(-16, 4); ctx.lineTo(-22, 18); ctx.closePath(); ctx.fill();
    // 右翼
    ctx.fillStyle = "#cbd5e1";
    ctx.beginPath(); ctx.moveTo(34, 0); ctx.lineTo(-22, 18); ctx.lineTo(-6, 12); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = "#111625"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(34, 0); ctx.lineTo(-28, -20); ctx.lineTo(-16, 4); ctx.lineTo(-22, 18); ctx.closePath(); ctx.stroke();
    ctx.restore();

    // 底部深色遮罩衬托歌词
    px(ctx, 0, 524, PW, PH - 524, "rgba(8,12,24,0.88)");
    glowAnchors.push({ x: planeX / PW, y: 1.0 - planeY / PH, color: [1.0, 0.82, 0.45], power: 0.30, r: 0.38, flare: 0.20 });
    return;
  }

  // =========================================================================
  // Shot 3 (11.0~18.5s): 【动作大戏 · 骤雨倾盆女孩抱肩小跑 -> 男孩冲刺急刹“嘭”弹开雨伞护人！】
  // =========================================================================
  if (effT < 18.5) {
    const u = clamp((effT - 11.0) / 7.5, 0, 1);
    const arrive = smoothstep(0.18, 0.44, u);   // 男孩从左画外高速冲刺入画！
    const popU = smoothstep(0.42, 0.58, u);     // 急刹后“嘭”一把弹开透明雨伞！
    const walkTogether = smoothstep(0.62, 1.0, u);

    if (cam) {
      // 弹伞瞬间微震动推镜强化冲击力！
      cam.zoom = lerp(1.03, 1.11, smoothstep(0.36, 0.56, u));
      if (u > 0.42 && u < 0.50) {
        cam.shakeX = Math.sin(effT * 80) * 0.008;
        cam.shakeY = Math.cos(effT * 75) * 0.008;
      }
    }

    drawGrad(ctx, 0, 444, "#061024", "#122645", "#1f324f");
    // 复古砖墙咖啡花店（带木格窗 + 吊灯 + 红米雨棚，低亮度突出主角！）
    const scroll = walkTogether * 90;
    for (let s = -1; s < 3; s++) {
      const sx = ((s * 204 - scroll) % 612 + 612) % 612 - 110;
      px(ctx, sx, 242, 144, 204, "#182130");
      px(ctx, sx + 10, 294, 124, 134, "#7a4e24");
      px(ctx, sx + 12, 296, 120, 118, "#94612d");
      px(ctx, sx + 16, 368, 112, 46, "#4d2f15");
      px(ctx, sx + 44, 296, 1, 16, "#2c1b0e"); pxCircle(ctx, sx + 44, 314, 4, "#e6b85c");
      px(ctx, sx + 100, 296, 1, 18, "#2c1b0e"); pxCircle(ctx, sx + 100, 316, 4, "#e6b85c");
      px(ctx, sx + 70, 294, 4, 134, "#1e293b");
      px(ctx, sx + 10, 352, 124, 4, "#1e293b");
      for (let st = 0; st < 8; st++) {
        px(ctx, sx + st * 18, 274, 18, 18, st % 2 === 0 ? "#9e2a2b" : "#c7bfb2");
      }
      px(ctx, sx + 166, 188, 5, 258, "#263244");
      pxCircle(ctx, sx + 168, 194, 5, "#f5d061");
    }

    // 湿润石板路 + 踩水溅起像素水花
    px(ctx, 0, 446, PW, PH - 446, "#0b1220");
    px(ctx, 0, 446, PW, 3, "#334155");
    for (let r = 0; r < 14; r++) {
      const rx = ((r * 73 - scroll * 1.2) % (PW + 60) + (PW + 60)) % (PW + 60) - 30;
      px(ctx, rx, 466 + (r % 4) * 18, 34, 3, r % 2 === 0 ? "rgba(217,155,38,0.22)" : "rgba(56,189,248,0.20)");
    }

    const girlX = lerp(224, 194, smoothstep(0.0, 0.25, u)) + walkTogether * 28;
    const boyX = lerp(-40, girlX - 42, easeOutCubic(arrive));

    // 男孩急刹冲刺带起的地面白色雨雾水花！
    if (arrive > 0.1 && arrive < 0.96) {
      for (let sp = 0; sp < 8; sp++) {
        px(ctx, boyX - 16 - sp * 6, 488 - (sp % 3) * 5, 3, 3, "#bae6fd");
      }
    }

    drawActor(ctx, boyX, 492, {
      role: "boy",
      facing: 1,
      pose: popU < 0.05 ? "sprint" : "umbrella_pop",
      umbrellaOpen: popU,
      lean: popU < 0.05 ? 0.22 : (popU < 0.5 ? -0.06 : 0.02), // 冲刺前倾 -> 急刹后仰弹伞！
      squash: (u > 0.40 && u < 0.50) ? 0.88 : 1.0,
      t: effT,
      blush: popU > 0.6,
      smile: popU > 0.5,
      bubble: popU > 0.7 ? "double_heart" : null,
      bubblePop: (popU - 0.7) * 3.5,
      scale: 1.36,
    });

    drawActor(ctx, girlX, 492, {
      role: "girl",
      facing: popU < 0.75 ? -1 : 1,
      pose: popU < 0.2 ? "shiver" : (walkTogether > 0.05 ? "hold_hand" : "idle"),
      surprised: popU > 0.15 && popU < 0.65,
      blush: popU > 0.45,
      smile: popU > 0.65,
      t: effT,
      bubble: (popU > 0.15 && popU < 0.62) ? "exclaim" : (walkTogether > 0.2 ? "heart" : null),
      bubblePop: popU < 0.62 ? 1.0 : walkTogether * 3.0,
      scale: 1.36,
    });

    if (walkTogether > 0.05) {
      const hx = (boyX + girlX) * 0.5;
      pxCircle(ctx, hx, 461, 5, "rgba(225,29,72,0.38)");
      px(ctx, hx - 2, 460, 4, 3, "#dfb498");
    }

    // 密集斜雨丝
    ctx.save();
    ctx.globalAlpha = 0.42;
    for (let i = 0; i < 76; i++) {
      const rx = ((i * 43 - effT * 100) % (PW + 20) + (PW + 20)) % (PW + 20) - 10;
      const ry = (i * 61 + effT * 290) % PH;
      pxLine(ctx, rx, ry, rx - 3, ry + 11, "#93c5fd", 1);
    }
    ctx.restore();
    glowAnchors.push({ x: girlX / PW, y: 1.0 - 418 / PH, color: [1.0, 0.78, 0.45], power: 0.24, r: 0.36, flare: 0.12 });
    return;
  }

  // =========================================================================
  // Shot 4 (18.5~24.0s): 【爆款特色分镜 · 三格斜切动态漫画蒙太奇！！】
  //  顶斜格：十指紧扣发光特写 | 中斜格：海边夕阳并肩骑行冲刺 | 底斜格：女孩发丝飞扬回眸甜笑！
  // =========================================================================
  if (effT < 24.0) {
    const u = clamp((effT - 18.5) / 5.5, 0, 1);
    const p1 = easeOutCubic(smoothstep(0.0, 0.22, u));
    const p2 = easeOutCubic(smoothstep(0.14, 0.38, u));
    const p3 = easeOutCubic(smoothstep(0.28, 0.52, u));

    px(ctx, 0, 0, PW, PH, "#090d1a");

    // --- 面板 1（上斜格 y: 0..215）：两只手靠近并「十指紧扣」精致日漫特写！ ---
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(0, 0); ctx.lineTo(PW, 0); ctx.lineTo(PW, 178); ctx.lineTo(0, 218); ctx.closePath();
    ctx.clip();
    drawGrad(ctx, 0, 220, "#241638", "#6d2859", "#c75d46");
    drawAnimeSpeedLines(ctx, 180, 110, effT, 0.14, "#fde68a");
    const grip = smoothstep(0.08, 0.62, u);
    const lx = lerp(72, 158, grip);
    const rx = lerp(288, 202, grip);
    pxLine(ctx, 0, 138, lx - 6, 112, "#111625", 26);
    pxLine(ctx, 0, 138, lx - 6, 112, "#25344f", 21);
    px(ctx, lx - 10, 102, 7, 21, "#c5ced9");
    pxCircle(ctx, lx + 10, 110, 12, "#dfb498");
    for (let fg = -1; fg <= 1; fg++) px(ctx, lx + 16, 104 + fg * 5, 9, 3, "#c99a7c");
    pxLine(ctx, PW, 86, rx + 6, 110, "#111625", 26);
    pxLine(ctx, PW, 86, rx + 6, 110, "#b89f8d", 21);
    px(ctx, rx + 4, 100, 6, 21, "#d94662");
    pxCircle(ctx, rx - 10, 110, 12, "#dfb498");
    for (let fg = -1; fg <= 1; fg++) px(ctx, rx - 24, 106 + fg * 5, 9, 3, "#dfb498");
    if (grip > 0.72) {
      const gp = (grip - 0.72) / 0.28;
      pxCircle(ctx, 180, 110, Math.round(20 * gp + Math.sin(effT * 8) * 3), "rgba(253,224,71,0.30)");
      pxCircle(ctx, 180, 110, Math.round(7 * gp), "#fde047");
      drawEmotionBubble(ctx, 180, 74, "heart", gp, effT);
    }
    ctx.restore();

    // --- 面板 2（中斜格 y: 218..388）：海岸夕阳公路并肩疾驰（橘红落日 + 动态高速流光）！ ---
    if (p2 > 0.01) {
      ctx.save();
      ctx.translate(lerp(PW, 0, p2), 0);
      ctx.beginPath();
      ctx.moveTo(0, 224); ctx.lineTo(PW, 184); ctx.lineTo(PW, 344); ctx.lineTo(0, 384); ctx.closePath();
      ctx.clip();
      drawGrad(ctx, 180, 388, "#1e3a6e", "#b84a5a", "#e88d48");
      pxCircle(ctx, 292, 268, 22, "#f5c451");
      px(ctx, 0, 294, PW, 40, "#1d4e78");
      for (let w = 0; w < 10; w++) {
        const wx = ((w * 54 - effT * 180) % (PW + 40) + (PW + 40)) % (PW + 40) - 20;
        px(ctx, wx, 304 + (w % 3) * 8, 22, 2, "#f5c451");
      }
      px(ctx, 0, 330, PW, 60, "#1e293b");
      const bikeX = 176 + Math.sin(effT * 4) * 8;
      const bikeY = 342;
      pxCircle(ctx, bikeX - 24, bikeY, 13, "#111625"); pxCircle(ctx, bikeX - 24, bikeY, 9, "#94a3b8");
      pxCircle(ctx, bikeX + 24, bikeY, 13, "#111625"); pxCircle(ctx, bikeX + 24, bikeY, 9, "#94a3b8");
      pxLine(ctx, bikeX - 24, bikeY, bikeX + 18, bikeY - 18, "#e11d48", 3);
      pxLine(ctx, bikeX + 18, bikeY - 18, bikeX + 24, bikeY, "#e11d48", 3);
      px(ctx, bikeX - 32, bikeY - 15, 18, 4, "#334155");
      drawActor(ctx, bikeX + 9, bikeY - 4, { role: "boy", facing: 1, pose: "run", lean: 0.16, smile: true, t: effT, scale: 0.96 });
      drawActor(ctx, bikeX - 23, bikeY - 12, { role: "girl", facing: 1, pose: "wave", blush: true, smile: true, t: effT, scale: 0.94 });
      ctx.restore();
    }

    // --- 面板 3（下斜格 y: 384..524）：女孩长发飞扬回眸绽放笑容大特写！ ---
    if (p3 > 0.01) {
      ctx.save();
      ctx.translate(lerp(-PW, 0, p3), 0);
      ctx.beginPath();
      ctx.moveTo(0, 390); ctx.lineTo(PW, 350); ctx.lineTo(PW, 526); ctx.lineTo(0, 526); ctx.closePath();
      ctx.clip();
      drawGrad(ctx, 348, 528, "#1c264a", "#4a2a5e", "#9e4d5c");
      drawAnimeSpeedLines(ctx, 180, 446, effT, 0.18, "#fda4af");
      drawCloseupPortrait(ctx, 184, 466, "girl", { facing: -1, t: effT, blush: true, smile: true, scale: 1.25 });
      drawEmotionBubble(ctx, 260, 424, "double_heart", p3, effT);
      ctx.restore();
    }

    // 漫画斜切白色电光分隔框线（超高辨识度电影分镜视觉标志！）
    pxLine(ctx, 0, 221, PW, 181, "#e2e8f0", 3);
    pxLine(ctx, 0, 387, PW, 347, "#e2e8f0", 3);
    px(ctx, 0, 524, PW, PH - 524, "#090d1a");
    px(ctx, 0, 524, PW, 2, "rgba(226,232,240,0.45)");
    glowAnchors.push({ x: 0.5, y: 0.5, color: [1.0, 0.72, 0.58], power: 0.24, r: 0.45, flare: 0.14 });
    return;
  }

  // =========================================================================
  // Shot 5 (24.0~32.0s): 【24s 钢琴独白催泪王炸 · 眼神落泪大特写 -> 仰拍雨夜狂风翻伞与跪地护花！】
  // =========================================================================
  if (effT < 32.0) {
    const u = clamp((effT - 24.0) / 8.0, 0, 1);

    // 24.0~26.4s (u < 0.30)：【超冲击眼神大特写！】深蓝雨夜窗光斜切，女孩双眸轻颤，一滴晶莹泪珠滑落！
    if (u < 0.30) {
      const eu = u / 0.30;
      if (cam) cam.zoom = lerp(1.06, 1.15, eu);
      drawGrad(ctx, 0, PH, "#050b1c", "#0f2042", "#091124");
      pxCircle(ctx, 64, 190, 28, "rgba(56,189,248,0.12)");
      pxCircle(ctx, 294, 240, 24, "rgba(251,113,133,0.10)");
      drawCloseupPortrait(ctx, 180, 346, "girl", { facing: -1, t: effT, crying: true, scale: 2.05 });
      ctx.save(); ctx.globalAlpha = 0.32;
      for (let i = 0; i < 28; i++) {
        const rx = (i * 53) % PW;
        const ry = (i * 71 + effT * 260) % PH;
        pxLine(ctx, rx, ry, rx - 3, ry + 14, "#7dd3fc", 1);
      }
      ctx.restore();
      const dropY = lerp(360, 490, smoothstep(0.25, 0.95, eu));
      pxCircle(ctx, 200, dropY, 5, "#38bdf8");
      px(ctx, 198, dropY - 7, 4, 5, "#38bdf8");
      px(ctx, 199, dropY - 2, 2, 2, "#e0f2fe");
      drawLetterbox(ctx, 64);
      glowAnchors.push({ x: 200 / PW, y: 1.0 - dropY / PH, color: [0.40, 0.78, 1.0], power: 0.28, r: 0.30, flare: 0.14 });
      return;
    }

    // 26.4~32.0s (u >= 0.30)：【低机位仰拍孤灯雨夜】透明雨伞被狂风吹翻滚飞走！女孩哭着走远，男孩追出一步滑落 -> 单膝跪地护住发光折花！
    const bu = (u - 0.30) / 0.70;
    const leaveU = smoothstep(0.05, 0.78, bu);
    const kneelU = smoothstep(0.45, 0.65, bu);
    drawGrad(ctx, 0, 456, "#050914", "#0c1730", "#162647");
    px(ctx, 0, 186, 92, 270, "#081022");
    px(ctx, 254, 158, 106, 298, "#081022");
    px(ctx, 108, 152, 6, 304, "#283548");
    px(ctx, 102, 148, 36, 5, "#3b4c66");
    pxCircle(ctx, 130, 158, 6, "#bae6fd");
    ctx.save();
    const cone = ctx.createLinearGradient(130, 160, 130, 488);
    cone.addColorStop(0.0, "rgba(125,211,252,0.24)");
    cone.addColorStop(1.0, "rgba(125,211,252,0.0)");
    ctx.fillStyle = cone;
    ctx.beginPath(); ctx.moveTo(124, 160); ctx.lineTo(136, 160); ctx.lineTo(224, 488); ctx.lineTo(36, 488); ctx.closePath(); ctx.fill();
    ctx.restore();
    px(ctx, 0, 456, PW, PH - 456, "#070c18");
    px(ctx, 0, 456, PW, 3, "#1e2e4a");

    // 失手脱手的透明雨伞在狂风中翻滚滑出画面（极具电影叙事感的小物理细节！）
    const umbX = lerp(172, 390, smoothstep(0.0, 0.70, bu));
    const umbY = 472 - Math.abs(Math.sin(bu * 9.0)) * 26;
    if (umbX < PW + 40) {
      ctx.save();
      ctx.translate(umbX, umbY);
      ctx.rotate(bu * 8.5);
      px(ctx, 0, -16, 2, 32, "#94a3b8");
      ctx.fillStyle = "rgba(125,211,252,0.30)";
      ctx.beginPath(); ctx.arc(0, -10, 22, Math.PI, 0, false); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = "#cbd5e1"; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(0, -10, 22, Math.PI, 0, false); ctx.stroke();
      ctx.restore();
    }

    // 地面微弱发光的折纸花信物
    const fx = 166;
    const fy = kneelU > 0.6 ? 484 : 494;
    pxCircle(ctx, fx, fy, 11 + Math.sin(effT * 6) * 2, "rgba(250,204,21,0.34)");
    px(ctx, fx - 3, fy - 3, 6, 6, "#facc15");
    px(ctx, fx - 1, fy - 1, 2, 2, "#fef9c3");

    drawActor(ctx, 134, 496, {
      role: "boy",
      facing: 1,
      pose: kneelU > 0.4 ? "kneel" : "fly_reach",
      lean: kneelU > 0.4 ? 0.08 : 0.16,
      sad: true,
      crying: true,
      t: effT,
      bubble: kneelU < 0.45 ? "broken_heart" : null,
      bubblePop: 1.0,
      scale: 1.36,
    });
    const gx = lerp(212, 360, leaveU);
    if (gx < PW + 28) {
      drawActor(ctx, gx, 496, {
        role: "girl", facing: 1, pose: "run", lean: 0.10, sad: true, crying: true, t: effT,
        alpha: 1.0 - smoothstep(0.68, 0.98, leaveU), scale: 1.36,
      });
    }

    ctx.save(); ctx.globalAlpha = 0.48;
    for (let i = 0; i < 92; i++) {
      const rx = ((i * 37 - effT * 110) % (PW + 30) + (PW + 30)) % (PW + 30) - 15;
      const ry = (i * 53 + effT * 330) % PH;
      pxLine(ctx, rx, ry, rx - 3, ry + 12, "#7dd3fc", 1);
    }
    ctx.restore();
    glowAnchors.push({ x: 130 / PW, y: 1.0 - 158 / PH, color: [0.42, 0.78, 1.0], power: 0.24, r: 0.34, flare: 0.12 });
    return;
  }

  // =========================================================================
  // Shot 6 (32.0~37.5s): 【视觉奇观 · 记忆漩涡时空回廊 · 男孩低头逆风冲刺蓄力！】
  // =========================================================================
  if (effT < 37.5) {
    const u = clamp((effT - 32.0) / 5.5, 0, 1);
    if (cam) {
      cam.zoom = lerp(1.00, 1.18, u); // 不断向漩涡中心急速推镜蓄势，直冲 37.5s 副歌爆发！
      cam.roll = Math.sin(u * Math.PI) * 0.08;
    }
    drawGrad(ctx, 0, PH, "#07091b", "#1a1444", "#2e194f");

    // 3D 纵深星光记忆漩涡环（由远及近高速放大扑面而来！）
    const vcx = 180;
    const vcy = 280;
    for (let r = 0; r < 9; r++) {
      const ringProg = ((effT * 1.45 + r / 9) % 1.0);
      const rad = 16 + ringProg * ringProg * 260;
      ctx.save();
      ctx.globalAlpha = (1.0 - ringProg) * 0.48;
      ctx.strokeStyle = r % 2 === 0 ? "#60a5fa" : "#e879f9";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(vcx, vcy, rad, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }
    // 环绕飞旋的发光回忆碎片拼图块
    for (let p = 0; p < 16; p++) {
      const ang = effT * 2.4 + (p / 16) * Math.PI * 2;
      const dist = 55 + ((p * 29 + effT * 120) % 180);
      drawPuzzlePiece(ctx, vcx + Math.cos(ang) * dist, vcy + Math.sin(ang) * dist * 0.75, 10 + (p % 3) * 3,
        p % 2 === 0 ? "#e6b84c" : "#60a5d8", "#1e1b4b", ang);
    }
    drawAnimeSpeedLines(ctx, vcx, vcy, effT, 0.28 + u * 0.22, "#bae6fd");

    // 发光光轨跑道 + 男孩手握发光折花拼命逆风冲刺！
    px(ctx, 0, 472, PW, 4, "#38bdf8");
    px(ctx, 0, 476, PW, PH - 476, "#080b18");
    const bx = lerp(70, 210, u);
    drawActor(ctx, bx, 488, {
      role: "boy",
      facing: 1,
      pose: "sprint",
      lean: 0.24, // 极速前倾冲刺剪影张力！
      t: effT,
      bubble: u > 0.55 ? "sparkle" : null,
      bubblePop: (u - 0.55) * 3.0,
      scale: 1.40,
    });
    // 身后拉出的金色回忆残影光带
    for (let t0 = 1; t0 <= 4; t0++) {
      px(ctx, bx - t0 * 16, 452 + (t0 % 2) * 8, 12, 3, `rgba(250,204,21,${0.48 - t0 * 0.1})`);
    }
    glowAnchors.push({ x: 0.5, y: 1.0 - vcy / PH, color: [0.75, 0.60, 1.0], power: 0.34 + 0.14 * u, r: 0.45, flare: 0.22 });
    return;
  }

  // =========================================================================
  // Shot 7 (37.5~44.5s): 【副歌高潮炸场 · 踏浮空拼图凌空飞跃 -> 半空十指相扣金色冲击波！！】
  // =========================================================================
  if (effT < 44.5) {
    const u = clamp((effT - 37.5) / 7.0, 0, 1);
    const leapU = smoothstep(0.18, 0.62, u); // 踏拼图纵身腾空飞跃！
    const claspU = smoothstep(0.62, 1.0, u); // 半空十指相扣瞬间炸开金色流光环！

    if (cam) {
      cam.roll = lerp(-0.07, 0.05, leapU) * (1.0 - claspU);
      cam.zoom = lerp(1.04, 1.14, Math.sin(claspU * Math.PI) * 0.6 + leapU * 0.25);
      if (u > 0.62 && u < 0.70) {
        cam.lightLeak = Math.max(cam.lightLeak, (1.0 - (u - 0.62) / 0.08) * 0.20);
      }
    }

    drawGrad(ctx, 0, PH, "#16123a", "#5c257a", "#cf5d35");
    drawAnimeSpeedLines(ctx, 180, 290, effT, 0.20 + claspU * 0.20, "#fde68a");

    const stepCoords = [[48, 456], [102, 412], [156, 368], [218, 368], [272, 412], [314, 456]];
    stepCoords.forEach(([sx, sy], idx) => {
      const bob = Math.sin(effT * 4.5 + idx) * 6;
      drawPuzzlePiece(ctx, sx, sy + bob, 22, idx % 2 === 0 ? "#e6b84c" : "#e0758c", "#854d0e");
    });
    for (let p = 0; p < 16; p++) {
      const px0 = ((p * 63 + effT * 36) % (PW + 40)) - 20;
      const py0 = 64 + (p * 37) % 260 + Math.sin(effT * 4 + p) * 10;
      drawPuzzlePiece(ctx, px0, py0, 11 + (p % 3) * 3, p % 3 === 0 ? "#e6b84c" : (p % 3 === 1 ? "#e0758c" : "#60a5d8"), "#1e1b4b");
    }

    px(ctx, 0, 514, PW, PH - 514, "rgba(10,12,28,0.88)");

    const bx = lerp(52, 138, easeOutCubic(leapU));
    const gx = lerp(308, 222, easeOutCubic(leapU));
    const arcY = 446 - Math.sin(clamp(leapU, 0, 1) * Math.PI * 0.72) * 126;
    const floatY = arcY + Math.sin(effT * 5.0) * 6 * claspU;

    drawActor(ctx, bx, floatY, {
      role: "boy", facing: 1, pose: "fly_reach", lean: lerp(0.22, 0.10, claspU), squash: 1.05,
      blush: true, smile: true, t: effT, scale: 1.38,
    });
    drawActor(ctx, gx, floatY, {
      role: "girl", facing: -1, pose: "fly_reach", lean: lerp(-0.22, -0.10, claspU), squash: 1.05,
      blush: true, smile: true, t: effT, scale: 1.38,
    });

    if (claspU > 0.02) {
      const ringR = 24 + easeOutCubic(claspU) * 145;
      ctx.save();
      ctx.globalAlpha = clamp((1.0 - claspU * 0.85) * 0.85, 0, 1);
      ctx.strokeStyle = "#facc15";
      ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(180, floatY - 46, ringR, 0, Math.PI * 2); ctx.stroke();
      ctx.strokeStyle = "#fb7185";
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(180, floatY - 46, ringR * 0.72, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
      pxCircle(ctx, 180, floatY - 46, 9 + Math.sin(effT * 10) * 2, "rgba(250,204,21,0.45)");
      pxCircle(ctx, 180, floatY - 46, 4, "#fef08a");
      drawEmotionBubble(ctx, 180, floatY - 122, "double_heart", claspU * 2.5, effT);
    }

    glowAnchors.push({ x: 0.5, y: 1.0 - (floatY - 46) / PH, color: [1.0, 0.76, 0.42], power: 0.24 + 0.10 * claspU, r: 0.42, flare: 0.16 });
    return;
  }

  // =========================================================================
  // Shot 8 (44.5~53.5s): 【封神名场面 · 双时空雾窗半身大特写 -> 各自手绘半颗心 -> 破屏融镜！】
  // 精准卡「就算如今 天各一方 窗外雨声不停」！
  // =========================================================================
  if (effT < 53.5) {
    const u = clamp((effT - 44.5) / 9.0, 0, 1);
    const drawU = smoothstep(0.08, 0.58, u);  // 两人抬手在起雾玻璃上一笔一划各画半颗爱心！
    const shatterU = smoothstep(0.68, 0.98, u); // 爱心画成合掌瞬间，分屏线轰然碎裂成金色星屑融为一景！

    if (cam) {
      cam.zoom = lerp(1.02, 1.10, smoothstep(0.45, 0.78, u));
    }

    // 融镜前左右分属暖橙/冷蓝两座雨城；融镜后渐变为同一片紫蓝璀璨星空！
    const splitOpen = easeOutCubic(shatterU);
    drawGrad(ctx, 0, 474,
      lerpHex("#17110d", "#0b1433", splitOpen),
      lerpHex("#3a1b0b", "#222459", splitOpen),
      lerpHex("#1c2233", "#362b63", splitOpen), 0, 180);
    drawGrad(ctx, 0, 474,
      lerpHex("#071024", "#0b1433", splitOpen),
      lerpHex("#132347", "#222459", splitOpen),
      lerpHex("#18243a", "#362b63", splitOpen), 180, 180);

    // 两侧多层次雨城楼宇暖窗与冷窗
    px(ctx, 8, 230, 50, 244, "#1f1510");
    px(ctx, 64, 186, 56, 288, "#291a12");
    for (let wy = 204; wy < 410; wy += 24) {
      px(ctx, 74, wy, 9, 9, "#d99b26"); px(ctx, 96, wy + 8, 9, 9, "#c96f28");
    }
    px(ctx, 240, 174, 58, 300, "#12234a");
    px(ctx, 304, 242, 48, 232, "#0c1730");
    for (let wy = 196; wy < 410; wy += 24) {
      px(ctx, 252, wy, 9, 9, "#38bdf8"); px(ctx, 278, wy + 10, 9, 9, "#e06d94");
    }

    // 半透明白雾玻璃层（衬托手指画出的发光爱心！）
    ctx.save();
    ctx.globalAlpha = 0.14 * (1.0 - splitOpen);
    px(ctx, 0, 0, PW, 474, "#cbd5e1");
    ctx.restore();
    px(ctx, 0, 472, PW, PH - 472, "#080c15");
    px(ctx, 0, 470, PW, 4, "#3b4963");

    // 数学心形曲线点阵：位于两人胸前与眉眼间的黄金舒适区（彻底告别长臂拉扯穿模！）
    const heartCx = 180;
    const heartCy = 414;
    const heartScale = 1.95;
    const sampleHeart = (ang) => {
      const hx = 16 * Math.pow(Math.sin(ang), 3);
      const hy = -(13 * Math.cos(ang) - 5 * Math.cos(2 * ang) - 2 * Math.cos(3 * ang) - Math.cos(4 * ang));
      return [heartCx + hx * heartScale, heartCy + hy * heartScale];
    };

    const steps = Math.floor(drawU * 36);
    let boyTip = sampleHeart(Math.PI);
    let girlTip = sampleHeart(Math.PI);
    for (let i = 0; i <= steps; i++) {
      const f = i / 36;
      const [lx, ly] = sampleHeart(Math.PI + f * Math.PI);
      const [rx, ry] = sampleHeart(Math.PI - f * Math.PI);
      pxCircle(ctx, lx, ly, 4, "rgba(250,204,21,0.34)");
      px(ctx, lx - 1, ly - 1, 3, 3, "#fde047");
      pxCircle(ctx, rx, ry, 4, "rgba(251,113,133,0.34)");
      px(ctx, rx - 1, ry - 1, 3, 3, "#fda4af");
      boyTip = [lx, ly];
      girlTip = [rx, ry];
    }

    const bx = lerp(128, 140, splitOpen);
    const gx = lerp(232, 220, splitOpen);
    const bScale = 1.56;
    drawActor(ctx, bx, 488, {
      role: "boy", facing: 1, pose: "draw_heart",
      drawX: clamp((boyTip[0] - bx) / bScale, 6, 26),
      drawY: clamp((boyTip[1] - 488) / bScale, -54, -18),
      blush: true, smile: drawU > 0.8, t: effT, scale: bScale,
    });
    drawActor(ctx, gx, 488, {
      role: "girl", facing: -1, pose: "draw_heart",
      drawX: clamp((girlTip[0] - gx) / bScale, -26, -6),
      drawY: clamp((girlTip[1] - 488) / bScale, -54, -18),
      blush: true, smile: drawU > 0.8, t: effT, scale: bScale,
    });

    // 中央分屏线：画心完成前为玻璃边界；shatterU > 0 时轰然化作金色光屑向两侧碎裂消散！！
    if (shatterU < 0.05) {
      px(ctx, 178, 0, 4, 474, "#020617");
      px(ctx, 179, 0, 2, 474, "rgba(226,232,240,0.55)");
    } else {
      for (let sh = 0; sh < 28; sh++) {
        const dir = sh % 2 === 0 ? 1 : -1;
        const sx = 180 + dir * shatterU * (40 + (sh * 19) % 130);
        const sy = (sh * 17) + shatterU * 35;
        ctx.save();
        ctx.globalAlpha = clamp(1.0 - shatterU, 0, 1);
        px(ctx, sx, sy, 4, 4, sh % 2 === 0 ? "#fde047" : "#bae6fd");
        ctx.restore();
      }
    }

    // 完整爱心合拢瞬间的温暖星光脉动！
    if (drawU > 0.88) {
      const gp = (drawU - 0.88) / 0.12;
      pxCircle(ctx, heartCx, heartCy - 12, Math.round(18 * gp + Math.sin(effT * 8) * 3), "rgba(253,224,71,0.34)");
      pxCircle(ctx, heartCx, heartCy - 12, Math.round(7 * gp), "#fef08a");
      glowAnchors.push({ x: 0.5, y: 1.0 - (heartCy - 12) / PH, color: [1.0, 0.82, 0.52], power: 0.36 * gp, r: 0.36, flare: 0.24 });
    }

    // 窗外细雨丝与滑落玻璃水珠
    ctx.save(); ctx.globalAlpha = 0.38 * (1.0 - splitOpen * 0.7);
    for (let i = 0; i < 62; i++) {
      const rx = (i * 41) % PW;
      const ry = (i * 59 + effT * 220) % 468;
      pxLine(ctx, rx, ry, rx - 2, ry + 10, "#93c5fd", 1);
    }
    ctx.restore();
    return;
  }

  // =========================================================================
  // Shot 9 (53.5~60.0s): 【大师鹤拍收尾 · 漫天多环大烟花下奔向相拥 + 缓缓拉远 + 宽银幕温柔合拢！】
  // =========================================================================
  const u = clamp((effT - 53.5) / 6.5, 0, 1);
  const hugU = smoothstep(0.05, 0.38, u);
  const craneOut = smoothstep(0.42, 1.0, u);
  if (cam) {
    cam.zoom = lerp(1.16, 1.00, craneOut); // 电影鹤拍由近景深情相拥缓缓拉远至宏大烟花星空！
  }

  drawGrad(ctx, 0, 456, "#070c20", "#171742", "#2b286b");
  const stars = (state && state.stars) || [];
  stars.forEach((s) => px(ctx, s.x, s.y * 0.9, s.big ? 2 : 1, s.big ? 2 : 1, s.col));

  // 四朵盛夏夜空璀璨大烟花错落绽放！
  drawPixelFirework(ctx, 88, 152, ((effT - 53.5) * 0.45) % 1.0, "#facc15", "#fde68a");
  drawPixelFirework(ctx, 266, 134, ((effT - 53.5) * 0.45 + 0.28) % 1.0, "#fb7185", "#fecdd3");
  drawPixelFirework(ctx, 180, 198, ((effT - 53.5) * 0.45 + 0.56) % 1.0, "#38bdf8", "#bae6fd");
  drawPixelFirework(ctx, 134, 240, ((effT - 53.5) * 0.45 + 0.80) % 1.0, "#c084fc", "#f3e8ff");

  // 漫天升腾的回忆金星灯
  for (let k = 0; k < 16; k++) {
    const lx = 180 + Math.sin(effT * 1.9 + k * 1.4) * 90 + (k - 8) * 16;
    const ly = 420 - ((u * 270 + k * 24) % 350);
    pxCircle(ctx, lx, ly, 4, "rgba(250,204,21,0.32)");
    px(ctx, lx - 1, ly - 1, 3, 3, "#facc15");
  }

  // 远景璀璨城市天际线与天台栏杆
  px(ctx, 0, 388, 76, 68, "#0b1226"); px(ctx, 84, 404, 88, 52, "#0f1933");
  px(ctx, 184, 392, 92, 64, "#0b1226"); px(ctx, 286, 408, 74, 48, "#0f1933");
  for (let bx = 10; bx < PW; bx += 22) {
    px(ctx, bx, 412 + (bx % 3) * 6, 4, 4, bx % 2 === 0 ? "#d99b26" : "#38bdf8");
  }
  px(ctx, 0, 456, PW, 5, "#475569");
  px(ctx, 0, 461, PW, PH - 461, "#090f1e");

  // 两人张开双臂冲向彼此紧紧相拥！
  const bx = lerp(124, 166, hugU);
  const gx = lerp(236, 194, hugU);
  drawActor(ctx, bx, 492, {
    role: "boy", facing: 1, pose: hugU > 0.72 ? "hug" : "run",
    lean: hugU > 0.72 ? 0.06 : 0.14, blush: true, smile: true, t: effT, scale: 1.38,
  });
  drawActor(ctx, gx, 492, {
    role: "girl", facing: -1, pose: hugU > 0.72 ? "hug" : "run",
    lean: hugU > 0.72 ? -0.06 : -0.14, blush: true, smile: true, t: effT, scale: 1.38,
  });
  if (hugU > 0.75) {
    drawEmotionBubble(ctx, 180, 390, "double_heart", (hugU - 0.75) * 4.0, effT);
  }

  // 终幕 2.35:1 电影宽银幕黑边缓缓温柔合拢，留下极强电影余韵！
  const outBar = lerp(0, 56, smoothstep(0.62, 1.0, u));
  drawLetterbox(ctx, outBar);
  glowAnchors.push({ x: 0.5, y: 1.0 - 205 / PH, color: [1.0, 0.78, 0.45], power: 0.34, r: 0.48, flare: 0.24 });
}
