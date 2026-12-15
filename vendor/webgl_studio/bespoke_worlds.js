/**
 * Douyin Autopilot Studio v7.0 — 「一歌一世界」五大独立空间透视像素电影剧场库 (bespoke_worlds.js)
 *
 * 彻底打破单一「地平线双人 + 湖面倒影 + 烟花重逢」流水线模具，为不同曲风与歌词提供
 * 空间透视、画面构图、专属道具与情感结局完全迥异的 360×640 高精像素世界：
 *
 * 1. subway_empty_seat         : 都市深夜地铁车厢内景透视（车窗流光 / 摇晃吊环 / 车门离别 / 空座位 / 玻璃记忆淡影）
 * 2. seaside_highway_ride      : 海岸公路低机位斜向卷轴（62% 阔天积云 / 骑行追风 / 冲破雨云 / 破晓海鸥光翼）
 * 3. classroom_summer_window   : 午后教室 45° 斜阳窗景特写（波浪白纱窗帘 / 随身听素描本 / 纸飞机起飞 / 积雨云晚霞）
 * 4. rooftop_city_dawn         : 深夜天台高机位俯瞰剪影（菱形铁丝网 / 千窗摩天楼 / 车流光河 / 流星与鱼肚白黎明）
 * 5. midnight_convenience_rain : 零点街角便利店与斑马线雨巷（左暖右冷橱窗 / 避雨眨眼橘猫 / 红绿灯错身 / 沥青雨影）
 */

const PW = 360;
const PH = 640;

const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
const lerp = (a, b, t) => a + (b - a) * t;
const smoothstep = (a, b, x) => {
  const t = clamp((x - a) / Math.max(1e-6, b - a), 0, 1);
  return t * t * (3 - 2 * t);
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
  if (ctx.__WIDE_MODE__) {
    const minX = ctx.__WIDE_MIN_X__;
    const maxX = ctx.__WIDE_MAX_X__;
    if (x <= 2 && w >= 354) {
      ctx.fillRect(Math.round(minX), Math.round(y), Math.round(maxX - minX), Math.round(h));
      return;
    }
    if (x <= 2 && w >= 90 && w < 354) {
      ctx.fillRect(Math.round(minX), Math.round(y), Math.round(x + w - minX), Math.round(h));
      return;
    }
    if (x >= 100 && x + w >= 356 && w >= 90) {
      ctx.fillRect(Math.round(x), Math.round(y), Math.round(maxX - x), Math.round(h));
      return;
    }
  }
  ctx.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
}

