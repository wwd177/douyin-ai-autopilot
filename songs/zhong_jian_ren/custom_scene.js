/**
 * 《中间人》（Ice Paper）全曲完整版（200.77s / 3分21秒）原生 16:9 电影横屏（640×360 -> 1920×1080）
 *
 * 真正「一歌一世界」哲学都市像素微电影，零复用、全长无注水，严格咬合 78.0 BPM 与 8 大叙事章节：
 *   Act 1 (  0.00~ 23.60s) : 【0.0s 强钩子】霓虹双色十字路口，蓝红人潮左右分流，驼色风衣主角独居中线
 *   Act 2 ( 23.60~ 48.30s) : 【立场天平】左蓝肯定 × 右红否定对峙辩论场，主角踩在巨型像素天平支点拒不站队
 *   Act 3 ( 48.30~ 72.80s) : 【夜班与蚁群】深夜孤灯写字楼夜班 × 地面发光觉醒蚁群 -> 破晓早高峰地铁人潮逆立
 *   Act 4 ( 72.80~ 85.20s) : 【吉他留白】12s 爵士电吉他间奏 · 深夜天台霓虹轻轨全景 + 音符星光呼吸
 *   Act 5 ( 85.20~109.80s) : 【三联斜切回忆窗】左酒馆拍桌发脾气 / 中雨巷低头自省 / 右清晨天台碰拳和解
 *   Act 6 (109.80~134.90s) : 【空手行者】横移长镜头穿越金碧奢华霓虹橱窗，摊开空手不将就 -> 134s 全街熄灯蓄力
 *   Act 7 (135.00~183.40s) : 【终极三段爆发】
 *      7A (135.00~147.20s) : 广场机械点头人海矩阵中，唯独主角沐浴金光逆行昂首
 *      7B (147.20~159.50s) : 王家卫风霓虹雨夜窗边剪影，指尖火星明灭化作星云频谱
 *      7C (159.50~183.40s) : 辽阔像素深海独舟破浪 + 褪色纪念碑 -> 终极「不向左也不向右」中央金青光道！(封神封面帧 180.5s)
 *   Act 8 (183.40~200.77s) : 【破晓尾奏】纯净电吉他余韵中，独行者沿正中海天大道渐行渐远，温柔谢幕
 */

