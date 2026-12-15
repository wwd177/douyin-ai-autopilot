/**
 * Douyin Autopilot Studio v6.0 — HD-2D 8幕大师级剧情像素微电影引擎 (hd2d_pixel_engine.js)
 *
 * 专为 60~90 秒电影级叙事像素微电影 MV 打造：
 * 1. 大师级 8 幕起承转合完整戏剧弧光（伏笔 -> 初逢定情 -> 冲突泪别 -> 四季流转青丝成雪
 *    -> 戏腔狂澜双线奔赴 -> 0.2×子弹时间屏息相望 -> 白首相拥×水中黑发少年跨时空倒影 -> 举杯万灯银河落款）；
 * 2. 角色外观与表情情绪深化：
 *    - 支持 hairFrost (0.0 乌黑青丝 -> 1.0 满头霜雪白发) 实时动态渐白；
 *    - 支持 armorMode (玄甲红披风出征战袍)、brokenUmbrella (十年褪色旧伞)；
 *    - 9 种专属互动姿态：idle / walk / umbrella / pipa / hold_hand / lantern / jump / embrace(紧贴相拥) / toast(举杯敬月)；
 *    - 情绪气泡新增 heartbroken(碎心) / tear(泪滴) / cup(举杯) / music / heart / double_heart / lantern；
 * 3. 神级电影叙事视觉奇观：
 *    - 「岸上白发 vs 水中黑发少年」跨时空湖面镜面倒影（第1幕埋伏笔，第7幕相拥终极回收！）；
 *    - 「四季日月高速轮转」时间流逝蒙太奇（春梅 -> 夏萤 -> 秋枫 -> 冬雪，亲眼见证青丝染雪）；
 *    - 「0.2× 子弹时间飞雪悬浮」静默屏息名场面；
 *    - 「狼牙弯月 + 战火狼烟 + 180片斜风弯月飞花转场 + 东方水墨抽色→360°时空水波燃彩 + 暖金胶片漏光 + 星瀑烟花流星雨」；
 *    - 同步赋能 snow_pavilion / rain_station / sunset_seaside 三大 8 幕剧情像素剧场！
 */

import * as THREE from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { hasBespokeWorld, renderBespokeWorld } from "./bespoke_worlds.js";
import { hasCloseupShot, renderCloseupShot } from "./cinematic_shots.js";
import * as CinemaTransitions from "./cinema_transitions.js";
import * as TactileSurfaces from "./tactile_surfaces.js";

if (typeof window !== "undefined" && !window.CinemaTransitions) {
  window.CinemaTransitions = CinemaTransitions;
}
if (typeof window !== "undefined" && !window.TactileSurfaces) {
  window.TactileSurfaces = TactileSurfaces;
}

let OUT_W = 1920;
let OUT_H = 1080;
let PW = 640; // 高精逻辑像素宽 (默认 16:9: 640×360 -> 1920×1080；9:16: 360×640 -> 1080×1920)
let PH = 360;
const BASE_PW = 360;
const BASE_PH = 640;