function pxCircle(ctx, cx, cy, r, color) {
  ctx.fillStyle = color;
  const x0 = Math.round(cx);
  const y0 = Math.round(cy);
  const ri = Math.round(r);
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

function drawSkyGrad(ctx, y0, y1, topHex, midHex, botHex) {
  const total = Math.max(1, y1 - y0);
  const step = 3;
  for (let y = y0; y < y1; y += step) {
    const f = (y - y0) / total;
    const col = f < 0.5 ? lerpHex(topHex, midHex, f * 2.0) : lerpHex(midHex, botHex, (f - 0.5) * 2.0);
    px(ctx, 0, y, PW, step + 1, col);
  }
}

// 通用高精现代都市小人（坐姿 / 站姿 / 撑伞 / 倚栏 / 骑车复用工具）
function drawSeatedPerson(ctx, cx, seatY, opts) {
  const {
    coat = "#1e293b",
    coatHi = "#334155",
    scarf = "#fb7185",
    hair = "#0f172a",
    skin = "#fde2cc",
    longHair = false,
    tiltHead = 0,
    alpha = 1.0,
    bag = false,
  } = opts || {};

  ctx.save();
  ctx.globalAlpha = clamp(alpha, 0, 1);
  // 双腿与鞋（垂在座椅前沿）
  px(ctx, cx - 7, seatY + 2, 5, 19, "#0f172a");
  px(ctx, cx + 2, seatY + 2, 5, 19, "#111827");
  px(ctx, cx - 8, seatY + 20, 7, 4, "#334155");
  px(ctx, cx + 2, seatY + 20, 7, 4, "#334155");
  // 大衣上身
  px(ctx, cx - 10, seatY - 22, 20, 25, coat);
  px(ctx, cx - 9, seatY - 20, 4, 21, coatHi);
  px(ctx, cx + 6, seatY - 20, 3, 21, "#0b1120");
  // 围巾
  px(ctx, cx - 9, seatY - 25, 18, 5, scarf);
  px(ctx, cx + 4, seatY - 21, 4, 9, scarf);
  // 膝上背包或手部
  if (bag) {
    px(ctx, cx - 8, seatY - 9, 16, 11, "#78350f");
    px(ctx, cx - 6, seatY - 7, 12, 3, "#b45309");
  } else {
    px(ctx, cx - 5, seatY - 4, 4, 3, skin);
    px(ctx, cx + 1, seatY - 4, 4, 3, skin);
  }
  // 头部与发丝
  const hx = cx + Math.round(tiltHead);
  const hy = seatY - 40;
  if (longHair) {
    px(ctx, hx - 9, hy + 2, 18, 19, hair);
  }
  px(ctx, hx - 7, hy + 2, 14, 13, skin);
  px(ctx, hx - 8, hy - 1, 16, 6, hair);
  px(ctx, hx - 8, hy + 3, 3, 7, hair);
  px(ctx, hx + 6, hy + 3, 3, 7, hair);
  // 细腻双眼（偶发微低眉）
  px(ctx, hx - 4, hy + 8, 2, 2, "#1e1b4b");
  px(ctx, hx + 2, hy + 8, 2, 2, "#1e1b4b");
  ctx.restore();
}

function drawStandingModernPerson(ctx, cx, footY, opts) {
  const {
    coat = "#1e293b",
    scarf = "#38bdf8",
    hair = "#0f172a",
    skin = "#fde2cc",
    longHair = false,
    walkPhase = 0,
    umbrella = "",
    bag = false,
    facing = 1,
    alpha = 1.0,
    wind = 0,
  } = opts || {};

  ctx.save();
  ctx.globalAlpha = clamp(alpha, 0, 1);
  const stepL = Math.round(Math.sin(walkPhase) * 4);
  const stepR = -stepL;
  // 腿部
  px(ctx, cx - 5 + stepL, footY - 17, 4, 17, "#0f172a");
  px(ctx, cx + 1 + stepR, footY - 17, 4, 17, "#111827");
  // 大衣
  px(ctx, cx - 9, footY - 41, 18, 25, coat);
  px(ctx, cx - 7, footY - 40, 4, 22, "rgba(255,255,255,0.09)");
  // 围巾随风轻摆
  px(ctx, cx - 8, footY - 44, 16, 4, scarf);
  px(ctx, cx - 8 - Math.round(wind * 4), footY - 41, 4, 8, scarf);
  if (bag) {
    px(ctx, cx + facing * 8, footY - 26, 7, 11, "#92400e");
    px(ctx, cx + facing * 9, footY - 29, 5, 3, "#b45309");
  }
  // 头部
  const hy = footY - 58;
  if (longHair) {
    px(ctx, cx - 8 - Math.round(wind * 3), hy + 3, 16, 18, hair);
  }
  px(ctx, cx - 6, hy + 2, 12, 12, skin);
  px(ctx, cx - 7, hy - 1, 14, 6, hair);
  px(ctx, cx + (facing >= 0 ? 1 : -4), hy + 7, 2, 2, "#0f172a");
  px(ctx, cx + (facing >= 0 ? 4 : -1), hy + 7, 2, 2, "#0f172a");

  // 透明伞或深色雨伞
  if (umbrella) {
    const ux = cx + facing * 4;
    const uy = hy - 15;
    px(ctx, ux, uy, 1, 30, "#cbd5e1");
    for (let dx = -22; dx <= 22; dx++) {
      const arch = Math.round((dx * dx) / 48);
      px(ctx, ux + dx, uy + arch, 1, 8 - Math.floor(arch * 0.4), umbrella);
    }
    px(ctx, ux - 22, uy + 10, 45, 1, "rgba(255,255,255,0.45)");
  }
  ctx.restore();
}

// ===========================================================================
// 世界 1：subway_empty_seat（都市深夜地铁车厢内景透视 · 错身退场 / 空座位记忆）
// ===========================================================================
function renderSubwayEmptySeat(ctx, t, duration, audio, state, cam, glowAnchors, posterMode, script) {
  const prog = posterMode ? 0.68 : clamp(t / Math.max(1, duration), 0, 1);
  const phases = (script && script.phases) || {};
  const climaxStart = clamp(Number(phases.climax_start || 0.36), 0.22, 0.50);
  const outroStart = clamp(Number(phases.outro_start || 0.84), 0.72, 0.92);
  const arc = (script && script.narrativeArc) || "bittersweet_departure";

  // 列车动态阶段：
  // 0 .. climaxStart-0.06  : 并肩行驶于深夜隧道
  // climaxStart-0.06 .. +0.16 : 进站停靠、车门打开、一人离开走上站台、车门合拢
  // climaxStart+0.16 .. outroStart : 独自坐在空座位旁、隧道飞驰、车窗浮现半透明旧影
  // outroStart .. 1.0      : 驶出高架迎向黎明晨光
  const stopIn = smoothstep(climaxStart - 0.08, climaxStart - 0.01, prog);
  const stopOut = smoothstep(climaxStart + 0.13, climaxStart + 0.20, prog);
  const isAtStation = stopIn * (1.0 - stopOut);
  const doorOpen = smoothstep(climaxStart - 0.01, climaxStart + 0.03, prog) * (1.0 - smoothstep(climaxStart + 0.09, climaxStart + 0.13, prog));
  const afterLeave = smoothstep(climaxStart + 0.04, climaxStart + 0.12, prog);
  const dawnMix = smoothstep(outroStart - 0.04, 0.99, prog);
  const speed = lerp(1.0, 0.0, isAtStation) * (0.85 + 0.25 * audio.rms);

  // 1. 车窗外世界（先绘在最底层，再由车厢金属墙挖出三扇大车窗与中央双开门！）
  const winTop = 122;
  const winBot = 352;
  if (dawnMix > 0.02) {
    drawSkyGrad(ctx, winTop, winBot,
      lerpHex("#060918", "#1e3a5f", dawnMix),
      lerpHex("#0d152c", "#f59e0b", dawnMix * 0.78),
      lerpHex("#17203a", "#fde68a", dawnMix * 0.88)
    );
    // 黎明高架桥外的远山与建筑轮廓
    const cityShift = (t * 48 * speed) % 180;
    for (let i = -1; i < 6; i++) {
      const bx = i * 86 - cityShift;
      const bh = 48 + ((i * 37) & 63);
      px(ctx, bx, winBot - bh, 52, bh, lerpHex("#0b1224", "#33294a", dawnMix));
      px(ctx, bx + 56, winBot - bh * 0.65, 24, bh * 0.65, lerpHex("#090f1f", "#453052", dawnMix));
    }
  } else {
    px(ctx, 0, winTop, PW, winBot - winTop, "#050712");
  }

  // 隧道高速流动霓虹灯带 / 电缆（非停站且未完全黎明时）
  if (isAtStation < 0.88 && dawnMix < 0.85) {
    const tunAlpha = (1.0 - isAtStation) * (1.0 - dawnMix * 0.85);
    ctx.save();
    ctx.globalAlpha = tunAlpha;
    // 隧道管壁横条纹
    for (let y = winTop + 14; y < winBot; y += 28) {
      px(ctx, 0, y, PW, 1, "#111830");
    }
    // 疾驰隧道灯管光带（霓虹青 + 暖橘交替飞掠）
    const scroll = (t * 290 * (0.4 + 0.6 * speed)) % 140;
    for (let k = -1; k < 5; k++) {
      const lx = k * 140 - scroll;
      const isWarm = k % 2 === 0;
      px(ctx, lx, winTop + 54, 46, 5, isWarm ? "#fbbf24" : "#38bdf8");
      px(ctx, lx - 12, winTop + 56, 70, 2, isWarm ? "rgba(251,191,36,0.35)" : "rgba(56,189,248,0.35)");
      px(ctx, lx + 20, winTop + 150, 32, 3, isWarm ? "#fb7185" : "#818cf8");
    }
    ctx.restore();
  }

  // 进站停靠时的站台暖黄灯牌与离开背影
  if (isAtStation > 0.04) {
    ctx.save();
    ctx.globalAlpha = isAtStation;
    px(ctx, 0, winTop, PW, winBot - winTop, "#101728");
    // 站台瓷砖墙面与温暖顶灯带
    px(ctx, 0, winTop + 18, PW, 16, "#1e293b");
    px(ctx, 20, winTop + 23, 320, 4, "#fef08a");
    // 站台指示灯牌
    px(ctx, 134, winTop + 52, 92, 26, "#0f172a");
    px(ctx, 136, winTop + 54, 88, 22, "#1e3a5f");
    px(ctx, 144, winTop + 62, 72, 4, "#f8fafc");
    px(ctx, 152, winTop + 69, 56, 2, "#38bdf8");
    // 站台立柱与长椅
    px(ctx, 42, winTop + 34, 18, winBot - winTop - 34, "#1e293b");
    px(ctx, 300, winTop + 34, 18, winBot - winTop - 34, "#1e293b");
    px(ctx, 0, winBot - 22, PW, 22, "#1f2937");
    px(ctx, 0, winBot - 22, PW, 3, "#facc15"); // 站台安全黄线

    // 错身退场叙事：离开的那个人走出车门站在站台上微停回望后远去
    if (arc !== "epic_reunion" && afterLeave > 0.15) {
      const walkAway = smoothstep(climaxStart + 0.06, climaxStart + 0.18, prog);
      const pxOut = lerp(188, 272, walkAway);
      drawStandingModernPerson(ctx, pxOut, winBot - 16, {
        coat: "#7c2d12",
        scarf: "#fde68a",
        hair: "#1c1917",
        longHair: true,
        walkPhase: walkAway * 14,
        bag: true,
        facing: 1,
        alpha: 0.92,
      });
    }
    ctx.restore();
  }

  // 车窗玻璃上的半透明回忆淡影（离开后在副歌高潮浮现曾经两人并肩的微暖残影，随黎明消散）
  if (afterLeave > 0.3 && dawnMix < 0.75) {
    const ghostAlpha = smoothstep(climaxStart + 0.14, climaxStart + 0.24, prog)
      * (1.0 - smoothstep(outroStart - 0.08, outroStart + 0.06, prog))
      * (0.28 + 0.12 * Math.sin(t * 1.6));
    if (ghostAlpha > 0.02) {
      drawSeatedPerson(ctx, 256, 336, {
        coat: "#f59e0b",
        coatHi: "#fde68a",
        scarf: "#fb7185",
        hair: "#fef3c7",
        skin: "#fef9c3",
        longHair: true,
        tiltHead: -2,
        alpha: ghostAlpha,
      });
    }
  }

  // 车窗斜雨滴与玻璃反光斜纹
  ctx.save();
  ctx.globalAlpha = 0.22;
  for (let i = 0; i < 28; i++) {
    const rx = ((i * 53 + t * (16 + speed * 42)) % (PW + 20)) - 10;
    const ry = winTop + ((i * 31 + t * 44) % (winBot - winTop - 14));
    px(ctx, rx, ry, 1, 7, "#bae6fd");
  }
  ctx.restore();

  // 2. 地铁车厢内部金属主体墙面（精准挖出左窗、中央双开门、右窗！）
  const wallDark = lerpHex("#151c2e", "#1e273d", dawnMix * 0.5);
  const wallMid = lerpHex("#1e293b", "#2a3752", dawnMix * 0.5);
  const wallTrim = "#475569";

  // 顶棚弧顶 (0..122)
  px(ctx, 0, 0, PW, 122, "#0c111e");
  px(ctx, 0, 26, PW, 76, "#131b2e");
  px(ctx, 0, 100, PW, 22, wallMid);
  px(ctx, 0, 120, PW, 3, wallTrim);

  // 三条嵌入式车厢日光灯（柔和呼吸，音频低频驱动轻微车厢电压微闪）
  const lampPulse = 0.88 + 0.12 * Math.sin(t * 2.4) + 0.08 * audio.bass;
  const lampCol = dawnMix > 0.4 ? "#fef3c7" : "#e0f2fe";
  [54, 180, 306].forEach((lx) => {
    px(ctx, lx - 36, 48, 72, 10, "#1e293b");
    px(ctx, lx - 33, 50, 66, 6, lampCol);
    glowAnchors.push({
      x: lx / PW,
      y: 1.0 - 54 / PH,
      color: dawnMix > 0.4 ? [1.0, 0.86, 0.58] : [0.68, 0.88, 1.0],
      power: 0.26 * lampPulse,
      r: 0.26,
      flare: 0.14,
    });
  });

  // 车厢上方电子报站路线灯条 (y: 80..95)
  px(ctx, 114, 78, 132, 18, "#090d16");
  px(ctx, 116, 80, 128, 14, "#111827");
  px(ctx, 124, 86, 112, 2, "#334155");
  for (let s = 0; s < 8; s++) {
    const sx = 128 + s * 15;
    const passed = prog >= s / 8;
    const isCur = Math.floor(prog * 8) === s;
    pxCircle(ctx, sx, 87, isCur ? 3 : 2, isCur ? "#fb7185" : (passed ? "#34d399" : "#475569"));
  }

  // 车厢实心侧柱与下墙（留出 3 个通透窗/门开口：左窗 14..116，中门 132..228，右窗 244..346）
  px(ctx, 0, 122, 14, 232, wallMid);
  px(ctx, 116, 122, 16, 232, wallMid);
  px(ctx, 228, 122, 16, 232, wallMid);
  px(ctx, 346, 122, 14, 232, wallMid);

  // 金属窗框包边
  [[14, 102], [244, 102]].forEach(([wx, ww]) => {
    px(ctx, wx, 122, ww, 4, wallTrim);
    px(ctx, wx, 348, ww, 5, wallTrim);
    px(ctx, wx, 122, 4, 230, wallTrim);
    px(ctx, wx + ww - 4, 122, 4, 230, wallTrim);
  });

  // 中央自动双开地铁车门（带上下门窗，随 doorOpen 真正向左右滑开！）
  const slidePx = Math.round(doorOpen * 38);
  const drawHalfDoor = (dx) => {
    px(ctx, dx, 122, 47, 336, "#243047");
    px(ctx, dx + 2, 124, 43, 332, "#1c263b");
    // 门上细长玻璃窗（镂空感，仅绘边框与暗玻璃）
    px(ctx, dx + 8, 142, 31, 140, "rgba(10,16,32,0.58)");
    px(ctx, dx + 7, 141, 33, 2, "#64748b");
    px(ctx, dx + 7, 282, 33, 2, "#64748b");
    px(ctx, dx + 7, 141, 2, 143, "#64748b");
    px(ctx, dx + 38, 141, 2, 143, "#64748b");
    // 门缝黄色警示条
    px(ctx, dx + 44, 124, 2, 332, "#475569");
  };
  ctx.save();
  ctx.beginPath();
  ctx.rect(132, 122, 96, 336);
  ctx.clip();
  drawHalfDoor(132 - slidePx);
  drawHalfDoor(181 + slidePx);
  ctx.restore();
  // 门框不锈钢包裹
  px(ctx, 130, 122, 3, 336, "#94a3b8");
  px(ctx, 227, 122, 3, 336, "#94a3b8");

  // 车窗下方车厢挡板与长排座椅
  px(ctx, 0, 352, 130, 112, wallDark);
  px(ctx, 230, 352, 130, 112, wallDark);

  // 左右两排地铁绒面长椅 (seatY = 408)
  const drawBench = (bx, bw) => {
    px(ctx, bx, 366, bw, 36, "#312e81");        // 靠背
    px(ctx, bx + 2, 368, bw - 4, 28, "#3730a3");
    px(ctx, bx, 402, bw, 14, "#4338ca");        // 坐垫
    px(ctx, bx, 416, bw, 6, "#1e1b4b");         // 座下阴影
    px(ctx, bx, 422, bw, 36, "#0f172a");        // 座底金属箱
    px(ctx, bx, 400, bw, 2, "#6366f1");         // 坐垫高光
    // 不锈钢立柱扶手
    px(ctx, bx + bw - 3, 108, 3, 350, "#94a3b8");
    px(ctx, bx + bw - 2, 108, 1, 350, "#e2e8f0");
  };
  drawBench(8, 114);
  drawBench(238, 114);

  // 3. 车顶吊环扶手（5 个，随列车启动/制动与音乐低音物理摆动！）
  px(ctx, 0, 107, PW, 3, "#94a3b8");
  const swayBase = Math.sin(t * (2.6 + speed * 1.4)) * (3 + speed * 4 + audio.bass * 3);
  [36, 86, 180, 274, 324].forEach((hx, idx) => {
    const sw = Math.round(swayBase * Math.cos(idx * 0.7));
    pxLine(ctx, hx, 110, hx + sw, 144, "#cbd5e1", 2);
    px(ctx, hx + sw - 7, 144, 14, 12, "#e2e8f0");
    px(ctx, hx + sw - 5, 146, 10, 8, "#0f172a");
  });

  // 4. 车厢人物表演（优先采用 Character Bank 锁定大衣/围巾配色，保证跨镜头 100% 一致！）
  const cbLead = (script && script.characterBank && script.characterBank.lead) || {};
  const cbComp = (script && script.characterBank && script.characterBank.companion) || {};
  const swayY = Math.round(Math.sin(t * 9.0) * speed * 0.8);
  // 主角坐在左排座椅
  drawSeatedPerson(ctx, 64, 405 + swayY, {
    coat: cbLead.coat || "#1e293b",
    coatHi: cbLead.coatHi || "#334155",
    scarf: cbLead.scarf || "#38bdf8",
    hair: cbLead.hair || "#090d16",
    skin: cbLead.skin || "#fde2cc",
    longHair: Boolean(cbLead.longHair),
    tiltHead: dawnMix > 0.3 ? 2 : (afterLeave > 0.3 ? -2 : 1),
    bag: false,
  });

  // 右侧空座位区域的主角伴侣（进站离别前坐在右排；门开后离开，只留一个醒目的空座位！）
  const companionStay = arc === "epic_reunion" ? 1.0 : (1.0 - afterLeave);
  if (companionStay > 0.05) {
    const shiftOut = Math.round((1.0 - companionStay) * 32);
    drawSeatedPerson(ctx, 286 - shiftOut, 405 + swayY, {
      coat: cbComp.coat || "#7c2d12",
      coatHi: cbComp.coatHi || "#9a3412",
      scarf: cbComp.scarf || "#fde68a",
      hair: cbComp.hair || "#1c1917",
      skin: cbComp.skin || "#fde2cc",
      longHair: cbComp.longHair !== false,
      tiltHead: -1,
      alpha: companionStay,
      bag: true,
    });
  } else {
    // 醒目的「空座位」意象：一束从顶灯斜落到空座位上的安静微暖光斑 + 留下一张遗落车票/纸条
    ctx.save();
    ctx.globalAlpha = 0.14 + 0.05 * Math.sin(t * 1.8);
    px(ctx, 266, 368, 46, 48, "#fde68a");
    ctx.restore();
    // 座椅分割缝与遗落的一张小小车票
    px(ctx, 276, 370, 1, 44, "#1e1b4b");
    px(ctx, 314, 370, 1, 44, "#1e1b4b");
    px(ctx, 286, 405, 8, 4, "#fef3c7");
    px(ctx, 287, 406, 4, 2, "#fb7185");
    glowAnchors.push({
      x: 290 / PW,
      y: 1.0 - 404 / PH,
      color: [1.0, 0.86, 0.52],
      power: 0.24,
      r: 0.18,
      flare: 0.08,
    });
  }

  // 5. 车厢透视地板与滑动窗光倒影 (y: 458..640)
  px(ctx, 0, 458, PW, PH - 458, "#0f172a");
  px(ctx, 0, 458, PW, 3, "#334155");
  // 地板纵深防滑条纹
  for (let y = 468; y < PH; y += 16) {
    px(ctx, 0, y, PW, 1, "rgba(148,163,184,0.09)");
  }
  // 从三扇车窗斜投在车厢地板上的温暖流光斑（随列车移动！）
  const floorShift = ((t * 110 * speed) % 120) - 40;
  ctx.save();
  ctx.globalAlpha = dawnMix > 0.2 ? 0.28 : 0.16;
  for (let k = 0; k < 3; k++) {
    const fx = 24 + k * 124 - floorShift * (dawnMix > 0.2 ? 0.3 : 1.0);
    px(ctx, fx, 476, 68, 92, dawnMix > 0.2 ? "#fbbf24" : "#38bdf8");
    px(ctx, fx + 12, 492, 44, 62, "#fef3c7");
  }
  ctx.restore();
}

// ===========================================================================
// 世界 2：seaside_highway_ride（海岸公路低机位斜向卷轴 · 破风追光 / 破晓日出）
// ===========================================================================
function renderSeasideHighwayRide(ctx, t, duration, audio, state, cam, glowAnchors, posterMode, script) {
  const prog = posterMode ? 0.78 : clamp(t / Math.max(1, duration), 0, 1);
  const phases = (script && script.phases) || {};
  const climaxStart = clamp(Number(phases.climax_start || 0.35), 0.20, 0.52);

  // 天色情绪弧：风暴前蓝灰微阴 -> 冲出云层金色曙光 -> 满天橘粉破晓日出！
  const breakCloud = smoothstep(climaxStart - 0.05, climaxStart + 0.22, prog);
  const goldenPeak = smoothstep(climaxStart + 0.18, 0.92, prog);

  // 1. 阔天电影朝霞穹顶 (y: 0..344，明亮蓝金撞色绝不发灰！)
  drawSkyGrad(ctx, 0, 344,
    lerpHex("#1e3a8a", "#0c4a6e", breakCloud),
    lerpHex("#3b82f6", lerpHex("#0284c7", "#38bdf8", goldenPeak * 0.45), breakCloud),
    lerpHex("#93c5fd", lerpHex("#fde68a", "#fb923c", goldenPeak * 0.65), breakCloud)
  );

  // 缓缓升起的海平线破晓金日（高潮起刺破海平线！）
  const sunY = lerp(356, 250, breakCloud * 0.65 + goldenPeak * 0.35);
  const sunX = 258;
  if (breakCloud > 0.05) {
    pxCircle(ctx, sunX, sunY, 32 + Math.round(goldenPeak * 8), "rgba(254,240,138,0.22)");
    pxCircle(ctx, sunX, sunY, 19 + Math.round(goldenPeak * 4), "#fef08a");
    pxCircle(ctx, sunX, sunY, 13, "#fffbeb");
    glowAnchors.push({
      x: sunX / PW,
      y: 1.0 - sunY / PH,
      color: [1.0, 0.82, 0.48],
      power: 0.42 + 0.42 * goldenPeak + 0.14 * audio.bass,
      r: 0.40,
      flare: 0.68 * goldenPeak,
    });
  }

  // 蓬松多层体积感像素积云（先铺底影再叠加顶光，绝不啃出黑洞！）
  const cloudSpeed = 14 + breakCloud * 18;
  const cloudBase = lerpHex("#475569", lerpHex("#93c5fd", "#f9a8d4", goldenPeak * 0.65), breakCloud);
  const cloudMid = lerpHex("#94a3b8", lerpHex("#e0f2fe", "#fed7aa", goldenPeak), breakCloud);
  const cloudHi = lerpHex("#cbd5e1", "#fffbeb", breakCloud);
  for (let i = 0; i < 6; i++) {
    const cx = ((i * 86 - t * cloudSpeed * (0.55 + (i % 3) * 0.22)) % (PW + 160) + (PW + 160)) % (PW + 160) - 80;
    const cy = 70 + (i % 3) * 56;
    const rw = 42 + (i % 3) * 16;
    // 底层云影
    px(ctx, cx - rw * 0.45, cy + 4, rw * 1.45, 14, cloudBase);
    pxCircle(ctx, cx - rw * 0.15, cy + 4, rw * 0.36, cloudBase);
    pxCircle(ctx, cx + rw * 0.32, cy - 2, rw * 0.46, cloudBase);
    pxCircle(ctx, cx + rw * 0.78, cy + 5, rw * 0.32, cloudBase);
    // 中层主体
    pxCircle(ctx, cx - rw * 0.14, cy + 1, rw * 0.32, cloudMid);
    pxCircle(ctx, cx + rw * 0.32, cy - 6, rw * 0.42, cloudMid);
    pxCircle(ctx, cx + rw * 0.76, cy + 2, rw * 0.28, cloudMid);
    px(ctx, cx - rw * 0.35, cy + 2, rw * 1.25, 9, cloudMid);
    // 顶部朝霞亮缘
    pxCircle(ctx, cx + rw * 0.30, cy - 11, rw * 0.30, cloudHi);
    pxCircle(ctx, cx - rw * 0.10, cy - 3, rw * 0.22, cloudHi);
  }

  // 副歌高潮掠过天际的白色像素海鸥群（乘风破浪自由意象！）
  if (breakCloud > 0.2) {
    ctx.save();
    ctx.globalAlpha = smoothstep(0.2, 0.55, breakCloud);
    for (let b = 0; b < 7; b++) {
      const bx = ((b * 62 + 40 - t * (34 + b * 4)) % (PW + 60) + (PW + 60)) % (PW + 60) - 30;
      const by = 122 + b * 22 + Math.sin(t * 4.5 + b) * 6;
      const wing = Math.round(Math.sin(t * 9.5 + b * 1.4) * 3);
      pxLine(ctx, bx - 6, by + wing, bx, by, "#ffffff", 2);
      pxLine(ctx, bx, by, bx + 6, by + wing, "#ffffff", 2);
    }
    ctx.restore();
  }

  // 2. 波光粼粼的无垠海面 (y: 344..428) + 远方白红灯塔
  drawSkyGrad(ctx, 344, 428,
    lerpHex("#1e3a5f", lerpHex("#0284c7", "#ea580c", goldenPeak * 0.55), breakCloud),
    lerpHex("#152c4a", lerpHex("#0369a1", "#2563eb", goldenPeak * 0.45), breakCloud),
    lerpHex("#0f1f38", "#1e3a5f", breakCloud)
  );
  // 太阳碎金海面反光柱
  for (let row = 0; row < 22; row++) {
    const ry = 348 + row * 3.5;
    const spread = 14 + row * 2.1;
    const wShift = Math.sin(t * 5.2 + row * 0.9) * 6;
    const sw = Math.max(4, spread * (0.45 + 0.55 * Math.abs(Math.sin(t * 3.1 + row))));
    px(ctx, sunX - sw * 0.5 + wShift, ry, sw, 2, goldenPeak > 0.3 ? "#fef08a" : "#7dd3fc");
  }
  // 远方海岬灯塔（慢速远景视差）
  const lhX = ((310 - t * 6) % (PW + 100) + (PW + 100)) % (PW + 100) - 40;
  px(ctx, lhX - 18, 338, 42, 8, "#0f172a");
  px(ctx, lhX - 4, 310, 8, 30, "#f8fafc");
  px(ctx, lhX - 4, 318, 8, 5, "#ef4444");
  px(ctx, lhX - 4, 328, 8, 5, "#ef4444");
  px(ctx, lhX - 3, 305, 6, 5, "#fef08a");

  // 3. 海岸防波堤护栏 + 高速后退的电线杆与路灯 (y: 424..456)
  px(ctx, 0, 428, PW, 13, "#cbd5e1");
  px(ctx, 0, 428, PW, 3, "#f8fafc");
  px(ctx, 0, 440, PW, 4, "#64748b");
  const poleSpeed = 165 + goldenPeak * 85 + audio.bass * 30;
  const poleShift = (t * poleSpeed) % 130;
  const poleStart = ctx.__WIDE_MODE__ ? -3 : -1;
  const poleEnd = ctx.__WIDE_MODE__ ? 6 : 5;
  for (let p = poleStart; p < poleEnd; p++) {
    const pxPos = p * 130 - poleShift;
    // 护栏立柱
    px(ctx, pxPos, 420, 5, 24, "#94a3b8");
    px(ctx, pxPos + 65, 420, 5, 24, "#94a3b8");
    // 高耸海边路灯杆
    px(ctx, pxPos + 22, 224, 4, 204, "#1e293b");
    px(ctx, pxPos + 14, 222, 16, 4, "#334155");
    px(ctx, pxPos + 14, 226, 7, 3, "#fef08a");
    // 路灯间垂坠电线
    for (let s = 0; s < 130; s += 6) {
      const sag = Math.sin((s / 130) * Math.PI) * 14;
      px(ctx, pxPos + 24 + s, 238 + sag, 6, 1, "rgba(15,23,42,0.55)");
    }
  }

  // 4. 海滨柏油公路高速卷轴 (y: 444..640，骑行主体在 y=492，底部留出纯净暗色路肩给字幕不撞车！)
  px(ctx, 0, 444, PW, PH - 444, "#1e293b");
  px(ctx, 0, 444, PW, 4, "#475569");
  px(ctx, 0, 526, PW, PH - 526, "#0f172a");
  px(ctx, 0, 524, PW, 2, "#334155");
  // 高速移动的白色公路中线
  const dashShift = (t * poleSpeed * 1.15) % 58;
  const dashStart = ctx.__WIDE_MODE__ ? -5 : -1;
  const dashEnd = ctx.__WIDE_MODE__ ? 13 : 9;
  for (let d = dashStart; d < dashEnd; d++) {
    px(ctx, d * 58 - dashShift, 496, 30, 4, "#e2e8f0");
  }
  // 路面金色破晓反光条
  if (goldenPeak > 0.15) {
    ctx.save();
    ctx.globalAlpha = goldenPeak * 0.20;
    px(ctx, 0, 450, PW, 42, "#fbbf24");
    ctx.restore();
  }

  // 5. 黄金左侧三分之一处：迎风骑行公路单车的像素追梦人！（位于 y=494，彻底远离底部字幕区！）
  const bikeX = Math.round(118 + goldenPeak * 28 + Math.sin(t * 1.4) * 5);
  const bikeY = 494 + Math.round(Math.sin(t * 11.0) * 1.2 - audio.kick * 2.5);
  const wheelRot = t * 14.0;

  // 地面投影
  px(ctx, bikeX - 28, bikeY + 2, 58, 5, "rgba(2,6,23,0.55)");

  // 前后双车轮 + 旋转辐条
  [bikeX - 18, bikeX + 19].forEach((wx) => {
    pxCircle(ctx, wx, bikeY - 12, 12, "#0f172a");
    pxCircle(ctx, wx, bikeY - 12, 9, "#334155");
    pxCircle(ctx, wx, bikeY - 12, 7, "#1e293b");
    const sx = Math.cos(wheelRot) * 7;
    const sy = Math.sin(wheelRot) * 7;
    pxLine(ctx, wx - sx, bikeY - 12 - sy, wx + sx, bikeY - 12 + sy, "#cbd5e1", 1);
    pxLine(ctx, wx - sy, bikeY - 12 + sx, wx + sy, bikeY - 12 - sx, "#cbd5e1", 1);
    pxCircle(ctx, wx, bikeY - 12, 2, "#f8fafc");
  });

  // 车架（亮红/白复古公路车架）
  pxLine(ctx, bikeX - 18, bikeY - 12, bikeX - 2, bikeY - 26, "#ef4444", 2);
  pxLine(ctx, bikeX - 2, bikeY - 26, bikeX + 14, bikeY - 27, "#ef4444", 2);
  pxLine(ctx, bikeX - 18, bikeY - 12, bikeX, bikeY - 12, "#ef4444", 2);
  pxLine(ctx, bikeX, bikeY - 12, bikeX + 14, bikeY - 27, "#ef4444", 2);
  pxLine(ctx, bikeX + 19, bikeY - 12, bikeX + 13, bikeY - 33, "#e2e8f0", 2);
  px(ctx, bikeX + 11, bikeY - 34, 8, 3, "#cbd5e1"); // 车把
  px(ctx, bikeX - 8, bikeY - 29, 9, 3, "#78350f");  // 车座

  // 踩动双腿 + 身体 + 迎风飘动围巾
  const pedalY = Math.round(Math.sin(wheelRot) * 4);
  pxLine(ctx, bikeX - 4, bikeY - 30, bikeX + 1, bikeY - 13 + pedalY, "#0f172a", 4);
  px(ctx, bikeX - 10, bikeY - 50, 16, 22, "#f8fafc"); // 白蓝拼色防风衣
  px(ctx, bikeX - 10, bikeY - 40, 16, 10, "#2563eb");
  // 高潮释放双手迎风张开，其余握紧车把
  if (goldenPeak > 0.55) {
    pxLine(ctx, bikeX + 2, bikeY - 46, bikeX + 15, bikeY - 62, "#f8fafc", 3);
    pxLine(ctx, bikeX - 4, bikeY - 46, bikeX - 18, bikeY - 60, "#f8fafc", 3);
  } else {
    pxLine(ctx, bikeX + 2, bikeY - 46, bikeX + 14, bikeY - 34, "#f8fafc", 3);
  }
  // 迎风翻飞的 Character Bank 同款长围巾（波浪像素尾迹）
  const bikeScarf = (script && script.characterBank && script.characterBank.lead && script.characterBank.lead.scarf) || "#fb7185";
  for (let s = 0; s < 22; s += 2) {
    const sy = Math.round(Math.sin(t * 14.0 - s * 0.35) * (2.5 + s * 0.18));
    px(ctx, bikeX - 8 - s, bikeY - 49 + sy, 3, 4, bikeScarf);
  }
  // 头部与飘扬发丝
  px(ctx, bikeX - 5, bikeY - 63, 12, 12, "#fde2cc");
  px(ctx, bikeX - 7, bikeY - 66, 14, 6, "#0f172a");
  px(ctx, bikeX - 12, bikeY - 63 + Math.round(Math.sin(t * 12) * 1.5), 6, 4, "#0f172a");
  px(ctx, bikeX + 4, bikeY - 58, 2, 2, "#0f172a");
}

// ===========================================================================
// 世界 3：classroom_summer_window（午后课桌窗边白帘 · 45° 斜射光影青春特写）
// ===========================================================================
function renderClassroomSummerWindow(ctx, t, duration, audio, state, cam, glowAnchors, posterMode, script) {
  const prog = posterMode ? 0.58 : clamp(t / Math.max(1, duration), 0, 1);
  const phases = (script && script.phases) || {};
  const climaxStart = clamp(Number(phases.climax_start || 0.38), 0.22, 0.52);

  // 盛夏湛蓝午后 -> 橘金斜阳 -> 晚霞初星黄昏
  const dusk = smoothstep(climaxStart, 0.94, prog);
  const lateDusk = smoothstep(0.75, 1.0, prog);

  // 1. 窗外无垠盛夏积雨云与晚霞天空（宝蓝到橘粉晚霞高饱和分层，绝不发灰过曝！）
  drawSkyGrad(ctx, 30, 452,
    lerpHex("#0369a1", lerpHex("#c2410c", "#1e1b4b", lateDusk), dusk),
    lerpHex("#0ea5e9", lerpHex("#ea580c", "#9d174d", lateDusk), dusk),
    lerpHex("#7dd3fc", lerpHex("#fbbf24", "#f97316", lateDusk), dusk)
  );

  // 窗外新海诚式巨型积雨云（控制明度不过曝触发 Bloom 爆白）
  const cDrift = t * 4.5;
  const cMain = lerpHex("#e0f2fe", lerpHex("#fed7aa", "#fda4af", lateDusk), dusk);
  const cShad = lerpHex("#60a5fa", lerpHex("#ea580c", "#6b21a8", lateDusk), dusk);
  const clouds = [
    [250, 290, 62], [315, 250, 74], [190, 325, 50], [285, 200, 48], [345, 310, 56],
  ];
  clouds.forEach(([bx, by, br], idx) => {
    const cx = bx - (cDrift * (0.4 + idx * 0.1)) % 70;
    pxCircle(ctx, cx, by + 10, br, cShad);
    pxCircle(ctx, cx - 6, by - 4, br * 0.88, cMain);
  });

  // 窗外远景树冠与教学楼剪影
  px(ctx, 108, 398, 252, 54, lerpHex("#15803d", "#3f2e4e", dusk));
  for (let tr = 0; tr < 12; tr++) {
    pxCircle(ctx, 118 + tr * 24, 396 + (tr % 3) * 6, 18, lerpHex("#166534", "#2e1f3d", dusk));
  }

  // 高潮放飞的白色像素纸飞机：从桌边起飞优雅滑翔过窗外云海！
  const planeProg = smoothstep(climaxStart + 0.05, climaxStart + 0.36, prog);
  if (planeProg > 0.01 && planeProg < 0.99) {
    const ppx = lerp(128, 354, planeProg);
    const ppy = lerp(420, 148, planeProg) - Math.sin(planeProg * Math.PI) * 52;
    pxLine(ctx, ppx - 10, ppy + 4, ppx + 12, ppy - 4, "#ffffff", 2);
    pxLine(ctx, ppx - 6, ppy + 7, ppx + 12, ppy - 4, "#e2e8f0", 2);
    px(ctx, ppx - 18, ppy + 6, 5, 1, "rgba(255,255,255,0.45)");
  }

  // 2. 教室复古木格窗框 + 左侧温润阴影暖灰墙面（室内背光略暗，衬托窗外明亮夏空与片名！）
  const wallCol = lerpHex("#8f877f", lerpHex("#8c6b58", "#3d2f44", lateDusk), dusk);
  const wallDark = lerpHex("#6b635c", "#66493a", dusk);
  const woodCol = lerpHex("#78350f", "#451a03", dusk);
  const woodHi = lerpHex("#b45309", "#7c2d12", dusk);

  // 顶部窗楣与左侧墙面
  px(ctx, 0, 0, PW, 40, wallDark);
  px(ctx, 0, 0, 112, 456, wallCol);
  px(ctx, 106, 0, 6, 456, wallDark);

  // 左侧黑板边缘与圆形壁挂教室钟
  px(ctx, 0, 162, 62, 168, "#14532d");
  px(ctx, 0, 158, 66, 4, woodCol);
  px(ctx, 0, 330, 66, 6, woodCol);
  px(ctx, 62, 158, 4, 178, woodCol);
  // 教室圆钟 (cx=56, cy=96)
  pxCircle(ctx, 56, 96, 22, "#44403c");
  pxCircle(ctx, 56, 96, 19, "#dfd7c8");
  pxLine(ctx, 56, 96, 56 + Math.cos(t * 0.25) * 10, 96 + Math.sin(t * 0.25) * 10, "#1c1917", 2);
  pxLine(ctx, 56, 96, 56 + Math.cos(t * 1.8) * 14, 96 + Math.sin(t * 1.8) * 14, "#dc2626", 1);

  // 复古四格大木窗框
  px(ctx, 112, 36, 248, 8, woodCol);
  px(ctx, 112, 232, 248, 8, woodCol);
  px(ctx, 112, 440, 248, 12, woodCol);
  px(ctx, 112, 36, 9, 412, woodCol);
  px(ctx, 234, 36, 8, 412, woodCol);
  px(ctx, 352, 36, 8, 412, woodCol);
  px(ctx, 112, 440, 248, 3, woodHi); // 窗台高光

  // 窗檐下叮当摇曳的日式玻璃风铃
  const bellSwing = Math.sin(t * 2.8 + audio.high * 1.2) * 8;
  pxLine(ctx, 172, 44, 172 + bellSwing * 0.4, 82, "#e2e8f0", 1);
  pxCircle(ctx, 172 + bellSwing * 0.4, 88, 9, "rgba(186,230,253,0.78)");
  px(ctx, 169 + bellSwing * 0.4, 84, 3, 4, "#ffffff");
  pxLine(ctx, 172 + bellSwing * 0.4, 97, 172 + bellSwing * 1.25, 134, "#fb7185", 5);
  pxLine(ctx, 172 + bellSwing * 0.4, 97, 172 + bellSwing * 1.25, 134, "#fff1f2", 2);

  // 3. 物理波浪飘动的半透明白纱窗帘（最迷人的青春电影视觉锚点！）
  ctx.save();
  const windAmp = 14 + 12 * Math.sin(t * 1.35) + 10 * audio.mid;
  for (let y = 44; y < 442; y += 3) {
    const ny = (y - 44) / 398;
    const wave = Math.sin(ny * 4.2 - t * 2.4) * windAmp * ny + Math.sin(t * 1.1) * 8 * ny;
    // 左窗帘（半透明温润纱白，控制高光不触发 Bloom 泛白）
    const leftW = Math.max(18, 44 + wave * 0.75);
    px(ctx, 118, y, leftW, 4, dusk > 0.4 ? "rgba(254,215,170,0.58)" : "rgba(226,232,240,0.62)");
    px(ctx, 118 + leftW - 3, y, 3, 4, "rgba(241,245,249,0.78)");
    // 右窗帘
    const rightW = Math.max(16, 36 - wave * 0.55);
    px(ctx, 354 - rightW, y, rightW, 4, dusk > 0.4 ? "rgba(254,215,170,0.52)" : "rgba(226,232,240,0.56)");
  }
  ctx.restore();

  // 4. 45° 丝滑斜射进室内的温暖丁达尔光柱（真实多边形渐变，告别百叶窗条纹！）
  ctx.save();
  const rayGrad = ctx.createLinearGradient(290, 90, 60, 520);
  rayGrad.addColorStop(0.0, dusk > 0.35 ? "rgba(251,191,36,0.28)" : "rgba(254,249,195,0.26)");
  rayGrad.addColorStop(0.65, dusk > 0.35 ? "rgba(251,146,60,0.14)" : "rgba(254,243,199,0.14)");
  rayGrad.addColorStop(1.0, "rgba(254,243,199,0.0)");
  ctx.fillStyle = rayGrad;
  ctx.beginPath();
  ctx.moveTo(154, 48);
  ctx.lineTo(352, 48);
  ctx.lineTo(222, 456);
  ctx.lineTo(28, 456);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
  glowAnchors.push({
    x: 276 / PW,
    y: 1.0 - 180 / PH,
    color: dusk > 0.35 ? [1.0, 0.72, 0.36] : [1.0, 0.94, 0.78],
    power: 0.36 + 0.12 * audio.bass,
    r: 0.45,
    flare: 0.22,
  });

  // 4.5 靠窗双人青春校园像素小人互动（坐姿并肩共享耳机听歌 + 抬头目送纸飞机，告别纯空桌静物！）
  const charBank = (script && script.characterBank) || {};
  const leadStyle = charBank.lead || {};
  const compStyle = charBank.companion || {};
  const shareHeadphone = smoothstep(0.18, 0.42, prog);
  const nod = Math.sin(t * 3.4 + audio.bass * 1.4) * 1.6;
  // 男孩坐在靠窗左后方（微侧身向女孩）
  drawSeatedPerson(ctx, 168, 456, {
    coat: leadStyle.coat || "#25344f",
    coatHi: leadStyle.coatHi || "#3b4f73",
    scarf: leadStyle.scarf || "#38bdf8",
    hair: leadStyle.hair || "#182032",
    skin: "#dfb498",
    longHair: false,
    tiltHead: shareHeadphone * 2.2 + nod * 0.5,
  });
  // 女孩坐在靠窗右侧（长发随窗风轻晃，高潮时抬头望向窗外纸飞机）
  drawSeatedPerson(ctx, 224, 456, {
    coat: compStyle.coat || "#b89f8d",
    coatHi: compStyle.coatHi || "#cfc0b3",
    scarf: compStyle.scarf || "#e11d48",
    hair: compStyle.hair || "#35211b",
    skin: "#dfb498",
    longHair: true,
    tiltHead: -shareHeadphone * 1.8 - nod * 0.4,
  });
  // 两人之间牵起的白色像素有线耳机与头顶微表情音符/爱心气泡
  if (shareHeadphone > 0.25) {
    for (let k = 0; k <= 12; k++) {
      const fu = k / 12;
      const ex = lerp(176, 216, fu);
      const ey = 426 + Math.sin(fu * Math.PI) * 14;
      px(ctx, ex, ey, 2, 2, "#cbd5e1");
    }
    const bubBob = Math.round(Math.sin(t * 4.5) * 1.5);
    const bx = 196;
    const by = 392 + bubBob;
    px(ctx, bx - 10, by - 12, 20, 14, "#131726");
    px(ctx, bx - 9, by - 11, 18, 12, "#dcd2c2");
    px(ctx, bx - 2, by + 2, 4, 2, "#dcd2c2");
    // 气泡内小爱心/音符随阶段切换
    if (prog < climaxStart) {
      px(ctx, bx - 3, by - 8, 6, 2, "#1d4ed8");
      px(ctx, bx - 3, by - 8, 2, 5, "#1d4ed8");
      px(ctx, bx + 1, by - 8, 2, 4, "#1d4ed8");
    } else {
      px(ctx, bx - 4, by - 7, 3, 3, "#e11d48");
      px(ctx, bx + 1, by - 7, 3, 3, "#e11d48");
      px(ctx, bx - 3, by - 5, 6, 3, "#e11d48");
      px(ctx, bx - 1, by - 2, 2, 1, "#e11d48");
    }
  }

  // 5. 前景温润木质课桌特写 (y: 452..640，底部 y>535 保持深沉木色衬托电影字幕！)
  drawSkyGrad(ctx, 452, PH,
    lerpHex("#b45309", "#6c2810", lateDusk),
    lerpHex("#8a3e0d", "#4c1b0a", lateDusk),
    lerpHex("#451a03", "#260e04", lateDusk)
  );
  px(ctx, 0, 452, PW, 4, lerpHex("#fcd34d", "#fb923c", dusk)); // 桌沿高光
  // 桌面上斜投下来的温和木格窗光影
  ctx.save();
  ctx.globalAlpha = 0.14;
  px(ctx, 34, 462, 114, 72, "#fef3c7");
  px(ctx, 170, 462, 118, 72, "#fef3c7");
  ctx.restore();

  // 道具 A：复古米黄素描本（温润不爆白 + 避开底部字幕区！）
  px(ctx, 148, 468, 120, 62, "#dfd1b4");
  px(ctx, 148, 468, 120, 3, "#ece2cb");
  px(ctx, 206, 468, 4, 62, "#a8987b");
  for (let ln = 0; ln < 5; ln++) {
    px(ctx, 158, 478 + ln * 9, 40, 2, "#8c7d63");
    px(ctx, 218, 478 + ln * 9, 40, 2, "#8c7d63");
  }
  // 桌面铅笔
  pxLine(ctx, 250, 526, 276, 492, "#d97706", 3);
  px(ctx, 275, 490, 3, 3, "#1c1917");
  // 微风翻起的弧形书页边缘
  const pageFlip = Math.max(0, Math.sin(t * 2.1)) * 16;
  if (pageFlip > 2) {
    px(ctx, 210, 468 - pageFlip * 0.35, 30 - pageFlip * 0.45, 58, "#ece2cb");
  }

  // 道具 B：复古卡带随身听（双卷轴随歌曲旋转！）
  px(ctx, 28, 474, 78, 52, "#1e293b");
  px(ctx, 32, 478, 70, 44, "#334155");
  px(ctx, 40, 486, 54, 24, "#0f172a");
  pxCircle(ctx, 53, 498, 7, "#cbd5e1");
  pxCircle(ctx, 81, 498, 7, "#cbd5e1");
  const reelAng = t * 4.5;
  px(ctx, 53 + Math.cos(reelAng) * 4, 498 + Math.sin(reelAng) * 4, 2, 2, "#0f172a");
  px(ctx, 81 + Math.cos(reelAng) * 4, 498 + Math.sin(reelAng) * 4, 2, 2, "#0f172a");
  px(ctx, 38, 514, 10, 4, "#fb7185"); // 播放红键

  // 道具 C：冰镇玻璃汽水瓶
  px(ctx, 304, 456, 22, 66, "rgba(56,189,248,0.72)");
  px(ctx, 309, 438, 12, 20, "rgba(186,230,253,0.82)");
  px(ctx, 306, 478, 18, 20, "#fde047"); // 瓶身标签
  px(ctx, 308, 462, 3, 48, "rgba(255,255,255,0.58)");
}

// ===========================================================================
// 世界 4：rooftop_city_dawn（深夜天台高机位俯瞰剪影 · 城市灯海、流星与破晓）
// ===========================================================================
function renderRooftopCityDawn(ctx, t, duration, audio, state, cam, glowAnchors, posterMode, script) {
  const prog = posterMode ? 0.65 : clamp(t / Math.max(1, duration), 0, 1);
  const phases = (script && script.phases) || {};
  const climaxStart = clamp(Number(phases.climax_start || 0.36), 0.22, 0.50);
  const outroStart = clamp(Number(phases.outro_start || 0.80), 0.70, 0.90);

  const dawn = smoothstep(outroStart - 0.06, 1.0, prog);

  // 1. 深邃午夜靛蓝银河与地平线紫霞破晓 (y: 0..340，饱满蓝紫渐变绝不黑死！)
  drawSkyGrad(ctx, 0, 340,
    lerpHex("#0f172a", "#1e1b4b", dawn),
    lerpHex("#1e2952", "#6d28d9", dawn * 0.75),
    lerpHex("#313a6e", "#fb923c", dawn * 0.90)
  );

  // 高空轻柔夜云带与一弯清冷细眉月
  ctx.save();
  ctx.globalAlpha = 0.22;
  px(ctx, 0, 152, PW, 18, "#6366f1");
  px(ctx, 40, 188, 220, 14, "#818cf8");
  ctx.restore();
  pxCircle(ctx, 74, 118, 14, "#fef9c3");
  pxCircle(ctx, 80, 115, 13, lerpHex("#152042", "#2e2068", dawn));

  // 璀璨银河繁星（缓慢微闪）
  const stars = (state && state.stars) || [];
  stars.forEach((s) => {
    const tw = 0.35 + 0.65 * Math.abs(Math.sin(t * s.speed + s.phase));
    ctx.save();
    ctx.globalAlpha = tw * (1.0 - dawn * 0.72);
    px(ctx, s.x, s.y * 0.82, s.big ? 2 : 1, s.big ? 2 : 1, s.col);
    ctx.restore();
  });

  // 高潮划破夜空的数道流星雨
  if (prog >= climaxStart - 0.05) {
    for (let m = 0; m < 4; m++) {
      const mCycle = (t * 0.36 + m * 0.27) % 1.0;
      if (mCycle < 0.32) {
        const u = mCycle / 0.32;
        const mx = lerp(60 + m * 72, 200 + m * 68, u);
        const my = lerp(38 + m * 24, 172 + m * 26, u);
        pxLine(ctx, mx - 24, my - 18, mx, my, "rgba(254,240,138,0.55)", 1);
        px(ctx, mx - 1, my - 1, 3, 3, "#ffffff");
      }
    }
  }

  // 2. 远中近三层摩天大楼天际线与万家灯火 (y: 235..485)
  const layers = [
    { baseY: 455, col: lerpHex("#0b1120", "#1e1b4b", dawn), step: 34, minH: 95, maxH: 175, winCol: "#38bdf8" },
    { baseY: 472, col: lerpHex("#090d1a", "#17153b", dawn), step: 42, minH: 85, maxH: 165, winCol: "#fbbf24" },
    { baseY: 492, col: "#060812", step: 54, minH: 60, maxH: 130, winCol: "#fde68a" },
  ];
  const bxStart = ctx.__WIDE_MODE__ ? -280 : -10;
  const bxEnd = ctx.__WIDE_MODE__ ? 640 : (PW + 20);
  layers.forEach((lay, li) => {
    for (let bx = bxStart; bx < bxEnd; bx += lay.step) {
      const hash = Math.abs((bx * 73 + li * 197) % 100);
      const bh = lay.minH + Math.round((hash / 100) * (lay.maxH - lay.minH));
      const bw = lay.step - 4;
      const by = lay.baseY - bh;
      px(ctx, bx, by, bw, bh + 30, lay.col);
      // 楼顶闪烁红色航空警示灯
      if (hash > 62) {
        px(ctx, bx + Math.floor(bw / 2), by - 14, 1, 14, "#334155");
        if (Math.sin(t * 3.5 + bx) > 0) {
          px(ctx, bx + Math.floor(bw / 2) - 1, by - 16, 3, 3, "#f43f5e");
        }
      }
      // 千窗灯火（随音频频段轻柔呼吸）
      const bandVal = audio.bands[Math.abs(bx + li) & 15] || 0.4;
      for (let wy = by + 10; wy < lay.baseY - 22; wy += 9) {
        for (let wx = bx + 5; wx < bx + bw - 7; wx += 8) {
          const wh = Math.abs((wx * 31 + wy * 17 + li * 13) % 19);
          if (wh < 6) {
            ctx.save();
            ctx.globalAlpha = 0.45 + 0.45 * clamp(bandVal, 0, 1);
            px(ctx, wx, wy, 4, 4, wh === 0 ? "#fb7185" : lay.winCol);
            ctx.restore();
          }
        }
      }
    }
  });

  // 3. 脚下川流不息的城市高架车流光河 (y: 468..510)
  px(ctx, 0, 470, PW, 36, "#090c18");
  const carSpan = ctx.__WIDE_MODE__ ? 940 : (PW + 60);
  const carLeft = ctx.__WIDE_MODE__ ? -290 : -30;
  const carCnt = ctx.__WIDE_MODE__ ? 34 : 18;
  for (let c = 0; c < carCnt; c++) {
    const dir = c % 2 === 0 ? 1 : -1;
    const cy = dir > 0 ? 480 + (c % 3) * 4 : 494 + (c % 3) * 4;
    const cx = ((c * 43 + dir * t * (55 + (c % 4) * 18)) % carSpan + carSpan) % carSpan + carLeft;
    px(ctx, cx, cy, 16, 2, dir > 0 ? "#fef08a" : "#fb7185");
    px(ctx, cx + (dir > 0 ? -10 : 12), cy, 12, 1, dir > 0 ? "rgba(254,240,138,0.35)" : "rgba(251,113,133,0.35)");
  }

  // 城市地平线柔和暖芒锚点（无刺眼菊花线）
  glowAnchors.push({
    x: 0.5,
    y: 1.0 - 430 / PH,
    color: dawn > 0.3 ? [1.0, 0.72, 0.46] : [0.36, 0.66, 1.0],
    power: 0.28 + 0.28 * dawn + 0.10 * audio.bass,
    r: 0.52,
    flare: 0.12,
  });

  // 4. 前景天台矮墙与半透明菱形网格铁丝网 (y: 422..640，抬高避让底部字幕区！)
  ctx.save();
  ctx.globalAlpha = 0.40;
  const netStart = ctx.__WIDE_MODE__ ? -360 : -120;
  const netEnd = ctx.__WIDE_MODE__ ? 720 : (PW + 120);
  for (let x = netStart; x < netEnd; x += 18) {
    pxLine(ctx, x, 422, x + 76, 498, "#64748b", 1);
    pxLine(ctx, x + 76, 422, x, 498, "#64748b", 1);
  }
  ctx.restore();
  px(ctx, 0, 420, PW, 4, "#475569"); // 顶部钢管
  for (let p = ctx.__WIDE_MODE__ ? -206 : 14; p < (ctx.__WIDE_MODE__ ? 640 : PW); p += 110) {
    px(ctx, p, 420, 5, 82, "#334155");
  }

  // 天台水泥矮墙与透视地面 (y: 498..640)
  px(ctx, 0, 498, PW, 18, "#1e293b");
  px(ctx, 0, 498, PW, 3, "#64748b");
  px(ctx, 0, 516, PW, PH - 516, "#0f172a");
  for (let ty = 532; ty < PH; ty += 20) {
    px(ctx, 0, ty, PW, 1, "rgba(148,163,184,0.08)");
  }

  // 天台左侧空调外机与旋转扇叶
  px(ctx, 18, 470, 46, 36, "#1e293b");
  pxCircle(ctx, 41, 488, 12, "#090d16");
  const fanA = t * 6.0;
  pxLine(ctx, 41 - Math.cos(fanA) * 10, 488 - Math.sin(fanA) * 10, 41 + Math.cos(fanA) * 10, 488 + Math.sin(fanA) * 10, "#475569", 2);
  pxLine(ctx, 41 - Math.sin(fanA) * 10, 488 + Math.cos(fanA) * 10, 41 + Math.sin(fanA) * 10, 488 - Math.cos(fanA) * 10, "#475569", 2);

  // 5. 天台栏杆边的独行像素身影（锁定 Character Bank 外貌与围巾）
  const rtLead = (script && script.characterBank && script.characterBank.lead) || {};
  const wind = Math.sin(t * 2.1) * 0.7 + 0.5;
  drawStandingModernPerson(ctx, 182, 526, {
    coat: rtLead.coat || "#1e293b",
    scarf: rtLead.scarf || "#f59e0b",
    hair: rtLead.hair || "#090d16",
    skin: rtLead.skin || "#fde2cc",
    longHair: Boolean(rtLead.longHair),
    wind,
    facing: 1,
  });
  // 矮墙上放着一罐热咖啡（微微冒热气）
  px(ctx, 212, 489, 7, 10, "#e2e8f0");
  px(ctx, 212, 492, 7, 4, "#fb7185");
  px(ctx, 215 + Math.round(Math.sin(t * 4) * 2), 482 - Math.round((t * 10) % 8), 2, 4, "rgba(255,255,255,0.45)");
}

// ===========================================================================
// 世界 5：midnight_convenience_rain（零点街角便利店与斑马线雨巷 · 温暖治愈/错身）
// ===========================================================================
function renderMidnightConvenienceRain(ctx, t, duration, audio, state, cam, glowAnchors, posterMode, script) {
  const prog = posterMode ? 0.52 : clamp(t / Math.max(1, duration), 0, 1);
  const phases = (script && script.phases) || {};
  const climaxStart = clamp(Number(phases.climax_start || 0.36), 0.20, 0.52);
  const arc = (script && script.narrativeArc) || "solitary_nocturne";

  // 信号灯在副歌高潮由红灯切换为绿灯！
  const isGreen = prog >= climaxStart;
  const rainEase = 1.0 - smoothstep(0.78, 0.98, prog) * 0.65;

  // 1. 深邃蓝调雨夜天空与远景街巷 (y: 0..476)
  drawSkyGrad(ctx, 0, 476, "#081229", "#0f2044", "#1b3358");
  // 右侧远景暗蓝高楼、点亮零星楼窗与霓虹竖招牌
  px(ctx, 188, 120, 68, 356, "#0f1c36");
  px(ctx, 266, 86, 94, 390, "#0b152b");
  for (let wy = 108; wy < 360; wy += 24) {
    px(ctx, 276, wy, 8, 6, wy % 48 === 0 ? "#fbbf24" : "#1e3a5f");
    px(ctx, 328, wy + 8, 8, 6, wy % 36 === 0 ? "#38bdf8" : "#1e3a5f");
  }
  // 霓虹竖牌（冷青与品红，与左侧便利店暖琥珀形成强烈冷暖电影对比！）
  px(ctx, 206, 178, 18, 72, "#164e63");
  px(ctx, 208, 180, 14, 68, "#22d3ee");
  px(ctx, 211, 188, 8, 52, "#083344");
  px(ctx, 294, 148, 20, 86, "#831843");
  px(ctx, 296, 150, 16, 82, "#fb7185");
  px(ctx, 300, 160, 8, 60, "#4c0519");

  // 2. 左侧 24 小时温暖街角便利店 (x: 0..176, y: 196..476)
  px(ctx, 0, 196, 178, 280, "#1e293b");
  // 三色经典发光招牌灯箱（温润不爆白）
  px(ctx, 0, 218, 176, 32, "#dbeafe");
  px(ctx, 0, 221, 176, 7, "#dc2626");
  px(ctx, 0, 232, 176, 7, "#16a34a");
  px(ctx, 0, 243, 176, 5, "#2563eb");
  // 24H 暖灯文字块
  px(ctx, 122, 224, 42, 20, "#0f172a");
  px(ctx, 127, 230, 32, 8, "#fbbf24");

  // 温润琥珀色落地玻璃大橱窗（控制明度绝不触发 Bloom 过曝发白，清晰透出货架与橘猫！）
  px(ctx, 10, 264, 154, 194, "#92400e");
  px(ctx, 14, 268, 146, 186, "#d49a4c");
  // 室内天花板暖灯带与深木货架
  px(ctx, 14, 268, 146, 12, "#fde68a");
  px(ctx, 14, 398, 146, 56, "#7c471b"); // 玻璃底部收银台暗影衬托前景橘猫！
  for (let sh = 0; sh < 3; sh++) {
    const sy = 312 + sh * 32;
    px(ctx, 20, sy, 86, 4, "#5c2d16");
    for (let item = 0; item < 7; item++) {
      const col = ["#dc2626", "#2563eb", "#059669", "#ea580c", "#7c3aed"][(item + sh) % 5];
      px(ctx, 23 + item * 12, sy - 12, 8, 12, col);
      px(ctx, 24 + item * 12, sy - 11, 2, 4, "#fef3c7");
    }
  }
  // 玻璃自动门中缝边框与轻斜反光
  px(ctx, 114, 264, 4, 194, "#334155");
  px(ctx, 10, 366, 154, 3, "rgba(255,251,235,0.42)");
  // 便利店柔和暖光主锚点（克制 power 绝不过曝）
  glowAnchors.push({
    x: 86 / PW,
    y: 1.0 - 340 / PH,
    color: [1.0, 0.72, 0.34],
    power: 0.32 + 0.10 * audio.bass,
    r: 0.42,
    flare: 0.12,
  });

  // 便利店外雨棚与屋檐下避雨的像素橘猫！（会眨眼 + 甩尾巴！）
  px(ctx, 0, 252, 184, 8, "#334155");
  px(ctx, 0, 458, 184, 18, "#334155"); // 干爽人行道台阶
  const catX = 48;
  const catY = 456;
  const blink = Math.floor(t * 0.8) % 5 === 0 && (t * 0.8) % 1 < 0.15;
  const tailWag = Math.round(Math.sin(t * 3.8) * 4);
  px(ctx, catX - 9, catY - 14, 18, 14, "#ea580c");      // 猫身深橘轮廓
  px(ctx, catX - 7, catY - 13, 14, 12, "#f97316");      // 猫身
  px(ctx, catX - 7, catY - 22, 13, 10, "#fb923c");      // 猫头
  px(ctx, catX - 7, catY - 26, 4, 4, "#ea580c");        // 左耳
  px(ctx, catX + 2, catY - 26, 4, 4, "#ea580c");        // 右耳
  px(ctx, catX - 5, catY - 8, 9, 6, "#ffedd5");         // 白肚皮
  pxLine(ctx, catX + 8, catY - 4, catX + 16 + tailWag, catY - 14, "#ea580c", 2); // 摇摆尾巴
  if (!blink) {
    px(ctx, catX - 4, catY - 18, 2, 2, "#0f172a");
    px(ctx, catX + 2, catY - 18, 2, 2, "#0f172a");
  }

  // 3. 路口行人红绿灯柱 (x=214, y=288..476)
  px(ctx, 214, 288, 5, 188, "#334155");
  px(ctx, 206, 294, 20, 42, "#0f172a");
  pxCircle(ctx, 216, 306, 5, isGreen ? "#450a0a" : "#fb7185");
  pxCircle(ctx, 216, 324, 5, isGreen ? "#34d399" : "#064e3b");
  glowAnchors.push({
    x: 216 / PW,
    y: 1.0 - (isGreen ? 324 : 306) / PH,
    color: isGreen ? [0.22, 0.92, 0.62] : [1.0, 0.35, 0.48],
    power: 0.28,
    r: 0.18,
    flare: 0.12,
  });

  // 4. 湿润沥青柏油路口与白色斑马线 + 街头碎裂霓虹水渍反光 (y: 476..640)
  px(ctx, 0, 476, PW, PH - 476, "#0c1322");
  // 透视斜白斑马线
  for (let z = 0; z < 6; z++) {
    const zy = 492 + z * 24;
    px(ctx, 208 - z * 5, zy, 128 + z * 8, 11, "rgba(226,232,240,0.68)");
  }
  // 便利店暖光与红绿灯在湿润沥青上的竖向散碎反光
  for (let r = 0; r < 22; r++) {
    const ry = 482 + r * 7;
    const wob = Math.sin(t * 4.5 + r) * 4;
    px(ctx, 18 + wob, ry, 146 - r * 3, 4, "rgba(253,224,71,0.16)");
    px(ctx, 206 - wob, ry, 24, 3, isGreen ? "rgba(52,211,153,0.20)" : "rgba(251,113,133,0.20)");
  }

  // 5. 人物动态演绎（锁定 Character Bank 服装配色，按叙事弧决定「绿灯错身」或「治愈喂猫」）
  const cvLead = (script && script.characterBank && script.characterBank.lead) || {};
  const cvComp = (script && script.characterBank && script.characterBank.companion) || {};
  if (arc === "bittersweet_departure") {
    const cross = smoothstep(climaxStart, climaxStart + 0.32, prog);
    const p1x = lerp(246, 138, cross);
    const p2x = lerp(278, 344, cross);
    drawStandingModernPerson(ctx, p1x, 496, {
      coat: cvLead.coat || "#1e293b", scarf: cvLead.scarf || "#38bdf8", hair: cvLead.hair || "#0f172a",
      umbrella: cvLead.umbrella || "rgba(186,230,253,0.72)",
      walkPhase: cross * 16, facing: -1,
    });
    drawStandingModernPerson(ctx, p2x, 492, {
      coat: cvComp.coat || "#7f1d1d", scarf: cvComp.scarf || "#fde68a", hair: cvComp.hair || "#1c1917",
      longHair: cvComp.longHair !== false, umbrella: cvComp.umbrella || "#e11d48",
      walkPhase: cross * 16, facing: 1, alpha: 1.0 - smoothstep(0.75, 0.96, prog),
    });
  } else {
    const walkIn = smoothstep(0.08, climaxStart, prog);
    const pxHero = lerp(296, 134, walkIn);
    drawStandingModernPerson(ctx, pxHero, 488, {
      coat: cvLead.coat || "#0f172a", scarf: cvLead.scarf || "#fbbf24", hair: cvLead.hair || "#090d16",
      umbrella: rainEase > 0.45 ? (cvLead.umbrella || "#38bdf8") : "",
      walkPhase: walkIn < 0.98 ? walkIn * 18 : 0,
      facing: -1,
    });
  }

  // 6. 细密雨夜斜雨丝（宽屏自动铺满整个 16:9 视野！）
  ctx.save();
  ctx.globalAlpha = 0.42 * rainEase;
  const rSpan = ctx.__WIDE_MODE__ ? 920 : (PW + 30);
  const rLeft = ctx.__WIDE_MODE__ ? -280 : -15;
  const rCnt = ctx.__WIDE_MODE__ ? 180 : 95;
  for (let i = 0; i < rCnt; i++) {
    const rx = ((i * 37 - t * 90) % rSpan + rSpan) % rSpan + rLeft;
    const ry = ((i * 59 + t * 290) % (PH + 20));
    pxLine(ctx, rx, ry, rx - 3, ry + 11, "#bae6fd", 1);
  }
  ctx.restore();
}

// ===========================================================================
// 统一注册表与分发器
// ===========================================================================
export const BESPOKE_WORLD_RENDERERS = {
  subway_empty_seat: renderSubwayEmptySeat,
  seaside_highway_ride: renderSeasideHighwayRide,
  classroom_summer_window: renderClassroomSummerWindow,
  rooftop_city_dawn: renderRooftopCityDawn,
  midnight_convenience_rain: renderMidnightConvenienceRain,
};

export function hasBespokeWorld(worldId) {
  return Boolean(worldId && Object.prototype.hasOwnProperty.call(BESPOKE_WORLD_RENDERERS, worldId));
}

export function renderBespokeWorld(worldId, ctx, t, duration, audio, state, cam, glowAnchors, posterMode, script) {
  const fn = BESPOKE_WORLD_RENDERERS[worldId];
  if (!fn) return false;
  fn(ctx, t, duration, audio, state, cam, glowAnchors, posterMode, script);
  return true;
}