export const SCENE_META = {
  name: "zhong_jian_ren_16x9_full_cinema",
  song: "中间人",
  artist: "Ice Paper",
  aspectRatio: "16:9",
  supportsWidescreen: true,
  durationSec: 200.77,
  version: "1.0-16x9-full-song",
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
  const bands = 28;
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
// 抗 Bloom 泛白像素主角与群像精灵（所有非光源亮度严格 <= 0.78！）
// ---------------------------------------------------------------------------
function drawHero(ctx, x, footY, opts) {
  const {
    facing = 1,          // 1 右, -1 左, 0 正面/背影
    backView = false,
    pose = "idle",       // idle|walk|shrug|empty_hands|guitar|angry|regret|fistbump|nod|smoke|sit_desk
    t = 0,
    scale = 1.0,
    headphones = true,
    coatColor = "#b58453",  // 标志性温暖驼色风衣（在冷蓝红潮中一眼认出！）
    coatShade = "#8a6038",
    shirtColor = "#242c3c",
    scarfColor = "#38bdf8",
    hairColor = "#141824",
    alpha = 1.0,
    lean = 0.0,
  } = opts || {};

  ctx.save();
  ctx.globalAlpha = clamp(alpha, 0, 1);
  ctx.translate(Math.round(x), Math.round(footY));
  if (lean) ctx.rotate(lean);
  if (scale !== 1.0) ctx.scale(scale, scale);

  const outline = "#0d111a";
  const skin = "#d8ad8e";
  const pants = "#171e2c";
  const shoe = "#252b38";
  const breath = Math.round(Math.sin(t * 3.4) * 0.6);
  const blink = (Math.floor(t * 0.7) % 6 === 0) && ((t * 0.7) % 1 < 0.12);

  if (pose !== "sit_desk") {
    px(ctx, -11, -2, 22, 4, "rgba(2,6,23,0.45)");
  }

  let bodyY = -34 + breath;
  let headY = -53 + breath;
  const stride = pose === "walk" ? Math.round(Math.sin(t * 9.5) * 5) : 0;
  const bounce = pose === "walk" ? -Math.abs(Math.round(Math.sin(t * 9.5) * 1.5)) : 0;
  bodyY += bounce;
  headY += bounce;

  // 1. 腿部
  if (pose === "sit_desk") {
    bodyY = -28 + breath;
    headY = -47 + breath;
    px(ctx, -7, -12, 14, 10, pants);
  } else {
    const l1 = Math.round(-6 - stride * 0.55);
    const l2 = Math.round(2 + stride * 0.55);
    px(ctx, l1 - 1, -15, 6, 13, outline);
    px(ctx, l2 - 1, -15, 6, 13, outline);
    px(ctx, l1, -14, 4, 11, pants);
    px(ctx, l2, -14, 4, 11, "#111622");
    px(ctx, l1 - 1, -3, 6, 3, shoe);
    px(ctx, l2 - 1, -3, 6, 3, shoe);
  }

  // 2. 长风衣躯干（含飘逸微摆风衣下摆）
  const hemSway = Math.round(Math.sin(t * 4.5) * 1.5);
  px(ctx, -10, bodyY - 1, 20, 22, outline);
  px(ctx, -11, bodyY + 1, 22, 18, outline);
  px(ctx, -9, bodyY, 18, 20, coatColor);
  px(ctx, -9, bodyY, 3, 20, coatShade);
  px(ctx, 6, bodyY, 3, 20, coatShade);
  // 下摆风衣衣角
  px(ctx, -10 + hemSway, bodyY + 16, 4, 5, coatShade);
  px(ctx, 6 + hemSway, bodyY + 16, 4, 5, coatShade);

  if (!backView) {
    // 敞开风衣内搭深色高领衫与领口微亮点
    px(ctx, -3, bodyY, 6, 18, shirtColor);
    px(ctx, -5, bodyY + 1, 2, 7, coatShade);
    px(ctx, 3, bodyY + 1, 2, 7, coatShade);
    if (scarfColor) px(ctx, -3, bodyY, 6, 2, scarfColor);
  } else {
    // 背影风衣腰带与后背褶皱
    px(ctx, -9, bodyY + 11, 18, 2, coatShade);
    px(ctx, -1, bodyY + 1, 2, 18, coatShade);
  }

  // 3. 高表现力手臂动作
  const dir = facing === 0 ? 1 : facing;
  if (pose === "shrug" || pose === "empty_hands") {
    // 双手向外摊开（空空两手 / 摊手耸肩！）
    const lift = pose === "shrug" ? -3 : 1;
    pxLine(ctx, -8, bodyY + 4, -17, bodyY + 8 + lift, outline, 5);
    pxLine(ctx, -8, bodyY + 4, -17, bodyY + 8 + lift, coatColor, 3);
    px(ctx, -20, bodyY + 6 + lift, 4, 3, skin);
    pxLine(ctx, 8, bodyY + 4, 17, bodyY + 8 + lift, outline, 5);
    pxLine(ctx, 8, bodyY + 4, 17, bodyY + 8 + lift, coatColor, 3);
    px(ctx, 16, bodyY + 6 + lift, 4, 3, skin);
  } else if (pose === "guitar") {
    // 怀抱复古像素电吉他轻扫和弦！
    pxLine(ctx, -9, bodyY + 11, 14, bodyY + 3, "#1f2937", 4); // 琴颈
    pxCircle(ctx, -7, bodyY + 12, 6, "#9f3a2e");              // 琴身
    pxCircle(ctx, -5, bodyY + 11, 2, "#d8c4a0");
    px(ctx, 13, bodyY + 1, 4, 3, "#94a3b8");                  // 琴头
    const strum = Math.round(Math.sin(t * 10) * 2);
    pxLine(ctx, -6, bodyY + 4, -5, bodyY + 11 + strum, coatColor, 3);
    pxLine(ctx, 6, bodyY + 4, 10, bodyY + 5, coatColor, 3);
    px(ctx, -6, bodyY + 11 + strum, 3, 3, skin);
    px(ctx, 10, bodyY + 4, 3, 3, skin);
  } else if (pose === "angry") {
    // 拍桌/激动挥臂
    const slam = Math.round(Math.sin(t * 12) * 4);
    pxLine(ctx, dir * 7, bodyY + 4, dir * 18, bodyY + 2 + slam, outline, 5);
    pxLine(ctx, dir * 7, bodyY + 4, dir * 18, bodyY + 2 + slam, coatColor, 3);
    px(ctx, dir * 17, bodyY + slam, 4, 4, skin);
  } else if (pose === "regret") {
    // 低头捂额/垂臂
    pxLine(ctx, -7, bodyY + 4, -4, headY + 14, coatColor, 3);
    px(ctx, -5, headY + 13, 3, 3, skin);
    px(ctx, 8, bodyY + 3, 3, 13, coatColor);
  } else if (pose === "fistbump") {
    // 伸拳向前碰拳和解
    pxLine(ctx, dir * 7, bodyY + 5, dir * 19, bodyY + 5, outline, 5);
    pxLine(ctx, dir * 7, bodyY + 5, dir * 19, bodyY + 5, coatColor, 3);
    px(ctx, dir * 18 - (dir < 0 ? 3 : 0), bodyY + 3, 4, 4, skin);
  } else if (pose === "sit_desk") {
    const typeA = Math.round(Math.sin(t * 15) * 1.5);
    pxLine(ctx, dir * 6, bodyY + 5, dir * 15, bodyY + 11 + typeA, coatColor, 3);
    px(ctx, dir * 14, bodyY + 10 + typeA, 3, 3, skin);
  } else if (pose === "walk") {
    const sw = Math.round(Math.sin(t * 9.5) * 5);
    pxLine(ctx, -8, bodyY + 3, -9 - sw, bodyY + 14, coatColor, 3);
    pxLine(ctx, 8, bodyY + 3, 9 + sw, bodyY + 14, coatColor, 3);
  } else {
    // 酷飒双手插兜
    px(ctx, -11, bodyY + 2, 3, 12, coatColor);
    px(ctx, 8, bodyY + 2, 3, 12, coatColor);
    px(ctx, -10, bodyY + 12, 3, 3, coatShade);
    px(ctx, 7, bodyY + 12, 3, 3, coatShade);
  }

  // 4. 头部与标志性头戴耳机（若为 nod 则轻微点头）
  const nodY = pose === "nod" ? Math.round(Math.sin(t * 7.5) * 2.5) : (pose === "regret" ? 3 : 0);
  const hy = headY + nodY;
  px(ctx, -8, hy - 2, 16, 20, outline);
  px(ctx, -10, hy, 20, 17, outline);
  px(ctx, -11, hy + 3, 22, 12, outline);

  if (backView) {
    px(ctx, -9, hy, 18, 17, hairColor);
    px(ctx, -10, hy + 2, 20, 13, hairColor);
    px(ctx, -6, hy + 2, 12, 2, "#2b364d");
  } else {
    px(ctx, -8, hy + 4, 16, 13, skin);
    px(ctx, -9, hy + 6, 18, 9, skin);
    px(ctx, -8, hy - 1, 16, 6, hairColor);
    px(ctx, -10, hy + 1, 20, 6, hairColor);
    px(ctx, -10, hy + 5, 3, 7, hairColor);
    px(ctx, 7, hy + 5, 3, 7, hairColor);
    px(ctx, -5, hy + 5, 3, 3, hairColor);
    px(ctx, 1, hy + 5, 3, 3, hairColor);
    px(ctx, -5, hy + 1, 5, 2, "#354563");
    const eyeOff = facing * 2;
    if (blink || pose === "regret") {
      px(ctx, -5 + eyeOff, hy + 11, 3, 1, outline);
      px(ctx, 2 + eyeOff, hy + 11, 3, 1, outline);
    } else {
      px(ctx, -5 + eyeOff, hy + 9, 3, 4, outline);
      px(ctx, 2 + eyeOff, hy + 9, 3, 4, outline);
      px(ctx, -5 + eyeOff, hy + 9, 1, 1, "#cbd5e1");
      px(ctx, 2 + eyeOff, hy + 9, 1, 1, "#cbd5e1");
    }
    if (pose === "angry") {
      px(ctx, -2 + eyeOff, hy + 14, 4, 2, "#9f1239");
    } else if (pose === "fistbump") {
      px(ctx, -1 + eyeOff, hy + 15, 3, 1, "#8c4d3b");
    }
  }

  // 头戴式复古监听耳机（中间人标志视觉锚点）
  if (headphones) {
    px(ctx, -9, hy - 3, 18, 2, "#94a3b8");
    px(ctx, -12, hy + 6, 3, 7, "#334155");
    px(ctx, 9, hy + 6, 3, 7, "#334155");
    px(ctx, -12, hy + 8, 2, 3, "#38bdf8");
    px(ctx, 10, hy + 8, 2, 3, "#f59e0b");
  }

  ctx.restore();
}

// 简洁生动的人群像素小人（含圆润头发刘海与清晰肩腿剪影，绝不僵硬像方块机器人！）
function drawCrowdPerson(ctx, x, footY, opts) {
  const {
    dir = 1,
    color = "#263348",
    accent = "#64748b",
    pose = "walk",       // walk|nod|cheer|stand
    t = 0,
    phase = 0,
    scale = 0.85,
    sign = null,         // "check" | "cross" | null
  } = opts || {};

  ctx.save();
  ctx.translate(Math.round(x), Math.round(footY));
  ctx.scale(scale, scale);

  const stride = pose === "walk" ? Math.round(Math.sin(t * 9.5 + phase) * 5) : 0;
  const nod = pose === "nod" ? Math.round(Math.sin(t * 7.8 + phase * 0.12) * 3) : 0;
  const cheer = pose === "cheer" ? Math.round(Math.sin(t * 10 + phase) * 3) : 0;
  const outline = "#0b101b";

  px(ctx, -7, -2, 14, 3, "rgba(2,6,23,0.45)");
  // 腿部与鞋
  px(ctx, -5 - stride * 0.4, -13, 4, 11, "#111827");
  px(ctx, 1 + stride * 0.4, -13, 4, 11, "#0b1120");
  // 躯干外套与手臂
  px(ctx, -8, -29, 16, 17, outline);
  px(ctx, -7, -28, 14, 15, color);
  px(ctx, -2, -27, 4, 13, accent);
  px(ctx, -9, -26, 2, 11, color);
  px(ctx, 7, -26, 2, 11, color);
  // 圆润像素头 + 深色头发刘海 + 自然灰暖肤色
  const hy = -43 + nod;
  px(ctx, -7, hy - 1, 14, 14, outline);
  px(ctx, -6, hy + 4, 12, 8, "#b7a699");
  px(ctx, -6, hy, 12, 5, "#151c2c");
  px(ctx, -7, hy + 2, 2, 5, "#151c2c");
  px(ctx, 5, hy + 2, 2, 5, "#151c2c");
  px(ctx, -4 + dir, hy + 6, 2, 3, outline);
  px(ctx, 2 + dir, hy + 6, 2, 3, outline);

  // 举牌抗议/辩论标语牌
  if (sign) {
    const sy = -61 + cheer;
    px(ctx, dir * 7, sy + 12, 2, 24, "#94a3b8");
    px(ctx, dir * 7 - 9, sy, 20, 14, sign === "check" ? "#0369a1" : "#9f1239");
    px(ctx, dir * 7 - 8, sy + 1, 18, 12, sign === "check" ? "#0ea5e9" : "#e11d48");
    if (sign === "check") {
      pxLine(ctx, dir * 7 - 4, sy + 7, dir * 7 - 1, sy + 10, "#e2e8f0", 2);
      pxLine(ctx, dir * 7 - 1, sy + 10, dir * 7 + 5, sy + 4, "#e2e8f0", 2);
    } else {
      pxLine(ctx, dir * 7 - 4, sy + 3, dir * 7 + 4, sy + 11, "#e2e8f0", 2);
      pxLine(ctx, dir * 7 + 4, sy + 3, dir * 7 - 4, sy + 11, "#e2e8f0", 2);
    }
  }
  ctx.restore();
}

// 霓虹方向巨牌（左冷蓝 / 右炽红）
function drawNeonSign(ctx, cx, cy, label, colorMain, glowPower = 1.0) {
  ctx.save();
  ctx.globalAlpha = clamp(glowPower, 0.18, 1.0);
  px(ctx, cx - 54, cy - 18, 108, 36, "#0b1120");
  ctx.strokeStyle = colorMain;
  ctx.lineWidth = 2;
  ctx.strokeRect(Math.round(cx - 52), Math.round(cy - 16), 104, 32);
  ctx.fillStyle = colorMain;
  ctx.font = 'bold 13px "Consolas", "Microsoft YaHei UI", monospace';
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(label, cx, cy + 1);
  ctx.restore();
}

// 远景都市天际线（可调色调）
function drawCitySkyline(ctx, baseY, t, mode = "night") {
  const bldgs = [
    [0, 44, 92], [46, 36, 130], [84, 52, 76], [138, 40, 148], [180, 56, 104],
    [238, 38, 86], [278, 48, 138], [328, 44, 118], [374, 52, 92], [428, 40, 152],
    [470, 54, 110], [526, 42, 134], [570, 46, 98], [616, 28, 120],
  ];
  const bodyCol = mode === "dawn" ? "#1e293b" : "#0b1224";
  const winA = mode === "dawn" ? "rgba(253,224,71,0.45)" : "#d9a441";
  const winB = mode === "dawn" ? "rgba(56,189,248,0.35)" : "#38bdf8";
  bldgs.forEach(([bx, bw, bh], i) => {
    px(ctx, bx, baseY - bh, bw, bh, bodyCol);
    for (let wy = baseY - bh + 10; wy < baseY - 12; wy += 12) {
      for (let wx = bx + 6; wx < bx + bw - 8; wx += 10) {
        const hash = (wx * 13 + wy * 7 + i * 29) % 11;
        if (hash < 4) {
          px(ctx, wx, wy, 4, 6, hash === 0 ? winB : winA);
        }
      }
    }
  });
}

// ===========================================================================
// 统一导出渲染主入口（200.77 秒全长 8 幕原生 16:9 像素微电影）
// ===========================================================================
export function renderCustomScene(ctx, t, duration, audio, state, cam, glowAnchors, posterMode, script) {
  // 封面帧锁定 180.4s：终极「不向左也不向右」破海金青大道！
  const effT = posterMode ? 180.4 : t;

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
    if (!posterMode) {
      const cuts = [
        { at: 23.60, kind: "leak" },
        { at: 48.30, kind: "dark" },
        { at: 60.30, kind: "leak" },
        { at: 72.80, kind: "dark" },
        { at: 85.20, kind: "leak" },
        { at: 109.80, kind: "dark" },
        { at: 135.00, kind: "leak" },
        { at: 147.20, kind: "dark" },
        { at: 159.50, kind: "leak" },
        { at: 183.40, kind: "leak" },
      ];
      for (const c of cuts) {
        const d = Math.abs(effT - c.at);
        if (d < 0.25) {
          const w = 1.0 - d / 0.25;
          if (c.kind === "dark") cam.cutDark = Math.max(cam.cutDark, w * 0.65);
          else cam.lightLeak = Math.max(cam.lightLeak, w * 0.36);
        }
      }
    }
  }

  // =========================================================================
  // Act 1 (0.00 ~ 23.60s): 【0.0s 强钩子 · 霓虹分流十字路口，蓝红人潮左右狂奔，主角独居中线】
  // =========================================================================
  if (effT < 23.60) {
    const u = clamp(effT / 23.60, 0, 1);
    if (cam) {
      cam.zoom = lerp(1.00, 1.09, easeOutCubic(u));
    }

    drawGrad(ctx, 0, 224, "#060b1d", "#0e1a36", "#1d2747");
    for (let s = 0; s < 48; s++) {
      px(ctx, (s * 67 + 13) % PW, (s * 31 + 7) % 115, 1, 1, s % 3 === 0 ? "#cbd5e1" : "#64748b");
    }
    drawCitySkyline(ctx, 224, effT, "night");

    // 悬于十字路口上方的巨大蓝红霓虹分叉指示灯牌
    const pulse = 0.72 + 0.28 * Math.sin(effT * 3.0) + audio.bass * 0.22;
    px(ctx, 134, 48, 3, 176, "#1e293b");
    px(ctx, 504, 48, 3, 176, "#1e293b");
    px(ctx, 134, 58, 372, 4, "#1e293b");
    drawNeonSign(ctx, 166, 74, "← LEFT", "#38bdf8", pulse);
    drawNeonSign(ctx, 474, 74, "RIGHT →", "#f43f5e", pulse);

    // 16:9 宽银幕透视十字路口路面与中央金色实线
    px(ctx, 0, 224, PW, PH - 224, "#0a101d");
    px(ctx, 0, 224, PW, 2, "#334155");
    // 斑马线
    for (let z = 0; z < 11; z++) {
      px(ctx, 32 + z * 56, 252, 34, 6, "rgba(148,163,184,0.22)");
    }
    // 笔直通向地平线的中央分割光带
    ctx.fillStyle = "rgba(250,204,21,0.18)";
    ctx.beginPath(); ctx.moveTo(316, 224); ctx.lineTo(324, 224); ctx.lineTo(348, 310); ctx.lineTo(292, 310); ctx.closePath(); ctx.fill();
    px(ctx, 319, 224, 2, 86, "#eab308");

    // 左侧向左分流的冷蓝人潮 + 右侧向右分流的炽红人潮（高密动态！）
    for (let i = 0; i < 8; i++) {
      const lx = ((288 - ((effT * 42 + i * 44) % 310)) + 310) % 310 - 15;
      const ly = 242 + (i % 3) * 18;
      drawCrowdPerson(ctx, lx, ly, { dir: -1, color: "#1d3557", accent: "#38bdf8", pose: "walk", t: effT, phase: i * 1.4, scale: 0.72 + (i % 3) * 0.1 });

      const rx = 352 + ((effT * 42 + i * 44) % 310);
      const ry = 242 + ((i + 1) % 3) * 18;
      drawCrowdPerson(ctx, rx, ry, { dir: 1, color: "#4c1d3d", accent: "#f43f5e", pose: "walk", t: effT, phase: i * 1.7, scale: 0.72 + (i % 3) * 0.1 });
    }

    // 脚下随电吉他节奏轻柔扩散的声波光环
    const waveR = 14 + ((effT * 18) % 38);
    ctx.save();
    ctx.strokeStyle = "rgba(250,204,21,0.38)";
    ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.ellipse(320, 286, waveR * 1.8, waveR * 0.45, 0, 0, Math.PI * 2); ctx.stroke();
    ctx.restore();

    // 穿驼色风衣的主角冷静独居中线！
    drawHero(ctx, 320, 288, { facing: 0, pose: "idle", t: effT, scale: 1.24, headphones: true });

    // 克制无框电影片名（稳居中上部黄金安全区 y=70，夹在 LEFT 与 RIGHT 两块霓虹牌正中央，绝不裁顶！）
    if (effT > 1.2 && effT < 8.4) {
      const ta = smoothstep(1.2, 2.2, effT) * (1.0 - smoothstep(7.2, 8.4, effT));
      ctx.save();
      ctx.globalAlpha = ta * 0.94;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillStyle = "#f1e8d8";
      ctx.font = 'bold 22px "Microsoft YaHei UI", sans-serif';
      ctx.fillText("中 间 人", 320, 68);
      ctx.fillStyle = "#94a3b8";
      ctx.font = '10px "Consolas", "Microsoft YaHei UI", sans-serif';
      ctx.fillText("ICE PAPER", 320, 88);
      ctx.restore();
    }

    px(ctx, 0, 308, PW, PH - 308, "rgba(6,10,20,0.82)");
    glowAnchors.push({ x: 166 / PW, y: 1.0 - 74 / PH, color: [0.22, 0.74, 0.97], power: 0.24, r: 0.30, flare: 0.15 });
    glowAnchors.push({ x: 474 / PW, y: 1.0 - 74 / PH, color: [0.95, 0.25, 0.37], power: 0.24, r: 0.30, flare: 0.15 });
    return;
  }

  // =========================================================================
  // Act 2 (23.60 ~ 48.30s): 【立场天平 · 肯定蓝潮 × 否定红潮对峙，主角踩于巨型天平支点拒绝站队】
  // =========================================================================
  if (effT < 48.30) {
    const u = clamp((effT - 23.60) / 24.70, 0, 1);
    // 天平先向左倾、再向右倾、最后归零平衡！
    const tilt = u < 0.32 ? -0.14 * Math.sin((u / 0.32) * Math.PI)
      : (u < 0.68 ? 0.14 * Math.sin(((u - 0.32) / 0.36) * Math.PI) : 0.0);

    // 左蓝右红对立极化背景（柔和中间光晕，绝不画穿过主角头顶的硬竖线！）
    drawGrad(ctx, 0, 308, "#071429", "#0f294a", "#173c66", 0, 320);
    drawGrad(ctx, 0, 308, "#240914", "#471124", "#6b1931", 320, 320);
    px(ctx, 312, 0, 16, 308, "rgba(15,23,42,0.42)");

    // 两侧巨型像素「肯定 / 否定」霓虹标牌
    drawNeonSign(ctx, 118, 66, "✓  YES", "#38bdf8", 0.9);
    drawNeonSign(ctx, 522, 66, "✕  NO", "#fb7185", 0.9);

    // 地面
    px(ctx, 0, 266, PW, 44, "#0b101d");
    px(ctx, 0, 266, PW, 2, "#475569");

    // 左侧疯狂举「✓」牌欢呼人群；右侧疯狂举「✕」牌抗议人群
    for (let i = 0; i < 5; i++) {
      drawCrowdPerson(ctx, 38 + i * 44, 286, { dir: 1, color: "#1d3557", accent: "#38bdf8", pose: "cheer", t: effT, phase: i * 1.1, scale: 0.92, sign: "check" });
      drawCrowdPerson(ctx, 424 + i * 44, 286, { dir: -1, color: "#4c1d3d", accent: "#f43f5e", pose: "cheer", t: effT, phase: i * 1.3, scale: 0.92, sign: "cross" });
    }

    // 画面正中巨型像素金属天平支架与横梁
    px(ctx, 315, 198, 10, 88, "#334155");
    px(ctx, 294, 280, 52, 8, "#475569");
    ctx.save();
    ctx.translate(320, 202);
    ctx.rotate(tilt);
    px(ctx, -108, -4, 216, 8, "#64748b");
    px(ctx, -106, -2, 212, 3, "#cbd5e1");
    px(ctx, -110, 4, 24, 6, "#38bdf8");
    px(ctx, 86, 4, 24, 6, "#f43f5e");
    // 主角立在天平正中支点，随歌词左右张望、到最后摊手耸肩（「WTF baby 你向右或是左」）！
    const heroPose = u > 0.72 ? "shrug" : "idle";
    const heroFacing = u < 0.32 ? -1 : (u < 0.68 ? 1 : 0);
    drawHero(ctx, 0, -4, { facing: heroFacing, pose: heroPose, t: effT, scale: 1.20, headphones: true });
    ctx.restore();

    px(ctx, 0, 308, PW, PH - 308, "#080c18");
    glowAnchors.push({ x: 0.5, y: 0.44, color: [0.98, 0.80, 0.25], power: 0.24 + audio.bass * 0.14, r: 0.36, flare: 0.16 });
    return;
  }

  // =========================================================================
  // Act 3 (48.30 ~ 72.80s): 【夜班孤灯 × 觉醒发光蚁群 -> 破晓早高峰地铁人潮逆立】
  // =========================================================================
  if (effT < 72.80) {
    const u = clamp((effT - 48.30) / 24.50, 0, 1);

    // 前半段 (48.30~60.30s): 深夜写字楼孤灯夜班 + 地面发光觉醒小蚂蚁！
    if (u < 0.49) {
      const lu = u / 0.49;
      drawGrad(ctx, 0, 268, "#040814", "#0a1429", "#13203d");
      // 远处暗夜城市建筑与高架桥驶过的单节夜班电车
      drawCitySkyline(ctx, 250, effT, "night");
      const nightTrainX = ((effT * 85) % (PW + 220)) - 180;
      px(ctx, 0, 198, PW, 4, "#1e293b");
      px(ctx, nightTrainX, 184, 130, 14, "#1e293b");
      for (let w = 0; w < 6; w++) px(ctx, nightTrainX + 8 + w * 20, 187, 12, 6, "#eab308");

      // 主体：16:9 宏大漆黑玻璃写字楼剖面（带细密玻璃幕墙网格反光），唯独中央格暖黄孤灯彻夜未熄！
      px(ctx, 180, 42, 280, 226, "#0f192d");
      px(ctx, 180, 42, 280, 4, "#334155");
      for (let gx = 180; gx <= 460; gx += 28) px(ctx, gx, 46, 1, 222, "rgba(56,189,248,0.08)");
      for (let r = 0; r < 3; r++) {
        for (let c = 0; c < 3; c++) {
          const wx = 198 + c * 86;
          const wy = 58 + r * 66;
          const isLit = (r === 1 && c === 1);
          px(ctx, wx, wy, 72, 52, isLit ? "#2e2418" : "#070c17");
          if (!isLit) {
            ctx.strokeStyle = "rgba(51,65,85,0.45)";
            ctx.lineWidth = 1;
            ctx.strokeRect(wx, wy, 72, 52);
          } else {
            // 暖黄台灯与发光电脑屏、桌前敲键盘的夜班人 + 热咖啡袅袅白汽！
            px(ctx, wx, wy, 72, 52, "rgba(250,204,21,0.12)");
            px(ctx, wx + 8, wy + 34, 56, 4, "#785334"); // 办公桌
            px(ctx, wx + 44, wy + 20, 16, 14, "#1e293b"); // 显示器
            px(ctx, wx + 46, wy + 22, 12, 10, "#38bdf8");
            px(ctx, wx + 12, wy + 26, 7, 8, "#cbd5e1");   // 热咖啡杯
            const stOff = Math.round(Math.sin(effT * 5) * 2);
            px(ctx, wx + 14 + stOff, wy + 20, 2, 4, "rgba(226,232,240,0.45)");
            px(ctx, wx + 16 - stOff, wy + 15, 2, 4, "rgba(226,232,240,0.28)");
            drawHero(ctx, wx + 28, wy + 50, { facing: 1, pose: "sit_desk", t: effT, scale: 0.72, headphones: false, coatColor: "#475569", coatShade: "#334155" });
          }
        }
      }

      // 地面人行道 + 「假如有天蚂蚁都会进化野蛮」：一列发光青金小蚂蚁整齐昂首前进！
      px(ctx, 0, 268, PW, 42, "#090e1c");
      px(ctx, 0, 268, PW, 2, "#334155");
      const antGlow = smoothstep(0.45, 0.92, lu);
      for (let a = 0; a < 14; a++) {
        const ax = ((a * 48 + effT * (28 + antGlow * 35)) % (PW + 40)) - 20;
        const ay = 290 + (a % 2) * 5;
        const col = antGlow > 0.35 ? "#f59e0b" : "#64748b";
        px(ctx, ax, ay, 4, 3, col);
        px(ctx, ax + 5, ay - 1, 5, 4, col);
        px(ctx, ax + 11, ay - 2, 3, 3, antGlow > 0.35 ? "#fb7185" : col);
        pxLine(ctx, ax + 13, ay - 2, ax + 16, ay - 6, col, 1);
      }
      px(ctx, 0, 308, PW, PH - 308, "#080c18");
      glowAnchors.push({ x: 320 / PW, y: 1.0 - 150 / PH, color: [1.0, 0.78, 0.35], power: 0.32, r: 0.36, flare: 0.20 });
      return;
    }

    // 后半段 (60.30~72.80s): 忙忙碌碌的早晨 · 破晓地铁站台极速早高峰人流，主角孤身逆立柱旁！
    const ru = (u - 0.49) / 0.51;
    drawGrad(ctx, 0, 240, "#1c3659", "#4f6d8f", "#d69e6c");
    drawCitySkyline(ctx, 210, effT, "dawn");

    // 16:9 宽银幕高架地铁站台棚顶与呼啸驶过的发光早高峰银蓝列车！
    px(ctx, 0, 56, PW, 10, "#1e293b");
    px(ctx, 100, 66, 10, 198, "#334155");
    px(ctx, 530, 66, 10, 198, "#334155");
    const trainX = lerp(-420, PW + 120, easeOutCubic(clamp(ru * 1.15, 0, 1)));
    px(ctx, trainX, 152, 420, 82, "#cbd5e1");
    px(ctx, trainX, 198, 420, 8, "#0284c7");
    for (let w = 0; w < 10; w++) {
      px(ctx, trainX + 14 + w * 40, 164, 28, 24, "#1e293b");
      px(ctx, trainX + 16 + w * 40, 166, 24, 20, "#38bdf8");
    }

    // 站台地面与安全黄线
    px(ctx, 0, 236, PW, 74, "#1f2937");
    px(ctx, 0, 244, PW, 4, "#eab308");

    // 密密麻麻向右匆忙赶车的西装通勤人潮
    for (let c = 0; c < 11; c++) {
      const cx = ((c * 64 + effT * 68) % (PW + 60)) - 30;
      const cy = 266 + (c % 3) * 12;
      if (Math.abs(cx - 210) > 22) {
        drawCrowdPerson(ctx, cx, cy, { dir: 1, color: "#1e293b", accent: "#64748b", pose: "walk", t: effT, phase: c * 0.9, scale: 0.84 });
      }
    }
    // 唯独穿驼色风衣的主角静止站在左侧立柱旁，冷静凝望呼啸的早高峰人群
    drawHero(ctx, 210, 290, { facing: 1, pose: ru > 0.55 ? "shrug" : "idle", t: effT, scale: 1.24, headphones: true });

    px(ctx, 0, 308, PW, PH - 308, "#080c18");
    glowAnchors.push({ x: 0.75, y: 0.65, color: [1.0, 0.72, 0.42], power: 0.25, r: 0.40, flare: 0.16 });
    return;
  }

  // =========================================================================
  // Act 4 (72.80 ~ 85.20s): 【12 秒爵士电吉他呼吸间奏 · 深夜天台独弹 + 发光城市轻轨全景】
  // =========================================================================
  if (effT < 85.20) {
    const u = clamp((effT - 72.80) / 12.40, 0, 1);
    if (cam) cam.zoom = lerp(1.01, 1.08, u);

    drawGrad(ctx, 0, 250, "#050919", "#101b3d", "#29224d");
    // 漫天繁星与柔和弦月
    for (let i = 0; i < 55; i++) px(ctx, (i * 59 + 17) % PW, (i * 29 + 5) % 140, 1, 1, "#cbd5e1");
    pxCircle(ctx, 512, 68, 28, "rgba(253,224,71,0.14)");
    pxCircle(ctx, 512, 68, 17, "#e5dcc5");
    pxCircle(ctx, 520, 64, 15, "#0d1633");

    drawCitySkyline(ctx, 246, effT, "night");
    // 远方缓慢穿行的温暖星光轻轨
    const trX = lerp(PW + 60, -220, u);
    px(ctx, trX, 206, 170, 9, "#334155");
    for (let k = 0; k < 8; k++) px(ctx, trX + 8 + k * 20, 208, 12, 4, "#facc15");

    // 天台铁丝护栏与宽阔水泥台面
    px(ctx, 0, 246, PW, 64, "#0b1120");
    px(ctx, 0, 246, PW, 3, "#475569");
    for (let x = 0; x < PW; x += 28) px(ctx, x, 214, 2, 32, "rgba(100,116,139,0.5)");
    px(ctx, 0, 214, PW, 2, "#64748b");

    // 随电吉他琴弦飘散向星空的温暖像素音符光点
    for (let n = 0; n < 12; n++) {
      const nu = ((effT * 0.45 + n * 0.17) % 1.0);
      const nx = 320 + Math.sin(effT * 2.2 + n) * 42 + nu * 75;
      const ny = 248 - nu * 145;
      pxCircle(ctx, nx, ny, 3, "rgba(250,204,21,0.28)");
      px(ctx, nx - 1, ny - 1, 3, 3, n % 2 === 0 ? "#fde047" : "#38bdf8");
    }

    // 主角倚在天台边轻弹像素电吉他，沉浸在自己的 78 BPM 节奏中！
    drawHero(ctx, 304, 290, { facing: 1, pose: "guitar", t: effT, scale: 1.26, headphones: true });

    px(ctx, 0, 308, PW, PH - 308, "#080c18");
    glowAnchors.push({ x: 304 / PW, y: 1.0 - 220 / PH, color: [1.0, 0.76, 0.36], power: 0.28 + audio.rms * 0.15, r: 0.40, flare: 0.18 });
    return;
  }

  // =========================================================================
  // Act 5 (85.20 ~ 109.80s): 【16:9 三联斜切记忆胶片窗 · 发脾气 / 雨夜自省 / 清晨碰拳和解】
  // =========================================================================
  if (effT < 109.80) {
    const u = clamp((effT - 85.20) / 24.60, 0, 1);
    const p2 = easeOutCubic(smoothstep(0.24, 0.42, u));
    const p3 = easeOutCubic(smoothstep(0.50, 0.68, u));

    px(ctx, 0, 0, PW, PH, "#070b17");

    // --- 左斜幅：昔日暖黄深夜酒馆 · 不留情面拍桌发脾气 ---
    ctx.save();
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(246, 0); ctx.lineTo(192, 310); ctx.lineTo(0, 310); ctx.closePath();
    ctx.clip();
    drawGrad(ctx, 0, 310, "#2b1318", "#571f27", "#7c2d2d", 0, 250);
    px(ctx, 0, 256, 250, 56, "#170e14");
    // 酒馆圆桌与暖吊灯
    px(ctx, 108, 0, 2, 74, "#64748b");
    px(ctx, 96, 74, 26, 8, "#d97706");
    px(ctx, 94, 240, 44, 6, "#785334");
    px(ctx, 114, 246, 4, 24, "#573b24");
    drawHero(ctx, 78, 274, { facing: 1, pose: "angry", t: effT, scale: 1.14, headphones: false });
    drawCrowdPerson(ctx, 152, 274, { dir: -1, color: "#334155", accent: "#94a3b8", pose: "stand", t: effT, scale: 1.05 });
    // 怒气火花像素
    for (let k = 0; k < 5; k++) {
      px(ctx, 106 + Math.sin(effT * 12 + k) * 14, 214 - k * 9, 3, 3, "#fb7185");
    }
    ctx.restore();

    // --- 中斜幅：冷蓝暴雨巷口 · 独自低头懊悔自省 ---
    if (p2 > 0.01) {
      ctx.save();
      ctx.translate(0, lerp(160, 0, p2));
      ctx.beginPath(); ctx.moveTo(254, 0); ctx.lineTo(462, 0); ctx.lineTo(408, 310); ctx.lineTo(200, 310); ctx.closePath();
      ctx.clip();
      drawGrad(ctx, 0, 310, "#050d21", "#0e2245", "#19335c", 195, 270);
      px(ctx, 195, 256, 270, 56, "#09101f");
      px(ctx, 376, 102, 4, 156, "#334155");
      pxCircle(ctx, 368, 106, 5, "#bae6fd");
      for (let r = 0; r < 42; r++) {
        const rx = 200 + (r * 23) % 260;
        const ry = (r * 39 + effT * 260) % 300;
        pxLine(ctx, rx, ry, rx - 3, ry + 11, "rgba(125,211,252,0.45)", 1);
      }
      drawHero(ctx, 314, 276, { facing: 1, pose: "regret", t: effT, scale: 1.16, headphones: true });
      ctx.restore();
    }

    // --- 右斜幅：清晨天台 · 主动伸拳与老友碰拳和解 ---
    if (p3 > 0.01) {
      ctx.save();
      ctx.translate(0, lerp(-160, 0, p3));
      ctx.beginPath(); ctx.moveTo(470, 0); ctx.lineTo(PW, 0); ctx.lineTo(PW, 310); ctx.lineTo(416, 310); ctx.closePath();
      ctx.clip();
      drawGrad(ctx, 0, 310, "#1a3c63", "#4e80a8", "#e0ab7b", 412, 230);
      pxCircle(ctx, 594, 72, 16, "#f5cb5c");
      px(ctx, 412, 256, 230, 56, "#1f2937");
      const bump = smoothstep(0.68, 0.85, u);
      drawHero(ctx, lerp(472, 502, bump), 276, { facing: 1, pose: "fistbump", t: effT, scale: 1.14, headphones: true });
      drawHero(ctx, lerp(586, 550, bump), 276, { facing: -1, pose: "fistbump", t: effT, scale: 1.14, headphones: false, coatColor: "#3b5978", coatShade: "#273d54", scarfColor: "#fb7185" });
      if (bump > 0.7) {
        pxCircle(ctx, 526, 240, 4 + Math.round(Math.sin(effT * 10) * 2), "#fde047");
      }
      ctx.restore();
    }

    pxLine(ctx, 250, 0, 196, 310, "#e2e8f0", 3);
    pxLine(ctx, 466, 0, 412, 310, "#e2e8f0", 3);
    px(ctx, 0, 308, PW, PH - 308, "#080c18");
    px(ctx, 0, 308, PW, 2, "rgba(226,232,240,0.4)");
    glowAnchors.push({ x: 0.5, y: 0.5, color: [0.98, 0.65, 0.42], power: 0.24, r: 0.42, flare: 0.14 });
    return;
  }

  // =========================================================================
  // Act 6 (109.80 ~ 134.90s): 【空手行者 · 长镜头穿越金碧奢华霓虹橱窗，134s 骤停熄灯蓄力！】
  // =========================================================================
  if (effT < 134.90) {
    const u = clamp((effT - 109.80) / 25.10, 0, 1);
    const blackout = smoothstep(0.955, 0.985, u); // 134.0s 全鼓骤停 1 秒，霓虹瞬间熄灭蓄力大副歌！

    drawGrad(ctx, 0, 260, "#08091a", "#141430", "#24193a");

    // 横移滚动的繁华奢华霓虹商业橱窗（金光闪闪却与主角格格不入）
    const scroll = (effT - 109.80) * 46;
    const shopW = 156;
    for (let i = -1; i < 6; i++) {
      const sx = Math.round(i * shopW - (scroll % shopW));
      px(ctx, sx + 4, 62, shopW - 8, 196, "#13172b");
      // 奢华亮灯玻璃大橱窗
      if (blackout < 0.5) {
        const winCol = i % 2 === 0 ? "rgba(250,204,21,0.18)" : "rgba(244,114,182,0.16)";
        px(ctx, sx + 14, 96, shopW - 28, 134, winCol);
        ctx.strokeStyle = i % 2 === 0 ? "#d9a441" : "#db2777";
        ctx.lineWidth = 2;
        ctx.strokeRect(sx + 14, 96, shopW - 28, 134);
        // 橱窗内奖杯/皇冠/香槟派对符号
        px(ctx, sx + 66, 178, 24, 34, "#475569");
        px(ctx, sx + 72, 152, 12, 22, "#facc15");
        px(ctx, sx + 66, 154, 24, 6, "#facc15");
        // 顶部霓虹招牌
        px(ctx, sx + 22, 68, shopW - 44, 18, "#090d1a");
        px(ctx, sx + 28, 74, shopW - 56, 6, i % 2 === 0 ? "#facc15" : "#f472b6");
      } else {
        px(ctx, sx + 14, 96, shopW - 28, 134, "#090d18");
      }
    }

    // 宽阔湿润步行街石板地与暖金反光
    px(ctx, 0, 258, PW, 52, "#0c101d");
    px(ctx, 0, 258, PW, 2, "#334155");
    if (blackout < 0.5) {
      for (let r = 0; r < 10; r++) {
        px(ctx, (r * 73 + 20) % (PW - 40), 274 + (r % 2) * 12, 34, 3, r % 2 === 0 ? "rgba(250,204,21,0.22)" : "rgba(244,114,182,0.20)");
      }
    }

    // 主角一路走过繁华橱窗，唱到「空空两手 / 也许是我不将就」时摊开空手坦然前行！
    const heroPose = (u > 0.25 && u < 0.52) || (u > 0.72 && u < 0.94) ? "empty_hands" : "walk";
    drawHero(ctx, 256, 290, { facing: 1, pose: blackout > 0.5 ? "idle" : heroPose, t: effT, scale: 1.26, headphones: true });

    // 134s 骤停熄灯瞬间：正前方骤然拉出一道微光星门蓄力！
    if (blackout > 0.05) {
      ctx.fillStyle = `rgba(3,6,16,${blackout * 0.65})`;
      ctx.fillRect(0, 0, PW, 308);
      px(ctx, 318, 0, 4, 308, `rgba(254,240,138,${blackout * 0.85})`);
    }

    px(ctx, 0, 308, PW, PH - 308, "#080c18");
    glowAnchors.push({ x: 0.5, y: 0.5, color: [1.0, 0.78, 0.35], power: blackout > 0.5 ? 0.38 : 0.24, r: 0.42, flare: 0.16 });
    return;
  }

  // =========================================================================
  // Act 7A (135.00 ~ 147.20s): 【副歌第一爆 · 机械点头人海矩阵中，唯独主角沐浴金光昂首逆行！】
  // =========================================================================
  if (effT < 147.20) {
    const u = clamp((effT - 135.00) / 12.20, 0, 1);
    if (cam) {
      cam.zoom = lerp(1.03, 1.10, u);
    }

    drawGrad(ctx, 0, 308, "#070b18", "#11182c", "#1a2238");

    // 从高空斜射而下的金色舞台追光柱（牢牢锁定唯一清醒的逆行者！）
    const heroX = lerp(240, 412, u);
    ctx.save();
    ctx.fillStyle = "rgba(250, 204, 21, 0.14)";
    ctx.beginPath();
    ctx.moveTo(heroX - 24, 0); ctx.lineTo(heroX + 24, 0);
    ctx.lineTo(heroX + 76, 308); ctx.lineTo(heroX - 76, 308);
    ctx.closePath(); ctx.fill();
    ctx.restore();

    // 后排两列密密麻麻整齐机械点头的灰度人群（「超过一半的只会点着头」）！
    for (let row = 0; row < 2; row++) {
      const ry = 198 + row * 40;
      for (let col = 0; col < 13; col++) {
        const cx = 24 + col * 50 + (row * 22);
        drawCrowdPerson(ctx, cx, ry, {
          dir: -1, color: "#1e293b", accent: "#475569", pose: "nod", t: effT, phase: col * 0.2, scale: 0.78 + row * 0.08,
        });
      }
    }

    // 地面
    px(ctx, 0, 252, PW, 58, "#0c1222");
    px(ctx, 0, 252, PW, 2, "#334155");

    // 主角在逆光广场前沿大步向右逆行，每一步脚下激起金色圆环涟漪！
    const stepR = 10 + ((effT * 28) % 34);
    ctx.strokeStyle = "rgba(250,204,21,0.55)";
    ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.ellipse(heroX, 290, stepR * 1.5, stepR * 0.4, 0, 0, Math.PI * 2); ctx.stroke();

    drawHero(ctx, heroX, 292, { facing: 1, pose: "walk", t: effT, scale: 1.28, headphones: true });

    // 前排零星低头点头人影增加景深对比
    [68, 572].forEach((fx, idx) => {
      drawCrowdPerson(ctx, fx, 302, { dir: -1, color: "#0f172a", accent: "#334155", pose: "nod", t: effT, phase: idx, scale: 1.05 });
    });

    px(ctx, 0, 308, PW, PH - 308, "#080c18");
    glowAnchors.push({ x: heroX / PW, y: 0.55, color: [1.0, 0.80, 0.30], power: 0.34 + audio.bass * 0.16, r: 0.36, flare: 0.22 });
    return;
  }

  // =========================================================================
  // Act 7B (147.20 ~ 159.50s): 【副歌第二爆 · 王家卫雨夜落地窗剪影，指尖火星化作星云频谱！】
  // =========================================================================
  if (effT < 159.50) {
    const u = clamp((effT - 147.20) / 12.30, 0, 1);
    if (cam) cam.zoom = lerp(1.02, 1.08, u);

    // 16:9 落地玻璃窗外的深青红霓虹雨夜城市
    drawGrad(ctx, 0, 308, "#060d1c", "#0f2438", "#2b1630");
    drawCitySkyline(ctx, 266, effT, "night");

    // 窗外实时音频霓虹城市声波天际线
    for (let i = 0; i < 42; i++) {
      const bx = 24 + i * 14;
      const bh = 8 + Math.round((0.3 + 0.7 * Math.abs(Math.sin(effT * 4.5 + i * 0.5))) * (18 + audio.bass * 46));
      px(ctx, bx, 266 - bh, 8, bh, i % 2 === 0 ? "rgba(56,189,248,0.28)" : "rgba(244,63,94,0.24)");
    }

    // 玻璃窗斜雨丝
    ctx.save(); ctx.globalAlpha = 0.42;
    for (let r = 0; r < 68; r++) {
      const rx = (r * 37) % PW;
      const ry = (r * 53 + effT * 240) % 306;
      pxLine(ctx, rx, ry, rx - 3, ry + 12, "#7dd3fc", 1);
    }
    ctx.restore();

    // 电影感深色落地窗棂框（三分构图：主角倚靠左侧窗框，右侧留出大片霓虹雨夜与上升烟雾星云！）
    px(ctx, 0, 0, 152, 308, "#080c16");
    px(ctx, 152, 0, 8, 308, "#1e293b");
    px(ctx, 152, 232, PW - 152, 10, "#1e293b");
    px(ctx, 152, 242, PW - 152, 68, "#0a0f1c");

    // 倚在窗台的主角（全身清晰呈现）+ 指尖一点随鼓点明灭的炽红微光与化作星云的青白烟雾！
    drawHero(ctx, 212, 294, { facing: 1, pose: "idle", t: effT, scale: 1.32, headphones: true });
    const emberX = 232;
    const emberY = 250;
    const emberGlow = 2 + Math.round(audio.bass * 3);
    pxCircle(ctx, emberX, emberY, emberGlow + 2, "rgba(249,115,22,0.38)");
    px(ctx, emberX - 1, emberY - 1, 3, 3, "#fb923c");

    // 袅袅飘向右侧霓虹夜空的像素青烟星云（随音频舒展翻涌）
    for (let s = 0; s < 26; s++) {
      const su = ((effT * 0.28 + s * 0.04) % 1.0);
      const sx = emberX + su * 240 + Math.sin(effT * 2.5 + s * 0.7) * (10 + su * 26);
      const sy = emberY - su * 175 - Math.cos(effT * 1.8 + s) * 8;
      const sr = 2 + Math.round(su * 7);
      pxCircle(ctx, sx, sy, sr, `rgba(186,230,253,${((1.0 - su) * 0.22).toFixed(2)})`);
      if (s % 4 === 0 && su > 0.35) px(ctx, sx, sy, 2, 2, "#fde047");
    }

    px(ctx, 0, 308, PW, PH - 308, "#080c18");
    glowAnchors.push({ x: emberX / PW, y: 1.0 - emberY / PH, color: [1.0, 0.45, 0.18], power: 0.30 + audio.bass * 0.18, r: 0.32, flare: 0.20 });
    return;
  }

  // =========================================================================
  // Act 7C (159.50 ~ 183.40s): 【年度封神终极高潮 · 深海独舟 -> 劈开海面的「不向左也不向右」中央光道！】
  // =========================================================================
  if (effT < 183.40) {
    const u = clamp((effT - 159.50) / 23.90, 0, 1);
    // 前半 (159.5~177.2s, u < 0.74)：深海独行与远方风化纪念碑；
    // 终极金句 (177.2~183.4s, u >= 0.74)：「所以我不向左也不向右」——海面劈开笔直金青大道，左右霓虹路牌褪色熄灭！(封神封面帧 180.4s!)
    const pathReveal = easeOutCubic(smoothstep(0.68, 0.86, u));

    if (cam) {
      cam.zoom = lerp(1.01, 1.11, pathReveal);
    }

    // 壮阔 16:9 破晓星海天空（随高潮推进从深蓝星夜绽放出金色地平线晨光！）
    drawGrad(
      ctx, 0, 178,
      lerpHex("#050a1e", "#0b1936", pathReveal),
      lerpHex("#11244f", "#1e3a5f", pathReveal),
      lerpHex("#233b6e", "#d4884c", pathReveal)
    );
    // 璀璨星空
    for (let i = 0; i < 58; i++) {
      px(ctx, (i * 61 + 19) % PW, (i * 29 + 11) % 125, i % 5 === 0 ? 2 : 1, 1, "#e2e8f0");
    }

    // 远方海平线正中央升起的破晓暖阳与十字星芒
    const sunR = 18 + Math.round(pathReveal * 16);
    pxCircle(ctx, 320, 178, sunR + 18, `rgba(250,204,21,${(0.10 + pathReveal * 0.16).toFixed(2)})`);
    pxCircle(ctx, 320, 178, sunR, lerpHex("#7dd3fc", "#f5cb5c", pathReveal));

    // 远景左右两端海面上矗立的「正在风化褪色的旧纪念碑」与「渐渐熄灭的 LEFT / RIGHT 巨型路牌」
    const monumentAlpha = clamp(1.0 - smoothstep(0.45, 0.85, u) * 0.65, 0.25, 1.0);
    ctx.save();
    ctx.globalAlpha = monumentAlpha;
    // 左碑 + 熄灭中的 LEFT 牌
    px(ctx, 84, 108, 22, 70, "#1e293b");
    px(ctx, 76, 168, 38, 10, "#334155");
    // 风化飘散的金色石粒（「谁在渴望自己永垂不朽 / 现在是新的以后也会旧」）
    for (let d = 0; d < 12; d++) {
      const dx = 95 + ((effT * 22 + d * 19) % 70);
      const dy = 112 + (d * 11) % 52 - Math.sin(effT * 2 + d) * 6;
      px(ctx, dx, dy, 2, 2, "#d9a441");
    }
    // 右碑
    px(ctx, 534, 114, 22, 64, "#1e293b");
    px(ctx, 526, 168, 38, 10, "#334155");
    ctx.restore();

    // 左右霓虹路牌保持清晰隐喻对比（保留 0.62 清晰度，封面一眼读懂「不向左也不向右」！）
    const signFade = 1.0 - pathReveal * 0.36;
    drawNeonSign(ctx, 108, 76, "← LEFT", "#38bdf8", signFade);
    drawNeonSign(ctx, 532, 76, "RIGHT →", "#f43f5e", signFade);

    // 展翅掠过晨曦海天线的白鸥剪影
    for (let g = 0; g < 4; g++) {
      const gx = 190 + g * 88 + Math.sin(effT * 1.5 + g) * 10;
      const gy = 98 + (g % 2) * 24;
      const fw = Math.round(Math.sin(effT * 8 + g) * 2.5);
      pxLine(ctx, gx - 5, gy + fw, gx, gy, "#cbd5e1", 1);
      pxLine(ctx, gx, gy, gx + 5, gy + fw, "#cbd5e1", 1);
    }

    // 16:9 辽阔深蓝海面与层层像素浪纹 + 暖阳海面波光粼粼
    drawGrad(ctx, 178, 308, "#0b2042", "#081630", "#050d1e");
    for (let w = 0; w < 22; w++) {
      const wy = 186 + w * 6;
      const wx = ((w * 79 + effT * (w % 2 === 0 ? 18 : -14)) % PW + PW) % PW;
      px(ctx, wx, wy, 28 + (w % 3) * 14, 2, w < 8 ? "rgba(253,224,71,0.22)" : "rgba(125,211,252,0.24)");
    }

    // 核心封神奇观：海面正中央劈开一条笔直通向破晓朝阳的金青光之大道！
    if (pathReveal > 0.02) {
      const topW = 14 * pathReveal;
      const botW = 128 * pathReveal;
      ctx.save();
      ctx.fillStyle = "rgba(14, 27, 52, 0.85)";
      ctx.beginPath();
      ctx.moveTo(320 - topW, 178); ctx.lineTo(320 + topW, 178);
      ctx.lineTo(320 + botW, 308); ctx.lineTo(320 - botW, 308);
      ctx.closePath(); ctx.fill();

      // 大道两侧炽亮金青边界光浪
      pxLine(ctx, 320 - topW, 178, 320 - botW, 308, "#38bdf8", 3);
      pxLine(ctx, 320 + topW, 178, 320 + botW, 308, "#f59e0b", 3);

      // 路面中央流动的金辉光带
      for (let st = 0; st < 10; st++) {
        const su = ((st * 0.1 + effT * 0.45) % 1.0);
        const sy = lerp(182, 304, su * su);
        const sw = lerp(4, 34, su * su);
        px(ctx, 320 - sw / 2, sy, sw, 2, "#fde047");
      }
      ctx.restore();
    }

    // 主角表演：前半乘一叶像素小舟破浪前行；后半踏上正中光之大道、驼色风衣迎风大步向画心正前方远行！
    if (pathReveal < 0.35) {
      const boatX = lerp(176, 320, smoothstep(0.0, 0.68, u));
      const bob = Math.round(Math.sin(effT * 3.5) * 3);
      // 像素孤舟
      px(ctx, boatX - 28, 256 + bob, 56, 7, "#785334");
      px(ctx, boatX - 22, 263 + bob, 44, 5, "#573b24");
      px(ctx, boatX - 36, 268 + bob, 72, 2, "rgba(186,230,253,0.45)");
      drawHero(ctx, boatX, 258 + bob, { facing: 1, pose: "idle", t: effT, scale: 1.18, headphones: true });
    } else {
      // 封神终极背影：大步正中向前，绝不向左、绝不向右！
      const walkU = clamp((effT - 177.2) / 6.2, 0, 1);
      const hy = lerp(296, 276, walkU);
      const sc = lerp(1.36, 1.16, walkU);
      // 脚下炸开的金青光纹
      px(ctx, 320 - 24, hy - 2, 48, 3, "rgba(250,204,21,0.55)");
      drawHero(ctx, 320, hy, { facing: 0, backView: true, pose: "walk", t: effT, scale: sc, headphones: true });
    }

    px(ctx, 0, 308, PW, PH - 308, "rgba(6,10,20,0.82)");
    glowAnchors.push({ x: 0.5, y: 1.0 - 178 / PH, color: [1.0, 0.78, 0.36], power: 0.34 + 0.16 * pathReveal + 0.12 * audio.bass, r: 0.48, flare: 0.26 });
    return;
  }

  // =========================================================================
  // Act 8 (183.40 ~ 200.77s): 【纯净电吉他尾奏 · 破晓海天光道，独行背影渐远，温柔电影谢幕】
  // =========================================================================
  const u = clamp((effT - 183.40) / 17.37, 0, 1);
  if (cam) {
    cam.zoom = lerp(1.11, 1.00, easeOutCubic(u));
  }

  drawGrad(ctx, 0, 178, "#0b1936", "#23426b", "#df9a5e");
  for (let i = 0; i < 36; i++) px(ctx, (i * 61 + 19) % PW, (i * 29 + 11) % 95, 1, 1, "rgba(226,232,240,0.55)");
  pxCircle(ctx, 320, 178, 52, "rgba(250,204,21,0.22)");
  pxCircle(ctx, 320, 178, 32, "#f5cb5c");

  // 宁静温柔的晨光海面与中央光道
  drawGrad(ctx, 178, 308, "#162d52", "#0c1c38", "#071024");
  ctx.fillStyle = "rgba(15, 29, 54, 0.78)";
  ctx.beginPath();
  ctx.moveTo(306, 178); ctx.lineTo(334, 178);
  ctx.lineTo(448, 308); ctx.lineTo(192, 308);
  ctx.closePath(); ctx.fill();
  pxLine(ctx, 306, 178, 192, 308, "rgba(56,189,248,0.65)", 2);
  pxLine(ctx, 334, 178, 448, 308, "rgba(245,158,11,0.65)", 2);

  // 随吉他扫弦缓缓飘升的暖金微粒
  for (let p = 0; p < 16; p++) {
    const px0 = 210 + p * 14 + Math.sin(effT * 1.6 + p) * 12;
    const py0 = 288 - ((effT * 18 + p * 23) % 210);
    px(ctx, px0, py0, 2, 2, p % 2 === 0 ? "#fde047" : "#bae6fd");
  }

  // 主角背影沿着正中央大道一步步走向地平线朝阳，越来越远、从容笃定
  const hy = lerp(276, 212, easeOutCubic(u));
  const sc = lerp(1.16, 0.56, easeOutCubic(u));
  drawHero(ctx, 320, hy, { facing: 0, backView: true, pose: "walk", t: effT, scale: sc, headphones: true });

  // 195.5s ~ 200.77s 随最后吉他余音温柔电影渐暗收束（保留一丝深蓝海夜余韵，不落死黑）
  const fadeOut = smoothstep(0.72, 0.98, u);
  if (fadeOut > 0.01) {
    ctx.fillStyle = `rgba(6,10,20,${(fadeOut * 0.84).toFixed(3)})`;
    ctx.fillRect(0, 0, PW, PH);
  }
  px(ctx, 0, 308, PW, PH - 308, "#050811");
  glowAnchors.push({ x: 0.5, y: 1.0 - 178 / PH, color: [1.0, 0.76, 0.40], power: 0.32 * (1.0 - fadeOut), r: 0.48, flare: 0.22 });
}