// ---------------------------------------------------------------------------
// 1. 确定性随机、色彩混合 & 迪士尼 12 法则运动曲线
// ---------------------------------------------------------------------------
function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
const lerp = (a, b, t) => a + (b - a) * t;
const smoothstep = (a, b, x) => {
  const t = clamp((x - a) / Math.max(1e-6, b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
const easeOutCubic = (t) => 1 - Math.pow(1 - clamp(t, 0, 1), 3);
const easeInOutCubic = (t) => {
  const x = clamp(t, 0, 1);
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
};
const easeOutQuint = (t) => 1 - Math.pow(1 - clamp(t, 0, 1), 5);
const easeOutBack = (t, s = 1.85) => {
  const x = clamp(t, 0, 1) - 1;
  return 1 + (s + 1) * x * x * x + s * x * x;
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
    if (e2 > -dy) {
      err -= dy;
      ax += sx;
    }
    if (e2 < dx) {
      err += dx;
      ay += sy;
    }
  }
}

function getAudioSample(envelope, frameIdx) {
  if (!envelope || !envelope.bass || !envelope.bass.length) {
    const t = frameIdx / 30;
    const beat = Math.pow(0.5 + 0.5 * Math.sin(t * Math.PI * 2.4), 4);
    const bands = new Array(16).fill(0).map((_, k) =>
      clamp(0.32 + 0.45 * Math.abs(Math.sin(t * (2.0 + k * 0.3) + k * 0.4)), 0.1, 1.0)
    );
    return {
      bass: 0.4 + 0.45 * beat,
      mid: 0.5 + 0.32 * Math.sin(t * 1.8),
      high: 0.35 + 0.32 * Math.cos(t * 2.9),
      rms: 0.48 + 0.28 * beat,
      kick: beat > 0.78 ? beat : 0.0,
      bands,
    };
  }
  const i = clamp(Math.floor(frameIdx), 0, envelope.bass.length - 1);
  const rawBands = (envelope.bands && envelope.bands[i]) || new Array(16).fill(0.42);
  return {
    bass: clamp(Number(envelope.bass[i]) || 0, 0, 1.3),
    mid: clamp(Number(envelope.mid[i]) || 0, 0, 1.3),
    high: clamp(Number(envelope.high[i]) || 0, 0, 1.3),
    rms: clamp(Number(envelope.rms[i]) || 0, 0, 1.3),
    kick: clamp(Number(envelope.kick[i]) || 0, 0, 1.2),
    bands: rawBands.map((v) => clamp(Number(v) || 0, 0, 1.3)),
  };
}

// ---------------------------------------------------------------------------
// 2. 8幕电影导演级时间轴与摄像机/转场编排器（严格映射 60s 完整音乐结构！）
//    支持任意时长按比例自适应映射，60s 时每幕精确卡点：
//    Act1 [0.000, 0.148]: 0.0s  ~ 8.9s  白首孤影·焚香观镜
//    Act2 [0.148, 0.292]: 8.9s  ~ 17.5s 拾年前·红梅初逢与月下抚琴
//    Act3 [0.292, 0.437]: 17.5s ~ 26.2s 突变·烽烟披甲泪别（情感刀！）
//    Act4 [0.437, 0.590]: 26.2s ~ 35.4s 沧桑·四季流转青丝染雪刻石碑
//    Act5 [0.590, 0.793]: 35.4s ~ 47.6s 轮回·戏腔急奏双线奔赴与时空燃彩
//    Act6 [0.793, 0.880]: 47.6s ~ 52.8s 静默·古筝骤停 0.2×子弹时间屏息相望
//    Act7 [0.880, 0.953]: 52.8s ~ 57.2s 重逢·狼牙月白首相拥（水中现少年倒影！）
//    Act8 [0.953, 1.000]: 57.2s ~ 60.0s 尾声·举杯敬风雪万灯银河电影落款
// ---------------------------------------------------------------------------
const ACT_BOUNDS = [0.0, 0.148, 0.292, 0.437, 0.590, 0.793, 0.880, 0.953, 1.0];

function getActInfo(prog) {
  for (let i = 0; i < 8; i++) {
    if (prog < ACT_BOUNDS[i + 1] || i === 7) {
      const a0 = ACT_BOUNDS[i];
      const a1 = ACT_BOUNDS[i + 1];
      return {
        act: i + 1, // 1..8
        u: clamp((prog - a0) / Math.max(1e-5, a1 - a0), 0, 1),
      };
    }
  }
  return { act: 8, u: 1.0 };
}

const DEFAULT_DIRECTOR_CFG = {
  directorStyle: "shinkai_makoto",
  gradeId: 0,
  tyndallScale: 1.25,
  rollScale: 1.0,
  letterboxScale: 1.0,
  stepPrint: 0.0,
  whipPanEnabled: false,
  vertigoStrength: 0.0,
  inkBias: 0.0,
  vignetteBoost: 0.0,
  r4MaxSlams: 2,
  slamTimesSec: [],
};

function evaluateMasterDirector(prog, t, audio, posterMode, dCfg = DEFAULT_DIRECTOR_CFG) {
  const dc = Object.assign({}, DEFAULT_DIRECTOR_CFG, dCfg || {});
  if (posterMode) {
    return {
      act: 7,
      actU: 0.55,
      zoom: 1.24,
      panX: 0.0,
      panY: -0.025,
      roll: 0.0,
      shakeX: 0.0,
      shakeY: 0.0,
      petalWipe: 0.0,
      rippleProg: 0.0,
      inkDesat: dc.inkBias * 0.4,
      tyndallBurst: 0.26 * dc.tyndallScale,
      radialBlur: 0.0,
      lightLeak: 0.0,
      letterbox: 0.0,
      anamorphicBoost: 0.65,
      lightningFlash: 0.0,
      slowMoFactor: 1.0,
      whipPan: 0.0,
      vertigo: dc.vertigoStrength * 0.35,
      filmGrade: dc.gradeId,
      vignetteBoost: dc.vignetteBoost,
      endFade: 0.0,
    };
  }

  const { act, u } = getActInfo(prog);
  let zoom = 1.0;
  let panX = 0.0;
  let panY = 0.0;
  let roll = 0.0;
  let anamorphicBoost = 0.30;
  let inkDesat = 0.0;
  let rippleProg = 0.0;
  let tyndallBurst = 0.14;
  let radialBlur = 0.0;
  let lightLeak = 0.0;
  let lightningFlash = 0.0;
  let slowMoFactor = 1.0;

  if (act === 1) {
    // 序·白首孤影：高空星月缓慢俯摇 -> 缓缓推向水中少年幻影倒影！
    const down = easeInOutCubic(clamp(u / 0.48, 0, 1));
    const lookWater = easeInOutCubic(clamp((u - 0.52) / 0.42, 0, 1));
    panY = lerp(0.15, -0.03, down) - 0.055 * lookWater;
    zoom = 1.04 + 0.30 * lookWater;
    anamorphicBoost = 0.35;
  } else if (act === 2) {
    // 拾年前·红梅初逢与抚琴：温柔推镜至递伞特写 (1.46×)，后半段轻摇展示琵琶流体光带
    const push = easeInOutCubic(clamp(u / 0.48, 0, 1));
    const sway = Math.sin(u * Math.PI * 1.4) * 0.03;
    zoom = 1.08 + 0.38 * push;
    panX = sway;
    panY = lerp(0.02, -0.045, push);
    roll = Math.sin(u * Math.PI) * 0.012;
    anamorphicBoost = 0.42 + 0.38 * audio.mid;
  } else if (act === 3) {
    // 突变·烽烟别离：雷光闪耀 + 离别瞬间反向绝望拉远镜头（Pull-Back）+ 逐渐抽色为冰冷东方水墨黑白！
    const pull = easeInOutCubic(clamp((u - 0.42) / 0.55, 0, 1));
    zoom = lerp(1.38, 1.04, pull);
    panX = lerp(-0.02, 0.05, u);
    panY = -0.035;
    roll = -0.022 * Math.sin(u * Math.PI);
    // 闪电在 u≈0.08 与 u≈0.44 瞬间劈亮天空
    lightningFlash = Math.exp(-Math.pow((u - 0.08) * 32, 2)) * 0.85 + Math.exp(-Math.pow((u - 0.44) * 28, 2)) * 0.7;
    // 少年转身踏入风雪后，画面缓缓抽色成悲怆水墨黑白
    inkDesat = smoothstep(0.55, 0.92, u) * 0.86;
  } else if (act === 4) {
    // 沧桑·四季流转青丝染雪：从水墨缓慢回温 -> 1.54× 屏息推近特写见证乌发染白与刻碑金光！
    const dolly = easeInOutCubic(u);
    zoom = 1.06 + 0.48 * dolly;
    panX = lerp(0.03, -0.01, dolly);
    panY = lerp(0.01, -0.05, dolly);
    inkDesat = (1.0 - smoothstep(0.0, 0.25, u)) * 0.65;
    anamorphicBoost = 0.35 + 0.45 * smoothstep(0.5, 1.0, u);
  } else if (act === 5) {
    // 轮回·戏腔急奏双线奔赴：副歌核爆！跟拍横移 + 荷式微倾 3.2° + 节奏推镜狂飙！
    const subCut = Math.floor(u * 4.0); // 4 个极富张力的 3 秒双线电影切镜
    const subU = (u * 4.0) - subCut;
    zoom = 1.20 + 0.26 * Math.sin(subU * Math.PI) + 0.06 * audio.bass;
    panX = subCut % 2 === 0 ? lerp(-0.09, 0.09, subU) : lerp(0.06, -0.06, subU);
    panY = -0.04;
    roll = (subCut % 2 === 0 ? 1 : -1) * 0.036 * Math.sin(subU * Math.PI);
    anamorphicBoost = 0.62 + 0.55 * audio.kick;
  } else if (act === 6) {
    // 静默·古筝骤停 0.2× 子弹时间屏息相望：极度丝滑慢推至 1.58× 双人特写，万物近乎静止！
    slowMoFactor = 0.18;
    const hold = easeInOutCubic(u);
    zoom = lerp(1.16, 1.58, hold);
    panX = 0.0;
    panY = lerp(-0.02, -0.055, hold);
    roll = 0.0;
    tyndallBurst = 0.22 + 0.35 * hold;
    anamorphicBoost = 0.55 + 0.35 * hold;
  } else if (act === 7) {
    // 重逢·狼牙月白首相拥（水中现黑发少年倒影！）：微微俯拍连带展示岸上相拥与水中少年倒影！
    const embracePush = easeInOutCubic(clamp(u / 0.55, 0, 1));
    zoom = lerp(1.44, 1.24, embracePush);
    panX = 0.0;
    panY = lerp(-0.05, -0.075, embracePush); // 稍微下移露出清澈的水中黑发少年倒影彩蛋！
    tyndallBurst = 0.32 + 0.25 * Math.sin(u * Math.PI);
    anamorphicBoost = 0.72;
  } else {
    // 尾声·举杯敬风雪万灯银河落款：随祈愿大天灯仰摇升空（Crane Up），烟花流星满屏！
    const lift = easeInOutCubic(u);
    zoom = lerp(1.22, 1.0, lift);
    panY = lerp(-0.04, 0.14, lift);
    tyndallBurst = 0.30;
    anamorphicBoost = 0.85;
  }

  // 三大高能无缝特殊转场精准触发窗口：
  // 转场 A（Act1 -> Act2 穿越回十年前，prog ∈ [0.128, 0.168]）：180片弯月红梅飞花风暴斜扫遮罩！
  const petalWipe = prog >= 0.128 && prog <= 0.168
    ? clamp((prog - 0.128) / 0.040, 0, 1)
    : 0.0;

  // 转场 B（Act4 -> Act5 戏腔高潮大爆发，prog ∈ [0.572, 0.622]）：水墨抽色蓄力 -> 360° GPU 径向水波折射 + 丁达尔旋焦燃彩核爆！
  if (prog >= 0.570 && prog <= 0.625) {
    const tu = (prog - 0.570) / 0.055;
    if (tu < 0.36) {
      inkDesat = Math.max(inkDesat, smoothstep(0.0, 0.32, tu) * 0.96);
      zoom *= 1.0 - 0.08 * smoothstep(0.0, 0.36, tu);
      radialBlur = smoothstep(0.1, 0.36, tu) * 0.40;
    } else {
      const bu = (tu - 0.36) / 0.64;
      rippleProg = clamp(bu, 0.001, 1.0);
      inkDesat = (1.0 - smoothstep(0.0, 0.65, bu)) * 0.95;
      tyndallBurst = 0.24 + Math.sin(bu * Math.PI) * 1.25;
      radialBlur = (1.0 - bu) * 0.75;
      zoom *= 1.0 + 0.11 * Math.sin(bu * Math.PI);
    }
  }

  // 转场 C（Act6 -> Act7 慢动作相望切入白首相拥瞬间，prog ∈ [0.862, 0.898]）：暖金电影胶片漏光温情溶解！
  if (prog >= 0.862 && prog <= 0.898) {
    lightLeak = Math.sin(((prog - 0.862) / 0.036) * Math.PI);
  }
  // 额外微漏光（Act2 -> Act3 与 Act3 -> Act4 柔化呼吸）
  if (prog >= 0.280 && prog <= 0.304) {
    lightLeak = Math.max(lightLeak, Math.sin(((prog - 0.280) / 0.024) * Math.PI) * 0.45);
  }

  // 强低音鼓点与 R4 审美防狂震护栏（整画面大 Slam 冲击严格限定在最强 Hit 窗口，绝不逐拍狂震！）
  const slamList = Array.isArray(dc.slamTimesSec) && dc.slamTimesSec.length > 0 ? dc.slamTimesSec : [];
  let inSlamWindow = true;
  if (slamList.length > 0) {
    inSlamWindow = slamList.some((st) => Math.abs(t - Number(st)) <= 0.18);
  }
  const rawKick = act === 6 ? 0.0 : (audio.kick > 0.36 ? (audio.kick - 0.36) * 1.45 : 0.0);
  const kickImpact = inSlamWindow ? rawKick : 0.0;
  const shakeAmt = kickImpact * (act === 5 ? 0.008 : act === 3 ? 0.005 : 0.0025);
  const shakeX = Math.sin(t * 53.0) * shakeAmt;
  const shakeY = Math.cos(t * 47.0) * shakeAmt;
  radialBlur = Math.max(radialBlur, kickImpact * (act === 5 ? 0.24 : 0.06));

  // 大师级光学通道叠加：
  // 1) 韦斯·安德森/诺兰高速甩镜 Whip Pan（Act5 戏腔 4 段双线蒙太奇每次空间切镜自动爆发丝滑横向甩镜！）
  let whipPan = 0.0;
  if (act === 5) {
    const cutPos = u * 4.0;
    for (let c = 1; c <= 3; c++) {
      const dist = Math.abs(cutPos - c);
      if (dist < 0.095) {
        const w = Math.cos((dist / 0.095) * Math.PI * 0.5);
        whipPan = Math.max(whipPan, w * 0.92);
        // 甩镜前瞬向目标方向加速甩出，切镜后顺势制动落位（符合迪士尼 Anticipation + Follow Through）
        panX += (cutPos < c ? 0.055 : -0.055) * w * (c % 2 === 1 ? 1 : -1);
      }
    }
  }
  if (dc.whipPanEnabled) {
    for (let bi = 1; bi <= 7; bi++) {
      const dist = Math.abs(prog - ACT_BOUNDS[bi]);
      if (dist < 0.011) {
        whipPan = Math.max(whipPan, Math.cos((dist / 0.011) * Math.PI * 0.5));
      }
    }
  }

  // 2) 希区柯克 Dolly Zoom 光学心理拉伸（在第3幕烽烟转身离别泪点自动爆发心理失重感！）
  let vertigo = dc.vertigoStrength > 0.01
    ? dc.vertigoStrength * (act === 3 || act === 5 || act === 6 ? (0.55 + 0.45 * Math.sin(u * Math.PI)) : 0.35)
    : 0.0;
  if (act === 3 && u >= 0.36 && u <= 0.92) {
    const vu = (u - 0.36) / 0.56;
    vertigo = Math.max(vertigo, Math.sin(vu * Math.PI) * 0.24);
  }

  // 3) 王家卫梦境胶片微残影（全局预设或在 Act6 0.18× 古筝子弹时间自动轻柔浮现如梦似幻！）
  const dreamStepPrint = act === 6 ? Math.sin(u * Math.PI) * 0.28 : 0.0;

  roll *= dc.rollScale;
  tyndallBurst *= dc.tyndallScale;
  inkDesat = clamp(Math.max(inkDesat, dc.inkBias * (act === 3 || act === 4 ? 1.45 : 0.85)), 0, 0.96);

  // 宽银幕上下黑边开合呼吸（序幕开合、子弹时间收窄制造胶片窒息感、尾幕优雅闭合）
  const openBar = 1.0 - smoothstep(0.01, 0.06, prog);
  const slowBar = act === 6 ? Math.sin(u * Math.PI) * 0.55 : 0.0;
  const closeBar = smoothstep(0.92, 0.99, prog);
  const letterbox = clamp((Math.max(openBar * 0.9, slowBar, closeBar * 1.0) + 0.24) * dc.letterboxScale, 0, 1.25);

  // 影片最后 1.2 秒温柔渐暗电影尾声
  const endFade = smoothstep(0.978, 1.0, prog);

  return {
    act,
    actU: u,
    zoom,
    panX,
    panY,
    roll,
    shakeX,
    shakeY,
    petalWipe,
    rippleProg,
    inkDesat,
    tyndallBurst,
    radialBlur,
    lightLeak,
    letterbox,
    anamorphicBoost,
    lightningFlash,
    slowMoFactor,
    whipPan,
    vertigo,
    dreamStepPrint,
    filmGrade: dc.gradeId,
    vignetteBoost: dc.vignetteBoost,
    endFade,
  };
}

// ---------------------------------------------------------------------------
// 2B. Studio v7.0 一歌一世界专属呼吸运镜器（拒绝套用古风闪电/红梅花瓣/固定8幕模具！）
// ---------------------------------------------------------------------------
function evaluateBespokeCamera(prog, t, audio, posterMode, dCfg = DEFAULT_DIRECTOR_CFG, storyScript = null) {
  const dc = Object.assign({}, DEFAULT_DIRECTOR_CFG, dCfg || {});
  const world = (storyScript && storyScript.world) || "subway_empty_seat";
  const phases = (storyScript && storyScript.phases) || {};
  const introEnd = clamp(Number(phases.intro_end || 0.16), 0.08, 0.25);
  const climaxStart = clamp(Number(phases.climax_start || 0.38), 0.20, 0.56);
  const climaxPeak = clamp(Number(phases.climax_peak || 0.68), climaxStart + 0.10, 0.85);
  const outroStart = clamp(Number(phases.outro_start || 0.88), climaxPeak + 0.05, 0.95);

  if (posterMode) {
    // 定制世界纯净封面保持 1.05× 舒展完整构图，充分展现每个世界独特的建筑/车厢/窗景/天台透视
    return {
      act: 7,
      actU: 0.55,
      zoom: 1.05,
      panX: 0.0,
      panY: 0.0,
      roll: 0.0,
      shakeX: 0.0,
      shakeY: 0.0,
      petalWipe: 0.0,
      rippleProg: 0.0,
      inkDesat: dc.inkBias * 0.25,
      tyndallBurst: (world === "seaside_highway_ride" || world === "classroom_summer_window" ? 0.30 : 0.16) * dc.tyndallScale,
      radialBlur: 0.0,
      lightLeak: 0.0,
      letterbox: 0.0,
      anamorphicBoost: 0.55,
      lightningFlash: 0.0,
      slowMoFactor: 1.0,
      whipPan: 0.0,
      vertigo: 0.0,
      dreamStepPrint: 0.0,
      filmGrade: dc.gradeId,
      vignetteBoost: dc.vignetteBoost * 0.85,
      endFade: 0.0,
    };
  }

  // 按音频真实能量段落平滑呼吸运镜，各世界独有电影机位语言
  const climaxBell = smoothstep(climaxStart - 0.05, climaxPeak, prog) * (1.0 - smoothstep(outroStart, 1.0, prog) * 0.6);
  let zoom = 1.02;
  let panX = 0.0;
  let panY = 0.0;
  let roll = 0.0;
  let tyndallBurst = 0.12;
  let anamorphicBoost = 0.38 + 0.30 * climaxBell;
  let lightLeak = 0.0;

  if (world === "subway_empty_seat") {
    // 地铁内景：克制缓慢推镜至靠窗空座位，副歌微倾摇晃模拟车厢行进感
    zoom = 1.02 + 0.12 * smoothstep(introEnd, climaxPeak, prog) - 0.05 * smoothstep(outroStart, 1.0, prog);
    panX = Math.sin(prog * Math.PI * 1.3) * 0.024;
    panY = lerp(0.015, -0.022, smoothstep(0.2, 0.8, prog));
    roll = Math.sin(t * 0.9) * 0.006 * dc.rollScale;
    tyndallBurst = 0.10 + 0.12 * climaxBell;
  } else if (world === "seaside_highway_ride") {
    // 海岸公路：低机位跟拍推拉 + 破晓冲破乌云时强丁达尔圣光绽放
    zoom = 1.03 + 0.15 * climaxBell + 0.03 * audio.bass;
    panX = lerp(-0.028, 0.026, smoothstep(0.12, 0.88, prog));
    panY = lerp(0.025, -0.015, climaxBell);
    roll = Math.sin(prog * Math.PI * 2.0) * 0.014 * dc.rollScale;
    tyndallBurst = 0.18 + 0.42 * climaxBell;
    anamorphicBoost = 0.48 + 0.42 * climaxBell;
  } else if (world === "classroom_summer_window") {
    // 午后教室窗边：极温柔斜阳呼吸缓推 + 纸飞机起飞时轻柔微仰
    zoom = 1.02 + 0.13 * smoothstep(0.10, 0.72, prog) - 0.06 * smoothstep(0.78, 1.0, prog);
    panX = lerp(0.022, -0.018, smoothstep(0.15, 0.85, prog));
    panY = lerp(-0.015, 0.025, smoothstep(climaxStart, 0.92, prog));
    roll = Math.sin(prog * Math.PI) * 0.008 * dc.rollScale;
    tyndallBurst = 0.22 + 0.34 * climaxBell;
  } else if (world === "rooftop_city_dawn") {
    // 深夜天台俯瞰：由高楼夜空缓缓俯视灯海，黎明将至时优雅拉阔视野
    zoom = 1.12 - 0.09 * smoothstep(0.0, 0.45, prog) + 0.09 * smoothstep(climaxStart, climaxPeak, prog) - 0.07 * smoothstep(outroStart, 1.0, prog);
    panX = Math.sin(prog * Math.PI * 1.1) * 0.020;
    panY = lerp(0.035, -0.018, smoothstep(0.0, 0.65, prog));
    tyndallBurst = 0.14 + 0.26 * smoothstep(0.70, 0.98, prog);
  } else {
    // 零点便利店雨巷 & 任意单曲 customRenderer：左暖橱窗到右冷路口电影横摇
    zoom = 1.03 + 0.12 * climaxBell;
    panX = lerp(-0.026, 0.024, smoothstep(0.12, 0.85, prog));
    panY = lerp(0.012, -0.018, climaxBell);
    roll = Math.sin(prog * Math.PI) * 0.007 * dc.rollScale;
    tyndallBurst = 0.14 + 0.20 * climaxBell;
  }

  // 在主歌进副歌与情绪转折点加入极温柔的电影暖金漏光呼吸（绝不暴力切场）
  if (Math.abs(prog - climaxStart) < 0.026) {
    lightLeak = Math.cos(((prog - climaxStart) / 0.026) * Math.PI * 0.5) * 0.52;
  } else if (Math.abs(prog - outroStart) < 0.022) {
    lightLeak = Math.cos(((prog - outroStart) / 0.022) * Math.PI * 0.5) * 0.35;
  }

  // R4 防抖护栏下的轻盈鼓点脉冲
  const slamList = Array.isArray(dc.slamTimesSec) && dc.slamTimesSec.length > 0 ? dc.slamTimesSec : [];
  const inSlam = slamList.length > 0 ? slamList.some((st) => Math.abs(t - Number(st)) <= 0.16) : false;
  const kickImpact = inSlam && audio.kick > 0.40 ? (audio.kick - 0.40) * 1.2 : 0.0;
  const shakeAmt = kickImpact * 0.004;
  const shakeX = Math.sin(t * 49.0) * shakeAmt;
  const shakeY = Math.cos(t * 43.0) * shakeAmt;

  const openBar = 1.0 - smoothstep(0.01, 0.06, prog);
  const closeBar = smoothstep(0.93, 0.99, prog);
  const letterbox = clamp((Math.max(openBar * 0.85, closeBar * 0.95) + 0.22) * dc.letterboxScale, 0, 1.15);
  const endFade = smoothstep(0.976, 1.0, prog);

  const act = prog < introEnd ? 1 : prog < climaxStart ? 2 : prog < climaxPeak ? 5 : prog < outroStart ? 7 : 8;
  return {
    act,
    actU: prog,
    zoom,
    panX,
    panY,
    roll,
    shakeX,
    shakeY,
    petalWipe: 0.0,
    rippleProg: 0.0,
    inkDesat: clamp(dc.inkBias * 0.45, 0, 0.65),
    tyndallBurst: tyndallBurst * dc.tyndallScale,
    radialBlur: kickImpact * 0.10,
    lightLeak,
    letterbox,
    anamorphicBoost,
    lightningFlash: 0.0,
    slowMoFactor: 1.0,
    whipPan: 0.0,
    vertigo: clamp(dc.vertigoStrength * 0.42 * climaxBell, 0, 0.22),
    dreamStepPrint: 0.0,
    filmGrade: dc.gradeId,
    vignetteBoost: dc.vignetteBoost,
    endFade,
  };
}

// ---------------------------------------------------------------------------
// 3. 高精像素小人精灵与 9 大大师级剧情互动姿态（支持青丝渐白 hairFrost、玄甲披风、相拥、举杯、心碎气泡）
// ---------------------------------------------------------------------------
function drawPixelBubble(ctx, cx, bottomY, iconType, popProgress, t) {
  if (popProgress <= 0.02) return;
  const sc = easeOutBack(clamp(popProgress, 0, 1), 1.9);
  const bob = Math.round(Math.sin(t * 5.2) * 1.5);
  const x = Math.round(cx);
  const y = Math.round(bottomY - 12 * sc + bob);

  const w = Math.max(12, Math.round(22 * sc));
  const h = Math.max(10, Math.round(17 * sc));
  const left = x - Math.floor(w / 2);
  const top = y - h;

  px(ctx, left + 1, top - 1, w - 2, h + 2, "#1e1b2e");
  px(ctx, left - 1, top + 1, w + 2, h - 2, "#1e1b2e");
  px(ctx, left, top, w, h, "#fff7ed");
  px(ctx, left + 1, top + 1, w - 2, 2, "#ffffff");
  px(ctx, x - 2, top + h, 5, 2, "#1e1b2e");
  px(ctx, x - 1, top + h, 3, 2, "#fff7ed");
  px(ctx, x, top + h + 2, 1, 1, "#1e1b2e");

  if (sc < 0.65) return;
  const icx = x;
  const icy = top + Math.floor(h / 2);

  if (iconType === "heart" || iconType === "double_heart") {
    const drawMiniHeart = (hx, hy, col, hi) => {
      px(ctx, hx - 3, hy - 2, 2, 2, col);
      px(ctx, hx + 1, hy - 2, 2, 2, col);
      px(ctx, hx - 4, hy - 1, 9, 3, col);
      px(ctx, hx - 3, hy + 2, 7, 1, col);
      px(ctx, hx - 2, hy + 3, 5, 1, col);
      px(ctx, hx - 1, hy + 4, 3, 1, col);
      px(ctx, hx, hy + 5, 1, 1, col);
      px(ctx, hx - 3, hy - 1, 1, 1, hi);
    };
    const pulse = Math.sin(t * 9.0) > 0.35 ? 1 : 0;
    if (iconType === "double_heart") {
      drawMiniHeart(icx - 4, icy - 1 - pulse, "#f43f5e", "#fecdd3");
      drawMiniHeart(icx + 4, icy + 1 + pulse, "#fb7185", "#fff1f2");
    } else {
      drawMiniHeart(icx, icy - 1 - pulse, "#f43f5e", "#fecdd3");
    }
  } else if (iconType === "broken_heart") {
    // 裂成两半的像素心碎图标 💔（离别虐心神器！）
    px(ctx, icx - 5, icy - 2, 4, 3, "#e11d48");
    px(ctx, icx - 4, icy + 1, 3, 2, "#e11d48");
    px(ctx, icx - 2, icy + 3, 2, 1, "#e11d48");
    px(ctx, icx + 1, icy - 2, 4, 3, "#9f1239");
    px(ctx, icx + 2, icy + 1, 3, 2, "#9f1239");
    px(ctx, icx + 1, icy + 3, 2, 1, "#9f1239");
    // 裂纹高光
    px(ctx, icx, icy - 2, 1, 2, "#fff7ed");
    px(ctx, icx - 1, icy, 1, 2, "#fff7ed");
    px(ctx, icx, icy + 2, 1, 2, "#fff7ed");
  } else if (iconType === "tear") {
    // 晶莹泪滴 💧
    px(ctx, icx, icy - 4, 1, 2, "#38bdf8");
    px(ctx, icx - 1, icy - 2, 3, 2, "#38bdf8");
    px(ctx, icx - 2, icy, 5, 3, "#0ea5e9");
    px(ctx, icx - 1, icy + 3, 3, 1, "#0284c7");
    px(ctx, icx - 1, icy, 1, 2, "#e0f2fe");
  } else if (iconType === "cup") {
    // 古风白玉酒盏 🍶
    px(ctx, icx - 3, icy - 2, 7, 4, "#f59e0b");
    px(ctx, icx - 2, icy - 1, 5, 2, "#fef08a");
    px(ctx, icx - 1, icy + 2, 3, 2, "#b45309");
    px(ctx, icx - 3, icy + 4, 7, 1, "#92400e");
  } else if (iconType === "note") {
    px(ctx, icx - 4, icy + 1, 3, 3, "#0284c7");
    px(ctx, icx + 2, icy, 3, 3, "#e11d48");
    px(ctx, icx - 2, icy - 5, 1, 7, "#0284c7");
    px(ctx, icx + 4, icy - 6, 1, 7, "#e11d48");
    px(ctx, icx - 2, icy - 6, 7, 2, "#7c3aed");
  } else if (iconType === "exclaim") {
    px(ctx, icx - 1, icy - 5, 3, 7, "#f59e0b");
    px(ctx, icx, icy - 5, 1, 6, "#fef08a");
    px(ctx, icx - 1, icy + 3, 3, 2, "#f59e0b");
  } else if (iconType === "snow") {
    px(ctx, icx, icy - 4, 1, 9, "#38bdf8");
    px(ctx, icx - 4, icy, 9, 1, "#38bdf8");
    px(ctx, icx - 2, icy - 2, 1, 1, "#bae6fd");
    px(ctx, icx + 2, icy - 2, 1, 1, "#bae6fd");
    px(ctx, icx - 2, icy + 2, 1, 1, "#bae6fd");
    px(ctx, icx + 2, icy + 2, 1, 1, "#bae6fd");
  } else if (iconType === "lantern") {
    px(ctx, icx - 3, icy - 4, 7, 8, "#f59e0b");
    px(ctx, icx - 2, icy - 3, 5, 6, "#fef08a");
    px(ctx, icx - 1, icy - 1, 3, 3, "#ffffff");
    px(ctx, icx - 2, icy + 4, 5, 1, "#92400e");
  } else {
    const step = Math.floor(t * 4.5) % 4;
    for (let k = 0; k < 3; k++) {
      px(ctx, icx - 5 + k * 4, icy - 1, 2, 2, k < step ? "#fb7185" : "#94a3b8");
    }
  }
}

function drawPixelUmbrella(ctx, cx, topY, style = "paper", tilt = 0, weathered = false) {
  const x = Math.round(cx);
  const y = Math.round(topY);
  const shift = Math.round(tilt * 3);

  pxLine(ctx, x, y + 6, x - shift, y + 32, style === "paper" ? "#78350f" : "#94a3b8", 2);
  px(ctx, x - shift - 1, y + 32, 3, 2, "#451a03");

  const mainCol = style === "paper" ? (weathered ? "#e7dcc8" : "#fef3c7") : "rgba(186,230,253,0.75)";
  const shadeCol = style === "paper" ? (weathered ? "#b48a5a" : "#f59e0b") : "rgba(56,189,248,0.68)";
  const rimCol = style === "paper" ? (weathered ? "#9f3a4a" : "#be123c") : "#e0f2fe";
  const outline = "#1e1b2e";

  const rows = [
    [-4, 9], [-10, 21], [-16, 33], [-21, 43], [-24, 49], [-26, 53], [-27, 55],
  ];
  rows.forEach(([ox, w], idx) => {
    const ry = y + idx;
    px(ctx, x + ox - 1, ry, w + 2, 1, outline);
    px(ctx, x + ox, ry, w, 1, idx < 2 ? "#fffbeb" : idx < 5 ? mainCol : shadeCol);
  });
  px(ctx, x - 27, y + 7, 55, 2, rimCol);
  px(ctx, x - 28, y + 9, 57, 1, outline);
  px(ctx, x - 1, y - 2, 3, 3, rimCol);
  for (let rib = -18; rib <= 18; rib += 9) {
    pxLine(ctx, x, y + 1, x + rib, y + 7, "rgba(180,83,9,0.55)", 1);
  }
}

function drawHD2DCharacter(ctx, footX, footY, opts) {
  const {
    variant = "scholar_white",
    facing = 1,
    pose = "idle",
    walkPhase = 0,
    t = 0,
    audio = { bass: 0.4, mid: 0.4, kick: 0 },
    blush = false,
    hairFrost = 0.0, // 0.0 乌黑青丝 -> 1.0 满头霜白「发如雪」！
    armorMode = false, // 边关战袍+绯红披风（第3/5幕戏剧冲突）
    umbrellaWeathered = false,
    bubble = null,
    bubblePop = 0,
    bubbleLift = 0,
  } = opts;

  const isWalking = pose === "walk" || (pose === "hold_hand" && walkPhase > 0);
  const isJumping = pose === "jump";
  const stepSin = isWalking ? Math.sin(walkPhase) : 0;
  const bobY = isJumping
    ? -Math.round(Math.abs(Math.sin(t * 6.5)) * 9)
    : isWalking
      ? -Math.round(Math.abs(Math.cos(walkPhase)) * 2.2)
      : Math.round(Math.sin(t * 2.6 + (facing > 0 ? 0 : 1.7)) * 0.65);

  const cx = Math.round(footX);
  const fy = Math.round(footY + bobY);

  const STYLES = {
    scholar_white: {
      outline: "#111827", skin: "#fde6d2", skinShade: "#e7b99a",
      hairDark: "#1e293b", hairDarkHi: "#475569",
      coat: armorMode ? "#1e293b" : "#f1f5f9",
      coatShade: armorMode ? "#0f172a" : "#cbd5e1",
      trim: armorMode ? "#f59e0b" : "#38bdf8",
      sash: armorMode ? "#9f1239" : "#1d4ed8",
      ribbon: armorMode ? "#e11d48" : "#7dd3fc",
      boot: "#1e293b",
      longHair: false, hairpin: null,
    },
    maiden_crimson: {
      outline: "#1f1224", skin: "#ffeadb", skinShade: "#eebca3",
      hairDark: "#1b1426", hairDarkHi: "#4c3563",
      coat: "#e11d48", coatShade: "#9f1239",
      trim: "#fde68a", sash: "#fff1f2", ribbon: "#fda4af", boot: "#4c0519",
      longHair: true, hairpin: "#fde047",
    },
    modern_boy: {
      outline: "#0f172a", skin: "#fde4cf", skinShade: "#e2b292",
      hairDark: "#1e293b", hairDarkHi: "#64748b",
      coat: "#334155", coatShade: "#1e293b",
      trim: "#38bdf8", sash: "#f59e0b", ribbon: "#38bdf8", boot: "#0f172a",
      longHair: false, hairpin: null,
    },
    modern_girl: {
      outline: "#1e1b2e", skin: "#ffece0", skinShade: "#ebbaa0",
      hairDark: "#3b1d2e", hairDarkHi: "#7c3f58",
      coat: "#fef3c7", coatShade: "#fcd34d",
      trim: "#fb7185", sash: "#f43f5e", ribbon: "#fb7185", boot: "#451a03",
      longHair: true, hairpin: "#fb7185",
    },
  };
  const st = STYLES[variant] || STYLES.scholar_white;
  // 实时发色渐白算法（从乌黑青丝到璀璨霜白「发如雪」！）
  const hairCol = lerpHex(st.hairDark, "#e2e8f0", hairFrost);
  const hairHiCol = lerpHex(st.hairDarkHi, "#ffffff", hairFrost);

  // 接地投影
  ctx.fillStyle = "rgba(4, 7, 18, 0.44)";
  ctx.fillRect(cx - 10, Math.round(footY) - 1, 20, 3);
  ctx.fillRect(cx - 7, Math.round(footY) + 1, 14, 1);

  const wind = Math.sin(t * 3.6 + cx * 0.04) * 2.8 + (isWalking ? -facing * 4.8 : -facing * 2.2);

  // 战甲出征绯红长披风（第3/5幕大风猎猎飘扬！）
  if (armorMode) {
    for (let c = 0; c < 18; c++) {
      const cw = Math.round((wind * 1.6 - facing * 4.0) * (c / 16) + Math.sin(t * 7.5 - c * 0.4) * 1.8);
      px(ctx, cx - facing * 4 + cw - 3, fy - 24 + c, 7 + Math.floor(c * 0.25), 2, c % 3 === 0 ? "#be123c" : "#881337");
    }
  }

  // 物理飘动长发（支持渐白霜发，发梢先白再染满头！）
  if (st.longHair) {
    for (let seg = 0; seg < 16; seg++) {
      const segFrost = clamp(hairFrost * 1.35 - (1.0 - seg / 15) * 0.35, 0, 1);
      const segCol = lerpHex(st.hairDark, "#e2e8f0", segFrost);
      const segHi = lerpHex(st.hairDarkHi, "#ffffff", segFrost);
      const sway = Math.round(wind * (seg / 15) * (0.85 + 0.35 * Math.sin(t * 5.2 - seg * 0.35)));
      const hx = cx - facing * 4 + sway;
      const hy = fy - 34 + seg;
      const hw = seg < 5 ? 9 : seg < 12 ? 8 : 5;
      px(ctx, hx - Math.floor(hw / 2) - 1, hy, hw + 2, 2, st.outline);
      px(ctx, hx - Math.floor(hw / 2), hy, hw, 1, seg % 4 === 0 ? segHi : segCol);
    }
  }
  for (let r = 0; r < 11; r++) {
    const rw = Math.round((wind * 1.45 - facing * 2.5) * (r / 10) + Math.sin(t * 6.5 - r * 0.45) * 1.5);
    px(ctx, cx - facing * 5 + rw, fy - 24 + Math.floor(r * 0.8), 3, 2, st.ribbon);
  }

  // 4 帧流畅步态双腿
  const legSpread = isWalking ? Math.round(stepSin * 4.5) : 0;
  const leftLegX = cx - 4 + legSpread;
  const rightLegX = cx + 1 - legSpread;
  const leftLift = isWalking && stepSin > 0 ? -Math.round(stepSin * 2.2) : 0;
  const rightLift = isWalking && stepSin < 0 ? -Math.round(-stepSin * 2.2) : 0;

  px(ctx, leftLegX - 1, fy - 11 + leftLift, 5, 11, st.outline);
  px(ctx, leftLegX, fy - 10 + leftLift, 3, 7, st.coatShade);
  px(ctx, leftLegX, fy - 4 + leftLift, 4, 3, st.boot);

  px(ctx, rightLegX - 1, fy - 11 + rightLift, 5, 11, st.outline);
  px(ctx, rightLegX, fy - 10 + rightLift, 3, 7, st.coatShade);
  px(ctx, rightLegX, fy - 4 + rightLift, 4, 3, st.boot);

  // 身躯长袍/战甲与下摆
  px(ctx, cx - 8, fy - 26, 16, 18, st.outline);
  px(ctx, cx - 7, fy - 25, 14, 16, st.coat);
  px(ctx, facing > 0 ? cx - 7 : cx + 3, fy - 25, 4, 16, st.coatShade);
  px(ctx, cx - 2, fy - 25, 4, 5, st.trim);
  px(ctx, cx - 7, fy - 16, 14, 3, st.sash);
  px(ctx, cx - 2, fy - 16, 4, 5, st.trim);
  if (armorMode) {
    // 金属护肩与胸甲高光
    px(ctx, cx - 8, fy - 26, 5, 4, "#94a3b8");
    px(ctx, cx + 3, fy - 26, 5, 4, "#94a3b8");
    px(ctx, cx - 4, fy - 22, 8, 2, "#fbbf24");
  }
  const hemSway = Math.round(wind * 0.35);
  px(ctx, cx - 9 + hemSway, fy - 12, 18, 4, st.outline);
  px(ctx, cx - 8 + hemSway, fy - 11, 16, 3, st.coat);
  px(ctx, cx - 8 + hemSway, fy - 9, 16, 1, st.trim);

  // 头部与发丝（支持青丝->白发实时渐白）
  const headY = fy - 40;
  px(ctx, cx - 8, headY - 2, 16, 14, st.outline);
  px(ctx, cx - 7, headY - 1, 14, 12, hairCol);
  px(ctx, cx - 5, headY, 9, 2, hairHiCol);
  if (variant === "scholar_white") {
    px(ctx, cx - 3, headY - 5, 6, 4, st.outline);
    px(ctx, cx - 2, headY - 4, 4, 3, hairCol);
    px(ctx, cx - 2, headY - 3, 4, 1, st.trim);
  } else if (st.hairpin) {
    px(ctx, cx - 4, headY - 4, 8, 3, st.outline);
    px(ctx, cx - 3, headY - 3, 6, 2, hairCol);
    px(ctx, cx - 6, headY - 3, 12, 1, st.hairpin);
    px(ctx, cx + facing * 5, headY - 4, 2, 3, "#fb7185");
  }

  const faceX = cx - 5 + (facing > 0 ? 1 : -1);
  px(ctx, faceX, headY + 3, 10, 9, st.skin);
  px(ctx, facing > 0 ? faceX : faceX + 8, headY + 3, 2, 9, st.skinShade);
  px(ctx, cx - 6, headY + 2, 12, 2, hairCol);
  px(ctx, facing > 0 ? cx - 6 : cx + 3, headY + 3, 3, 4, hairCol);

  const blinkCycle = (t + (facing > 0 ? 0.4 : 2.1)) % 3.6;
  const isBlinking = blinkCycle > 3.44 || pose === "embrace"; // 深情相拥时轻轻闭目！
  const eyeY = headY + 6;
  const eye1X = faceX + (facing > 0 ? 3 : 1);
  const eye2X = faceX + (facing > 0 ? 7 : 5);
  if (isBlinking) {
    px(ctx, eye1X, eyeY + 1, 2, 1, st.outline);
    px(ctx, eye2X, eyeY + 1, 2, 1, st.outline);
  } else {
    px(ctx, eye1X, eyeY, 2, 3, st.outline);
    px(ctx, eye2X, eyeY, 2, 3, st.outline);
    px(ctx, eye1X, eyeY, 1, 1, "#ffffff");
    px(ctx, eye2X, eyeY, 1, 1, "#ffffff");
  }
  if (blush) {
    px(ctx, eye1X - 1, eyeY + 3, 2, 1, "#fb7185");
    px(ctx, eye2X + 1, eyeY + 3, 2, 1, "#fb7185");
  }

  // 9 大专属剧情互动姿态
  const armY = fy - 22;
  if (pose === "umbrella") {
    px(ctx, cx + facing * 5, armY - 2, 6, 4, st.outline);
    px(ctx, cx + facing * 6, armY - 1, 4, 2, st.coat);
    px(ctx, cx + facing * 9, armY - 1, 2, 2, st.skin);
    drawPixelUmbrella(ctx, cx + facing * 12, headY - 24, variant.startsWith("modern") ? "clear" : "paper", facing * 0.4, umbrellaWeathered);
  } else if (pose === "pipa") {
    const strum = Math.round(Math.sin(t * 14.0) * (0.6 + audio.mid * 1.5));
    px(ctx, cx - 2, armY - 4, 8, 10, "#451a03");
    px(ctx, cx - 1, armY - 3, 6, 8, "#d97706");
    px(ctx, cx + 1, armY - 1, 2, 4, "#fef3c7");
    pxLine(ctx, cx + 2, armY - 3, cx + facing * 10, armY - 11, "#78350f", 2);
    px(ctx, cx + facing * 10, armY - 12, 3, 2, "#f59e0b");
    px(ctx, cx + 1, armY + 1 + strum, 3, 2, st.skin);
    px(ctx, cx + facing * 7, armY - 8, 2, 2, st.skin);
  } else if (pose === "hold_hand") {
    const handX = facing > 0 ? cx + 7 : cx - 12;
    px(ctx, handX, armY + 1, 6, 4, st.outline);
    px(ctx, handX + 1, armY + 2, 4, 2, st.coat);
    px(ctx, facing > 0 ? cx + 11 : cx - 13, armY + 2, 2, 2, st.skin);
  } else if (pose === "embrace") {
    // 专属深情相拥环抱手臂姿态！
    const hugX = facing > 0 ? cx + 4 : cx - 12;
    px(ctx, hugX, armY, 9, 4, st.outline);
    px(ctx, hugX + 1, armY + 1, 7, 2, st.coat);
    px(ctx, facing > 0 ? cx + 11 : cx - 12, armY + 1, 2, 2, st.skin);
  } else if (pose === "toast") {
    // 举杯敬月饮尽风雪姿态！
    const cupX = cx + facing * 9;
    px(ctx, cx + facing * 4, armY - 4, 6, 4, st.outline);
    px(ctx, cx + facing * 5, armY - 3, 4, 2, st.coat);
    px(ctx, cupX - 1, armY - 7, 5, 4, "#f59e0b");
    px(ctx, cupX, armY - 6, 3, 2, "#fef08a");
  } else if (pose === "lantern") {
    px(ctx, cx + facing * 5, armY - 5, 5, 4, st.outline);
    px(ctx, cx + facing * 6, armY - 4, 3, 2, st.coat);
    px(ctx, cx + facing * 8, armY - 5, 2, 2, st.skin);
  } else if (pose === "jump") {
    px(ctx, cx - 10, armY - 5, 4, 6, st.outline);
    px(ctx, cx - 9, armY - 4, 2, 4, st.coat);
    px(ctx, cx + 6, armY - 5, 4, 6, st.outline);
    px(ctx, cx + 7, armY - 4, 2, 4, st.coat);
  } else {
    const swing = Math.round(stepSin * 2.5);
    px(ctx, cx - 9, armY + swing, 3, 7, st.outline);
    px(ctx, cx - 8, armY + 1 + swing, 2, 5, st.coatShade);
    px(ctx, cx + 6, armY - swing, 3, 7, st.outline);
    px(ctx, cx + 6, armY + 1 - swing, 2, 5, st.coat);
  }

  if (bubble && bubblePop > 0.02) {
    const bubbleBaseY = (pose === "umbrella" ? headY - 30 : headY - 8) - bubbleLift;
    drawPixelBubble(ctx, cx, bubbleBaseY, bubble, bubblePop, t);
  }
}

// ---------------------------------------------------------------------------
// 4. 电影自然景观与艺术奇观绘制库（含狼牙弯月、战火狼烟、四季轮转天穹、跨时空镜面倒影）
// ---------------------------------------------------------------------------
function drawSkyAndCelestial(ctx, t, audio, mode, stars, cam, glowAnchors, extra = {}) {
  const skyGrad = ctx.createLinearGradient(0, 0, 0, 440);
  if (mode === "war_storm") {
    // 第3幕：烽烟别离暗红雷云天幕！
    skyGrad.addColorStop(0.0, "#090710");
    skyGrad.addColorStop(0.45, "#1f1224");
    skyGrad.addColorStop(0.82, "#4c1424");
    skyGrad.addColorStop(1.0, "#7f1d1d");
  } else if (mode === "season_montage") {
    // 第4幕：四季流转天色平滑渐变（春靛 -> 夏蓝 -> 秋暮琥珀 -> 冬深靛）
    const su = extra.seasonU || 0;
    const topC = su < 0.33 ? lerpHex("#071128", "#0c2142", su * 3) : su < 0.66 ? lerpHex("#0c2142", "#2b162d", (su - 0.33) * 3) : lerpHex("#2b162d", "#050919", (su - 0.66) * 3);
    const botC = su < 0.33 ? lerpHex("#253a68", "#1d4e6b", su * 3) : su < 0.66 ? lerpHex("#1d4e6b", "#9a3412", (su - 0.33) * 3) : lerpHex("#9a3412", "#243b68", (su - 0.66) * 3);
    skyGrad.addColorStop(0.0, topC);
    skyGrad.addColorStop(1.0, botC);
  } else if (mode === "sunset_seaside") {
    skyGrad.addColorStop(0.0, "#17143b");
    skyGrad.addColorStop(0.32, "#4a1d54");
    skyGrad.addColorStop(0.66, "#be3a5f");
    skyGrad.addColorStop(0.88, "#f58245");
    skyGrad.addColorStop(1.0, "#fde08d");
  } else if (mode === "rain_station") {
    skyGrad.addColorStop(0.0, "#070b1a");
    skyGrad.addColorStop(0.45, "#111a38");
    skyGrad.addColorStop(0.82, "#1c254a");
    skyGrad.addColorStop(1.0, "#241b3d");
  } else {
    skyGrad.addColorStop(0.0, "#040817");
    skyGrad.addColorStop(0.38, "#0d1a38");
    skyGrad.addColorStop(0.74, "#192d57");
    skyGrad.addColorStop(1.0, "#293e6d");
  }
  ctx.fillStyle = skyGrad;
  if (ctx.__WIDE_MODE__) {
    ctx.fillRect(ctx.__WIDE_MIN_X__, 0, ctx.__WIDE_MAX_X__ - ctx.__WIDE_MIN_X__, BASE_PH);
  } else {
    ctx.fillRect(0, 0, BASE_PW, BASE_PH);
  }

  const farDx = Math.round(-cam.panX * BASE_PW * 0.28);
  const farDy = Math.round(cam.panY * BASE_PH * 0.28);

  // 星辰（宽屏下无缝铺满左右延伸天穹）
  if (mode !== "war_storm") {
    const wideSpan = ctx.__WIDE_MODE__ ? (ctx.__WIDE_MAX_X__ - ctx.__WIDE_MIN_X__) : BASE_PW;
    const wideLeft = ctx.__WIDE_MODE__ ? ctx.__WIDE_MIN_X__ : 0;
    for (let i = 0; i < stars.length; i++) {
      const s = stars[i];
      if (mode === "sunset_seaside" && s.y > 205) continue;
      const tw = 0.45 + 0.55 * Math.sin(t * s.speed + s.phase);
      if (tw < 0.35) continue;
      const sx = (((s.x * (wideSpan / BASE_PW) + farDx) % wideSpan + wideSpan) % wideSpan) + wideLeft;
      const sy = s.y + farDy;
      if (sy < 0 || sy > 360) continue;
      ctx.globalAlpha = tw * 0.92;
      px(ctx, sx, sy, s.big ? 2 : 1, s.big ? 2 : 1, s.col);
      if (s.big && tw > 0.78) {
        px(ctx, sx - 1, sy, 4, 1, "#ffffff");
        px(ctx, sx, sy - 1, 1, 4, "#ffffff");
      }
    }
    ctx.globalAlpha = 1.0;
  }

  // 夜空许愿流星（在重逢与尾声密集划过！）
  const meteorCnt = extra.extraMeteors ? 6 : 2;
  for (let m = 0; m < meteorCnt; m++) {
    const mCycle = (t * 0.26 + m * (1.0 / meteorCnt)) % 1.0;
    if (mCycle < 0.17) {
      const u = mCycle / 0.17;
      const mx = Math.round(lerp(350 - m * 42, 40 - m * 14, u));
      const my = Math.round(lerp(28 + m * 24, 175 + m * 22, u));
      ctx.save();
      ctx.globalAlpha = Math.sin(u * Math.PI) * 0.92;
      pxLine(ctx, mx, my, mx + 28, my - 13, "#bae6fd", 1);
      pxLine(ctx, mx, my, mx + 12, my - 5, "#ffffff", 2);
      px(ctx, mx - 1, my - 1, 3, 3, "#fef9c3");
      ctx.restore();
    }
  }

  // 天体渲染：满月 / 狼牙弯月（第7/8幕点题「狼牙月，伊人憔悴」！）/ 四季日月高速轮转 / 落日
  if (extra.crescentMoon) {
    const mx = 252 + farDx;
    const my = 136 + farDy;
    pxCircle(ctx, mx, my, 36, "rgba(254,240,138,0.14)");
    pxCircle(ctx, mx, my, 27, "#fef3c7");
    pxCircle(ctx, mx, my, 25, "#ffffff");
    // 用深蓝夜空圆切出锐利绝美的弯弯「狼牙月」！
    pxCircle(ctx, mx - 10, my - 6, 23, "#091229");
    glowAnchors.push({ x: mx / PW, y: 1.0 - my / PH, r: 0.36, color: [1.0, 0.88, 0.56], power: 0.58, flare: 1.0 });
  } else if (mode === "season_montage") {
    // 神级时间流逝：日月在天穹轨道高速交替划过三次！
    const orbit = (extra.seasonU || 0) * Math.PI * 5.0;
    const ox = Math.round(180 + Math.cos(orbit) * 125);
    const oy = Math.round(188 - Math.sin(orbit) * 95);
    const isSun = Math.sin(orbit) > 0 && Math.floor((extra.seasonU || 0) * 5) % 2 === 1;
    pxCircle(ctx, ox, oy, 26, isSun ? "rgba(251,146,60,0.28)" : "rgba(186,230,253,0.24)");
    pxCircle(ctx, ox, oy, 18, isSun ? "#fbbf24" : "#f0f9ff");
    glowAnchors.push({ x: ox / PW, y: 1.0 - oy / PH, r: 0.34, color: isSun ? [1.0, 0.65, 0.25] : [0.6, 0.82, 1.0], power: 0.55, flare: 0.85 });
  } else if (mode === "sunset_seaside") {
    const sunX = 180 + farDx;
    const sunY = 264 + farDy;
    pxCircle(ctx, sunX, sunY, 44, "#f97316");
    pxCircle(ctx, sunX, sunY, 37, "#fbbf24");
    pxCircle(ctx, sunX, sunY, 27, "#fef3c7");
    glowAnchors.push({ x: sunX / PW, y: 1.0 - sunY / PH, r: 0.36, color: [1.0, 0.56, 0.26], power: 0.54, flare: 1.0 });
  } else if (mode === "war_storm") {
    // 血色残月 + 远山狼烟火光
    const mx = 265 + farDx;
    const my = 140 + farDy;
    pxCircle(ctx, mx, my, 24, "#fca5a5");
    pxCircle(ctx, mx - 2, my - 1, 20, "#fee2e2");
    glowAnchors.push({ x: mx / PW, y: 1.0 - my / PH, r: 0.30, color: [1.0, 0.32, 0.25], power: 0.52, flare: 0.5 });
  } else if (mode !== "rain_station") {
    const moonX = 252 + farDx;
    const moonY = 144 + farDy;
    pxCircle(ctx, moonX, moonY, 39, "rgba(186,230,253,0.16)");
    pxCircle(ctx, moonX, moonY, 32, "rgba(224,242,254,0.28)");
    pxCircle(ctx, moonX, moonY, 26, "#f0f9ff");
    pxCircle(ctx, moonX - 3, moonY - 2, 23, "#ffffff");
    pxCircle(ctx, moonX + 7, moonY - 5, 5, "#dbeafe");
    pxCircle(ctx, moonX - 8, moonY + 7, 4, "#dbeafe");
    glowAnchors.push({ x: moonX / PW, y: 1.0 - moonY / PH, r: 0.38, color: [0.55, 0.78, 1.0], power: 0.56 + 0.14 * audio.bass, flare: 0.85 });
  }
}

function drawDistantMountains(ctx, baseY, colFar, colNear, cam, snowCap = true, warSmoke = false, t = 0) {
  const midDx = Math.round(-cam.panX * PW * 0.52);
  const midDy = Math.round(cam.panY * PH * 0.48);
  const by = baseY + midDy;

  for (let x = 0; x < PW; x += 2) {
    const sx = x - midDx;
    const hFar = Math.round(36 + 24 * Math.sin(sx * 0.017 + 0.5) + 12 * Math.sin(sx * 0.043));
    px(ctx, x, by - hFar, 2, hFar + 55, colFar);
    if (snowCap && hFar > 46) {
      const capH = Math.min(9, Math.floor((hFar - 44) * 0.55));
      px(ctx, x, by - hFar, 2, capH, "rgba(203, 213, 225, 0.55)");
      px(ctx, x, by - hFar, 2, Math.max(1, Math.floor(capH * 0.45)), "rgba(241, 245, 249, 0.72)");
    }
  }
  // 边关猩红狼烟火柱（第3幕烽烟别离！）
  if (warSmoke) {
    [76, 286].forEach((bx, bi) => {
      const topY = by - 28;
      px(ctx, bx - 4, topY, 8, 6, "#f97316");
      px(ctx, bx - 2, topY - 2, 4, 4, "#fef08a");
      for (let s = 0; s < 22; s++) {
        const sy = topY - 4 - s * 4;
        const drift = Math.round(Math.sin(t * 2.5 + s * 0.4 + bi) * (2 + s * 0.35) - s * 0.6);
        px(ctx, bx + drift - 3, sy, 6 + Math.floor(s * 0.4), 4, s < 6 ? "rgba(239,68,68,0.55)" : "rgba(30,27,46,0.55)");
      }
    });
  }
  for (let x = 0; x < PW; x += 2) {
    const sx = x - Math.round(midDx * 1.25);
    const hNear = Math.round(22 + 16 * Math.sin(sx * 0.024 + 2.3) + 9 * Math.cos(sx * 0.055));
    px(ctx, x, by - hNear + 10, 2, hNear + 55, colNear);
    if (snowCap && hNear > 30) {
      px(ctx, x, by - hNear + 10, 2, Math.min(6, Math.floor((hNear - 28) * 0.5)), "rgba(226, 232, 240, 0.52)");
    }
  }
}

function drawSnowPavilion(ctx, baseX, groundY, t, audio, glowAnchors, withIncense = false) {
  const x = Math.round(baseX);
  const y = Math.round(groundY);

  px(ctx, x - 56, y - 8, 112, 10, "#1e293b");
  px(ctx, x - 52, y - 12, 104, 5, "#334155");
  px(ctx, x - 52, y - 12, 104, 2, "#e2e8f0");

  px(ctx, x - 36, y - 62, 72, 50, "#1f1215");
  px(ctx, x - 31, y - 56, 62, 42, "#d97706");
  px(ctx, x - 28, y - 53, 56, 36, "#fbbf24");
  px(ctx, x - 22, y - 48, 44, 26, "#fef08a");
  for (let gx = x - 20; gx <= x + 20; gx += 10) px(ctx, gx, y - 56, 2, 42, "#451a03");
  for (let gy = y - 48; gy <= y - 22; gy += 12) px(ctx, x - 31, gy, 62, 2, "#451a03");
  glowAnchors.push({ x: x / PW, y: 1.0 - (y - 36) / PH, r: 0.34, color: [1.0, 0.66, 0.25], power: 0.58 + 0.14 * audio.mid, flare: 0.55 });

  [-44, -22, 20, 42].forEach((ox) => {
    px(ctx, x + ox, y - 66, 5, 54, "#881337");
    px(ctx, x + ox + 1, y - 66, 2, 54, "#be123c");
  });
  px(ctx, x - 48, y - 24, 96, 3, "#9f1239");
  px(ctx, x - 48, y - 25, 96, 1, "#f8fafc");

  for (let i = 0; i < 14; i++) {
    const rw = 128 - i * 4;
    px(ctx, x - Math.floor(rw / 2), y - 66 - i, rw, 1, i < 4 ? "#e2e8f0" : i % 2 === 0 ? "#1e293b" : "#334155");
  }
  px(ctx, x - 70, y - 70, 10, 3, "#e2e8f0");
  px(ctx, x + 60, y - 70, 10, 3, "#e2e8f0");

  for (let i = 0; i < 20; i++) {
    const rw = 82 - i * 4;
    px(ctx, x - Math.floor(rw / 2), y - 82 - i, rw, 1, i < 3 ? "#f8fafc" : "#1e293b");
  }
  px(ctx, x - 2, y - 108, 4, 7, "#fbbf24");
  px(ctx, x - 1, y - 110, 2, 3, "#fef9c3");

  [-54, 54].forEach((ox, idx) => {
    const sway = Math.round(Math.sin(t * 2.4 + idx * 1.3) * 2.0);
    const lx = x + ox + sway;
    const ly = y - 58;
    px(ctx, lx, y - 66, 1, 8, "#451a03");
    px(ctx, lx - 4, ly, 9, 12, "#9f1239");
    px(ctx, lx - 3, ly + 1, 7, 10, "#f43f5e");
    px(ctx, lx - 2, ly + 2, 5, 7, "#fbbf24");
    px(ctx, lx - 1, ly + 4, 3, 4, "#fef9c3");
    px(ctx, lx - 3, ly - 1, 7, 2, "#451a03");
    px(ctx, lx - 3, ly + 12, 7, 2, "#451a03");
    px(ctx, lx, ly + 14, 1, 5, "#fbbf24");
    glowAnchors.push({ x: lx / PW, y: 1.0 - (ly + 6) / PH, r: 0.20, color: [1.0, 0.42, 0.22], power: 0.42 + 0.14 * audio.bass, flare: 0.35 });
  });

  // 亭前青铜香炉与袅袅青烟（第1幕点题「我焚香 感动了谁」！）
  if (withIncense) {
    const ix = x + 36;
    const iy = y - 12;
    px(ctx, ix - 6, iy - 7, 12, 7, "#78350f");
    px(ctx, ix - 4, iy - 6, 8, 5, "#b45309");
    px(ctx, ix - 2, iy - 9, 4, 2, "#fb923c");
    for (let s = 0; s < 16; s++) {
      const age = ((t * 0.55 + s * 0.12) % 1.0);
      const sx = Math.round(ix + Math.sin(age * 9.0 + t * 2.0) * (3 + age * 8));
      const sy = Math.round(iy - 10 - age * 52);
      ctx.globalAlpha = (1.0 - age) * 0.65;
      px(ctx, sx, sy, 2, 2, "#e0f2fe");
    }
    ctx.globalAlpha = 1.0;
  }
}

function drawPlumTree(ctx, trunkX, groundY, dir = 1, t = 0, seasonTint = "plum") {
  const x = Math.round(trunkX);
  const y = Math.round(groundY);
  const sway = Math.round(Math.sin(t * 1.6) * 1.0);

  pxLine(ctx, x, y, x + dir * 7, y - 34, "#24151a", 7);
  pxLine(ctx, x + dir * 7, y - 34, x + dir * 20, y - 62, "#2f1b22", 5);
  pxLine(ctx, x + dir * 20, y - 62, x + dir * 48 + sway, y - 88, "#3a222a", 3);
  pxLine(ctx, x + dir * 16, y - 52, x - dir * 18 + sway, y - 72, "#3a222a", 3);
  pxLine(ctx, x + dir * 28, y - 68, x + dir * 72 + sway, y - 76, "#452931", 2);
  pxLine(ctx, x + dir * 48 + sway, y - 88, x + dir * 82 + sway, y - 106, "#452931", 2);
  pxLine(ctx, x + dir * 40 + sway, y - 80, x + dir * 22 + sway, y - 102, "#452931", 2);
  pxLine(ctx, x - dir * 8 + sway, y - 66, x - dir * 28 + sway, y - 86, "#452931", 2);

  // 支持四季树冠色彩演进（红梅 / 盛夏翠绿 / 深秋枫红）
  const cols = seasonTint === "summer"
    ? ["#14532d", "#15803d", "#22c55e", "#bbf7d0"]
    : seasonTint === "autumn"
      ? ["#7c2d12", "#c2410c", "#f97316", "#fde047"]
      : ["#881337", "#e11d48", "#f43f5e", "#fff1f2"];

  const drawBlossomCluster = (cx, cy, seedBase, radius) => {
    const r = mulberry32(seedBase);
    for (let k = 0; k < 18; k++) {
      const ang = r() * Math.PI * 2;
      const dist = Math.pow(r(), 0.7) * radius;
      px(ctx, cx + Math.cos(ang) * dist * 1.25, cy + Math.sin(ang) * dist * 0.78, 3 + Math.floor(r() * 3), 2 + Math.floor(r() * 3), cols[0]);
    }
    for (let k = 0; k < 22; k++) {
      const ang = r() * Math.PI * 2;
      const dist = Math.pow(r(), 0.75) * radius * 0.92;
      px(ctx, cx + Math.cos(ang) * dist * 1.2, cy + Math.sin(ang) * dist * 0.72 - 1, 2 + Math.floor(r() * 3), 2 + Math.floor(r() * 2), k % 3 === 0 ? cols[2] : cols[1]);
    }
    for (let k = 0; k < 12; k++) {
      const ang = r() * Math.PI * 2;
      const dist = r() * radius * 0.85;
      px(ctx, cx + Math.cos(ang) * dist * 1.1, cy + Math.sin(ang) * dist * 0.6 - 2, 2, 2, k < 5 ? cols[3] : cols[2]);
    }
  };

  [
    [dir * 24, -72, 101, 14], [dir * 48, -90, 202, 16], [dir * 72, -78, 303, 13],
    [dir * 82, -104, 404, 14], [dir * 24, -100, 505, 11], [-dir * 16, -74, 606, 13], [-dir * 26, -86, 707, 10],
  ].forEach(([ox, oy, sd, rad]) => drawBlossomCluster(x + ox + sway, y + oy, sd + (dir > 0 ? 1 : 9), rad));
}

function drawArchBridge(ctx, bridgeY) {
  const baseY = Math.round(bridgeY);
  for (let x = 0; x < PW; x++) {
    const norm = (x - PW / 2) / (PW / 2);
    const arch = Math.round((1.0 - norm * norm) * 26);
    const surfaceY = baseY - arch;
    px(ctx, x, surfaceY, 1, 14, "#334155");
    px(ctx, x, surfaceY, 1, 3, "#e2e8f0");
    px(ctx, x, surfaceY + 12, 1, 4, "#1e293b");
    px(ctx, x, surfaceY - 14, 1, 3, "#9f1239");
    px(ctx, x, surfaceY - 15, 1, 1, "#f8fafc");
    if (x % 22 === 0) {
      px(ctx, x - 1, surfaceY - 17, 3, 18, "#881337");
      px(ctx, x, surfaceY - 19, 2, 2, "#fde68a");
    }
  }
  return (x) => {
    const norm = (x - PW / 2) / (PW / 2);
    return baseY - (1.0 - norm * norm) * 26;
  };
}

function drawSkyLanterns(ctx, lanterns, t, countLimit, cam, glowAnchors) {
  const pDx = Math.round(-cam.panX * PW * 0.55);
  const pDy = Math.round(cam.panY * PH * 0.55);
  for (let i = 0; i < Math.min(lanterns.length, countLimit); i++) {
    const L = lanterns[i];
    const ly = ((L.y0 - t * L.vy) % 390 + 390) % 390 + 18 + pDy;
    const lx = ((L.x0 + Math.sin(t * 1.4 + L.phase) * L.sway + pDx) % PW + PW) % PW;
    if (ly < -10 || ly > 430) continue;
    const sz = L.big ? 2 : 1;
    px(ctx, lx - 3 * sz, ly - 4 * sz, 6 * sz, 7 * sz, "#ea580c");
    px(ctx, lx - 2 * sz, ly - 3 * sz, 4 * sz, 5 * sz, "#fbbf24");
    px(ctx, lx - 1 * sz, ly - 1 * sz, 2 * sz, 3 * sz, "#fef9c3");
    if (i < 3) {
      glowAnchors.push({ x: lx / PW, y: 1.0 - ly / PH, r: 0.14, color: [1.0, 0.62, 0.2], power: 0.32, flare: 0.25 });
    }
  }
}

function drawPixelFireworkBurst(ctx, cx, cy, cycle, colMain, colHi) {
  const u = clamp(cycle, 0, 1);
  if (u <= 0.01 || u >= 0.99) return;
  const rad = easeOutCubic(u) * 54;
  const alpha = (1.0 - smoothstep(0.45, 1.0, u)) * 0.95;
  ctx.save();
  ctx.globalAlpha = alpha;
  for (let k = 0; k < 22; k++) {
    const ang = (k / 22) * Math.PI * 2 + u * 0.35;
    const grav = u * u * 18;
    const px0 = Math.round(cx + Math.cos(ang) * rad);
    const py0 = Math.round(cy + Math.sin(ang) * rad + grav);
    const trailX = Math.round(cx + Math.cos(ang) * rad * 0.72);
    const trailY = Math.round(cy + Math.sin(ang) * rad * 0.72 + grav * 0.6);
    pxLine(ctx, trailX, trailY, px0, py0, colMain, 1);
    px(ctx, px0 - 1, py0 - 1, 2, 2, colHi);
  }
  ctx.restore();
}

/**
 * 神级跨时空湖面镜面倒影！
 * 支持传入 optional `reflectionOverrideDrawer(mctx, wy)`：
 * - 第 1 幕：岸上是满头白发的暮年剑客，水中倒影竟闪现十年前黑发少年幻影！
 * - 第 7 幕：岸上是白首相拥的暮年恋人，水中倒影清晰映出十年前黑发少年与黑发少女相拥！！
 */
function drawWaterReflection(ctx, waterY, t, audio, tintTop, tintBot, reflectionOverrideDrawer = null) {
  const isWide = Boolean(ctx.__WIDE_MODE__);
  const cW = ctx.canvas.width;
  const cH = ctx.canvas.height;
  const wy = Math.round(waterY);
  if (isWide) {
    const sc = ctx.__WIDE_SCALE__ || 0.75;
    const tx = ctx.__WIDE_TX__ || 0;
    const ty = ctx.__WIDE_TY__ || -72;
    const wyPhys = clamp(Math.round((wy + ty) * sc), 10, cH - 10);
    const waterH = cH - wyPhys;
    const srcH = Math.min(waterH, wyPhys);
    const mirrorCanvas = drawWaterReflection._tmp || (drawWaterReflection._tmp = document.createElement("canvas"));
    if (mirrorCanvas.width !== cW || mirrorCanvas.height !== srcH) {
      mirrorCanvas.width = cW;
      mirrorCanvas.height = srcH;
    }
    const mctx = mirrorCanvas.getContext("2d");
    mctx.clearRect(0, 0, cW, srcH);
    mctx.save();
    mctx.translate(0, srcH);
    mctx.scale(1, -1);
    mctx.drawImage(ctx.canvas, 0, wyPhys - srcH, cW, srcH, 0, 0, cW, srcH);
    if (reflectionOverrideDrawer) {
      mctx.save();
      mctx.translate(0, -(wyPhys - srcH));
      mctx.scale(sc, sc);
      mctx.translate(tx, ty);
      reflectionOverrideDrawer(mctx, wy);
      mctx.restore();
    }
    mctx.restore();

    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    const wg = ctx.createLinearGradient(0, wyPhys, 0, cH);
    wg.addColorStop(0.0, tintTop);
    wg.addColorStop(1.0, tintBot);
    ctx.fillStyle = wg;
    ctx.fillRect(0, wyPhys, cW, waterH);
    ctx.globalAlpha = 0.60;
    for (let row = 0; row < waterH; row += 3) {
      const sy = Math.min(srcH - 3, Math.floor(row * 0.85));
      const amp = (1.0 + (row / waterH) * 3.4) * (0.85 + 0.35 * audio.bass);
      const waveShift = Math.round(Math.sin(t * 3.2 + row * 0.24) * amp);
      ctx.drawImage(mirrorCanvas, 0, sy, cW, 3, waveShift - 6, wyPhys + row, cW + 12, 3);
    }
    ctx.globalAlpha = 1.0;
    for (let k = 0; k < 48; k++) {
      const rx = Math.round(((k * 53 + Math.sin(t * 1.5 + k) * 28) % cW + cW) % cW);
      const ry = wyPhys + 5 + ((k * 17) % Math.max(16, waterH - 12));
      const rw = 8 + Math.round(10 * Math.abs(Math.sin(t * 2.8 + k * 1.3)));
      ctx.fillStyle = k % 3 === 0 ? "rgba(254, 240, 138, 0.36)" : "rgba(186, 230, 253, 0.28)";
      ctx.fillRect(rx, ry, rw, 1);
    }
    ctx.fillStyle = "rgba(226, 232, 240, 0.38)";
    ctx.fillRect(0, wyPhys, cW, 2);
    ctx.restore();
    return;
  }

  const waterH = BASE_PH - wy;
  if (waterH <= 0) return;

  const srcH = Math.min(waterH, wy);
  const mirrorCanvas = drawWaterReflection._tmp || (drawWaterReflection._tmp = document.createElement("canvas"));
  if (mirrorCanvas.width !== BASE_PW || mirrorCanvas.height !== srcH) {
    mirrorCanvas.width = BASE_PW;
    mirrorCanvas.height = srcH;
  }
  const mctx = mirrorCanvas.getContext("2d");
  mctx.clearRect(0, 0, BASE_PW, srcH);
  mctx.save();
  mctx.translate(0, srcH);
  mctx.scale(1, -1);
  mctx.drawImage(ctx.canvas, 0, wy - srcH, BASE_PW, srcH, 0, 0, BASE_PW, srcH);
  if (reflectionOverrideDrawer) {
    mctx.save();
    mctx.translate(0, -(wy - srcH));
    reflectionOverrideDrawer(mctx, wy);
    mctx.restore();
  }
  mctx.restore();

  const gradKey = `${wy}_${tintTop}_${tintBot}`;
  if (drawWaterReflection._gradKey !== gradKey) {
    const wg = ctx.createLinearGradient(0, wy, 0, BASE_PH);
    wg.addColorStop(0.0, tintTop);
    wg.addColorStop(1.0, tintBot);
    drawWaterReflection._grad = wg;
    drawWaterReflection._gradKey = gradKey;
  }
  ctx.fillStyle = drawWaterReflection._grad;
  ctx.fillRect(0, wy, BASE_PW, waterH);

  ctx.save();
  ctx.globalAlpha = 0.60;
  for (let row = 0; row < waterH; row += 3) {
    const sy = Math.min(srcH - 3, Math.floor(row * 0.85));
    const amp = (1.0 + (row / waterH) * 3.4) * (0.85 + 0.35 * audio.bass);
    const waveShift = Math.round(Math.sin(t * 3.2 + row * 0.24) * amp);
    ctx.drawImage(mirrorCanvas, 0, sy, BASE_PW, 3, waveShift - 6, wy + row, BASE_PW + 12, 3);
  }
  ctx.restore();

  for (let k = 0; k < 28; k++) {
    const rx = Math.round(((k * 53 + Math.sin(t * 1.5 + k) * 28) % BASE_PW + BASE_PW) % BASE_PW);
    const ry = wy + 6 + ((k * 17) % Math.max(20, waterH - 16));
    const rw = 8 + Math.round(10 * Math.abs(Math.sin(t * 2.8 + k * 1.3)));
    ctx.fillStyle = k % 3 === 0 ? "rgba(254, 240, 138, 0.36)" : "rgba(186, 230, 253, 0.28)";
    ctx.fillRect(rx, ry, rw, 1);
  }
  px(ctx, 0, wy, BASE_PW, 2, "rgba(226, 232, 240, 0.38)");
}

// ---------------------------------------------------------------------------
// 5. 大师级 8 幕剧情总编排：《发如雪 · 拾年》 (snow_pavilion 主剧场)
// ---------------------------------------------------------------------------
function renderMasterSnowEpic(ctx, t, duration, audio, state, cam, glowAnchors, posterMode, artisan = true) {
  const act = cam.act;
  const u = cam.actU;
  const waterY = 434;
  let reflectionMagic = null;
  let snowSpeed = 1.0;
  let seasonParticleKind = "snow";

  if (act === 1) {
    // 【第 1 幕 · 序：白首孤影·焚香观镜】
    // 十年后的白发暮年剑客独坐红梅古亭前焚香抱旧伞，湖面倒影中却闪现出十年前黑发少年的幻影！
    drawSkyAndCelestial(ctx, t, audio, "snow_pavilion", state.stars, cam, glowAnchors);
    drawDistantMountains(ctx, 326, "#111e3d", "#1b2e59", cam, true);
    drawSkyLanterns(ctx, state.lanterns, t, artisan ? 3 : 5, cam, glowAnchors);
    drawSnowPavilion(ctx, 114, waterY, t, audio, glowAnchors, true);
    drawPlumTree(ctx, 294, waterY, -1, t);
    px(ctx, 0, waterY - 8, PW, 10, "#1e293b");
    px(ctx, 0, waterY - 8, PW, 3, "#e2e8f0");

    const boyX = 182;
    drawHD2DCharacter(ctx, boyX, waterY - 8, {
      variant: "scholar_white", facing: 1, pose: "umbrella",
      hairFrost: 1.0, umbrellaWeathered: true,
      t, audio, blush: false,
      bubble: artisan ? null : (u < 0.55 ? "snow" : "ellipsis"),
      bubblePop: artisan ? 0.0 : smoothstep(0.12, 0.28, u),
    });

    // 跨时空倒影伏笔：后半幕湖水倒影中，白发剑客闪烁变回十年前黑发少年（且身旁浮现红衣少女微影）！
    if (u > 0.45) {
      const ghostA = smoothstep(0.45, 0.78, u);
      reflectionMagic = (mctx, wy) => {
        mctx.save();
        mctx.globalAlpha = ghostA;
        drawHD2DCharacter(mctx, boyX, wy - 8, {
          variant: "scholar_white", facing: 1, pose: "umbrella",
          hairFrost: 0.0, umbrellaWeathered: false, t, audio,
        });
        drawHD2DCharacter(mctx, boyX + 34, wy - 8, {
          variant: "maiden_crimson", facing: -1, pose: "idle",
          hairFrost: 0.0, t, audio, blush: true,
        });
        mctx.restore();
      };
    }
  } else if (act === 2) {
    // 【第 2 幕 · 拾年前：红梅初逢递伞 & 月下拱桥抚琵琶】
    drawSkyAndCelestial(ctx, t, audio, "snow_pavilion", state.stars, cam, glowAnchors);
    drawDistantMountains(ctx, 326, "#111e3d", "#1b2e59", cam, true);
    drawSkyLanterns(ctx, state.lanterns, t, 10, cam, glowAnchors);
    drawPlumTree(ctx, 42, waterY - 4, 1, t);
    drawPlumTree(ctx, 318, waterY - 4, -1, t);
    const getBridgeY = drawArchBridge(ctx, waterY - 12);

    if (u < 0.48) {
      // 前半段：十年前黑发少侠踏雪上前为奔来的红衣少女倾斜撑起崭新红梅油纸伞
      const lu = u / 0.48;
      const boyX = lerp(136, 162, easeOutCubic(clamp(lu / 0.6, 0, 1)));
      const girlX = lerp(272, 198, easeOutCubic(clamp(lu / 0.65, 0, 1)));
      const met = lu > 0.6;
      drawHD2DCharacter(ctx, boyX, getBridgeY(boyX), {
        variant: "scholar_white", facing: 1, pose: "umbrella",
        walkPhase: lu < 0.6 ? t * 9 : 0, hairFrost: 0.0, t, audio, blush: met,
        bubble: met ? "heart" : "exclaim", bubblePop: smoothstep(0.35, 0.55, lu),
      });
      drawHD2DCharacter(ctx, girlX, getBridgeY(girlX), {
        variant: "maiden_crimson", facing: -1, pose: lu < 0.65 ? "walk" : "idle",
        walkPhase: t * 10.5, hairFrost: 0.0, t, audio, blush: met,
        bubble: met ? "heart" : null, bubblePop: smoothstep(0.62, 0.80, lu), bubbleLift: 22,
      });
    } else {
      // 后半段：月下桥头抚琵琶，仙乐星环绕身，满屏像素音符飞舞！
      const lu = (u - 0.48) / 0.52;
      const boyX = 148;
      const girlX = 206;
      for (let k = 0; k < 20; k++) {
        const a = t * 1.9 + (k / 20) * Math.PI * 2;
        const rx = Math.round(177 + Math.cos(a) * (46 + 10 * audio.mid));
        const ry = Math.round(getBridgeY(177) - 24 + Math.sin(a) * 18);
        if (Math.sin(a) < 0) px(ctx, rx, ry, 2, 2, k % 2 === 0 ? "#fde047" : "#fda4af");
      }
      drawHD2DCharacter(ctx, boyX, getBridgeY(boyX), {
        variant: "scholar_white", facing: 1, pose: "idle", hairFrost: 0.0, t, audio, blush: true,
        bubble: "heart", bubblePop: smoothstep(0.08, 0.25, lu),
      });
      drawHD2DCharacter(ctx, girlX, getBridgeY(girlX), {
        variant: "maiden_crimson", facing: -1, pose: "pipa", hairFrost: 0.0, t, audio, blush: true,
        bubble: "note", bubblePop: smoothstep(0.04, 0.20, lu),
      });
      for (let n = 0; n < 9; n++) {
        const nt = (t * 0.72 + n * 0.19) % 1.0;
        const nx = Math.round(girlX - 8 - nt * 48 + Math.sin(t * 4.5 + n) * 7);
        const ny = Math.round(getBridgeY(girlX) - 22 - nt * 64);
        const col = n % 3 === 0 ? "#fde047" : n % 3 === 1 ? "#fb7185" : "#7dd3fc";
        ctx.globalAlpha = 1.0 - nt;
        px(ctx, nx, ny, 3, 3, col);
        px(ctx, nx + 2, ny - 5, 1, 6, col);
        px(ctx, nx + 2, ny - 5, 3, 1, col);
      }
      ctx.globalAlpha = 1.0;
    }
  } else if (act === 3) {
    // 【第 3 幕 · 突变：烽烟起·披甲泪别（整片最虐戏剧冲突转折！）】
    snowSpeed = 2.1;
    drawSkyAndCelestial(ctx, t, audio, "war_storm", state.stars, cam, glowAnchors);
    drawDistantMountains(ctx, 326, "#27101f", "#1b0b18", cam, false, true, t);
    drawPlumTree(ctx, 48, waterY - 4, 1, t);
    const getBridgeY = drawArchBridge(ctx, waterY - 12);

    // 前 42%：披玄甲绯红披风的少年郑重将红梅油纸伞交给少女；后 58%：少年狠心转身踏入暴雪渐行渐远，少女独撑伞心碎落泪！
    const depart = smoothstep(0.42, 0.96, u);
    const girlX = lerp(152, 168, clamp(u / 0.35, 0, 1));
    const boyX = lerp(194, 338, depart);

    drawHD2DCharacter(ctx, girlX, getBridgeY(girlX), {
      variant: "maiden_crimson", facing: 1,
      pose: u > 0.36 ? "umbrella" : "hold_hand",
      hairFrost: 0.0, t, audio, blush: false,
      bubble: u < 0.42 ? "exclaim" : u < 0.72 ? "broken_heart" : "tear",
      bubblePop: smoothstep(0.08, 0.24, u),
    });

    if (boyX < PW + 18) {
      drawHD2DCharacter(ctx, boyX, getBridgeY(clamp(boyX, 0, PW - 1)), {
        variant: "scholar_white",
        facing: u < 0.40 ? -1 : 1,
        pose: u < 0.40 ? "hold_hand" : "walk",
        walkPhase: t * 9.5,
        armorMode: true,
        hairFrost: 0.0, t, audio,
        bubble: u > 0.44 && u < 0.78 ? "ellipsis" : null,
        bubblePop: smoothstep(0.44, 0.56, u),
      });
    }
  } else if (act === 4) {
    // 【第 4 幕 · 沧桑：孤亭十载·四季流转青丝染成雪（神级时光蒙太奇！）】
    const seasonTint = u < 0.30 ? "plum" : u < 0.56 ? "summer" : u < 0.80 ? "autumn" : "plum";
    seasonParticleKind = seasonTint === "summer" ? "firefly" : seasonTint === "autumn" ? "maple" : "snow";
    drawSkyAndCelestial(ctx, t, audio, "season_montage", state.stars, cam, glowAnchors, { seasonU: u });
    drawDistantMountains(ctx, 326, "#16203d", "#1e294a", cam, u > 0.78);
    drawPlumTree(ctx, 56, waterY, 1, t, seasonTint);
    drawSnowPavilion(ctx, 274, waterY, t, audio, glowAnchors, false);
    px(ctx, 0, waterY - 8, PW, 10, "#1e293b");
    px(ctx, 0, waterY - 8, PW, 3, u > 0.75 ? "#e2e8f0" : "#64748b");

    // 孤亭石碑：随着少女十年坚守，碑上暖金誓言逐行亮起！
    const steleX = 128;
    px(ctx, steleX - 16, waterY - 64, 32, 56, "#1e293b");
    px(ctx, steleX - 13, waterY - 61, 26, 51, "#334155");
    px(ctx, steleX - 16, waterY - 65, 32, 3, u > 0.75 ? "#f1f5f9" : "#64748b");
    const carvedLines = Math.floor(smoothstep(0.18, 0.92, u) * 6.9);
    for (let g = 0; g < carvedLines; g++) {
      px(ctx, steleX - 2, waterY - 54 + g * 7, 4, 4, "#fde047");
    }

    // 少女乌黑长发在岁月流转中肉眼可见地从 0.0 -> 1.0 染成满头霜白「发如雪」！！
    const frostProg = smoothstep(0.12, 0.92, u);
    drawHD2DCharacter(ctx, 182, waterY - 8, {
      variant: "maiden_crimson", facing: -1, pose: "umbrella",
      hairFrost: frostProg, umbrellaWeathered: u > 0.55,
      t, audio,
      bubble: artisan ? null : (u < 0.45 ? "snow" : u < 0.75 ? "tear" : "lantern"),
      bubblePop: artisan ? 0.0 : smoothstep(0.08, 0.25, u),
    });
  } else if (act === 5) {
    // 【第 5 幕 · 轮回：戏腔急奏·双线剪辑狂奔与万灯齐升！】
    snowSpeed = 1.9;
    drawSkyAndCelestial(ctx, t, audio, "snow_pavilion", state.stars, cam, glowAnchors);
    drawDistantMountains(ctx, 326, "#111e3d", "#1b2e59", cam, true);
    drawSkyLanterns(ctx, state.lanterns, t, artisan ? 18 : 28, cam, glowAnchors);

    const subCut = Math.floor(u * 4.0); // 4 段电影双线蒙太奇快切
    const subU = (u * 4.0) - subCut;
    if (subCut === 0 || subCut === 2) {
      // 镜头线 A：已染霜发、披破旧红披风的归来剑客在漫天孔明灯与风雪长桥上奋力奔跑归乡！
      drawSnowPavilion(ctx, 74, waterY - 8, t, audio, glowAnchors);
      drawPlumTree(ctx, 304, waterY - 6, -1, t);
      const getBridgeY = drawArchBridge(ctx, waterY - 10);
      const bx = lerp(70, 290, subU);
      // 奔跑速度鎏金星尘光迹
      for (let sp = 0; sp < 10; sp++) {
        const sx = Math.round(bx - 8 - sp * 5);
        px(ctx, sx, getBridgeY(clamp(sx, 0, PW - 1)) - 4 - (sp % 3) * 3, 3, 2, sp % 2 === 0 ? "#fde047" : "#fb7185");
      }
      drawHD2DCharacter(ctx, bx, getBridgeY(clamp(bx, 0, PW - 1)), {
        variant: "scholar_white", facing: 1, pose: "walk", walkPhase: t * 14.0,
        armorMode: true, hairFrost: 0.95, t, audio,
        bubble: artisan ? null : "exclaim", bubblePop: artisan ? 0.0 : smoothstep(0.05, 0.25, subU),
      });
    } else if (subCut === 1) {
      // 镜头线 B：古亭前满头白发的伊人似有所感，缓缓转身望向桥头！
      drawPlumTree(ctx, 56, waterY, 1, t);
      drawSnowPavilion(ctx, 274, waterY, t, audio, glowAnchors);
      px(ctx, 0, waterY - 8, PW, 10, "#1e293b");
      px(ctx, 0, waterY - 8, PW, 3, "#e2e8f0");
      drawHD2DCharacter(ctx, 184, waterY - 8, {
        variant: "maiden_crimson", facing: -1, pose: "umbrella",
        hairFrost: 1.0, umbrellaWeathered: true, t, audio,
        bubble: artisan ? null : "exclaim", bubblePop: artisan ? 0.0 : smoothstep(0.1, 0.3, subU),
      });
    } else {
      // 镜头线 C（最后3秒合流）：两人在漫天孔明灯与梅花瓣中跨越长桥两端疯狂双向奔赴！
      drawPlumTree(ctx, 42, waterY - 4, 1, t);
      drawPlumTree(ctx, 318, waterY - 4, -1, t);
      const getBridgeY = drawArchBridge(ctx, waterY - 12);
      const boyX = lerp(48, 136, easeOutCubic(subU));
      const girlX = lerp(312, 224, easeOutCubic(subU));
      drawHD2DCharacter(ctx, boyX, getBridgeY(boyX), {
        variant: "scholar_white", facing: 1, pose: "walk", walkPhase: t * 13.5,
        armorMode: true, hairFrost: 1.0, t, audio,
      });
      drawHD2DCharacter(ctx, girlX, getBridgeY(girlX), {
        variant: "maiden_crimson", facing: -1, pose: "walk", walkPhase: t * 13.5,
        hairFrost: 1.0, t, audio,
      });
    }
  } else if (act === 6) {
    // 【第 6 幕 · 静默：古筝骤停 0.2× 子弹时间飞雪悬浮·四目相对屏息靠近！】
    snowSpeed = 0.16; // 超级慢动作悬浮飞雪！
    drawSkyAndCelestial(ctx, t, audio, "snow_pavilion", state.stars, cam, glowAnchors);
    drawDistantMountains(ctx, 326, "#111e3d", "#1b2e59", cam, true);
    drawSkyLanterns(ctx, state.lanterns, t * 0.25, 20, cam, glowAnchors);
    drawPlumTree(ctx, 42, waterY - 4, 1, t * 0.25);
    drawPlumTree(ctx, 318, waterY - 4, -1, t * 0.25);
    const getBridgeY = drawArchBridge(ctx, waterY - 12);

    const boyX = lerp(136, 166, easeInOutCubic(u));
    const girlX = lerp(224, 194, easeInOutCubic(u));
    // 桥心圣光聚焦锚点
    glowAnchors.push({ x: 0.5, y: 1.0 - (getBridgeY(180) - 24) / PH, r: 0.26, color: [1.0, 0.82, 0.48], power: 0.48 * u, flare: 0.7 });

    drawHD2DCharacter(ctx, boyX, getBridgeY(boyX), {
      variant: "scholar_white", facing: 1, pose: "walk", walkPhase: t * 3.8,
      hairFrost: 1.0, t, audio, blush: true,
      bubble: "ellipsis", bubblePop: smoothstep(0.15, 0.45, u),
    });
    drawHD2DCharacter(ctx, girlX, getBridgeY(girlX), {
      variant: "maiden_crimson", facing: -1, pose: "walk", walkPhase: t * 3.8,
      hairFrost: 1.0, t, audio, blush: true,
      bubble: "tear", bubblePop: smoothstep(0.25, 0.55, u),
    });
  } else if (act === 7) {
    // 【第 7 幕 · 重逢：狼牙弯月·白首相拥 × 水中倒影竟是十年前黑发少年相拥！（催泪核爆！）】
    drawSkyAndCelestial(ctx, t, audio, "snow_pavilion", state.stars, cam, glowAnchors, { crescentMoon: true, extraMeteors: true });
    drawDistantMountains(ctx, 326, "#111e3d", "#1b2e59", cam, true);
    drawSkyLanterns(ctx, state.lanterns, t, 26, cam, glowAnchors);
    drawPlumTree(ctx, 42, waterY - 4, 1, t);
    drawPlumTree(ctx, 318, waterY - 4, -1, t);
    const getBridgeY = drawArchBridge(ctx, waterY - 12);

    const boyX = 172;
    const girlX = 189; // 真正贴身依偎深情相拥！
    const by = getBridgeY(180);

    // 那把跨越十年的红梅油纸伞静静罩在相拥的白发恋人头顶！
    drawPixelUmbrella(ctx, 180, by - 64, "paper", 0, true);
    drawHD2DCharacter(ctx, boyX, by, {
      variant: "scholar_white", facing: 1, pose: "embrace",
      hairFrost: 1.0, t, audio, blush: true,
    });
    drawHD2DCharacter(ctx, girlX, by, {
      variant: "maiden_crimson", facing: -1, pose: "embrace",
      hairFrost: 1.0, t, audio, blush: true,
    });
    drawPixelBubble(ctx, 180, by - 70, "double_heart", smoothstep(0.06, 0.24, u), t);

    // ★★★ 电影终极情感回收奇观：岸上是满头白发的暮年恋人，湖面倒影中却清晰映出十年前黑发少年与黑发少女相拥！★★★
    reflectionMagic = (mctx) => {
      drawPixelUmbrella(mctx, 180, by - 64, "paper", 0, false);
      drawHD2DCharacter(mctx, boyX, by, {
        variant: "scholar_white", facing: 1, pose: "embrace",
        hairFrost: 0.0, t, audio, blush: true,
      });
      drawHD2DCharacter(mctx, girlX, by, {
        variant: "maiden_crimson", facing: -1, pose: "embrace",
        hairFrost: 0.0, t, audio, blush: true,
      });
    };
  } else {
    // 【第 8 幕 · 尾声：举杯饮尽风雪·万灯星瀑烟花银河电影落款】
    drawSkyAndCelestial(ctx, t, audio, "snow_pavilion", state.stars, cam, glowAnchors, { crescentMoon: true, extraMeteors: true });
    drawDistantMountains(ctx, 326, "#111e3d", "#1b2e59", cam, true);
    drawSkyLanterns(ctx, state.lanterns, t, 30, cam, glowAnchors);
    drawPlumTree(ctx, 56, waterY, 1, t);
    drawSnowPavilion(ctx, 274, waterY, t, audio, glowAnchors);
    px(ctx, 0, waterY - 8, PW, 10, "#1e293b");
    px(ctx, 0, waterY - 8, PW, 3, "#e2e8f0");

    // 满天流金、绯红、冰青三色像素星瀑烟花盛放！
    drawPixelFireworkBurst(ctx, 98, 128, (u * 1.15) % 1.0, "#fb7185", "#fff1f2");
    drawPixelFireworkBurst(ctx, 198, 92, (u * 1.15 + 0.3) % 1.0, "#fde047", "#ffffff");
    drawPixelFireworkBurst(ctx, 146, 168, (u * 1.15 + 0.62) % 1.0, "#38bdf8", "#e0f2fe");

    // 古碑金光长明 + 两人并肩面向狼牙月共举酒盏敬风雪！
    const steleX = 112;
    px(ctx, steleX - 16, waterY - 64, 32, 56, "#1e293b");
    px(ctx, steleX - 13, waterY - 61, 26, 51, "#334155");
    px(ctx, steleX - 16, waterY - 65, 32, 3, "#f1f5f9");
    for (let g = 0; g < 6; g++) px(ctx, steleX - 2, waterY - 54 + g * 7, 4, 4, "#fde047");

    drawHD2DCharacter(ctx, 170, waterY - 8, {
      variant: "scholar_white", facing: 1, pose: "toast",
      hairFrost: 1.0, t, audio, blush: true,
      bubble: "cup", bubblePop: smoothstep(0.05, 0.25, u),
    });
    drawHD2DCharacter(ctx, 200, waterY - 8, {
      variant: "maiden_crimson", facing: -1, pose: "toast",
      hairFrost: 1.0, t, audio, blush: true,
      bubble: "double_heart", bubblePop: smoothstep(0.15, 0.35, u),
    });
  }

  // 实时物理波纹镜面倒影（支持第 1/7 幕跨时空黑发少年倒影！）
  drawWaterReflection(ctx, waterY, t * Math.max(0.25, snowSpeed), audio, "#0e1d3d", "#050a18", reflectionMagic);

  // 随剧情与四季动态切换的像素中景飞雪/红梅/夏萤/秋枫粒子
  const timeArg = t * snowSpeed;
  for (let i = 0; i < state.snow.length; i++) {
    const p = state.snow[i];
    const sx = ((p.x0 + timeArg * p.vx + Math.sin(timeArg * 1.9 + p.phase) * 7) % PW + PW) % PW;
    const sy = ((p.y0 + timeArg * (seasonParticleKind === "firefly" ? -p.vy * 0.45 : p.vy)) % (waterY - 4) + (waterY - 4)) % (waterY - 4);
    let col = p.isPetal ? (p.bright ? "#fda4af" : "#fb7185") : "#f8fafc";
    if (seasonParticleKind === "firefly") col = i % 2 === 0 ? "#bef264" : "#fde047";
    else if (seasonParticleKind === "maple") col = i % 2 === 0 ? "#f97316" : "#dc2626";
    px(ctx, sx, sy, p.size, p.size, col);
  }
}

// 现代雨夜电车站 & 落日橘子海灯塔 8 幕剧情剧场（同步享受全套 v6.0 电影运镜与三大转场！）
function renderRainStationTheater(ctx, t, duration, audio, state, cam, glowAnchors, posterMode) {
  const act = cam.act;
  const u = cam.actU;
  const floorY = 438;

  drawSkyAndCelestial(ctx, t, audio, "rain_station", state.stars, cam, glowAnchors, { extraMeteors: act >= 7 });
  const midDx = Math.round(-cam.panX * PW * 0.45);
  const bldgs = [[8, 52, 185], [64, 44, 230], [114, 58, 170], [178, 48, 215], [232, 62, 195], [300, 56, 240]];
  bldgs.forEach(([bx, bw, bh], bi) => {
    const x0 = bx + midDx;
    const by = floorY - bh;
    px(ctx, x0, by, bw, bh, bi % 2 === 0 ? "#0f172a" : "#172038");
    for (let wy = by + 10; wy < floorY - 54; wy += 12) {
      for (let wx = x0 + 6; wx < x0 + bw - 8; wx += 10) {
        if ((wx * 7 + wy * 3 + bi) % 5 !== 0) px(ctx, wx, wy, 5, 6, (wx + bi) % 3 === 0 ? "#d97706" : "#0284c7");
      }
    }
  });

  px(ctx, 20, floorY - 122, 320, 8, "#1e293b");
  px(ctx, 20, floorY - 114, 320, 3, "#38bdf8");
  [66, 294].forEach((pxPos) => px(ctx, pxPos, floorY - 114, 6, 114, "#334155"));
  [108, 252].forEach((lx) => {
    px(ctx, lx - 10, floorY - 112, 20, 5, "#fde68a");
    glowAnchors.push({ x: lx / PW, y: 1.0 - (floorY - 106) / PH, r: 0.24, color: [1.0, 0.72, 0.32], power: 0.36, flare: 0.65 });
  });
  px(ctx, 28, floorY - 64, 34, 56, "#1e293b");
  px(ctx, 32, floorY - 58, 26, 30, "#bae6fd");
  px(ctx, 34, floorY - 54, 22, 5, "#f43f5e");
  px(ctx, 34, floorY - 45, 22, 5, "#0284c7");
  px(ctx, 34, floorY - 36, 22, 5, "#f59e0b");

  // 列车在别离/奔赴幕疾驰穿屏！
  if (act === 3 || act === 5 || posterMode) {
    const tx = posterMode ? 10 : Math.round(lerp(-380, 420, (u * 1.4) % 1.0));
    px(ctx, tx, floorY - 82, 340, 52, "#1e293b");
    px(ctx, tx, floorY - 42, 340, 5, "#fb7185");
    for (let w = 0; w < 8; w++) px(ctx, tx + 16 + w * 40, floorY - 72, 26, 22, "#fef08a");
  }
  px(ctx, 0, floorY - 8, PW, 10, "#1e293b");
  px(ctx, 0, floorY - 8, PW, 2, "#fbbf24");

  // 都市十年错身重逢 8 幕演出
  const embraced = act === 7;
  const parted = act === 3 || act === 4;
  const boyX = embraced ? 172 : parted ? lerp(170, 315, u) : act === 6 ? lerp(136, 166, u) : 158;
  const girlX = embraced ? 189 : act === 6 ? lerp(224, 194, u) : 192;

  if (!parted || boyX < PW + 16) {
    drawHD2DCharacter(ctx, boyX, floorY - 8, {
      variant: "modern_boy", facing: 1,
      pose: embraced ? "embrace" : act === 8 ? "toast" : act <= 2 ? "umbrella" : "walk",
      walkPhase: act === 3 || act === 5 ? t * 10 : 0, t, audio, blush: !parted,
      bubble: act === 3 ? "broken_heart" : act === 7 ? "double_heart" : "note",
      bubblePop: smoothstep(0.08, 0.25, u),
    });
  }
  drawHD2DCharacter(ctx, girlX, floorY - 8, {
    variant: "modern_girl", facing: parted ? 1 : -1,
    pose: embraced ? "embrace" : act === 8 ? "toast" : parted ? "umbrella" : "idle",
    t, audio, blush: !parted,
    bubble: parted ? "tear" : act === 2 ? "heart" : null,
    bubblePop: smoothstep(0.15, 0.35, u),
    bubbleLift: act <= 2 ? 22 : 0,
  });

  drawWaterReflection(ctx, floorY, t * cam.slowMoFactor, audio, "#12172f", "#060814");
  ctx.fillStyle = "rgba(186, 230, 253, 0.65)";
  const rt = t * cam.slowMoFactor;
  for (let i = 0; i < 95; i++) {
    const rx = ((i * 39 + rt * -68) % PW + PW) % PW;
    const ry = ((i * 23 + rt * 240) % floorY + floorY) % floorY;
    ctx.fillRect(Math.round(rx), Math.round(ry), 1, 7);
  }
}

function renderSunsetSeasideTheater(ctx, t, duration, audio, state, cam, glowAnchors, posterMode) {
  const act = cam.act;
  const u = cam.actU;
  const seaY = 434;

  drawSkyAndCelestial(ctx, t, audio, "sunset_seaside", state.stars, cam, glowAnchors, { extraMeteors: act >= 7 });
  drawDistantMountains(ctx, 365, "#4c1d45", "#2d1233", cam, false);
  px(ctx, 0, seaY - 52, PW, 42, "rgba(38, 17, 48, 0.58)");

  const ltX = 294;
  px(ctx, ltX - 12, seaY - 98, 24, 90, "#e2e8f0");
  px(ctx, ltX - 12, seaY - 80, 24, 16, "#be123c");
  px(ctx, ltX - 12, seaY - 46, 24, 16, "#be123c");
  px(ctx, ltX - 10, seaY - 114, 20, 16, "#fde68a");
  px(ctx, ltX - 14, seaY - 118, 28, 5, "#881337");
  glowAnchors.push({ x: ltX / PW, y: 1.0 - (seaY - 106) / PH, r: 0.24, color: [1.0, 0.78, 0.36], power: 0.42, flare: 0.9 });

  if (act >= 5 || posterMode) {
    drawPixelFireworkBurst(ctx, 96, 152, posterMode ? 0.5 : (t * 0.46) % 1.0, "#fde047", "#ffffff");
    drawPixelFireworkBurst(ctx, 228, 128, posterMode ? 0.65 : (t * 0.46 + 0.33) % 1.0, "#fb7185", "#fff1f2");
    drawPixelFireworkBurst(ctx, 156, 186, posterMode ? 0.4 : (t * 0.46 + 0.66) % 1.0, "#38bdf8", "#e0f2fe");
  }
  px(ctx, 0, seaY - 12, PW, 14, "#312e4b");
  px(ctx, 0, seaY - 12, PW, 3, "#fdba74");

  const embraced = act === 7;
  const boyX = embraced ? 172 : act === 3 ? lerp(156, 260, u) : 156;
  const girlX = embraced ? 189 : 192;
  drawHD2DCharacter(ctx, boyX, seaY - 12, {
    variant: "modern_boy", facing: 1,
    pose: embraced ? "embrace" : act === 5 ? "jump" : act === 8 ? "toast" : "hold_hand",
    t, audio, blush: true,
    bubble: act === 3 ? "broken_heart" : act === 7 ? "double_heart" : "note",
    bubblePop: smoothstep(0.06, 0.22, u),
  });
  drawHD2DCharacter(ctx, girlX, seaY - 12, {
    variant: "modern_girl", facing: -1,
    pose: embraced ? "embrace" : act === 5 ? "jump" : act === 8 ? "toast" : "hold_hand",
    t, audio, blush: true,
    bubble: act === 5 ? "heart" : null,
    bubblePop: smoothstep(0.25, 0.42, u),
  });

  drawWaterReflection(ctx, seaY, t * cam.slowMoFactor, audio, "#7c2d3b", "#1e1233");
}

// ---------------------------------------------------------------------------
// 6. WebGL2 电影级光学与特殊转场着色器 (HD2DCinemaFXShader)
// ---------------------------------------------------------------------------
const HD2DCinemaFXShader = {
  uniforms: {
    tPixel: { value: null },
    uTime: { value: 0 },
    uZoom: { value: 1.0 },
    uPan: { value: new THREE.Vector2(0, 0) },
    uRoll: { value: 0.0 },
    uRippleProg: { value: 0.0 },
    uInkDesat: { value: 0.0 },
    uTyndallBurst: { value: 0.14 },
    uRadialBlur: { value: 0.0 },
    uLightLeak: { value: 0.0 },
    uLightning: { value: 0.0 },
    uAnamorphic: { value: 0.4 },
    uChromatic: { value: 0.0012 },
    uWhipPan: { value: 0.0 },
    uVertigo: { value: 0.0 },
    uFilmGrade: { value: 0.0 },
    uVignetteBoost: { value: 0.0 },
    uBayerStrength: { value: 0.0 },
    uAspect: { value: 1920.0 / 1080.0 },
    uLightPos: { value: [new THREE.Vector2(0.5, 0.5), new THREE.Vector2(0.5, 0.5), new THREE.Vector2(0.5, 0.5), new THREE.Vector2(0.5, 0.5)] },
    uLightCol: { value: [new THREE.Vector3(1, 0.7, 0.3), new THREE.Vector3(0.5, 0.8, 1), new THREE.Vector3(1, 0.5, 0.3), new THREE.Vector3(1, 0.7, 0.3)] },
    uLightPow: { value: [0.5, 0.4, 0.0, 0.0] },
    uLightRad: { value: [0.3, 0.3, 0.2, 0.2] },
    uLightFlare: { value: [0.8, 0.5, 0.0, 0.0] },
  },
  vertexShader: /* glsl */ `
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: /* glsl */ `
    uniform sampler2D tPixel;
    uniform float uTime;
    uniform float uZoom;
    uniform vec2 uPan;
    uniform float uRoll;
    uniform float uRippleProg;
    uniform float uInkDesat;
    uniform float uTyndallBurst;
    uniform float uRadialBlur;
    uniform float uLightLeak;
    uniform float uLightning;
    uniform float uAnamorphic;
    uniform float uChromatic;
    uniform float uWhipPan;
    uniform float uVertigo;
    uniform float uFilmGrade;
    uniform float uVignetteBoost;
    uniform float uBayerStrength;
    uniform float uAspect;
    uniform vec2 uLightPos[4];
    uniform vec3 uLightCol[4];
    uniform float uLightPow[4];
    uniform float uLightRad[4];
    uniform float uLightFlare[4];
    varying vec2 vUv;

    vec2 applyCamera(vec2 uv) {
      vec2 p = uv - 0.5;
      float cs = cos(uRoll);
      float sn = sin(uRoll);
      vec2 aspect = vec2(uAspect, 1.0);
      vec2 pa = p * aspect;
      vec2 rot = vec2(pa.x * cs - pa.y * sn, pa.x * sn + pa.y * cs) / aspect;
      // 希区柯克 Dolly Zoom 光学边缘透视拉伸（保持画心主角尺寸稳健，外围空间产生失重纵深变形）
      if (uVertigo > 0.005) {
        float r2 = dot(rot * aspect, rot * aspect);
        rot *= (1.0 + uVertigo * r2 * 2.15);
      }
      vec2 zoomed = rot / max(0.85, uZoom) + uPan;
      return clamp(zoomed + 0.5, 0.002, 0.998);
    }

    vec3 sampleHD2D(vec2 uv) {
      float focusDist = max(0.0, abs(uv.y - 0.39) - 0.24);
      float blurAmt = smoothstep(0.0, 0.32, focusDist) * 0.0028;
      if (blurAmt > 0.0002) {
        vec3 s0 = texture2D(tPixel, uv).rgb * 0.36;
        vec3 s1 = texture2D(tPixel, clamp(uv + vec2(blurAmt, 0.0), 0.002, 0.998)).rgb * 0.16;
        vec3 s2 = texture2D(tPixel, clamp(uv - vec2(blurAmt, 0.0), 0.002, 0.998)).rgb * 0.16;
        vec3 s3 = texture2D(tPixel, clamp(uv + vec2(0.0, blurAmt * 0.65), 0.002, 0.998)).rgb * 0.16;
        vec3 s4 = texture2D(tPixel, clamp(uv - vec2(0.0, blurAmt * 0.65), 0.002, 0.998)).rgb * 0.16;
        return s0 + s1 + s2 + s3 + s4;
      }
      return texture2D(tPixel, uv).rgb;
    }

    void main() {
      vec2 camUv = applyCamera(vUv);
      vec2 aspect = vec2(uAspect, 1.0);

      // 1. 360° GPU 径向时空水波折射环
      vec2 centerRef = vec2(0.5, 0.38);
      vec2 dc = (camUv - centerRef) * aspect;
      float rDist = length(dc);
      float waveFront = uRippleProg * 1.15;
      float ringEnv = 0.0;
      vec2 refrUv = camUv;
      if (uRippleProg > 0.001 && uRippleProg < 0.999) {
        float diff = rDist - waveFront;
        ringEnv = exp(-diff * diff * 95.0) * (1.0 - uRippleProg * 0.65);
        float rippleWave = sin(diff * 48.0) * ringEnv * 0.036;
        vec2 dir = rDist > 0.001 ? normalize(dc) / aspect : vec2(0.0);
        refrUv = clamp(camUv + dir * rippleWave, 0.002, 0.998);
      }

      // 2. 径向旋焦动感模糊 / 13-tap 丝滑高速水平甩镜 Whip Pan Motion Blur + 微 RGB 棱镜色散
      vec3 col;
      if (uWhipPan > 0.02) {
        vec3 acc = vec3(0.0);
        float wSum = 0.0;
        float span = uWhipPan * 0.055;
        for (int s = -6; s <= 6; s++) {
          float fn = float(s) / 6.0;
          float w = exp(-fn * fn * 1.8);
          float ox = fn * span;
          acc += sampleHD2D(clamp(refrUv + vec2(ox, 0.0), 0.002, 0.998)) * w;
          wSum += w;
        }
        col = (acc / max(0.001, wSum)) * (1.0 + uWhipPan * 0.14);
      } else if (uRadialBlur > 0.015) {
        vec2 dir = (refrUv - centerRef);
        vec3 acc = vec3(0.0);
        for (int s = 0; s < 5; s++) {
          float f = float(s) * 0.25 * uRadialBlur * 0.045;
          acc += sampleHD2D(clamp(refrUv - dir * f, 0.002, 0.998));
        }
        col = acc * 0.2;
      } else {
        float chr = uChromatic + ringEnv * 0.014;
        if (chr > 0.0016) {
          vec2 dir = (refrUv - 0.5) * chr;
          col = vec3(
            sampleHD2D(clamp(refrUv + dir, 0.002, 0.998)).r,
            sampleHD2D(refrUv).g,
            sampleHD2D(clamp(refrUv - dir, 0.002, 0.998)).b
          );
        } else {
          col = sampleHD2D(refrUv);
        }
      }

      // 3. 东方水墨银盐黑白 -> 丁达尔旋焦全彩爆发
      if (uInkDesat > 0.005) {
        float luma = dot(col, vec3(0.299, 0.587, 0.114));
        vec3 inkCol = vec3(pow(luma, 1.08) * 0.92, pow(luma, 1.05) * 0.96, pow(luma, 0.98) * 1.08);
        float colorMask = uRippleProg > 0.001 ? smoothstep(waveFront + 0.08, waveFront - 0.06, rDist) : 0.0;
        col = mix(col, inkCol, uInkDesat * (1.0 - colorMask));
      }
      col += vec3(1.0, 0.82, 0.45) * ringEnv * 0.92;

      // 4. 多光源柔和电影体积光晕 + 仅太阳/满月级强光源轻柔星芒 + 变形电影镜头拉丝炫光
      vec3 glowAcc = vec3(0.0);
      for (int i = 0; i < 4; i++) {
        float pw = uLightPow[i];
        if (pw > 0.01) {
          vec2 d = (camUv - uLightPos[i]) * aspect;
          float dist = length(d);
          float rad = max(0.06, uLightRad[i]);
          float halo = exp(-dist * dist / (rad * rad * 0.56)) * pw;
          float ang = atan(d.y, d.x);
          float rayMask = smoothstep(0.58, 0.95, uLightFlare[i]);
          float rays = mix(1.0, 0.90 + 0.10 * sin(ang * 10.0 + uTime * 0.65 + float(i)), rayMask);
          glowAcc += uLightCol[i] * halo * rays * (0.28 + 0.18 * uTyndallBurst);

          float fl = uLightFlare[i] * uAnamorphic;
          if (fl > 0.08) {
            float dy = abs(camUv.y - uLightPos[i].y);
            float dx = abs(camUv.x - uLightPos[i].x);
            float streak = exp(-dy * 185.0) * exp(-dx * 3.4) * fl * pw * 0.44;
            glowAcc += mix(uLightCol[i], vec3(0.55, 0.85, 1.0), 0.45) * streak;
          }
        }
      }
      col += glowAcc;

      // 5. 烽烟雷电瞬闪 + 暖金电影胶片漏光
      col += vec3(0.75, 0.85, 1.0) * uLightning * 0.42;
      if (uLightLeak > 0.01) {
        float leakGrad = exp(-pow((vUv.y - 0.48 + sin(vUv.x * 3.14) * 0.12) * 2.2, 2.0));
        float sweep = 0.65 + 0.35 * sin(vUv.x * 6.0 - uTime * 4.0);
        vec3 leakCol = mix(vec3(1.0, 0.45, 0.18), vec3(1.0, 0.86, 0.42), leakGrad);
        col += leakCol * uLightLeak * 0.46 * (0.45 + 0.55 * leakGrad * sweep);
      }

      // 6. 六大电影大师胶片色彩分级 LUT（0新海诚 / 1王家卫 / 2诺兰 / 3黑泽明 / 4希区柯克 / 5韦斯·安德森）
      float lumG = dot(col, vec3(0.299, 0.587, 0.114));
      if (uFilmGrade > 0.5 && uFilmGrade < 1.5) {
        // 王家卫：克制青绿阴影 + 暖琥珀高光胶片梦境（避免暗部全屏荧光绿偏色，保留霓虹冷蓝与绯红层次）
        vec3 shadowTint = vec3(-0.018, 0.032, 0.022) * (1.0 - smoothstep(0.12, 0.55, lumG));
        vec3 hiTint = vec3(0.085, 0.030, -0.045) * smoothstep(0.42, 0.96, lumG);
        col = col * vec3(1.02, 0.99, 0.96) + shadowTint + hiTint;
      } else if (uFilmGrade >= 1.5 && uFilmGrade < 2.5) {
        // 诺兰 IMAX：冷峻钢蓝暗位 + 锐利高反差
        col = mix(vec3(lumG), col, 0.84);
        col = (col - 0.5) * 1.14 + 0.5;
        col += vec3(-0.03, 0.01, 0.09) * (1.0 - lumG);
      } else if (uFilmGrade >= 2.5 && uFilmGrade < 3.5) {
        // 黑泽明：低饱和高雅东方水墨暖金（保留暗部青灰细节不死黑）
        col = mix(vec3(lumG), col, 0.78);
        col = col * 1.07 + vec3(0.015, 0.022, 0.036) * (1.0 - lumG);
        col += vec3(0.05, 0.03, -0.015) * smoothstep(0.42, 0.95, lumG);
      } else if (uFilmGrade >= 3.5 && uFilmGrade < 4.5) {
        // 希区柯克：暗调高反差心理悬疑张力
        col = (col - 0.48) * 1.20 + 0.46;
        col *= vec3(1.04, 0.95, 1.05);
      } else if (uFilmGrade >= 4.5) {
        // 韦斯·安德森：明亮复古暖粉黄糖果胶片
        col = col * vec3(1.09, 1.04, 0.95) + vec3(0.04, 0.025, 0.01);
      }

      // 7. 电影暗角（受大师级 uVignetteBoost 调制）
      float edgeDist = length((vUv - 0.5) * vec2(1.05, 1.0));
      float vig = smoothstep(0.96, 0.32, edgeDist);
      col *= mix(clamp(0.66 - uVignetteBoost * 0.55, 0.38, 0.85), 1.04, vig);

      // 8. Studio v8.0 GPU 4×4 Bayer 有序像素抖动（借鉴 Borealiscodes：赋予像素色阶《八方旅人/蔚蓝》独立游戏级手工颗粒感！）
      if (uBayerStrength > 0.005) {
        vec2 pix = floor(gl_FragCoord.xy / 3.0);
        int bx = int(mod(pix.x, 4.0));
        int by = int(mod(pix.y, 4.0));
        float bayer = 0.0;
        if (by == 0) {
          bayer = bx == 0 ? 0.0 : (bx == 1 ? 8.0 : (bx == 2 ? 2.0 : 10.0));
        } else if (by == 1) {
          bayer = bx == 0 ? 12.0 : (bx == 1 ? 4.0 : (bx == 2 ? 14.0 : 6.0));
        } else if (by == 2) {
          bayer = bx == 0 ? 3.0 : (bx == 1 ? 11.0 : (bx == 2 ? 1.0 : 9.0));
        } else {
          bayer = bx == 0 ? 15.0 : (bx == 1 ? 7.0 : (bx == 2 ? 13.0 : 5.0));
        }
        float dither = (bayer / 16.0 - 0.5) * (0.048 * uBayerStrength);
        // 仅作用于中间柔和色阶渐变，保持极暗黑边与最亮高光纯净通透
        float midMask = smoothstep(0.03, 0.16, lumG) * (1.0 - smoothstep(0.84, 0.98, lumG));
        col += vec3(dither * midMask);
      }

      gl_FragColor = vec4(max(col, 0.0), 1.0);
    }
  `,
};

// ---------------------------------------------------------------------------
// 7. 1080×1920 电影前景艺术合成层（垂枝框景 / 音浪彩带 / 弯月飞花转场 / 章节字卡 / 电影落款）
// ---------------------------------------------------------------------------
function drawRoundedRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

function _getFgBranchCache() {
  if (_getFgBranchCache._canvas) return _getFgBranchCache._canvas;
  // v6.3 性能优化：将带 blur(5px) 的前景虚化垂枝预渲染到 360×380 离屏缓存，砍掉每帧 207 万像素软件模糊开销！
  const c = document.createElement("canvas");
  c.width = 360;
  c.height = 380;
  const gctx = c.getContext("2d");
  gctx.save();
  gctx.filter = "blur(5px)";
  gctx.strokeStyle = "rgba(22, 11, 22, 0.68)";
  gctx.lineCap = "round";
  gctx.lineWidth = 14;
  gctx.beginPath();
  gctx.moveTo(10, 110);
  gctx.bezierCurveTo(100, 120, 180, 195, 275, 175);
  gctx.stroke();

  gctx.lineWidth = 8;
  gctx.beginPath();
  gctx.moveTo(155, 160);
  gctx.quadraticCurveTo(195, 225, 170, 295);
  gctx.stroke();

  const buds = [
    [108, 128, 22], [156, 155, 28], [208, 182, 26], [268, 174, 24],
    [184, 218, 25], [174, 272, 20], [226, 158, 18], [132, 186, 19],
  ];
  buds.forEach(([bx, by, br], i) => {
    const g = gctx.createRadialGradient(bx, by, 2, bx, by, br);
    g.addColorStop(0, i % 3 === 0 ? "rgba(255, 228, 236, 0.78)" : i % 2 === 0 ? "rgba(251, 113, 133, 0.78)" : "rgba(225, 29, 72, 0.72)");
    g.addColorStop(1, "rgba(136, 19, 55, 0.0)");
    gctx.fillStyle = g;
    gctx.beginPath();
    gctx.arc(bx, by, br, 0, Math.PI * 2);
    gctx.fill();
  });
  gctx.restore();
  _getFgBranchCache._canvas = c;
  return c;
}

function drawForegroundParallaxFrame(ctx, t, cam, theme) {
  if (theme !== "snow_pavilion") return;
  const fgDx = -cam.panX * OUT_W * 1.35;
  const fgDy = cam.panY * OUT_H * 1.15;
  const sway = Math.sin(t * 1.5) * 10;
  ctx.drawImage(_getFgBranchCache(), Math.round(-40 + fgDx + sway * 0.6), Math.round(fgDy));
}

function drawSilkMusicRibbons(ctx, t, cam, audio) {
  if (cam.act !== 2 || cam.actU < 0.46) return;
  const localAlpha = smoothstep(0.46, 0.56, cam.actU) * (1.0 - smoothstep(0.90, 1.0, cam.actU));
  if (localAlpha <= 0.01) return;

  ctx.save();
  ctx.globalAlpha = localAlpha * 0.80;
  ctx.globalCompositeOperation = "screen";
  for (let r = 0; r < 3; r++) {
    const grad = ctx.createLinearGradient(120, 1080, 960, 560);
    grad.addColorStop(0.0, "rgba(253, 224, 71, 0.0)");
    grad.addColorStop(0.35, r === 0 ? "rgba(254, 240, 138, 0.85)" : r === 1 ? "rgba(251, 113, 133, 0.75)" : "rgba(125, 211, 252, 0.78)");
    grad.addColorStop(0.75, "rgba(253, 164, 175, 0.55)");
    grad.addColorStop(1.0, "rgba(255, 255, 255, 0.0)");
    ctx.strokeStyle = grad;
    ctx.lineWidth = (5.5 - r * 1.2) * (0.85 + 0.55 * audio.mid);
    ctx.shadowColor = r === 0 ? "#fde047" : "#fb7185";
    ctx.shadowBlur = 18;
    ctx.beginPath();
    for (let i = 0; i <= 42; i++) {
      const u = i / 42;
      const x = lerp(630, 160 + r * 260, u) + Math.sin(u * Math.PI * 3.0 - t * 3.8 + r * 1.4) * (95 + 55 * audio.mid) * Math.sin(u * Math.PI);
      const y = lerp(1150, 420 + r * 80, u) + Math.cos(u * Math.PI * 2.5 - t * 3.1 + r) * (58 + 38 * audio.bass);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }
  ctx.restore();
}

function drawPetalStormWipe(ctx, wipeProg, wipePetals, t) {
  if (wipeProg <= 0.005 || wipeProg >= 0.995) return;
  const bell = Math.sin(wipeProg * Math.PI);
  ctx.save();
  const frontX = lerp(OUT_W + 360, -360, easeInOutCubic(wipeProg));
  const mist = ctx.createLinearGradient(frontX - 420, 0, frontX + 420, OUT_H);
  mist.addColorStop(0.0, "rgba(15, 23, 42, 0.0)");
  mist.addColorStop(0.35, `rgba(244, 63, 94, ${0.28 * bell})`);
  mist.addColorStop(0.50, `rgba(255, 241, 242, ${0.58 * bell})`);
  mist.addColorStop(0.65, `rgba(251, 113, 133, ${0.28 * bell})`);
  mist.addColorStop(1.0, "rgba(15, 23, 42, 0.0)");
  ctx.fillStyle = mist;
  ctx.fillRect(0, 0, OUT_W, OUT_H);

  for (let i = 0; i < wipePetals.length; i++) {
    const p = wipePetals[i];
    const slopeOffset = (p.y / OUT_H - 0.5) * 420;
    const px0 = lerp(OUT_W + 240 + p.delay * 780 + slopeOffset, -320 - (1.0 - p.delay) * 480 + slopeOffset, wipeProg);
    if (px0 < -140 || px0 > OUT_W + 140) continue;
    const py0 = p.y + Math.sin(wipeProg * 7.5 + p.phase) * 85 + (wipeProg - 0.5) * 320;
    const rot = p.rot0 + wipeProg * p.spin + t * 2.2;
    const tumble = 0.35 + 0.65 * Math.abs(Math.cos(wipeProg * 9.0 + p.phase));

    ctx.save();
    ctx.translate(px0, py0);
    ctx.rotate(rot);
    ctx.scale(1.0, tumble);
    ctx.globalAlpha = clamp(bell * 1.35, 0, 0.92);
    ctx.fillStyle = "rgba(253, 164, 175, 0.25)";
    ctx.beginPath();
    ctx.ellipse(p.rx * 0.9, 0, p.rx * 1.4, p.ry * 0.45, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = p.color;
    ctx.beginPath();
    ctx.moveTo(-p.rx, 0);
    ctx.quadraticCurveTo(0, -p.ry * 1.15, p.rx, 0);
    ctx.quadraticCurveTo(0, p.ry * 0.95, -p.rx, 0);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }
  ctx.restore();
}

function drawForegroundArtAndLyrics(ctx, t, duration, audio, config, cam, fgParticles, wipePetals, posterMode, isBespoke = false) {
  const theme = config.theme || "snow_pavilion";
  const storyScript = config.storyScript || null;
  const activeWorld = (storyScript && storyScript.world) || config.world || theme;
  const fgFx = (storyScript && storyScript.foregroundFx) || (theme === "snow_pavilion" ? "plum_snow" : (theme === "sunset_seaside" ? "wind_sparks" : "rain_bokeh"));

  // 仅古风雪夜剧场绘制红梅垂枝与琵琶光带，现代定制世界彻底摆脱流水线装饰！
  if (!isBespoke && fgFx === "plum_snow") {
    drawForegroundParallaxFrame(ctx, t, cam, theme);
    drawSilkMusicRibbons(ctx, t, cam, audio);
  }

  // 按不同电影世界定制专属前景轻盈空气粒子/焦外光斑（克制不遮挡画面主体）
  const pt = t * cam.slowMoFactor;
  const particleCount = isBespoke ? Math.min(20, fgParticles.length) : fgParticles.length;
  ctx.save();
  for (let i = 0; i < particleCount; i++) {
    const p = fgParticles[i];
    let vx = p.vx;
    let vy = p.vy;
    if (fgFx === "glass_bokeh") {
      vx = -120 - (i % 5) * 35;
      vy = 6;
    } else if (fgFx === "wind_sparks") {
      vx = -150 - (i % 4) * 40;
      vy = -26 - (i % 3) * 14;
    } else if (fgFx === "sun_dust") {
      vx = 14 + (i % 3) * 8;
      vy = -12 + Math.sin(p.phase) * 10;
    } else if (fgFx === "star_motes") {
      vx = -10;
      vy = -18;
    } else if (fgFx === "rain_bokeh") {
      vx = -22;
      vy = 62;
    }
    const px0 = ((p.x0 + pt * vx - cam.panX * OUT_W * 1.15 + Math.sin(pt * 1.2 + p.phase) * 24) % OUT_W + OUT_W) % OUT_W;
    const py0 = ((p.y0 + pt * vy + cam.panY * OUT_H * 1.15) % OUT_H + OUT_H) % OUT_H;
    const rad = p.radius * (isBespoke ? 0.72 : 1.0) * (0.9 + 0.22 * Math.sin(t * 2.4 + p.phase));
    const grad = ctx.createRadialGradient(px0, py0, 0, px0, py0, rad);
    if (fgFx === "sun_dust" || fgFx === "wind_sparks" || theme === "sunset_seaside" || (!isBespoke && p.kind === "ember")) {
      grad.addColorStop(0.0, "rgba(254, 240, 138, 0.48)");
      grad.addColorStop(0.5, "rgba(251, 146, 60, 0.16)");
      grad.addColorStop(1.0, "rgba(251, 146, 60, 0.0)");
    } else if (fgFx === "glass_bokeh" || fgFx === "rain_bokeh") {
      const warm = i % 2 === 0;
      grad.addColorStop(0.0, warm ? "rgba(253, 224, 71, 0.34)" : "rgba(125, 211, 252, 0.34)");
      grad.addColorStop(0.55, warm ? "rgba(251, 146, 60, 0.12)" : "rgba(56, 189, 248, 0.12)");
      grad.addColorStop(1.0, "rgba(15, 23, 42, 0.0)");
    } else if (fgFx === "star_motes") {
      grad.addColorStop(0.0, "rgba(224, 242, 254, 0.40)");
      grad.addColorStop(0.55, "rgba(147, 197, 253, 0.12)");
      grad.addColorStop(1.0, "rgba(147, 197, 253, 0.0)");
    } else if (p.kind === "petal") {
      grad.addColorStop(0.0, "rgba(253, 164, 175, 0.72)");
      grad.addColorStop(0.55, "rgba(244, 63, 94, 0.24)");
      grad.addColorStop(1.0, "rgba(244, 63, 94, 0.0)");
    } else {
      grad.addColorStop(0.0, "rgba(240, 249, 255, 0.58)");
      grad.addColorStop(0.55, "rgba(186, 230, 253, 0.18)");
      grad.addColorStop(1.0, "rgba(186, 230, 253, 0.0)");
    }
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(px0, py0, rad, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();

  if (!isBespoke && !posterMode && cam.petalWipe > 0.005) {
    drawPetalStormWipe(ctx, cam.petalWipe, wipePetals, t);
  }
  if (posterMode) return;

  const artisan = config.artisanRestraint !== false;
  const isLandscape = OUT_W > OUT_H;

  // 电影宽银幕上下黑边开合呼吸（16:9 与 9:16 自适应比例；启用 Diegetic 全屏流派或 noLetterbox 时自动释放 100% 全屏画卷）
  const activeLyricStyle = String(config.lyricStyle || "auto").trim().toLowerCase();
  const suppressLetterbox = Boolean(config.noLetterbox) || (activeLyricStyle !== "auto" && activeLyricStyle !== "");
  const barH = suppressLetterbox ? 0 : Math.round(cam.letterbox * (isLandscape ? OUT_H * 0.055 : 76));
  if (barH > 1) {
    ctx.fillStyle = "rgba(3, 5, 12, 0.94)";
    ctx.fillRect(0, 0, OUT_W, barH);
    ctx.fillRect(0, OUT_H - barH, OUT_W, barH);
  }

  // 真人独立电影暗场呼吸停顿（经典 8 幕用固定离别节点；v8.0 多景别总谱在 breath_black 切镜瞬间触发极柔呼吸暗场！）
  if (artisan && !isBespoke) {
    const progNow = clamp(t / Math.max(1, duration), 0, 1);
    let breathDark = 0.0;
    if (progNow >= 0.428 && progNow <= 0.448) {
      breathDark = Math.sin(((progNow - 0.428) / 0.020) * Math.PI) * 0.56;
    } else if (progNow >= 0.786 && progNow <= 0.802) {
      breathDark = Math.sin(((progNow - 0.786) / 0.016) * Math.PI) * 0.48;
    }
    if (breathDark > 0.01) {
      ctx.fillStyle = `rgba(4, 7, 15, ${breathDark})`;
      ctx.fillRect(0, 0, OUT_W, OUT_H);
    }
  } else if (isBespoke && cam.cutDark && cam.cutDark > 0.01) {
    ctx.fillStyle = `rgba(4, 7, 15, ${clamp(cam.cutDark, 0, 0.82)})`;
    ctx.fillRect(0, 0, OUT_W, OUT_H);
  }

  // 开场电影片名：instantHook 模式下跳过慢热占屏片名直接让首帧动作与副歌炸场！
  const instantHook = Boolean(config.instantHook || (storyScript && storyScript.instantHook));
  const titleStart = instantHook ? 9999.0 : (artisan ? 1.50 : 0.25);
  const titleEnd = instantHook ? -1.0 : (artisan ? 5.10 : 4.55);
  const titleBaseY = isLandscape
    ? Math.round(OUT_H * (activeWorld === "subway_empty_seat" ? 0.27 : 0.21))
    : (activeWorld === "subway_empty_seat" ? 632 : (activeWorld === "classroom_summer_window" ? 246 : 276));
  if (t >= titleStart && t <= titleEnd) {
    const aIn = easeOutCubic(clamp((t - titleStart) / 0.85, 0, 1));
    const aOut = 1.0 - smoothstep(titleEnd - 0.95, titleEnd, t);
    const alpha = aIn * aOut;
    if (alpha > 0.01) {
      ctx.save();
      ctx.globalAlpha = alpha * (artisan ? 0.92 : 1.0);
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      const yLift = (1.0 - aIn) * 16;
      if (artisan) {
        const cleanTitle = String(config.songTitle || "发如雪").replace(/[《》]/g, "").trim();
        ctx.shadowColor = "rgba(0, 0, 0, 0.78)";
        ctx.shadowBlur = 18;
        ctx.font = '300 66px "SimSun", "STSong", "Microsoft YaHei UI", serif';
        ctx.fillStyle = "rgba(255, 251, 240, 0.95)";
        ctx.fillText(cleanTitle.split("").join(" "), OUT_W / 2, titleBaseY + yLift);
        if (config.artist && config.artist !== "原唱") {
          ctx.font = '300 24px "Microsoft YaHei UI", "PingFang SC", sans-serif';
          ctx.fillStyle = "rgba(241, 245, 249, 0.74)";
          ctx.fillText(String(config.artist), OUT_W / 2, titleBaseY + 64 + yLift);
        }
      } else {
        ctx.shadowColor = "rgba(254, 240, 138, 0.72)";
        ctx.shadowBlur = 32;
        ctx.font = '800 84px "Microsoft YaHei UI", "PingFang SC", serif';
        ctx.fillStyle = "#fffbeb";
        ctx.fillText(config.heroHeadline || `《${config.songTitle || "发如雪"}》`, OUT_W / 2, titleBaseY - 8 + yLift);
        ctx.shadowBlur = 12;
        ctx.shadowColor = "rgba(0, 0, 0, 0.8)";
        ctx.font = '600 28px "Microsoft YaHei UI", "PingFang SC", sans-serif';
        ctx.fillStyle = "rgba(254, 243, 199, 0.92)";
        ctx.fillText(`${config.artist || "原唱"}  ·  HD-2D 像素微电影`, OUT_W / 2, titleBaseY + 68 + yLift);
      }
      ctx.restore();
    }
  }

  // 终幕落款：彻底杜绝给现代情歌硬塞 "拾 年" 流水线遗留！仅古风《发如雪》或显式指定 closingSignature 时显示
  const CHAPTER_TITLES = [
    "",
    "壹 · 拾年前 · 红梅初逢",
    "贰 · 烽烟骤起 · 长桥泪别",
    "叁 · 独守十载 · 青丝成雪",
    "肆 · 轮回奔赴 · 万灯归途",
    "伍 · 大雪落镜 · 屏息相望",
    "终 · 白首相拥 · 犹是少年",
    "拾年风雪 · 终不负君",
  ];
  const explicitClosing = (storyScript && storyScript.closingSignature) || "";
  const legacyTenYear = (!isBespoke && theme === "snow_pavilion" && String(config.songTitle || "").includes("发如雪")) ? "拾 年" : "";
  const artisanClosing = explicitClosing || legacyTenYear;
  if ((!artisan && !isBespoke && cam.act >= 2 && cam.act <= 8) || (artisan && artisanClosing && cam.act === 8)) {
    const chTxt = artisan ? artisanClosing : CHAPTER_TITLES[cam.act - 1];
    const chIn = easeOutCubic(clamp(cam.actU / 0.22, 0, 1));
    const chOut = cam.act === 8 ? (1.0 - smoothstep(0.75, 0.98, cam.actU)) : (1.0 - smoothstep(0.32, 0.48, cam.actU));
    const chAlpha = chIn * chOut;
    if (chTxt && chAlpha > 0.02) {
      ctx.save();
      ctx.globalAlpha = chAlpha * (artisan ? 0.82 : 0.92);
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      const cy = cam.act === 8 ? 316 : 196;
      ctx.font = artisan
        ? '300 40px "SimSun", "STSong", "Microsoft YaHei UI", serif'
        : (cam.act === 8 ? '700 44px "Microsoft YaHei UI", serif' : '600 26px "Microsoft YaHei UI", serif');
      if (!artisan) {
        const cw = ctx.measureText(chTxt).width;
        ctx.strokeStyle = "rgba(254, 240, 138, 0.55)";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(OUT_W / 2 - cw / 2 - 48, cy);
        ctx.lineTo(OUT_W / 2 - cw / 2 - 14, cy);
        ctx.moveTo(OUT_W / 2 + cw / 2 + 14, cy);
        ctx.lineTo(OUT_W / 2 + cw / 2 + 48, cy);
        ctx.stroke();
      }
      ctx.shadowColor = "rgba(0, 0, 0, 0.85)";
      ctx.shadowBlur = 14;
      ctx.fillStyle = "#fef3c7";
      ctx.fillText(chTxt, OUT_W / 2, cy);
      ctx.restore();
    }
  }

  // 底部液态声波丝带：真人留白模式下默认彻底移除（消除 KTV/自动模板味，把湖面纵深还给画面！）
  if (!artisan) {
    ctx.save();
    const waveY = isLandscape ? Math.round(OUT_H * 0.925) : 1698;
    const waveW = isLandscape ? 880 : 680;
    const startX = (OUT_W - waveW) / 2;
    const segs = 40;
    const stepX = waveW / segs;
    const grad = ctx.createLinearGradient(startX, waveY, startX + waveW, waveY);
    grad.addColorStop(0.0, "rgba(255,255,255,0.0)");
    grad.addColorStop(0.25, "rgba(186,230,253,0.78)");
    grad.addColorStop(0.5, "rgba(254,240,138,0.94)");
    grad.addColorStop(0.75, "rgba(253,164,175,0.82)");
    grad.addColorStop(1.0, "rgba(255,255,255,0.0)");
    ctx.strokeStyle = grad;
    ctx.lineWidth = 2.6;
    ctx.shadowColor = "rgba(254, 240, 138, 0.45)";
    ctx.shadowBlur = 10;
    const pts = [];
    for (let i = 0; i <= segs; i++) {
      const mirIdx = Math.abs(i - segs / 2);
      const val = audio.bands[Math.floor(mirIdx) % 16] || 0.3;
      const win = Math.sin((i / segs) * Math.PI);
      const amp = val * win * (22 + 14 * audio.bass);
      pts.push({ x: startX + i * stepX, y: waveY - amp * Math.sin(t * 5.8 + i * 0.35) });
    }
    ctx.beginPath();
    ctx.moveTo(pts[0].x, pts[0].y);
    for (let i = 1; i < pts.length - 1; i++) {
      ctx.quadraticCurveTo(pts[i].x, pts[i].y, (pts[i].x + pts[i + 1].x) * 0.5, (pts[i].y + pts[i + 1].y) * 0.5);
    }
    ctx.lineTo(pts[pts.length - 1].x, pts[pts.length - 1].y);
    ctx.stroke();
    ctx.restore();
  }

  // 同步歌词：支持 4 套 Diegetic 叙事歌词装置 (stardew_rpg_box / torn_paper_cards / kinetic_serif_glow / cinema_minimal_serif)
  const useCustomLyricStyle = activeLyricStyle !== "auto" && activeLyricStyle !== "";
  const inVisualSilence = artisan && !instantHook && !useCustomLyricStyle && (
    t < 1.65
    || (cam.act === 6 && cam.actU > 0.52)
    || (cam.act === 7 && cam.actU < 0.28)
    || t > duration - 2.2
  );
  const lyrics = config.lyrics || [];
  let active = null;
  if (!inVisualSilence) {
    for (let i = 0; i < lyrics.length; i++) {
      if (t >= lyrics[i].start && t <= lyrics[i].end) {
        active = lyrics[i];
        break;
      }
    }
  }
  if (active) {
    const localIn = easeOutQuint(clamp((t - active.start) / 0.36, 0, 1));
    const localOut = 1.0 - smoothstep(active.end - 0.30, active.end, t);
    const alpha = localIn * localOut;
    if (alpha > 0.01) {
      const txt = String(active.line1 || active.text || "").trim();
      const lStyle = String(active.style || activeLyricStyle || "auto").trim().toLowerCase();
      const slideY = (1.0 - localIn) * (artisan ? 8 : 16);
      ctx.save();
      ctx.globalAlpha = alpha * (lStyle === "auto" && artisan ? 0.90 : 0.98);
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";

      if (lStyle === "stardew_rpg_box") {
        // 装置 1：《星露谷》木纹金边羊皮纸 RPG 像素对话框（对标 87.8 万赞《麦恩莉》）
        const fontSize = isLandscape ? (txt.length > 16 ? 38 : 46) : (txt.length > 14 ? 36 : 44);
        ctx.font = `700 ${fontSize}px "Microsoft YaHei UI", "SimHei", sans-serif`;
        const tw = ctx.measureText(txt).width;
        const boxW = Math.min(OUT_W - 140, Math.max(460, tw + 136));
        const boxH = isLandscape ? 104 : 112;
        const bx = Math.round((OUT_W - boxW) / 2);
        const by = Math.round((isLandscape ? OUT_H * 0.855 : 1580) - boxH / 2 + slideY);

        // 立体落影
        ctx.fillStyle = "rgba(20, 12, 6, 0.42)";
        ctx.fillRect(bx + 8, by + 10, boxW, boxH);
        // 深棕木纹外框 -> 焦糖金中框 -> 暖米羊皮纸内底
        ctx.fillStyle = "#5c3317";
        ctx.fillRect(bx - 6, by - 6, boxW + 12, boxH + 12);
        ctx.fillStyle = "#c97a2b";
        ctx.fillRect(bx, by, boxW, boxH);
        ctx.fillStyle = "#eab676";
        ctx.fillRect(bx + 5, by + 5, boxW - 10, boxH - 10);
        ctx.fillStyle = "#faebd0";
        ctx.fillRect(bx + 10, by + 10, boxW - 20, boxH - 20);
        // 底部暖影立体折边与四角金属像素钉
        ctx.fillStyle = "#e8cfa6";
        ctx.fillRect(bx + 10, by + boxH - 18, boxW - 20, 8);
        for (const [rx, ry] of [[bx + 14, by + 14], [bx + boxW - 22, by + 14], [bx + 14, by + boxH - 22], [bx + boxW - 22, by + boxH - 22]]) {
          ctx.fillStyle = "#b45309";
          ctx.fillRect(rx, ry, 8, 8);
        }
        // 左侧粉色像素音符 ♪
        ctx.fillStyle = "#f472b6";
        ctx.font = `900 ${Math.round(fontSize * 0.92)}px "Microsoft YaHei UI", sans-serif`;
        ctx.fillText("♪", bx + 44, by + boxH / 2 + 2);
        // 深褐清晰歌词正文
        ctx.fillStyle = "#3b2314";
        ctx.font = `700 ${fontSize}px "Microsoft YaHei UI", "SimHei", sans-serif`;
        ctx.fillText(txt, bx + boxW / 2 + 12, by + boxH / 2 + 2);
      } else if (lStyle === "torn_paper_cards") {
        // 装置 2：手工牛皮撕纸方块字卡（对标 52.2 万赞《把回忆拼好给你》，含 '|' 时自动左右分屏贴字如 '时|差'）
        const drawCard = (label, cx, cy, cardSize, rotRad, isDarkSide) => {
          ctx.save();
          ctx.translate(cx, cy);
          ctx.rotate(rotRad);
          ctx.shadowColor = "rgba(15, 23, 42, 0.34)";
          ctx.shadowBlur = 12;
          ctx.shadowOffsetX = 3;
          ctx.shadowOffsetY = 5;
          ctx.fillStyle = isDarkSide ? "rgba(30, 41, 59, 0.76)" : "#f3e2bc";
          ctx.fillRect(-cardSize / 2, -cardSize / 2, cardSize, cardSize);
          ctx.shadowColor = "transparent";
          ctx.strokeStyle = isDarkSide ? "rgba(226, 232, 240, 0.58)" : "#d6be8c";
          ctx.lineWidth = 2.5;
          ctx.strokeRect(-cardSize / 2, -cardSize / 2, cardSize, cardSize);
          ctx.fillStyle = isDarkSide ? "#f8fafc" : "#292118";
          ctx.font = `700 ${Math.round(cardSize * 0.56)}px "KaiTi", "STKaiti", "SimSun", serif`;
          ctx.fillText(label, 0, 2);
          ctx.restore();
        };

        if (txt.includes("|")) {
          const [leftPart, rightPart] = txt.split("|", 2).map((s) => s.trim());
          const cy = Math.round(OUT_H * (active.yRatio != null ? active.yRatio : 0.24) + slideY);
          const sz = isLandscape ? 92 : 84;
          if (leftPart) drawCard(leftPart, Math.round(OUT_W * 0.24), cy, sz, -0.04, false);
          if (rightPart) drawCard(rightPart, Math.round(OUT_W * 0.74), cy, sz, 0.04, true);
        } else {
          const chars = Array.from(txt).slice(0, 12);
          const sz = isLandscape ? (chars.length > 8 ? 62 : 76) : 64;
          const gap = 8;
          const totalW = chars.length * sz + Math.max(0, chars.length - 1) * gap;
          const startX = (OUT_W - totalW) / 2 + sz / 2;
          const cy = Math.round(OUT_H * (active.yRatio != null ? active.yRatio : 0.84) + slideY);
          for (let i = 0; i < chars.length; i++) {
            const tilt = ((i % 3) - 1) * 0.045;
            const yOff = (i % 2 === 0 ? -3 : 4);
            drawCard(chars[i], startX + i * (sz + gap), cy + yOff, sz, tilt, false);
          }
        }
      } else if (lStyle === "kinetic_serif_glow") {
        // 装置 3：主副字号剧烈落差 + 白色辉光动能衬线排版（对标 8.1 万赞 Web 动能歌词）
        const chars = Array.from(txt);
        const cy = Math.round(OUT_H * (active.yRatio != null ? active.yRatio : 0.56) + slideY);
        const bigSz = isLandscape ? 104 : 84;
        const smallSz = isLandscape ? 54 : 46;
        const bigIndices = new Set([0]);
        if (chars.length >= 6) bigIndices.add(Math.floor(chars.length * 0.62));
        const metrics = chars.map((ch, idx) => {
          const sz = bigIndices.has(idx) ? bigSz : smallSz;
          ctx.font = `700 ${sz}px "SimSun", "STSong", "Noto Serif SC", serif`;
          return { ch, sz, w: ctx.measureText(ch).width + (bigIndices.has(idx) ? 8 : 3) };
        });
        const totalW = metrics.reduce((acc, m) => acc + m.w, 0);
        let curX = (OUT_W - totalW) / 2;
        const popScale = lerp(0.92, 1.0, localIn);
        ctx.save();
        ctx.translate(OUT_W / 2, cy);
        ctx.scale(popScale, popScale);
        ctx.translate(-OUT_W / 2, -cy);
        ctx.textAlign = "left";
        for (let i = 0; i < metrics.length; i++) {
          const m = metrics[i];
          const yBias = m.sz === bigSz ? -8 : 10;
          ctx.font = `700 ${m.sz}px "SimSun", "STSong", "Noto Serif SC", serif`;
          ctx.shadowColor = "rgba(255, 255, 255, 0.85)";
          ctx.shadowBlur = m.sz === bigSz ? 28 : 14;
          ctx.fillStyle = "#ffffff";
          ctx.fillText(m.ch, curX, cy + yBias);
          curX += m.w;
        }
        ctx.restore();
      } else if (lStyle === "cinema_minimal_serif") {
        // 装置 4：全屏无底框极简细衬线白字 + 细腻深色描边（对标 63.7 万赞《我不难过》）
        const ly = Math.round((isLandscape ? OUT_H * 0.90 : 1656) + slideY);
        const fontSize = isLandscape ? (txt.length > 18 ? 38 : 44) : 40;
        ctx.font = `400 ${fontSize}px "SimSun", "STSong", "Microsoft YaHei UI", serif`;
        ctx.lineWidth = 4.5;
        ctx.lineJoin = "round";
        ctx.strokeStyle = "rgba(18, 22, 34, 0.78)";
        ctx.strokeText(txt, OUT_W / 2, ly);
        ctx.shadowColor = "rgba(4, 8, 18, 0.85)";
        ctx.shadowBlur = 12;
        ctx.fillStyle = "rgba(255, 252, 245, 0.96)";
        ctx.fillText(txt, OUT_W / 2, ly);
      } else if (artisan) {
        // 默认保留原有极简院线无黑框电影字幕（100% 兼容旧测试与历史作品）
        const ly = (isLandscape ? Math.round(OUT_H * 0.895) : 1656) + slideY;
        const fontSize = isLandscape ? (txt.length > 18 ? 36 : 42) : (txt.length > 16 ? 36 : 42);
        ctx.font = `400 ${fontSize}px "Microsoft YaHei UI", "PingFang SC", sans-serif`;
        ctx.shadowColor = "rgba(3, 6, 16, 0.92)";
        ctx.shadowBlur = 18;
        ctx.shadowOffsetY = 2;
        ctx.fillStyle = "rgba(255, 251, 240, 0.93)";
        ctx.fillText(txt, OUT_W / 2, ly);
        ctx.shadowBlur = 6;
        ctx.fillText(txt, OUT_W / 2, ly);
      } else {
        const ly = (isLandscape ? Math.round(OUT_H * 0.885) : 1636) + slideY;
        const fontSize = isLandscape ? (txt.length > 18 ? 38 : 46) : (txt.length > 16 ? 42 : 52);
        ctx.font = `700 ${fontSize}px "Microsoft YaHei UI", "PingFang SC", sans-serif`;
        const tw = ctx.measureText(txt).width;
        const pillW = Math.min(OUT_W - 140, tw + 70);

        drawRoundedRect(ctx, (OUT_W - pillW) / 2, ly - 40, pillW, 80, 24);
        ctx.fillStyle = "rgba(8, 12, 26, 0.56)";
        ctx.fill();
        ctx.strokeStyle = "rgba(254, 243, 199, 0.24)";
        ctx.lineWidth = 1.5;
        ctx.stroke();

        ctx.shadowColor = "rgba(0, 0, 0, 0.85)";
        ctx.shadowBlur = 16;
        ctx.fillStyle = "#fffbeb";
        ctx.fillText(txt, OUT_W / 2, ly + 1);
      }
      ctx.restore();
    }
  }

  // 片尾温柔电影渐暗收束
  if (cam.endFade > 0.01) {
    ctx.fillStyle = `rgba(3, 5, 12, ${clamp(cam.endFade, 0, 0.96)})`;
    ctx.fillRect(0, 0, OUT_W, OUT_H);
  }
}

// ---------------------------------------------------------------------------
// 8. 统一控制器：window.VibeCinema (v6.0 Epic Master Story Edition)
// ---------------------------------------------------------------------------
class HD2DPixelStoryController {
  constructor() {
    this.initialized = false;
    this.config = null;
    this.envelope = null;
    this.renderer = null;
    this.composer = null;
    this.pixelCanvas = document.createElement("canvas");
    this.pixelCanvas.width = PW;
    this.pixelCanvas.height = PH;
    this.pctx = this.pixelCanvas.getContext("2d", { alpha: false });
    this.pctx.imageSmoothingEnabled = false;

    this.webglCanvas = document.getElementById("webgl-canvas");
    this.compositeCanvas = document.getElementById("composite-canvas");
    this.ctx2d = this.compositeCanvas.getContext("2d", { alpha: false });
    this.ghostCanvas = document.createElement("canvas");
    this.ghostCanvas.width = OUT_W;
    this.ghostCanvas.height = OUT_H;
    this.ghostCtx = this.ghostCanvas.getContext("2d", { alpha: false });
    this.lastGhostFrame = -999;
    this.customRenderer = null;
    this.customSceneMeta = null;
    this.storyScript = null;
    this.activeWorld = "snow_pavilion";
  }

  async loadCustomScene(sceneUrl) {
    if (!sceneUrl) {
      this.customRenderer = null;
      this.customSceneMeta = null;
      return { ok: true, loaded: false };
    }
    const sep = String(sceneUrl).includes("?") ? "&" : "?";
    const mod = await import(`${sceneUrl}${sep}v=${Date.now()}`);
    const fn = mod.renderCustomScene || mod.render || mod.default;
    if (typeof fn !== "function") {
      throw new Error(`单曲定制场景模块未导出 renderCustomScene / default 函数: ${sceneUrl}`);
    }
    this.customRenderer = fn;
    this.customSceneMeta = mod.SCENE_META || { url: sceneUrl };
    if (window.__VIBE_WEBGL_INFO__) {
      window.__VIBE_WEBGL_INFO__.hasCustomScene = true;
      window.__VIBE_WEBGL_INFO__.customSceneMeta = this.customSceneMeta;
    }
    return { ok: true, loaded: true, meta: this.customSceneMeta };
  }

  init(config, envelope) {
    this.config = Object.assign(
      {
        engine: "hd2d_pixel_story",
        theme: "snow_pavilion",
        palette: "snow_pavilion",
        world: "",
        storyScript: null,
        aspectRatio: "16:9",
        width: 1920,
        height: 1080,
        pixelWidth: 640,
        pixelHeight: 360,
        fps: 30,
        durationSec: 60.0,
        songTitle: "发如雪",
        artist: "周杰伦",
        heroHeadline: "《发如雪 · 拾年》",
        posterMode: false,
        artisanRestraint: true,
        seed: 20261210,
        lyrics: [],
        directorConfig: DEFAULT_DIRECTOR_CFG,
      },
      config || {}
    );
    const reqAr = String(this.config.aspectRatio || "16:9").trim().toLowerCase();
    const isPortrait = reqAr === "9:16" || reqAr === "portrait" || (Number(this.config.height) > Number(this.config.width));
    OUT_W = Number(this.config.width) || (isPortrait ? 1080 : 1920);
    OUT_H = Number(this.config.height) || (isPortrait ? 1920 : 1080);
    PW = Number(this.config.pixelWidth) || Math.round(OUT_W / 3);
    PH = Number(this.config.pixelHeight) || Math.round(OUT_H / 3);
    this.aspectRatio = OUT_W >= OUT_H ? "16:9" : "9:16";

    this.pixelCanvas.width = PW;
    this.pixelCanvas.height = PH;
    this.pctx.imageSmoothingEnabled = false;
    this.webglCanvas.width = OUT_W;
    this.webglCanvas.height = OUT_H;
    this.webglCanvas.style.width = `${OUT_W}px`;
    this.webglCanvas.style.height = `${OUT_H}px`;
    this.compositeCanvas.width = OUT_W;
    this.compositeCanvas.height = OUT_H;
    this.compositeCanvas.style.width = `${OUT_W}px`;
    this.compositeCanvas.style.height = `${OUT_H}px`;
    this.ghostCanvas.width = OUT_W;
    this.ghostCanvas.height = OUT_H;

    this.directorCfg = Object.assign({}, DEFAULT_DIRECTOR_CFG, this.config.directorConfig || {});
    this.lastGhostFrame = -999;
    if (["snow_pavilion", "rain_station", "sunset_seaside"].includes(this.config.palette) || hasBespokeWorld(this.config.palette)) {
      this.config.theme = this.config.palette;
    }
    this.storyScript = this.config.storyScript || null;
    this.activeWorld = (
      (this.storyScript && this.storyScript.world)
      || this.config.world
      || this.config.theme
      || "snow_pavilion"
    );
    this.envelope = envelope || null;

    const rng = mulberry32(this.config.seed || 20261210);
    this.state = {
      stars: Array.from({ length: 135 }, () => ({
        x: Math.floor(rng() * BASE_PW),
        y: Math.floor(rng() * 290),
        phase: rng() * Math.PI * 2,
        speed: 1.4 + rng() * 3.0,
        big: rng() < 0.18,
        col: rng() < 0.25 ? "#fde68a" : rng() < 0.6 ? "#bae6fd" : "#ffffff",
      })),
      snow: Array.from({ length: 155 }, () => ({
        x0: rng() * BASE_PW,
        y0: rng() * 440,
        vx: -14 - rng() * 20,
        vy: 18 + rng() * 34,
        size: rng() < 0.28 ? 2 : 1,
        phase: rng() * Math.PI * 2,
        isPetal: rng() < 0.28,
        bright: rng() < 0.45,
      })),
      lanterns: Array.from({ length: 32 }, () => ({
        x0: 20 + rng() * (BASE_PW - 40),
        y0: 36 + rng() * 360,
        vy: 8 + rng() * 14,
        sway: 4 + rng() * 8,
        phase: rng() * Math.PI * 2,
        big: rng() < 0.36,
      })),
    };

    this.fgParticles = Array.from({ length: 36 }, () => ({
      x0: rng() * OUT_W,
      y0: rng() * OUT_H,
      vx: -38 - rng() * 55,
      vy: 42 + rng() * 75,
      radius: 9 + rng() * 20,
      phase: rng() * Math.PI * 2,
      kind: rng() < 0.40 ? "petal" : rng() < 0.65 ? "ember" : "snow",
    }));

    const petalCols = ["#e11d48", "#f43f5e", "#fb7185", "#fda4af", "#fff1f2"];
    this.wipePetals = Array.from({ length: 180 }, () => ({
      y: rng() * OUT_H,
      delay: rng(),
      driftY: (rng() - 0.5) * 420,
      phase: rng() * Math.PI * 2,
      rot0: rng() * Math.PI * 2,
      spin: (rng() > 0.5 ? 1 : -1) * (4 + rng() * 8),
      rx: 14 + rng() * 32,
      ry: 8 + rng() * 18,
      color: petalCols[Math.floor(rng() * petalCols.length)],
    }));

    if (this.renderer) this.renderer.dispose();
    this.renderer = new THREE.WebGLRenderer({
      canvas: this.webglCanvas,
      antialias: false,
      alpha: false,
      powerPreference: "high-performance",
      preserveDrawingBuffer: true,
    });
    this.renderer.setSize(OUT_W, OUT_H, false);
    this.renderer.setPixelRatio(1);
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.0;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;

    const gl = this.renderer.getContext();
    const scoreObj = (this.storyScript && this.storyScript.directorScore) || null;
    const multishotList = (scoreObj && Array.isArray(scoreObj.shots)) ? scoreObj.shots : [];
    const bayerVal = (this.storyScript && typeof this.storyScript.bayerDither === "number")
      ? clamp(Number(this.storyScript.bayerDither), 0, 0.65)
      : (hasBespokeWorld(this.activeWorld) ? 0.24 : 0.0);
    const glInfo = {
      isWebGL2: this.renderer.capabilities.isWebGL2,
      version: gl.getParameter(gl.VERSION),
      renderer: gl.getParameter(gl.RENDERER),
      engine: "hd2d_pixel_story",
      directorVersion: "6.2",
      worldEngineVersion: "7.0",
      studioVersion: "8.0",
      directorStyle: this.directorCfg.directorStyle || "shinkai_makoto",
      artisanRestraint: this.config.artisanRestraint !== false,
      r4MaxSlams: this.directorCfg.r4MaxSlams || 2,
      actsCount: 8,
      theme: this.config.theme,
      world: this.activeWorld,
      narrativeArc: (this.storyScript && this.storyScript.narrativeArc) || "epic_reunion",
      hasCustomScene: Boolean(this.customRenderer),
      hasTactileSurfaces: true,
      lyricStyle: String(this.config.lyricStyle || "auto"),
      multishotCount: multishotList.length,
      bayerDither: bayerVal,
      aspectRatio: this.aspectRatio,
      outputResolution: `${OUT_W}x${OUT_H}`,
      logicalResolution: `${PW}x${PH}`,
    };
    window.__VIBE_WEBGL_INFO__ = glInfo;

    this.pixelTex = new THREE.CanvasTexture(this.pixelCanvas);
    this.pixelTex.magFilter = THREE.NearestFilter;
    this.pixelTex.minFilter = THREE.NearestFilter;
    this.pixelTex.generateMipmaps = false;
    this.pixelTex.colorSpace = THREE.SRGBColorSpace;

    this.scene = new THREE.Scene();
    this.camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

    this.shaderMat = new THREE.ShaderMaterial({
      uniforms: THREE.UniformsUtils.clone(HD2DCinemaFXShader.uniforms),
      vertexShader: HD2DCinemaFXShader.vertexShader,
      fragmentShader: HD2DCinemaFXShader.fragmentShader,
    });
    this.shaderMat.uniforms.tPixel.value = this.pixelTex;
    this.shaderMat.uniforms.uAspect.value = OUT_W / Math.max(1, OUT_H);
    this.scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.shaderMat));

    this.composer = new EffectComposer(this.renderer);
    this.composer.setSize(OUT_W, OUT_H);
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    this.bloomPass = new UnrealBloomPass(new THREE.Vector2(OUT_W, OUT_H), 0.34, 0.45, 0.72);
    this.composer.addPass(this.bloomPass);
    this.composer.addPass(new OutputPass());

    this.initialized = true;
    return glInfo;
  }

  _resolveActiveDirectorShot(t, duration, posterMode) {
    if (posterMode || !this.storyScript || this.storyScript.enableMultishot === false) {
      return null;
    }
    const score = this.storyScript.directorScore;
    if (!score || !Array.isArray(score.shots) || score.shots.length === 0) {
      return null;
    }
    const prog = clamp(t / Math.max(1e-3, duration), 0, 1);
    for (let i = 0; i < score.shots.length; i++) {
      const sh = score.shots[i];
      const r0 = typeof sh.start_ratio === "number" ? sh.start_ratio : (Number(sh.start_sec || 0) / Math.max(1e-3, duration));
      const r1 = typeof sh.end_ratio === "number" ? sh.end_ratio : (Number(sh.end_sec || duration) / Math.max(1e-3, duration));
      if (prog < r1 || i === score.shots.length - 1) {
        const localU = clamp((prog - r0) / Math.max(1e-5, r1 - r0), 0, 1);
        const dtIn = Math.max(0, t - r0 * duration);
        const dtOut = Math.max(0, r1 * duration - t);
        return { shot: sh, index: i, localU, dtIn, dtOut };
      }
    }
    return null;
  }

  _renderWebGLPass(frameIdx) {
    const fps = this.config.fps || 30;
    const t = frameIdx / fps;
    const duration = this.config.durationSec || 60.0;
    const posterMode = Boolean(this.config.posterMode);
    const useCustom = typeof this.customRenderer === "function";
    const useBespoke = !useCustom && hasBespokeWorld(this.activeWorld);
    const isBespokePipeline = useCustom || useBespoke;
    const prog = posterMode ? (isBespokePipeline ? 0.62 : 0.915) : clamp(t / Math.max(1, duration), 0, 1);
    const audio = getAudioSample(this.envelope, frameIdx);

    const cam = isBespokePipeline
      ? evaluateBespokeCamera(prog, t, audio, posterMode, this.directorCfg, this.storyScript || { world: this.activeWorld })
      : evaluateMasterDirector(prog, t, audio, posterMode, this.directorCfg);

    // Studio v8.0 音乐先导多景别总谱驱动切镜（远景 -> 中景 -> 歌词微距特写 -> 高潮全景 -> 尾声留白）
    let activeShotInfo = null;
    if (useBespoke) {
      activeShotInfo = this._resolveActiveDirectorShot(t, duration, posterMode);
      if (activeShotInfo) {
        const { shot, index, localU, dtIn, dtOut } = activeShotInfo;
        const z0 = Number(shot.zoom_from || 1.02);
        const z1 = Number(shot.zoom_to || 1.10);
        cam.zoom = lerp(z0, z1, easeInOutCubic(localU));
        cam.panX = Number(shot.pan_x || 0) * Math.sin(localU * Math.PI);
        cam.panY = Number(shot.pan_y || 0);
        cam.cutDark = 0.0;
        // 切镜转场柔化（前 0.28s 进场，后 0.22s 衔接）
        if (index > 0 && dtIn < 0.30) {
          const uIn = 1.0 - dtIn / 0.30;
          if (shot.transition_in === "breath_black") {
            cam.cutDark = Math.max(cam.cutDark, uIn * 0.72);
          } else if (shot.transition_in === "light_leak") {
            cam.lightLeak = Math.max(cam.lightLeak, uIn * 0.65);
          } else {
            cam.cutDark = Math.max(cam.cutDark, uIn * 0.32);
          }
        }
        if (index < (this.storyScript.directorScore.shots.length - 1) && dtOut < 0.22) {
          const uOut = 1.0 - dtOut / 0.22;
          cam.cutDark = Math.max(cam.cutDark, uOut * 0.36);
        }
      }
    }

    const glowAnchors = [];
    const isWide = PW > PH;
    this.pctx.setTransform(1, 0, 0, 1, 0, 0);
    this.pctx.clearRect(0, 0, PW, PH);
    this.pctx.__WIDE_MODE__ = false;

    const customNativeWide = Boolean(
      useCustom && this.customSceneMeta && (
        this.customSceneMeta.aspectRatio === "16:9"
        || this.customSceneMeta.supportsWidescreen === true
      )
    );

    if (useCustom) {
      if (isWide && !customNativeWide) {
        this.pctx.save();
        this.pctx.scale(PW / BASE_PW, PH / BASE_PH);
        this.customRenderer(this.pctx, t, duration, audio, this.state, cam, glowAnchors, posterMode, this.storyScript || this.config);
        this.pctx.restore();
      } else {
        this.customRenderer(this.pctx, t, duration, audio, this.state, cam, glowAnchors, posterMode, this.storyScript || this.config);
      }
    } else {
      let wideScale = 1.0;
      let wideTx = 0.0;
      let wideTy = 0.0;
      if (isWide) {
        wideScale = PH / 480.0;
        wideTx = (PW / wideScale - BASE_PW) * 0.5;
        wideTy = -72.0;
        this.pctx.save();
        this.pctx.scale(wideScale, wideScale);
        this.pctx.translate(wideTx, wideTy);
        this.pctx.__WIDE_MODE__ = true;
        this.pctx.__WIDE_SCALE__ = wideScale;
        this.pctx.__WIDE_TX__ = wideTx;
        this.pctx.__WIDE_TY__ = wideTy;
        this.pctx.__WIDE_MIN_X__ = -Math.ceil(wideTx) - 24;
        this.pctx.__WIDE_MAX_X__ = Math.ceil(BASE_PW + wideTx) + 24;
      }

      if (
        useBespoke
        && activeShotInfo
        && activeShotInfo.shot.render_mode === "closeup"
        && hasCloseupShot(activeShotInfo.shot.closeup_id)
      ) {
        renderCloseupShot(activeShotInfo.shot.closeup_id, this.pctx, t, audio, glowAnchors, this.storyScript || this.config);
      } else if (useBespoke) {
        renderBespokeWorld(this.activeWorld, this.pctx, t, duration, audio, this.state, cam, glowAnchors, posterMode, this.storyScript || this.config);
      } else if (this.config.theme === "rain_station") {
        renderRainStationTheater(this.pctx, t, duration, audio, this.state, cam, glowAnchors, posterMode);
      } else if (this.config.theme === "sunset_seaside") {
        renderSunsetSeasideTheater(this.pctx, t, duration, audio, this.state, cam, glowAnchors, posterMode);
      } else {
        renderMasterSnowEpic(this.pctx, t, duration, audio, this.state, cam, glowAnchors, posterMode, this.config.artisanRestraint !== false);
      }

      if (isWide) {
        this.pctx.restore();
        this.pctx.__WIDE_MODE__ = false;
        const xScaleUv = (BASE_PW * wideScale) / PW;
        for (let gi = 0; gi < glowAnchors.length; gi++) {
          const a = glowAnchors[gi];
          if (!a) continue;
          const origYFromTop = (1.0 - a.y) * BASE_PH;
          a.x = clamp(0.5 + (a.x - 0.5) * xScaleUv, 0.02, 0.98);
          a.y = clamp(1.0 - ((origYFromTop + wideTy) * wideScale) / PH, 0.02, 0.98);
        }
      }
    }
    this.pixelTex.needsUpdate = true;

    const u = this.shaderMat.uniforms;
    u.uTime.value = t;
    u.uZoom.value = cam.zoom;
    u.uPan.value.set(cam.panX + cam.shakeX, cam.panY + cam.shakeY);
    u.uRoll.value = cam.roll;
    u.uRippleProg.value = cam.rippleProg;
    u.uInkDesat.value = cam.inkDesat;
    u.uTyndallBurst.value = cam.tyndallBurst;
    u.uRadialBlur.value = cam.radialBlur;
    u.uLightLeak.value = cam.lightLeak;
    u.uLightning.value = cam.lightningFlash;
    u.uAnamorphic.value = cam.anamorphicBoost;
    u.uChromatic.value = 0.0010 + audio.kick * 0.0028;
    u.uWhipPan.value = cam.whipPan || 0.0;
    u.uVertigo.value = cam.vertigo || 0.0;
    u.uFilmGrade.value = cam.filmGrade || 0.0;
    u.uVignetteBoost.value = cam.vignetteBoost || 0.0;
    u.uBayerStrength.value = useBespoke
      ? clamp(Number((this.storyScript && this.storyScript.bayerDither != null) ? this.storyScript.bayerDither : 0.24), 0, 0.65)
      : 0.0;

    for (let i = 0; i < 4; i++) {
      const a = glowAnchors[i];
      if (a) {
        u.uLightPos.value[i].set(a.x, a.y);
        u.uLightCol.value[i].set(a.color[0], a.color[1], a.color[2]);
        u.uLightPow.value[i] = a.power;
        u.uLightRad.value[i] = a.r;
        u.uLightFlare.value[i] = a.flare || 0.0;
      } else {
        u.uLightPow.value[i] = 0.0;
        u.uLightFlare.value[i] = 0.0;
      }
    }

    if (typeof cam.bloomStrength === "number") {
      this.bloomPass.strength = clamp(cam.bloomStrength, 0.0, 1.2);
    } else {
      this.bloomPass.strength = 0.28 + 0.14 * audio.bass + 0.14 * cam.tyndallBurst + 0.18 * cam.lightLeak;
    }
    this.composer.render();
    return { t, duration, audio, cam, posterMode, isBespokePipeline };
  }

  renderFrame(frameIdx) {
    if (!this.initialized) throw new Error("HD2D Epic Story VibeCinema not initialized");
    const fps = this.config.fps || 30;
    const duration = this.config.durationSec || 60.0;
    const prog = this.config.posterMode ? 0.915 : clamp((frameIdx / fps) / Math.max(1, duration), 0, 1);
    const { act, u } = getActInfo(prog);
    const baseStep = Number(this.directorCfg.stepPrint || 0.0);
    const dreamStep = (!hasBespokeWorld(this.activeWorld) && !this.customRenderer && act === 6) ? Math.sin(u * Math.PI) * 0.28 : 0.0;
    const stepPrintAmt = Math.max(baseStep, dreamStep);

    // 王家卫 Step-Printing 确定性抽帧拖影：先渲染 4 帧前的锚点残影，保证单帧与全片 100% 一致可复现！
    if (stepPrintAmt > 0.02 && !this.config.posterMode && frameIdx >= 4) {
      const ghostIdx = Math.max(0, Math.floor((frameIdx - 4) / 3) * 3);
      if (this.lastGhostFrame !== ghostIdx) {
        this._renderWebGLPass(ghostIdx);
        this.ghostCtx.clearRect(0, 0, OUT_W, OUT_H);
        this.ghostCtx.drawImage(this.webglCanvas, 0, 0, OUT_W, OUT_H);
        this.lastGhostFrame = ghostIdx;
      }
    }

    const { t, audio, cam, posterMode, isBespokePipeline } = this._renderWebGLPass(frameIdx);

    this.ctx2d.clearRect(0, 0, OUT_W, OUT_H);
    this.ctx2d.drawImage(this.webglCanvas, 0, 0, OUT_W, OUT_H);
    if (stepPrintAmt > 0.02 && !posterMode && frameIdx >= 4) {
      this.ctx2d.save();
      this.ctx2d.globalAlpha = clamp(stepPrintAmt * 0.42, 0.06, 0.34);
      this.ctx2d.globalCompositeOperation = "screen";
      this.ctx2d.drawImage(this.ghostCanvas, 10, 0, OUT_W, OUT_H);
      this.ctx2d.restore();
    }
    drawForegroundArtAndLyrics(this.ctx2d, t, duration, audio, this.config, cam, this.fgParticles, this.wipePetals, posterMode, isBespokePipeline);
    return true;
  }

  captureJpegDataUrl(frameIdx, quality = 0.94) {
    this.renderFrame(frameIdx);
    return this.compositeCanvas.toDataURL("image/jpeg", quality);
  }

  captureJpegBatch(startIdx, count, quality = 0.92) {
    const out = new Array(count);
    for (let k = 0; k < count; k++) {
      this.renderFrame(startIdx + k);
      const url = this.compositeCanvas.toDataURL("image/jpeg", quality);
      out[k] = url.slice(url.indexOf(",") + 1);
    }
    return out;
  }

  capturePngDataUrl(frameIdx) {
    this.renderFrame(frameIdx);
    return this.compositeCanvas.toDataURL("image/png");
  }
}

window.VibeCinema = new HD2DPixelStoryController();
window.__VIBE_MODULE_READY__ = true;
