/**
 * Douyin Autopilot Studio v8.0 — 八套电影级歌词意象微距特写镜头库 (cinematic_shots.js)
 *
 * 借鉴 GitHub multimodal-art-projection/AutoMV + damdavid/music-video-maker + musVideoPrompt：
 * 彻底告别「一首歌 60 秒只有单机位远景」的单调感，让每一首歌在 pre_chorus / bridge 等关键乐段
 * 无缝切入与歌词意象和 Character Bank 高度绑定的 360×640 高精像素微距特写！
 *
 * 全部 8 套特写镜头底部 y>535 严格预留沉稳暗色调，绝不与院线级白色电影字幕冲突。
 */

const PW = 360;
const PH = 640;

const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
const lerp = (a, b, t) => a + (b - a) * t;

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

function pxRing(ctx, cx, cy, r, color, thick = 1) {
  ctx.fillStyle = color;
  const steps = Math.max(24, Math.round(r * 6));
  for (let i = 0; i < steps; i++) {
    const a = (i / steps) * Math.PI * 2;
    ctx.fillRect(Math.round(cx + Math.cos(a) * r), Math.round(cy + Math.sin(a) * r), thick, thick);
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

function drawGradBg(ctx, y0, y1, topHex, midHex, botHex) {
  const total = Math.max(1, y1 - y0);
  for (let y = y0; y < y1; y += 3) {
    const f = (y - y0) / total;
    const col = f < 0.5 ? lerpHex(topHex, midHex, f * 2.0) : lerpHex(midHex, botHex, (f - 0.5) * 2.0);
    px(ctx, 0, y, PW, 4, col);
  }
}

function getAccent(script, fallback = "#38bdf8") {
  return (script && script.characterBank && script.characterBank.accentColor) || fallback;
}

// ===========================================================================
// 特写 1：closeup_train_ticket（遗落地铁票与霓虹窗影 · 微距俯拍特写）
// ===========================================================================
function renderCloseupTrainTicket(ctx, t, audio, glowAnchors, script) {
  const accent = getAccent(script, "#38bdf8");
  // 深蓝地铁绒面座椅纹理底景
  drawGradBg(ctx, 0, PH, "#0f172a", "#1e1b4b", "#090d16");
  for (let y = 0; y < PH; y += 6) {
    px(ctx, 0, y, PW, 1, "rgba(99,102,241,0.14)");
  }
  for (let x = 0; x < PW; x += 12) {
    px(ctx, x, 0, 1, PH, "rgba(15,23,42,0.35)");
  }
  // 座椅缝隙与不锈钢扶手边缘
  px(ctx, 0, 178, PW, 5, "#090d16");
  px(ctx, 0, 183, PW, 2, "#312e81");
  px(ctx, 0, 466, PW, 6, "#090d16");
  px(ctx, 298, 0, 14, PH, "#475569");
  px(ctx, 302, 0, 4, PH, "#94a3b8");

  // 角色同款围巾一角搭在左下角座椅边（Character Bank 视觉回扣！）
  ctx.save();
  ctx.translate(48, 435);
  ctx.rotate(-0.22);
  px(ctx, -64, -22, 138, 52, accent);
  px(ctx, -64, -10, 138, 8, "rgba(255,255,255,0.22)");
  px(ctx, -64, 14, 138, 6, "rgba(15,23,42,0.26)");
  ctx.restore();

  // 中央主角物象：复古地铁单程票（微斜俯拍 + 细腻阴影 + 红色磁条与检票打孔）
  const sway = Math.sin(t * 2.2) * 1.5;
  ctx.save();
  ctx.translate(174, 316 + sway);
  ctx.rotate(-0.14);
  // 柔和阴影
  px(ctx, -84, -46, 174, 102, "rgba(2,6,23,0.58)");
  // 纸质车票本体（温润米黄不过曝）
  px(ctx, -88, -52, 174, 100, "#e7dcc8");
  px(ctx, -88, -52, 174, 14, "#fb7185"); // 顶部粉色线路色条
  px(ctx, -88, 28, 174, 12, "#1e293b");  // 底部黑色磁条
  // 票面虚线与站名条纹
  for (let d = -76; d < 76; d += 10) {
    px(ctx, d, -28, 6, 2, "#94a3b8");
  }
  px(ctx, -72, -16, 62, 7, "#334155");
  px(ctx, -72, -2, 98, 4, "#64748b");
  px(ctx, -72, 9, 48, 4, "#64748b");
  // 右上角复古检票缺口圆孔
  pxCircle(ctx, 64, -6, 10, "#1e1b4b");
  pxCircle(ctx, 64, -6, 7, "#0f172a");
  // 票面右下角红色时间戳章
  px(ctx, 28, -2, 34, 20, "rgba(225,29,72,0.18)");
  px(ctx, 32, 4, 26, 3, "#e11d48");
  px(ctx, 32, 11, 18, 3, "#e11d48");
  ctx.restore();

  // 窗外隧道掠过的青蓝/琥珀流光在座椅与车票上周期性斜扫！
  const sweepX = ((t * 145) % (PW + 220)) - 110;
  ctx.save();
  ctx.globalAlpha = 0.22 + 0.08 * audio.bass;
  const g = ctx.createLinearGradient(sweepX - 70, 0, sweepX + 70, PH);
  g.addColorStop(0.0, "rgba(56,189,248,0.0)");
  g.addColorStop(0.45, "rgba(253,224,71,0.55)");
  g.addColorStop(0.65, "rgba(56,189,248,0.45)");
  g.addColorStop(1.0, "rgba(56,189,248,0.0)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, PW, PH);
  ctx.restore();

  glowAnchors.push({
    x: 0.48,
    y: 1.0 - 310 / PH,
    color: [1.0, 0.84, 0.56],
    power: 0.24 + 0.08 * audio.bass,
    r: 0.34,
    flare: 0.14,
  });
}

// ===========================================================================
// 特写 2：closeup_rain_window（雨滴滑落车窗与焦外霓虹 · 微距特写）
// ===========================================================================
function renderCloseupRainWindow(ctx, t, audio, glowAnchors, script) {
  drawGradBg(ctx, 0, PH, "#071024", "#0f2042", "#081020");

  // 窗外失焦梦幻城市霓虹大圆斑（随列车/夜车缓缓横移）
  const bokehs = [
    [60, 148, 34, "rgba(251,191,36,0.24)"],
    [182, 198, 46, "rgba(56,189,248,0.22)"],
    [296, 134, 30, "rgba(251,113,133,0.24)"],
    [118, 312, 52, "rgba(253,224,71,0.20)"],
    [264, 356, 44, "rgba(52,211,153,0.20)"],
    [64, 448, 38, "rgba(244,114,182,0.20)"],
    [226, 476, 42, "rgba(56,189,248,0.18)"],
  ];
  bokehs.forEach(([bx, by, br, col], i) => {
    const sx = ((bx - t * (16 + (i % 3) * 8)) % (PW + 120) + (PW + 120)) % (PW + 120) - 60;
    const rad = br * (0.94 + 0.08 * Math.sin(t * 2.1 + i) + 0.06 * audio.mid);
    pxCircle(ctx, sx, by, rad, col);
    pxCircle(ctx, sx, by, rad * 0.65, col);
  });

  // 窗户黑色金属边缘框（暗示透过玻璃凝望）
  px(ctx, 0, 0, 16, PH, "#090d16");
  px(ctx, PW - 16, 0, 16, PH, "#090d16");
  px(ctx, 0, 0, PW, 22, "#090d16");

  // 玻璃表面 28 颗高清像素雨珠与向下拉长的重力水痕！
  for (let i = 0; i < 28; i++) {
    const seedX = 28 + ((i * 53) % (PW - 56));
    const speed = 18 + (i % 5) * 14;
    const ry = ((i * 71 + t * speed) % (PH - 110)) + 26;
    const size = i % 4 === 0 ? 5 : (i % 2 === 0 ? 3 : 2);
    // 细长水痕尾迹
    px(ctx, seedX, Math.max(24, ry - 26 - (i % 4) * 10), 1, 24 + (i % 4) * 10, "rgba(186,230,253,0.28)");
    // 雨珠暗底与顶部晶莹白高光
    pxCircle(ctx, seedX, ry, size, "rgba(125,211,252,0.52)");
    px(ctx, seedX - Math.max(1, size - 2), ry - Math.max(1, size - 2), Math.max(1, size - 1), Math.max(1, size - 1), "#f0f9ff");
  }

  // 底部加深保证电影字幕清晰锐利
  drawGradBg(ctx, 520, PH, "#081020", "#060b16", "#040710");
  glowAnchors.push({
    x: 0.42,
    y: 1.0 - 290 / PH,
    color: [0.65, 0.85, 1.0],
    power: 0.25 + 0.08 * audio.bass,
    r: 0.42,
    flare: 0.14,
  });
}

// ===========================================================================
// 特写 3：closeup_cassette_letter（旋转磁带随身听与手写旧信 · 微距特写）
// ===========================================================================
function renderCloseupCassetteLetter(ctx, t, audio, glowAnchors, script) {
  const accent = getAccent(script, "#f59e0b");
  // 温暖复古胡桃木课桌全景底纹
  drawGradBg(ctx, 0, PH, "#5c280e", "#451a03", "#230d03");
  for (let y = 0; y < PH; y += 14) {
    px(ctx, 0, y, PW, 2, "rgba(180,83,9,0.16)");
  }

  // 复古手写牛皮纸旧信笺（斜放于右下方）
  ctx.save();
  ctx.translate(232, 392);
  ctx.rotate(0.14);
  px(ctx, -92, -108, 188, 212, "rgba(15,8,2,0.45)");
  px(ctx, -96, -112, 188, 210, "#d8c8a8");
  px(ctx, -96, -112, 188, 5, "#e8dcc2");
  for (let ln = 0; ln < 10; ln++) {
    const w = 112 + ((ln * 29) % 44);
    px(ctx, -78, -86 + ln * 17, w, 2, "#857358");
  }
  // 邮票与红线印记
  px(ctx, 42, -96, 32, 38, accent);
  px(ctx, 46, -92, 24, 30, "#fef3c7");
  ctx.restore();

  // 核心主角：高精度透明复古卡带大特写（双卷轴随音乐旋转！）
  const cx = 172;
  const cy = 248;
  px(ctx, cx - 122, cy - 72, 250, 152, "rgba(10,5,2,0.52)"); // 投影
  px(ctx, cx - 126, cy - 76, 252, 152, "#1e293b");          // 外壳
  px(ctx, cx - 122, cy - 72, 244, 144, "#334155");
  // 顶部复古纸质贴标（暖色不爆白）
  px(ctx, cx - 112, cy - 64, 224, 42, "#e7d7b8");
  px(ctx, cx - 112, cy - 64, 224, 10, accent);
  px(ctx, cx - 98, cy - 46, 128, 4, "#475569");
  px(ctx, cx - 98, cy - 35, 86, 3, "#64748b");
  // 中央观察透明窗与深棕磁带卷
  px(ctx, cx - 88, cy - 12, 176, 56, "#0f172a");
  const ang = t * (3.8 + audio.bass * 1.4);
  [cx - 46, cx + 46].forEach((rx, idx) => {
    const tapeRad = idx === 0 ? 22 : 18;
    pxCircle(ctx, rx, cy + 16, tapeRad, "#3f2718");
    pxCircle(ctx, rx, cy + 16, 13, "#e2e8f0");
    pxCircle(ctx, rx, cy + 16, 6, "#0f172a");
    for (let k = 0; k < 3; k++) {
      const a = ang + k * (Math.PI * 2 / 3);
      pxLine(ctx, rx, cy + 16, rx + Math.cos(a) * 11, cy + 16 + Math.sin(a) * 11, "#1e293b", 2);
    }
  });
  // 底部磁头槽与螺丝
  px(ctx, cx - 72, cy + 52, 144, 20, "#0f172a");
  pxCircle(ctx, cx - 114, cy - 64, 3, "#94a3b8");
  pxCircle(ctx, cx + 114, cy - 64, 3, "#94a3b8");
  pxCircle(ctx, cx - 114, cy + 64, 3, "#94a3b8");
  pxCircle(ctx, cx + 114, cy + 64, 3, "#94a3b8");

  // 45° 斜射暖阳斜光扫过
  ctx.save();
  const ray = ctx.createLinearGradient(0, 40, 320, 460);
  ray.addColorStop(0.0, "rgba(254,240,138,0.22)");
  ray.addColorStop(0.6, "rgba(251,146,60,0.10)");
  ray.addColorStop(1.0, "rgba(251,146,60,0.0)");
  ctx.fillStyle = ray;
  ctx.beginPath();
  ctx.moveTo(0, 20);
  ctx.lineTo(220, 0);
  ctx.lineTo(360, 360);
  ctx.lineTo(60, 460);
  ctx.closePath();
  ctx.fill();
  ctx.restore();

  glowAnchors.push({
    x: 0.45,
    y: 1.0 - 245 / PH,
    color: [1.0, 0.80, 0.46],
    power: 0.24 + 0.08 * audio.mid,
    r: 0.42,
    flare: 0.14,
  });
}

// ===========================================================================
// 特写 4：closeup_guitar_strings（暖光琴弦微震声波 · 微距特写）
// ===========================================================================
function renderCloseupGuitarStrings(ctx, t, audio, glowAnchors, script) {
  drawGradBg(ctx, 0, PH, "#3b1808", "#7c2d12", "#260f06");
  // 木质纹理细线条
  for (let x = 0; x < PW; x += 8) {
    px(ctx, x, 0, 1, PH, "rgba(251,146,60,0.08)");
  }
  // 吉他圆形音孔与贝壳饰圈 (cx=180, cy=278)
  pxCircle(ctx, 180, 278, 114, "#9a3412");
  pxCircle(ctx, 180, 278, 108, "#d97706");
  pxCircle(ctx, 180, 278, 102, "#451a03");
  pxCircle(ctx, 180, 278, 92, "#1c0a04");
  pxCircle(ctx, 180, 278, 86, "#0c0503");

  // 音孔内微弱暖木反射标牌
  px(ctx, 144, 260, 72, 34, "rgba(217,119,6,0.18)");
  px(ctx, 154, 272, 52, 3, "rgba(254,243,199,0.24)");

  // 下方玫瑰木琴桥
  px(ctx, 56, 446, 248, 34, "#1c0a04");
  px(ctx, 74, 456, 212, 6, "#e7dcc8");

  // 6 根高精琴弦：每根绑定对应频段，实时物理震动并散发暖金声波光晕！
  for (let s = 0; s < 6; s++) {
    const sx = 110 + s * 28;
    const band = (audio.bands && audio.bands[s * 2]) || audio.mid || 0.4;
    const vib = Math.sin(t * (28.0 + s * 5.0)) * (1.2 + band * 4.2);
    const thick = s < 3 ? 3 : 2;
    // 琴弦震动残影
    if (band > 0.35) {
      pxLine(ctx, sx, 0, sx + vib * 1.4, 278, "rgba(254,240,138,0.28)", thick + 2);
      pxLine(ctx, sx + vib * 1.4, 278, sx, 456, "rgba(254,240,138,0.28)", thick + 2);
    }
    // 金属弦本体
    pxLine(ctx, sx, 0, sx + vib, 278, s < 3 ? "#f59e0b" : "#e2e8f0", thick);
    pxLine(ctx, sx + vib, 278, sx, 456, s < 3 ? "#f59e0b" : "#e2e8f0", thick);
    // 琴桥固弦锥
    pxCircle(ctx, sx, 468, 4, "#fef3c7");
  }

  // 随拨弦扩散的细腻金光音纹
  const waveR = 45 + ((t * 90) % 95);
  ctx.save();
  ctx.globalAlpha = clamp(0.45 * (1.0 - (waveR - 45) / 95) * (0.6 + audio.rms), 0, 0.55);
  pxRing(ctx, 180, 278, waveR, "#fef08a", 2);
  ctx.restore();

  glowAnchors.push({
    x: 0.5,
    y: 1.0 - 278 / PH,
    color: [1.0, 0.76, 0.36],
    power: 0.30 + 0.14 * audio.mid,
    r: 0.40,
    flare: 0.18,
  });
}

// ===========================================================================
// 特写 5：closeup_ferris_wheel（夜空发光摩天轮与流星 · 仰拍特写）
// ===========================================================================
function renderCloseupFerrisWheel(ctx, t, audio, glowAnchors, script) {
  const accent = getAccent(script, "#fb7185");
  drawGradBg(ctx, 0, PH, "#090f26", "#1a1b4b", "#0f172a");

  // 满天星光与偶发流星
  for (let i = 0; i < 65; i++) {
    const sx = (i * 67 + 19) % PW;
    const sy = (i * 43 + 11) % 440;
    const tw = 0.35 + 0.65 * Math.abs(Math.sin(t * 2.2 + i));
    ctx.save();
    ctx.globalAlpha = tw;
    px(ctx, sx, sy, i % 7 === 0 ? 2 : 1, i % 7 === 0 ? 2 : 1, i % 4 === 0 ? "#fde68a" : "#e0f2fe");
    ctx.restore();
  }
  const mU = (t * 0.45) % 1.0;
  if (mU < 0.35) {
    const u = mU / 0.35;
    pxLine(ctx, lerp(40, 210, u) - 26, lerp(60, 175, u) - 16, lerp(40, 210, u), lerp(60, 175, u), "#fef08a", 2);
  }

  // 巨型浪漫发光摩天轮（圆心 cx=180, cy=286, 半径 136）
  const cx = 180;
  const cy = 286;
  const R = 136;
  // 支撑 A 型钢塔脚（落入底部暗区）
  pxLine(ctx, cx, cy, 86, 560, "#1e293b", 6);
  pxLine(ctx, cx, cy, 274, 560, "#1e293b", 6);
  pxLine(ctx, cx, cy, 88, 560, "#475569", 2);
  pxLine(ctx, cx, cy, 272, 560, "#475569", 2);

  // 旋转钢丝辐条 + 12 座受重力保持竖直的彩色发光座舱！
  const rot = t * 0.28;
  const cabinCols = ["#fb7185", "#38bdf8", "#fbbf24", "#34d399", "#c084fc", accent];
  for (let k = 0; k < 12; k++) {
    const a = rot + (k / 12) * Math.PI * 2;
    const kx = cx + Math.cos(a) * R;
    const ky = cy + Math.sin(a) * R;
    pxLine(ctx, cx, cy, kx, ky, "rgba(148,163,184,0.45)", 1);
  }
  pxRing(ctx, cx, cy, R, "#94a3b8", 2);
  pxRing(ctx, cx, cy, R - 18, "rgba(186,230,253,0.55)", 2);
  pxRing(ctx, cx, cy, R * 0.55, "rgba(251,191,36,0.38)", 1);

  for (let k = 0; k < 12; k++) {
    const a = rot + (k / 12) * Math.PI * 2;
    const kx = Math.round(cx + Math.cos(a) * R);
    const ky = Math.round(cy + Math.sin(a) * R);
    const col = cabinCols[k % cabinCols.length];
    px(ctx, kx - 1, ky, 2, 5, "#cbd5e1");
    px(ctx, kx - 8, ky + 5, 16, 14, "#1e293b");
    px(ctx, kx - 6, ky + 7, 12, 8, col);
    px(ctx, kx - 4, ky + 8, 4, 3, "#ffffff");
  }

  // 轮心发光轮毂
  pxCircle(ctx, cx, cy, 16, "#1e293b");
  pxCircle(ctx, cx, cy, 10, accent);
  pxCircle(ctx, cx, cy, 5, "#fffbeb");

  // 底部暗夜剪影保证字幕通透清晰
  px(ctx, 0, 520, PW, PH - 520, "#070b18");

  glowAnchors.push({
    x: 0.5,
    y: 1.0 - cy / PH,
    color: [0.95, 0.55, 0.78],
    power: 0.28 + 0.12 * audio.bass,
    r: 0.46,
    flare: 0.16,
  });
}

// ===========================================================================
// 特写 6：closeup_coffee_steam（天台热咖啡白气与城市焦外灯斑 · 微距特写）
// ===========================================================================
function renderCloseupCoffeeSteam(ctx, t, audio, glowAnchors, script) {
  const accent = getAccent(script, "#fbbf24");
  drawGradBg(ctx, 0, 440, "#0b132b", "#1c2541", "#2b325c");

  // 失焦远景城市万家灯火圆斑（柔美焦外）
  for (let i = 0; i < 24; i++) {
    const bx = (i * 47 + 18) % PW;
    const by = 140 + ((i * 39) % 270);
    const br = 8 + (i % 4) * 5;
    const col = i % 3 === 0 ? "rgba(251,191,36,0.22)" : (i % 3 === 1 ? "rgba(56,189,248,0.20)" : "rgba(251,113,133,0.18)");
    pxCircle(ctx, bx, by, br, col);
  }

  // 前景天台水泥矮墙台面 (y: 416..640)
  px(ctx, 0, 416, PW, 26, "#334155");
  px(ctx, 0, 416, PW, 4, "#64748b");
  px(ctx, 0, 442, PW, PH - 442, "#0f172a");

  // 三缕缓缓升腾卷曲的白色热气（在杯口上方飘散）
  for (let s = 0; s < 3; s++) {
    for (let k = 0; k < 28; k++) {
      const u = k / 28;
      const sy = 280 - k * 4.8 - ((t * 28 + s * 22) % 34);
      const sx = 162 + s * 18 + Math.sin(t * 2.4 + k * 0.35 + s * 1.4) * (6 + u * 10);
      ctx.save();
      ctx.globalAlpha = clamp((1.0 - u) * 0.42, 0, 0.45);
      px(ctx, sx, sy, 4, 4, "#e2e8f0");
      ctx.restore();
    }
  }

  // 主角热咖啡杯大特写（带 Character Bank 主题色防烫杯套）
  const cx = 180;
  const baseY = 426;
  px(ctx, cx - 54, baseY - 2, 114, 10, "rgba(2,6,23,0.55)"); // 桌面投影
  px(ctx, cx - 46, baseY - 128, 92, 128, "#d6d3d1");        // 纸杯主体
  px(ctx, cx - 42, baseY - 128, 16, 126, "#f5f5f4");        // 左侧受光面
  px(ctx, cx + 26, baseY - 128, 18, 126, "#a8a29e");        // 右侧暗部
  // 主题色牛皮纸防烫杯套
  px(ctx, cx - 48, baseY - 94, 96, 52, accent);
  px(ctx, cx - 48, baseY - 94, 96, 4, "rgba(255,255,255,0.28)");
  pxCircle(ctx, cx, baseY - 68, 13, "#1e293b");
  pxCircle(ctx, cx, baseY - 68, 9, "#fef3c7");
  // 黑色复古咖啡杯盖
  px(ctx, cx - 52, baseY - 144, 104, 18, "#1e293b");
  px(ctx, cx - 48, baseY - 150, 96, 8, "#334155");
  px(ctx, cx - 18, baseY - 148, 14, 3, "#64748b");

  glowAnchors.push({
    x: 0.5,
    y: 1.0 - 290 / PH,
    color: [1.0, 0.80, 0.48],
    power: 0.24 + 0.08 * audio.rms,
    r: 0.42,
    flare: 0.12,
  });
}

// ===========================================================================
// 特写 7：closeup_umbrella_puddle（雨伞滴水入霓虹水洼涟漪 · 俯拍微距）
// ===========================================================================
function renderCloseupUmbrellaPuddle(ctx, t, audio, glowAnchors, script) {
  const accent = getAccent(script, "#38bdf8");
  // 深黑湿润沥青路面底色
  drawGradBg(ctx, 0, PH, "#0a101f", "#0d162a", "#070b15");
  // 沥青颗粒质感
  for (let i = 0; i < 160; i++) {
    px(ctx, (i * 83) % PW, (i * 59) % PH, 2, 1, "rgba(148,163,184,0.08)");
  }

  // 中央镜面霓虹水洼（多圆簇拼出自然水滩轮廓）
  const puddleCol = "#10213d";
  pxCircle(ctx, 180, 326, 118, puddleCol);
  pxCircle(ctx, 118, 344, 72, puddleCol);
  pxCircle(ctx, 246, 308, 68, puddleCol);

  // 水洼内倒映的便利店暖琥珀 + 霓虹品红/青色碎裂光斑（随水波轻颤）
  for (let r = 0; r < 18; r++) {
    const ry = 248 + r * 9;
    const wob = Math.sin(t * 4.2 + r * 0.7) * 5;
    px(ctx, 116 + wob, ry, 62, 5, "rgba(251,191,36,0.24)");
    px(ctx, 198 - wob, ry + 2, 46, 4, "rgba(251,113,133,0.22)");
    px(ctx, 160 + wob * 0.5, ry + 4, 34, 3, "rgba(56,189,248,0.22)");
  }

  // 多圈周期性扩散的同心雨滴像素涟漪！
  const drops = [
    [176, 324, 0.0],
    [134, 356, 0.33],
    [224, 298, 0.66],
  ];
  drops.forEach(([dx, dy, off]) => {
    const u = (t * 0.75 + off) % 1.0;
    const rad = 8 + u * 72;
    ctx.save();
    ctx.globalAlpha = clamp((1.0 - u) * 0.72, 0, 0.8);
    pxRing(ctx, dx, dy, rad, "#bae6fd", 2);
    if (rad > 20) pxRing(ctx, dx, dy, rad - 12, "rgba(253,224,71,0.55)", 1);
    ctx.restore();
  });

  // 画面左上角探入的一角半透明雨伞边缘（挂着摇摇欲坠的水珠）
  pxCircle(ctx, 42, 74, 126, accent);
  pxCircle(ctx, 36, 68, 116, "rgba(15,23,42,0.45)");
  pxLine(ctx, 42, 74, 152, 134, "#e2e8f0", 2);
  pxLine(ctx, 42, 74, 96, 188, "#e2e8f0", 2);
  // 伞尖下落的水滴
  const dropY = 188 + ((t * 165) % 140);
  px(ctx, 96, dropY, 3, 7, "#e0f2fe");

  glowAnchors.push({
    x: 0.5,
    y: 1.0 - 324 / PH,
    color: [0.45, 0.82, 1.0],
    power: 0.26 + 0.10 * audio.bass,
    r: 0.42,
    flare: 0.14,
  });
}

// ===========================================================================
// 特写 8：closeup_paper_plane_sky（纸飞机掠过盛夏云海与破晓天光 · 仰拍特写）
// ===========================================================================
function renderCloseupPaperPlaneSky(ctx, t, audio, glowAnchors, script) {
  // 澄澈通透新海诚苍穹渐变（由上至下柔和过渡，绝无生硬断层，底部沉稳蓝底衬托字幕）
  drawGradBg(ctx, 0, PH, "#07355c", "#0284c7", "#0b1e3b");

  // 远景蓬松多簇扁平积云海（铺在上下边缘，把纯蓝画心完整留给白色纸飞机！）
  const drift = (t * 24) % (PW + 200);
  const clusters = [
    [60, 118, 36],
    [275, 138, 42],
    [92, 438, 48],
    [268, 462, 52],
  ];
  clusters.forEach(([bx, by, rw], idx) => {
    const cx = ((bx - drift * (0.65 + idx * 0.14)) % (PW + 200) + (PW + 200)) % (PW + 200) - 100;
    // 先铺底云影，再叠加蓬松多圆簇，绝非单个大白球！
    px(ctx, cx - rw * 0.7, by + 6, rw * 1.9, 18, "#38bdf8");
    pxCircle(ctx, cx - rw * 0.35, by + 5, rw * 0.45, "#7dd3fc");
    pxCircle(ctx, cx + rw * 0.25, by - 4, rw * 0.56, "#bae6fd");
    pxCircle(ctx, cx + rw * 0.80, by + 4, rw * 0.42, "#7dd3fc");
    pxCircle(ctx, cx + rw * 0.22, by - 10, rw * 0.38, "#e0f2fe");
  });

  // 高速空气流线尾迹
  for (let w = 0; w < 9; w++) {
    const wx = ((w * 63 - t * 190) % (PW + 80) + (PW + 80)) % (PW + 80) - 40;
    const wy = 90 + w * 46;
    px(ctx, wx, wy, 36, 1, "rgba(255,255,255,0.45)");
  }

  // 主角巨幅立体折纸白纸飞机（随音乐呼吸微倾滑翔！）
  const px0 = 184 + Math.sin(t * 1.9) * 14;
  const py0 = 292 + Math.cos(t * 2.4) * 12 - audio.bass * 6;
  const tilt = -0.24 + Math.sin(t * 1.8) * 0.06;
  ctx.save();
  ctx.translate(px0, py0);
  ctx.rotate(tilt);

  // 上主翼（明亮纯白）
  ctx.fillStyle = "#f8fafc";
  ctx.beginPath();
  ctx.moveTo(88, 0);
  ctx.lineTo(-76, -42);
  ctx.lineTo(-42, 4);
  ctx.closePath();
  ctx.fill();

  // 中央机身折痕暗影（立体几何层次）
  ctx.fillStyle = "#94a3b8";
  ctx.beginPath();
  ctx.moveTo(88, 0);
  ctx.lineTo(-42, 4);
  ctx.lineTo(-56, 26);
  ctx.closePath();
  ctx.fill();

  // 下翼面（受天空蓝反光）
  ctx.fillStyle = "#dbeafe";
  ctx.beginPath();
  ctx.moveTo(88, 0);
  ctx.lineTo(-56, 26);
  ctx.lineTo(-68, 42);
  ctx.lineTo(-22, 14);
  ctx.closePath();
  ctx.fill();

  // 翼尖阳光高光边
  pxLine(ctx, 88, 0, -76, -42, "#ffffff", 2);
  // 飞机后方轻盈白雾气流尾迹
  px(ctx, -118, 6, 46, 2, "rgba(255,255,255,0.52)");
  px(ctx, -138, -22, 34, 1, "rgba(255,255,255,0.38)");
  ctx.restore();

  glowAnchors.push({
    x: 0.76,
    y: 1.0 - 150 / PH,
    color: [1.0, 0.92, 0.72],
    power: 0.30 + 0.10 * audio.bass,
    r: 0.45,
    flare: 0.26,
  });
}

// ===========================================================================
// 统一注册表与分发器
// ===========================================================================
export const CLOSEUP_RENDERERS = {
  closeup_train_ticket: renderCloseupTrainTicket,
  closeup_rain_window: renderCloseupRainWindow,
  closeup_cassette_letter: renderCloseupCassetteLetter,
  closeup_guitar_strings: renderCloseupGuitarStrings,
  closeup_ferris_wheel: renderCloseupFerrisWheel,
  closeup_coffee_steam: renderCloseupCoffeeSteam,
  closeup_umbrella_puddle: renderCloseupUmbrellaPuddle,
  closeup_paper_plane_sky: renderCloseupPaperPlaneSky,
};

export function hasCloseupShot(closeupId) {
  return Boolean(closeupId && Object.prototype.hasOwnProperty.call(CLOSEUP_RENDERERS, closeupId));
}

export function renderCloseupShot(closeupId, ctx, t, audio, glowAnchors, script) {
  const fn = CLOSEUP_RENDERERS[closeupId];
  if (!fn) return false;
  fn(ctx, t, audio, glowAnchors, script);
  return true;
}
