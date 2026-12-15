/**
 * Douyin Autopilot Studio v6.4 — Cinema Multi-Engine WebGL2 Visual Kernel
 *
 * 融合本机九大视觉/动效 Skill + cinematic-director-craft 六大电影大师光学管线 + human-creator-craft 留白美学：
 * - chladni_cosmic       : 3D 克拉尼声波驻波 GPU 粒子宇宙网 (72,000 粒子) + UnrealBloom + 摆动聚光灯扫字
 * - cyber_fisheye_3d     : Three.js 3D 赛博光影地形与频谱柱阵 + 屏摄鱼眼桶形畸变/弯曲扫描线摩尔纹
 * - vinyl_tyndall_cinema : 3D 各向异性高光复古黑胶唱机 + 黑白→丁达尔旋焦全彩揭示 + Shotcraft 玻璃态运镜
 * 统一内置：6 大电影大师 LUT + 13-tap 甩镜模糊 + 希区柯克心理拉伸 + 王家卫确定性抽帧残影 + R4 护栏 + 默认留白模式
 */

import * as THREE from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { ShaderPass } from "three/addons/postprocessing/ShaderPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";

let WIDTH = 1920;
let HEIGHT = 1080;

// ---------------------------------------------------------------------------
// 1. 确定性伪随机 & 迪士尼 12 法则运动工具库 (disney-animation-rule-skill)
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

// 迪士尼法则：慢入慢出 + 过冲回弹 + 蓄力爆发
const easeOutCubic = (t) => 1 - Math.pow(1 - clamp(t, 0, 1), 3);
const easeOutQuint = (t) => 1 - Math.pow(1 - clamp(t, 0, 1), 5);
const easeInOutQuart = (t) => {
  const x = clamp(t, 0, 1);
  return x < 0.5 ? 8 * x * x * x * x : 1 - Math.pow(-2 * x + 2, 4) / 2;
};
const easeOutBack = (t, s = 1.70158) => {
  const x = clamp(t, 0, 1) - 1;
  return 1 + (s + 1) * x * x * x + s * x * x;
};
const anticipationPop = (t) => {
  const x = clamp(t, 0, 1);
  if (x < 0.22) {
    // 蓄力收缩 (Anticipation)
    return 1.0 - 0.08 * Math.sin((x / 0.22) * Math.PI);
  }
  const u = (x - 0.22) / 0.78;
  return 0.96 + 0.04 * easeOutBack(u, 2.2);
};

// ---------------------------------------------------------------------------
// 2. 电影级配色表
// ---------------------------------------------------------------------------
const PALETTES = {
  crimson_snow: {
    bg: "#040712",
    primary: new THREE.Color("#38bdf8"),    // 冰霜极光青
    secondary: new THREE.Color("#fb7185"),  // 红梅绯红
    accent: new THREE.Color("#fde047"),     // 鎏金高光
    deep: new THREE.Color("#1e1b4b"),       // 午夜深靛
    hudAccent: "#fb7185",
    hudCyan: "#38bdf8",
    hudGold: "#fde68a",
    spotlightGlow: "#fef08a",
    tagText: "EASTERN CYBER · 3D CHLADNI",
  },
  nebula_cyan: {
    bg: "#030712",
    primary: new THREE.Color("#22d3ee"),    // 量子青
    secondary: new THREE.Color("#a855f7"),  // 深空紫
    accent: new THREE.Color("#f0f9ff"),     // 星核白
    deep: new THREE.Color("#0f172a"),
    hudAccent: "#22d3ee",
    hudCyan: "#a855f7",
    hudGold: "#e0f2fe",
    spotlightGlow: "#67e8f9",
    tagText: "QUANTUM NEBULA · WEBGL2",
  },
  cyber_neon: {
    bg: "#05040f",
    primary: new THREE.Color("#00f5d4"),    // 赛博青绿
    secondary: new THREE.Color("#ff2a85"),  // 霓虹洋红
    accent: new THREE.Color("#ffe800"),     // 荧光标注黄
    deep: new THREE.Color("#1a0b2e"),
    hudAccent: "#ffe800",
    hudCyan: "#00f5d4",
    hudGold: "#ff69b4",
    spotlightGlow: "#ffe800",
    tagText: "FISHEYE CRT · 3D CYBER",
  },
  amber_vinyl: {
    bg: "#090605",
    primary: new THREE.Color("#f59e0b"),    // 丁达尔暖琥珀
    secondary: new THREE.Color("#fb7185"),  // 晚霞玫瑰
    accent: new THREE.Color("#fef3c7"),     // 胶片香槟金
    deep: new THREE.Color("#1f120b"),
    hudAccent: "#f59e0b",
    hudCyan: "#fcd34d",
    hudGold: "#fef3c7",
    spotlightGlow: "#fde68a",
    tagText: "VINYL · TYNDALL COLORIZE",
  },
};

// ---------------------------------------------------------------------------
// 3. 音频帧读取与平滑器
// ---------------------------------------------------------------------------
function getAudioSample(envelope, frameIdx) {
  if (!envelope || !envelope.bass || !envelope.bass.length) {
    const t = frameIdx / 30;
    const beat = Math.pow(0.5 + 0.5 * Math.sin(t * Math.PI * 2.6), 4);
    const bands = new Array(16).fill(0).map((_, k) =>
      clamp(0.32 + 0.48 * Math.abs(Math.sin(t * (2.2 + k * 0.35) + k * 0.5)), 0.08, 1.0)
    );
    return {
      bass: 0.45 + 0.45 * beat,
      mid: 0.52 + 0.32 * Math.sin(t * 1.9),
      high: 0.38 + 0.35 * Math.cos(t * 3.1),
      rms: 0.5 + 0.3 * beat,
      kick: beat > 0.8 ? beat : 0.0,
      bands,
    };
  }
  const len = envelope.bass.length;
  const i = clamp(Math.floor(frameIdx), 0, len - 1);
  const rawBands = (envelope.bands && envelope.bands[i]) || new Array(16).fill(0.45);
  return {
    bass: clamp(Number(envelope.bass[i]) || 0, 0, 1.35),
    mid: clamp(Number(envelope.mid[i]) || 0, 0, 1.35),
    high: clamp(Number(envelope.high[i]) || 0, 0, 1.35),
    rms: clamp(Number(envelope.rms[i]) || 0, 0, 1.35),
    kick: clamp(Number(envelope.kick[i]) || 0, 0, 1.25),
    bands: rawBands.map((v) => clamp(Number(v) || 0, 0, 1.35)),
  };
}

const DEFAULT_DIRECTOR_CFG = {
  directorStyle: "shinkai_makoto",
  gradeId: 0.0,
  vignetteBoost: 0.0,
  letterboxScale: 0.0,
  stepPrint: 0.0,
  whipPanEnabled: false,
  vertigoStrength: 0.0,
  rollScale: 1.0,
  r4MaxSlams: 2,
  slamTimesSec: [],
};

// ---------------------------------------------------------------------------
// 4. 后期处理自定义着色器 (CinemaGrade / FisheyeMoire / MasterDirector)
// ---------------------------------------------------------------------------
const MasterDirectorShader = {
  uniforms: {
    tDiffuse: { value: null },
    uFilmGrade: { value: 0.0 },
    uWhipPan: { value: 0.0 },
    uVertigo: { value: 0.0 },
    uVignetteBoost: { value: 0.0 },
    uLetterbox: { value: 0.0 },
  },
  vertexShader: /* glsl */ `
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: /* glsl */ `
    uniform sampler2D tDiffuse;
    uniform float uFilmGrade;
    uniform float uWhipPan;
    uniform float uVertigo;
    uniform float uVignetteBoost;
    uniform float uLetterbox;
    varying vec2 vUv;

    void main() {
      // 1. 希区柯克心理边缘透视畸变 (perspective-illusion / Hitchcock Vertigo)
      vec2 p = vUv - 0.5;
      float r2 = dot(p, p);
      vec2 uv = vUv;
      if (abs(uVertigo) > 0.001) {
        uv = 0.5 + p * (1.0 + uVertigo * r2 * 0.85);
      }

      // 2. 13-tap 高斯加权水平甩镜动态模糊（平滑光流，无重影）
      vec3 col = vec3(0.0);
      if (abs(uWhipPan) > 0.0005) {
        float wSum = 0.0;
        for (int k = -6; k <= 6; k++) {
          float fk = float(k) / 6.0;
          float w = exp(-2.4 * fk * fk);
          vec2 sUv = clamp(uv + vec2(fk * uWhipPan * 0.045, 0.0), 0.001, 0.999);
          col += texture2D(tDiffuse, sUv).rgb * w;
          wSum += w;
        }
        col /= max(wSum, 1e-4);
      } else {
        col = texture2D(tDiffuse, clamp(uv, 0.001, 0.999)).rgb;
      }

      // 3. 六大电影大师调色 LUT（与 hd2d_pixel_engine.js 100% 对齐）
      float lumG = dot(col, vec3(0.299, 0.587, 0.114));
      if (uFilmGrade > 0.5 && uFilmGrade < 1.5) {
        // 王家卫：青绿暗部 + 暖琥珀高光胶片梦境
        vec3 shadowTint = vec3(-0.04, 0.09, 0.03) * (1.0 - smoothstep(0.15, 0.65, lumG));
        vec3 hiTint = vec3(0.10, 0.04, -0.05) * smoothstep(0.45, 0.95, lumG);
        col = col * vec3(1.03, 1.02, 0.90) + shadowTint + hiTint;
      } else if (uFilmGrade >= 1.5 && uFilmGrade < 2.5) {
        // 诺兰 IMAX：冷钢青影调 + 锐利暖金高光
        col = mix(vec3(lumG), col, 0.88);
        col = (col - 0.5) * 1.12 + 0.5;
        col += vec3(-0.03, 0.01, 0.06) * (1.0 - smoothstep(0.2, 0.7, lumG));
        col += vec3(0.08, 0.05, -0.03) * smoothstep(0.55, 0.98, lumG);
      } else if (uFilmGrade >= 2.5 && uFilmGrade < 3.5) {
        // 黑泽明：低饱和东方水墨暖金（保暗部青灰细节不死黑）
        col = mix(vec3(lumG), col, 0.78);
        col = (col - 0.44) * 1.10 + 0.46;
        col += vec3(0.05, 0.03, -0.015) * smoothstep(0.42, 0.95, lumG);
      } else if (uFilmGrade >= 3.5 && uFilmGrade < 4.5) {
        // 希区柯克：暗调高反差心理悬疑张力
        col = (col - 0.48) * 1.20 + 0.46;
        col *= vec3(1.04, 0.95, 1.05);
      } else if (uFilmGrade >= 4.5) {
        // 韦斯·安德森：复古暖粉黄胶片
        col = col * vec3(1.09, 1.04, 0.95) + vec3(0.04, 0.025, 0.01);
      }

      // 4. 大师级暗角增强与可选 2.39:1 宽银幕电影黑边
      if (uVignetteBoost > 0.001) {
        float dist = length(p);
        float vig = smoothstep(0.90, 0.25, dist);
        col *= mix(1.0 - clamp(uVignetteBoost, 0.0, 0.5), 1.0, vig);
      }
      if (uLetterbox > 0.001) {
        float bar = clamp(uLetterbox, 0.0, 0.12);
        if (vUv.y < bar || vUv.y > (1.0 - bar)) {
          col *= 0.04;
        }
      }

      gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
    }
  `,
};

const CinemaGradeShader = {
  uniforms: {
    tDiffuse: { value: null },
    uTime: { value: 0 },
    uChromatic: { value: 0.0018 },
    uVignette: { value: 0.42 },
    uGrain: { value: 0.028 },
    uFlash: { value: 0.0 },
  },
  vertexShader: /* glsl */ `
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: /* glsl */ `
    uniform sampler2D tDiffuse;
    uniform float uTime;
    uniform float uChromatic;
    uniform float uVignette;
    uniform float uGrain;
    uniform float uFlash;
    varying vec2 vUv;

    float hash12(vec2 p) {
      vec3 p3 = fract(vec3(p.xyx) * 0.1031);
      p3 += dot(p3, p3.yzx + 33.33);
      return fract((p3.x + p3.y) * p3.z);
    }

    void main() {
      vec2 center = vUv - 0.5;
      float dist = length(center);
      vec2 dir = dist > 1e-4 ? center / dist : vec2(0.0);
      float shift = uChromatic * (0.4 + 1.8 * dist * dist);

      float r = texture2D(tDiffuse, clamp(vUv + dir * shift, 0.001, 0.999)).r;
      float g = texture2D(tDiffuse, vUv).g;
      float b = texture2D(tDiffuse, clamp(vUv - dir * shift, 0.001, 0.999)).b;
      vec3 col = vec3(r, g, b);

      // 微光冲击高光（高潮节拍）
      col += vec3(0.95, 0.97, 1.0) * uFlash * 0.18;

      // 电影级胶片暗角
      float vig = smoothstep(0.95, 0.24, dist);
      col *= mix(1.0 - uVignette, 1.0, vig);

      // 细微胶片颗粒
      float grain = (hash12(vUv * vec2(1080.0, 1920.0) + uTime * 37.0) - 0.5) * uGrain;
      col += grain;

      gl_FragColor = vec4(max(col, 0.0), 1.0);
    }
  `,
};

// 严格融合 fisheye-motion 公式：p' = p * (1 + strength * r^2) / zoom + 弯曲扫描线摩尔纹 + 暗角
const FisheyeMoireShader = {
  uniforms: {
    tDiffuse: { value: null },
    uTime: { value: 0 },
    uStrength: { value: 0.28 },
    uZoom: { value: 1.0 },
    uFocus: { value: new THREE.Vector2(0.5, 0.5) },
    uMoireIntensity: { value: 0.24 },
    uMoireScale: { value: 780.0 },
    uVignetteAmount: { value: 0.68 },
    uChromatic: { value: 0.004 },
    uAspect: { value: 1920.0 / 1080.0 },
  },
  vertexShader: /* glsl */ `
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: /* glsl */ `
    uniform sampler2D tDiffuse;
    uniform float uTime;
    uniform float uStrength;
    uniform float uZoom;
    uniform vec2 uFocus;
    uniform float uMoireIntensity;
    uniform float uMoireScale;
    uniform float uVignetteAmount;
    uniform float uChromatic;
    uniform float uAspect;
    varying vec2 vUv;

    vec2 fisheyeUv(vec2 uv, float extraStrength) {
      vec2 aspect = vec2(uAspect, 1.0);
      vec2 p = (uv - uFocus) * 2.0;
      vec2 pa = p * aspect;
      float r2 = dot(pa, pa);
      float s = uStrength + extraStrength;
      vec2 warped = p * (1.0 + s * r2) / max(0.5, uZoom);
      return uFocus + warped * 0.5;
    }

    void main() {
      vec2 uvR = fisheyeUv(vUv, uChromatic * 14.0);
      vec2 uvG = fisheyeUv(vUv, 0.0);
      vec2 uvB = fisheyeUv(vUv, -uChromatic * 14.0);

      vec3 col = vec3(
        texture2D(tDiffuse, clamp(uvR, 0.002, 0.998)).r,
        texture2D(tDiffuse, clamp(uvG, 0.002, 0.998)).g,
        texture2D(tDiffuse, clamp(uvB, 0.002, 0.998)).b
      );

      // 屏摄弯曲扫描线 + 双频摩尔纹干涉 (fisheye-motion)
      vec2 d = (vUv - 0.5) * vec2(0.5625, 1.0);
      float r2 = dot(d, d);
      float scan1 = sin((uvG.y * uMoireScale + r2 * 90.0 + uTime * 3.0) * 3.14159);
      float scan2 = sin((vUv.y * (uMoireScale * 0.965) + vUv.x * 24.0) * 3.14159);
      float rgbSub = 0.5 + 0.5 * sin(uvG.x * 1080.0 * 1.5);
      float moire = 1.0 - uMoireIntensity * (0.28 * (0.5 - 0.5 * scan1) + 0.16 * (0.5 - 0.5 * scan1 * scan2) + 0.07 * (1.0 - rgbSub));
      col *= moire;

      // 镜片边缘暗角
      float r = length((vUv - 0.5) * vec2(1.1, 1.0));
      float vig = smoothstep(0.88, 0.28, r);
      col *= mix(1.0 - uVignetteAmount, 1.0, vig);

      gl_FragColor = vec4(max(col, 0.0), 1.0);
    }
  `,
};

// ---------------------------------------------------------------------------
// 5. 引擎 1：chladni_cosmic（72,000 颗 GPU 3D 克拉尼声波驻波宇宙粒子 + 星轨核心）
// ---------------------------------------------------------------------------
function createChladniCosmicEngine(scene, camera, palette, seed) {
  const rng = mulberry32(seed || 20261210);
  const group = new THREE.Group();
  scene.add(group);

  // A. 52,000 颗 3D 克拉尼声波驻波雕塑 + 螺旋星丝 + 景深雪星 GPU 粒子
  const COUNT = 52000;
  const positions = new Float32Array(COUNT * 3);
  const seeds = new Float32Array(COUNT * 4); // x: phase, y: layer(0主阵/1星丝/2深空星), z: radial, w: size
  for (let i = 0; i < COUNT; i++) {
    const u = rng();
    let layer = 0.0;
    let x = 0, y = 0, z = 0, sz = 1.0, rad = 0.5;
    if (u < 0.72) {
      // 主 3D 克拉尼声波神圣雕塑：球壳 + 双曲面分布，驻波节线刀刻般锐利！
      layer = 0.0;
      const theta = rng() * Math.PI * 2;
      const phi = Math.acos(2.0 * rng() - 1.0);
      const r = 0.32 + Math.pow(rng(), 0.7) * 1.18;
      x = Math.sin(phi) * Math.cos(theta) * r;
      y = Math.cos(phi) * r * 1.28;
      z = Math.sin(phi) * Math.sin(theta) * r;
      rad = r;
      sz = 0.75 + Math.pow(rng(), 2.5) * 1.65;
    } else if (u < 0.90) {
      // 3D 双螺旋宇宙流光丝带
      layer = 1.0;
      const t = rng();
      const ang = t * Math.PI * 10.0 + (i % 3) * ((Math.PI * 2) / 3);
      const radius = 0.95 + 0.95 * Math.sin(t * Math.PI);
      x = Math.cos(ang) * radius + (rng() - 0.5) * 0.14;
      y = (t * 2.0 - 1.0) * 2.85;
      z = Math.sin(ang) * radius + (rng() - 0.5) * 0.14;
      rad = radius;
      sz = 0.75 + rng() * 1.4;
    } else {
      // 深空微星与远景飞雪
      layer = 2.0;
      x = (rng() * 2 - 1) * 3.4;
      y = (rng() * 2 - 1) * 5.2;
      z = -2.8 + rng() * 4.5;
      rad = Math.sqrt(x * x + y * y);
      sz = 0.9 + Math.pow(rng(), 3.2) * 3.2;
    }
    positions[i * 3 + 0] = x;
    positions[i * 3 + 1] = y;
    positions[i * 3 + 2] = z;
    seeds[i * 4 + 0] = rng() * Math.PI * 2;
    seeds[i * 4 + 1] = layer;
    seeds[i * 4 + 2] = rad;
    seeds[i * 4 + 3] = sz;
  }

  const particleGeo = new THREE.BufferGeometry();
  particleGeo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  particleGeo.setAttribute("aSeed", new THREE.BufferAttribute(seeds, 4));

  const particleUniforms = {
    uTime: { value: 0 },
    uBass: { value: 0.4 },
    uMid: { value: 0.4 },
    uHigh: { value: 0.3 },
    uKick: { value: 0.0 },
    uShockRadius: { value: 0.0 },
    uModeA: { value: new THREE.Vector3(3.0, 5.0, 2.0) },
    uModeB: { value: new THREE.Vector3(4.0, 7.0, 3.0) },
    uModeMix: { value: 0.0 },
    uColorPrimary: { value: palette.primary.clone() },
    uColorSecondary: { value: palette.secondary.clone() },
    uColorAccent: { value: palette.accent.clone() },
  };

  const particleMat = new THREE.ShaderMaterial({
    uniforms: particleUniforms,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    vertexShader: /* glsl */ `
      attribute vec4 aSeed;
      uniform float uTime;
      uniform float uBass;
      uniform float uMid;
      uniform float uHigh;
      uniform float uKick;
      uniform float uShockRadius;
      uniform vec3 uModeA;
      uniform vec3 uModeB;
      uniform float uModeMix;

      varying float vEnergy;
      varying float vLayer;
      varying float vPhase;
      varying float vShock;
      varying float vHueMix;

      // 3D 克拉尼声波驻波场函数
      float chladni3D(vec3 p, vec3 m) {
        float a = cos(m.x * 3.14159 * p.x) * cos(m.y * 3.14159 * p.y) * cos(m.z * 3.14159 * p.z);
        float b = cos(m.y * 3.14159 * p.x) * cos(m.x * 3.14159 * p.y) * cos(m.z * 3.14159 * p.z * 0.7);
        return a - b;
      }

      void main() {
        float phase = aSeed.x;
        float layer = aSeed.y;
        float rad = aSeed.z;
        float baseSize = aSeed.w;

        vec3 p = position;
        float shock = 0.0;
        float energy = 0.5;
        float hueMix = 0.5;

        if (layer < 0.5) {
          // 真实 3D 克拉尼极坐标球谐驻波花瓣雕塑 + 节线汇聚：让 38,000 颗粒子绽放为肉眼一眼震撼的 3D 宇宙声波神圣星莲！
          float theta = atan(p.z, p.x);
          float rLen = max(0.001, length(p));
          float phi = acos(clamp(p.y / rLen, -1.0, 1.0));

          float harmonicA = cos(uModeA.x * theta + uTime * 0.45) * sin(uModeA.y * phi - uTime * 0.35)
                          + 0.55 * sin(uModeA.z * theta * 2.0) * cos(uModeA.x * phi);
          float harmonicB = cos(uModeB.x * theta - uTime * 0.38) * sin(uModeB.y * phi + uTime * 0.28)
                          + 0.55 * cos(uModeB.z * theta * 2.0) * sin(uModeB.y * phi);
          float cVal = mix(harmonicA, harmonicB, uModeMix);

          // 克拉尼驻波节线（nodal=1）处粒群凝成极其清晰的 3D 几何流光星网与莲瓣轮廓！
          float nodal = exp(-abs(cVal) * 3.8);
          float petalR = (0.86 + 0.62 * abs(cVal) + 0.26 * uBass) * (0.65 + 0.55 * clamp(rad, 0.2, 1.4));
          vec3 sculpted = vec3(
            sin(phi) * cos(theta) * petalR * 1.18,
            cos(phi) * petalR * 1.48,
            sin(phi) * sin(theta) * petalR * 1.18
          );

          // 优雅 3D 螺旋公转
          float swirl = uTime * (0.24 + 0.08 * uMid) + rad * 0.65;
          float cs = cos(swirl);
          float sn = sin(swirl);
          vec2 rotXZ = vec2(sculpted.x * cs - sculpted.z * sn, sculpted.x * sn + sculpted.z * cs);
          sculpted.x = rotXZ.x;
          sculpted.z = rotXZ.y;

          // 低音鼓点径向冲击波环
          float dist3 = length(sculpted.xz);
          shock = exp(-pow((dist3 - uShockRadius) * 3.8, 2.0)) * (0.32 + 0.90 * uKick);
          sculpted += normalize(sculpted + vec3(0.001)) * shock * 0.30;

          p = sculpted;
          energy = clamp(0.16 + 1.28 * nodal + 0.35 * uHigh * nodal + shock * 0.85, 0.12, 1.55);
          hueMix = clamp(0.5 + 0.5 * sin(cVal * 3.2 + theta * 2.0 - uTime * 0.6), 0.0, 1.0);
        } else if (layer < 1.5) {
          // 螺旋宇宙星丝（柔美青绯流光绸带）
          float rot = uTime * 0.32 + p.y * 0.45;
          float cs = cos(rot);
          float sn = sin(rot);
          vec3 sp = p;
          sp.x = p.x * cs - p.z * sn;
          sp.z = p.x * sn + p.z * cs;
          sp.xz *= 1.18 + 0.24 * sin(p.y * 2.1 - uTime * 1.8) + 0.16 * uBass;
          sp.y = mod(sp.y + uTime * 0.22 + 3.0, 6.0) - 3.0;
          p = sp;
          energy = 0.48 + 0.48 * (0.5 + 0.5 * sin(phase + uTime * 2.4)) + 0.25 * uMid;
          hueMix = clamp(0.5 + 0.5 * cos(p.y * 1.1 + uTime), 0.0, 1.0);
        } else {
          // 深空飞雪与微星
          p.y = mod(p.y - uTime * (0.28 + 0.14 * uHigh) + 5.2, 10.4) - 5.2;
          p.x += sin(uTime * 0.75 + phase) * 0.22;
          p.z += cos(uTime * 0.62 + phase) * 0.18;
          energy = 0.32 + 0.45 * (0.5 + 0.5 * sin(uTime * 2.0 + phase));
          hueMix = fract(phase * 0.3183);
        }

        vEnergy = energy;
        vLayer = layer;
        vPhase = phase;
        vShock = shock;
        vHueMix = hueMix;

        vec4 mvPosition = modelViewMatrix * vec4(p, 1.0);
        gl_Position = projectionMatrix * mvPosition;
        float distScale = 230.0 / max(1.0, -mvPosition.z);
        float sizeBoost = layer < 0.5 ? (1.0 + 0.42 * uBass + 0.65 * shock) : (1.05 + 0.22 * uHigh);
        gl_PointSize = clamp(baseSize * distScale * sizeBoost * 0.062, 1.8, layer > 1.5 ? 16.0 : 11.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uColorPrimary;
      uniform vec3 uColorSecondary;
      uniform vec3 uColorAccent;
      varying float vEnergy;
      varying float vLayer;
      varying float vPhase;
      varying float vShock;
      varying float vHueMix;

      void main() {
        vec2 uv = gl_PointCoord - 0.5;
        float d = length(uv);
        if (d > 0.5) discard;

        // 璀璨星尘核心 + 细腻羽化光晕，在深空背景上拉出锋利高饱和 3D 克拉尼声波沙纹！
        float softness = vLayer > 1.5 ? 2.8 : 4.6;
        float core = exp(-d * d * softness * 4.0);
        float halo = smoothstep(0.5, 0.06, d) * 0.38;
        float baseAlpha = vLayer > 1.5 ? 0.46 : (vLayer > 0.5 ? 0.52 : 0.56);
        float alpha = (core + halo) * baseAlpha * clamp(vEnergy, 0.14, 1.35);

        vec3 col = mix(uColorPrimary, uColorSecondary, vHueMix);
        col = mix(col, uColorAccent, clamp(core * 0.48 * vEnergy + vShock * 0.72, 0.0, 0.90));
        col *= (0.72 + 0.62 * vEnergy);

        gl_FragColor = vec4(col, alpha);
      }
    `,
  });

  const particleSystem = new THREE.Points(particleGeo, particleMat);
  group.add(particleSystem);

  // B. 中央神圣共振核心：双层旋转星轨光环 + 线框多面晶体核
  const coreGroup = new THREE.Group();
  group.add(coreGroup);

  const icoGeo = new THREE.IcosahedronGeometry(0.56, 2);
  const icoMat = new THREE.MeshBasicMaterial({
    color: palette.primary.clone().lerp(palette.accent, 0.35),
    wireframe: true,
    transparent: true,
    opacity: 0.42,
    blending: THREE.AdditiveBlending,
  });
  const coreMesh = new THREE.Mesh(icoGeo, icoMat);
  coreGroup.add(coreMesh);

  const rings = [];
  for (let rIdx = 0; rIdx < 3; rIdx++) {
    const ringGeo = new THREE.TorusGeometry(0.95 + rIdx * 0.42, 0.009 + (rIdx === 0 ? 0.005 : 0), 12, 160);
    const ringMat = new THREE.MeshBasicMaterial({
      color: rIdx % 2 === 0 ? palette.primary : palette.secondary,
      transparent: true,
      opacity: 0.58 - rIdx * 0.12,
      blending: THREE.AdditiveBlending,
    });
    const ring = new THREE.Mesh(ringGeo, ringMat);
    ring.rotation.x = Math.PI * (0.28 + rIdx * 0.22);
    ring.rotation.y = rIdx * 0.85;
    coreGroup.add(ring);
    rings.push(ring);
  }

  // C. 3D 环绕频谱晶体光针 (48 根 3D 立体环形声波棱柱)
  const specBars = [];
  const specGroup = new THREE.Group();
  group.add(specGroup);
  const barGeo = new THREE.BoxGeometry(0.024, 1.0, 0.024);
  const barCount = 48;
  for (let b = 0; b < barCount; b++) {
    const ang = (b / barCount) * Math.PI * 2;
    const mat = new THREE.MeshBasicMaterial({
      color: palette.primary.clone().lerp(palette.secondary, b / barCount),
      transparent: true,
      opacity: 0.65,
      blending: THREE.AdditiveBlending,
    });
    const mesh = new THREE.Mesh(barGeo, mat);
    const rad = 1.52;
    mesh.position.set(Math.cos(ang) * rad, 0, Math.sin(ang) * rad);
    mesh.lookAt(0, 0, 0);
    specGroup.add(mesh);
    specBars.push(mesh);
  }

  // 四幕克拉尼驻波高美学对称模态表
  const MODES = [
    new THREE.Vector3(3.0, 5.0, 2.0), // 冰花六瓣莲
    new THREE.Vector3(4.0, 7.0, 3.0), // 东方星盘曼陀罗
    new THREE.Vector3(6.0, 3.0, 5.0), // 极光双曲星涡
    new THREE.Vector3(5.0, 8.0, 4.0), // 永恒万象星环
  ];

  let shockRadius = 3.5;

  return {
    bloomParams: { strength: 0.48, radius: 0.48, threshold: 0.62 },
    update(t, duration, audio, bloomPass, gradePass, posterMode) {
      const prog = clamp(t / Math.max(1.0, duration), 0, 1);
      const actF = prog * 3.0;
      const actIdx = clamp(Math.floor(actF), 0, 2);
      const actBlend = smoothstep(0.15, 0.85, actF - actIdx);

      // 鼓点驱动冲击波环复位与传播（确定性状态，在 posterMode 固定在高潮瞬间）
      if (posterMode) {
        shockRadius = 1.25;
      } else if (audio.kick > 0.42) {
        shockRadius = 0.22;
      } else {
        shockRadius = Math.min(4.2, shockRadius + 0.11);
      }

      particleUniforms.uTime.value = t;
      particleUniforms.uBass.value = audio.bass;
      particleUniforms.uMid.value = audio.mid;
      particleUniforms.uHigh.value = audio.high;
      particleUniforms.uKick.value = audio.kick;
      particleUniforms.uShockRadius.value = shockRadius;
      particleUniforms.uModeA.value.copy(MODES[actIdx]);
      particleUniforms.uModeB.value.copy(MODES[actIdx + 1]);
      particleUniforms.uModeMix.value = actBlend;

      // 中央晶体核与三道星轨动态呼吸
      const coreScale = 0.78 + 0.26 * audio.bass + 0.14 * audio.kick;
      coreMesh.scale.setScalar(coreScale);
      coreMesh.rotation.y = t * 0.55;
      coreMesh.rotation.x = t * 0.32;

      rings.forEach((ring, idx) => {
        ring.rotation.z = t * (idx % 2 === 0 ? 0.48 : -0.36) + idx;
        ring.rotation.x = Math.PI * (0.28 + idx * 0.2) + Math.sin(t * 0.7 + idx) * 0.28;
        const sc = 1.0 + (0.07 + idx * 0.03) * audio.mid + 0.06 * audio.kick;
        ring.scale.setScalar(sc);
      });

      specGroup.rotation.y = -t * 0.26;
      specGroup.rotation.x = Math.sin(t * 0.4) * 0.22;
      for (let b = 0; b < barCount; b++) {
        const bandIdx = b % 16;
        const val = audio.bands[bandIdx] || 0.35;
        specBars[b].scale.y = 0.14 + val * 1.15;
      }

      // 电影 3D 轨道运镜：恰到好处的宏观宇宙纵深与四周深空留白
      const camAng = t * 0.19 + (posterMode ? 0.65 : 0.0);
      const camDist = posterMode ? 5.65 : 6.15 - 0.65 * Math.sin(prog * Math.PI) - 0.22 * audio.bass;
      const camY = posterMode ? 0.32 : Math.sin(t * 0.31) * 0.85;
      camera.position.set(Math.sin(camAng) * camDist, camY, Math.cos(camAng) * camDist);
      camera.lookAt(0, 0.05, 0);

      // 克制精准的电影辉光，绝不过曝洗白
      bloomPass.strength = 0.38 + 0.24 * audio.bass + 0.18 * audio.kick;
      gradePass.uniforms.uTime.value = t;
      gradePass.uniforms.uChromatic.value = 0.0014 + 0.0032 * audio.kick;
      gradePass.uniforms.uFlash.value = audio.kick * 0.28;
    },
  };
}

// ---------------------------------------------------------------------------
// 6. 引擎 2：cyber_fisheye_3d（Three.js 3D 赛博光影地形柱阵 + 屏摄鱼眼摩尔纹）
// ---------------------------------------------------------------------------
function createCyberFisheyeEngine(scene, camera, palette, seed) {
  const rng = mulberry32(seed || 20261211);
  const group = new THREE.Group();
  scene.add(group);

  // A. 无限向前流动的 3D 赛博发光频谱地形网格
  const terrainGeo = new THREE.PlaneGeometry(18, 42, 64, 96);
  terrainGeo.rotateX(-Math.PI / 2);
  const terrainUniforms = {
    uTime: { value: 0 },
    uBass: { value: 0.4 },
    uMid: { value: 0.4 },
    uColorPrimary: { value: palette.primary.clone() },
    uColorSecondary: { value: palette.secondary.clone() },
  };
  const terrainMat = new THREE.ShaderMaterial({
    uniforms: terrainUniforms,
    transparent: true,
    wireframe: true,
    blending: THREE.AdditiveBlending,
    vertexShader: /* glsl */ `
      uniform float uTime;
      uniform float uBass;
      uniform float uMid;
      varying float vElev;
      varying float vDepth;
      varying float vCorridor;
      void main() {
        vec3 p = position;
        float zScroll = p.z + mod(uTime * 5.2, 2.0);
        float corridor = smoothstep(1.3, 4.5, abs(p.x));
        float wave1 = sin(p.x * 0.85 + uTime * 1.4) * cos(zScroll * 0.42 - uTime * 1.8);
        float wave2 = sin(p.x * 2.1 - zScroll * 0.75 + uTime * 2.6) * 0.45;
        float elev = corridor * (1.25 + 1.1 * uBass) * (0.55 + 0.55 * wave1 + 0.45 * wave2);
        elev += (1.0 - corridor) * 0.14 * sin(zScroll * 1.6 - uTime * 6.0) * uMid;
        p.y += elev - 1.65;
        vElev = elev;
        vDepth = clamp((-p.z + 4.0) / 36.0, 0.0, 1.0);
        vCorridor = corridor;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uColorPrimary;
      uniform vec3 uColorSecondary;
      varying float vElev;
      varying float vDepth;
      varying float vCorridor;
      void main() {
        vec3 col = mix(uColorPrimary, uColorSecondary, clamp(vElev * 0.55 + vCorridor * 0.35, 0.0, 1.0));
        float fade = (1.0 - smoothstep(0.55, 1.0, vDepth)) * (0.45 + 0.55 * clamp(vElev * 0.6 + 0.35, 0.0, 1.0));
        gl_FragColor = vec4(col * 1.25, fade * 0.85);
      }
    `,
  });
  const terrain = new THREE.Mesh(terrainGeo, terrainMat);
  terrain.position.z = -12;
  group.add(terrain);

  // B. 36 座随频谱实时跳动的 3D 霓虹玻璃建筑/全息能量塔柱阵
  const towers = [];
  const towerGeo = new THREE.BoxGeometry(0.52, 1.0, 0.52);
  const edgesGeo = new THREE.EdgesGeometry(towerGeo);
  for (let i = 0; i < 36; i++) {
    const side = i % 2 === 0 ? -1 : 1;
    const row = Math.floor(i / 2);
    const zBase = -2.5 - row * 1.65;
    const xBase = side * (2.25 + (row % 3) * 0.72);
    const col = i % 3 === 0 ? palette.secondary : palette.primary;

    const fillMat = new THREE.MeshBasicMaterial({
      color: col.clone().multiplyScalar(0.28),
      transparent: true,
      opacity: 0.52,
    });
    const edgeMat = new THREE.MeshBasicMaterial({
      color: col.clone().lerp(palette.accent, 0.25),
      transparent: true,
      opacity: 0.9,
      blending: THREE.AdditiveBlending,
    });
    const holder = new THREE.Group();
    const fillMesh = new THREE.Mesh(towerGeo, fillMat);
    const edgeLines = new THREE.LineSegments(edgesGeo, edgeMat);
    holder.add(fillMesh, edgeLines);
    holder.position.set(xBase, -1.5, zBase);
    group.add(holder);
    towers.push({ holder, xBase, zBase, bandIdx: i % 16, baseH: 1.2 + rng() * 2.4 });
  }

  // C. 地平线巨型合成波切缝全息太阳 (锐利层次条纹，NormalBlending 绝不过曝糊白)
  const sunUniforms = {
    uTime: { value: 0 },
    uBass: { value: 0.4 },
    uColorTop: { value: new THREE.Color("#fde047") },
    uColorMid: { value: new THREE.Color("#ff2a85") },
    uColorBot: { value: new THREE.Color("#6d28d9") },
  };
  const sunMat = new THREE.ShaderMaterial({
    uniforms: sunUniforms,
    transparent: true,
    depthWrite: false,
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform float uBass;
      uniform vec3 uColorTop;
      uniform vec3 uColorMid;
      uniform vec3 uColorBot;
      varying vec2 vUv;
      void main() {
        vec2 p = vUv * 2.0 - 1.0;
        float r = length(p);
        if (r > 1.0) discard;
        float grad = smoothstep(-0.85, 0.85, p.y);
        vec3 col = mix(uColorBot, uColorMid, smoothstep(0.0, 0.55, grad));
        col = mix(col, uColorTop, smoothstep(0.5, 1.0, grad));

        // 标志性复古赛博水平切缝（锐利清晰）
        float sliceMask = 1.0;
        if (p.y < 0.22) {
          float stripes = sin((p.y * 20.0 - uTime * 1.1) * 3.14159);
          float cut = smoothstep(-0.15, 0.25, stripes + (p.y + 0.58) * 0.9);
          sliceMask = cut;
        }
        float rim = smoothstep(1.0, 0.92, r);
        gl_FragColor = vec4(col * (0.72 + 0.16 * uBass), rim * sliceMask * 0.95);
      }
    `,
  });
  const sunMesh = new THREE.Mesh(new THREE.PlaneGeometry(5.8, 5.8), sunMat);
  sunMesh.position.set(0, 2.45, -24);
  group.add(sunMesh);

  // D. 悬空 3D 全息数据核心环 + 10,000 颗迎面飞驰霓虹代码雨星
  const holoRing = new THREE.Mesh(
    new THREE.TorusKnotGeometry(0.86, 0.11, 140, 20),
    new THREE.MeshBasicMaterial({
      color: palette.primary.clone(),
      wireframe: true,
      transparent: true,
      opacity: 0.42,
      blending: THREE.AdditiveBlending,
    })
  );
  holoRing.position.set(0, 1.35, -8.5);
  group.add(holoRing);

  const RAIN_COUNT = 14000;
  const rainPos = new Float32Array(RAIN_COUNT * 3);
  const rainSeed = new Float32Array(RAIN_COUNT * 2);
  for (let i = 0; i < RAIN_COUNT; i++) {
    rainPos[i * 3 + 0] = (rng() * 2 - 1) * 9.5;
    rainPos[i * 3 + 1] = -1.5 + rng() * 9.5;
    rainPos[i * 3 + 2] = -rng() * 32.0;
    rainSeed[i * 2 + 0] = rng();
    rainSeed[i * 2 + 1] = 0.8 + rng() * 2.5;
  }
  const rainGeo = new THREE.BufferGeometry();
  rainGeo.setAttribute("position", new THREE.BufferAttribute(rainPos, 3));
  rainGeo.setAttribute("aSeed", new THREE.BufferAttribute(rainSeed, 2));
  const rainUniforms = {
    uTime: { value: 0 },
    uBass: { value: 0.4 },
    uColA: { value: palette.primary.clone() },
    uColB: { value: palette.secondary.clone() },
  };
  const rainMat = new THREE.ShaderMaterial({
    uniforms: rainUniforms,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    vertexShader: /* glsl */ `
      attribute vec2 aSeed;
      uniform float uTime;
      uniform float uBass;
      varying float vMix;
      void main() {
        vec3 p = position;
        p.z = mod(p.z + uTime * (6.5 + 3.0 * aSeed.x), 32.0) - 30.0;
        p.y += sin(uTime * 1.4 + aSeed.x * 12.0) * 0.25;
        vMix = aSeed.x;
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        gl_Position = projectionMatrix * mv;
        gl_PointSize = clamp((180.0 / max(1.0, -mv.z)) * aSeed.y * (0.045 + 0.025 * uBass), 1.5, 11.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uColA;
      uniform vec3 uColB;
      varying float vMix;
      void main() {
        float d = length(gl_PointCoord - 0.5);
        if (d > 0.5) discard;
        vec3 col = mix(uColA, uColB, vMix);
        gl_FragColor = vec4(col * 1.35, smoothstep(0.5, 0.05, d) * 0.78);
      }
    `,
  });
  group.add(new THREE.Points(rainGeo, rainMat));

  return {
    bloomParams: { strength: 0.48, radius: 0.46, threshold: 0.62 },
    usesFisheyePass: true,
    update(t, duration, audio, bloomPass, fisheyePass, posterMode) {
      terrainUniforms.uTime.value = t;
      terrainUniforms.uBass.value = audio.bass;
      terrainUniforms.uMid.value = audio.mid;
      sunUniforms.uTime.value = t;
      sunUniforms.uBass.value = audio.bass;
      rainUniforms.uTime.value = t;
      rainUniforms.uBass.value = audio.bass;

      // 柱阵随 16 频段跃动并持续迎面掠过
      towers.forEach((tw) => {
        const zFlow = ((tw.zBase + t * 5.2 + 30) % 30) - 28;
        const val = audio.bands[tw.bandIdx] || 0.35;
        const h = tw.baseH * (0.65 + val * 1.45);
        tw.holder.scale.y = h;
        tw.holder.position.y = -1.65 + h * 0.5;
        tw.holder.position.z = posterMode ? tw.zBase : zFlow;
      });

      holoRing.rotation.x = t * 0.65;
      holoRing.rotation.y = t * 0.92;
      holoRing.scale.setScalar(0.85 + 0.28 * audio.bass + 0.16 * audio.kick);

      camera.position.set(
        Math.sin(t * 0.45) * (posterMode ? 0.2 : 0.75),
        1.15 + Math.cos(t * 0.6) * 0.22 + audio.kick * 0.14,
        4.6
      );
      camera.lookAt(0, 1.25, -14);

      // fisheye-motion 动态聚焦推镜 + 弯曲摩尔纹呼吸
      const focusPulse = posterMode ? 0.35 : smoothstep(0.25, 0.8, 0.5 + 0.5 * Math.sin(t * 0.55));
      bloomPass.strength = 0.40 + 0.22 * audio.bass + 0.16 * audio.kick;
      fisheyePass.uniforms.uTime.value = t;
      fisheyePass.uniforms.uStrength.value = 0.22 + 0.14 * focusPulse + 0.08 * audio.kick;
      fisheyePass.uniforms.uZoom.value = 1.0 + 0.24 * focusPulse + 0.06 * audio.bass;
      fisheyePass.uniforms.uFocus.value.set(0.5 + Math.sin(t * 0.4) * 0.05, 0.54);
      fisheyePass.uniforms.uChromatic.value = 0.0028 + 0.0052 * audio.kick;
    },
  };
}

// ---------------------------------------------------------------------------
// 7. 引擎 3：vinyl_tyndall_cinema（3D 复古黑胶唱机 + 黑白→丁达尔旋焦全彩揭示）
// ---------------------------------------------------------------------------
function createVinylTyndallEngine(scene, camera, palette, config, seed) {
  const rng = mulberry32(seed || 20261212);
  const group = new THREE.Group();
  scene.add(group);

  // A. 全屏动态胶片星云 + colorize 丁达尔旋焦黑白→全彩上色背景平面
  const bgUniforms = {
    uTime: { value: 0 },
    uColorize: { value: 0.0 },
    uTyndallBurst: { value: 0.0 },
    uBass: { value: 0.4 },
    uColPrimary: { value: palette.primary.clone() },
    uColSecondary: { value: palette.secondary.clone() },
    uColAccent: { value: palette.accent.clone() },
  };
  const bgMat = new THREE.ShaderMaterial({
    uniforms: bgUniforms,
    depthWrite: false,
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform float uColorize;
      uniform float uTyndallBurst;
      uniform float uBass;
      uniform vec3 uColPrimary;
      uniform vec3 uColSecondary;
      uniform vec3 uColAccent;
      varying vec2 vUv;

      float hash(vec2 p) {
        return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
      }
      float noise(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        f = f * f * (3.0 - 2.0 * f);
        return mix(
          mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
          mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x),
          f.y
        );
      }
      float fbm(vec2 p) {
        float v = 0.0;
        float a = 0.5;
        for (int i = 0; i < 4; i++) {
          v += a * noise(p);
          p *= 2.04;
          a *= 0.5;
        }
        return v;
      }

      void main() {
        vec2 p = (vUv - vec2(0.5, 0.56)) * vec2(0.5625, 1.0);
        float r = length(p);
        float ang = atan(p.y, p.x);

        // 深邃胶片星云暗调光幕（严格压低暗位，衬托璀璨丁达尔金光与曜石黑胶）
        float n1 = fbm(p * 3.4 + vec2(uTime * 0.14, -uTime * 0.11));
        float n2 = fbm(p * 6.2 - vec2(uTime * 0.18, uTime * 0.09) + n1);
        vec3 vivid = mix(vec3(0.015, 0.01, 0.02), uColPrimary * 0.22, smoothstep(0.28, 0.88, n1));
        vivid += uColSecondary * 0.18 * smoothstep(0.38, 0.92, n2);

        // 径向丁达尔旋焦体积光束 (colorize 标志性旋焦暖金丁达尔射线)
        float rays = 0.5 + 0.5 * sin(ang * 14.0 - uTime * 0.85 + r * 4.5);
        float rays2 = 0.5 + 0.5 * cos(ang * 23.0 + uTime * 0.55 - r * 3.2);
        float tyndall = pow(rays * 0.65 + rays2 * 0.35, 3.0) * exp(-r * 1.95) * (0.28 + 0.45 * uTyndallBurst + 0.18 * uBass);
        vivid += mix(uColPrimary, uColAccent, 0.45) * tyndall * 0.72;

        // 从圆心向外扩散的黑白→全彩上色揭示波前 (colorize reveal)
        float revealRadius = uColorize * 1.55;
        float colorMask = smoothstep(revealRadius + 0.18, revealRadius - 0.12, r);
        float waveRing = exp(-pow((r - revealRadius) * 14.0, 2.0)) * smoothstep(0.02, 0.15, uColorize) * (1.0 - smoothstep(0.85, 1.0, uColorize));

        float luma = dot(vivid, vec3(0.299, 0.587, 0.114));
        vec3 mono = vec3(luma * 0.88, luma * 0.92, luma * 0.98);
        vec3 finalCol = mix(mono, vivid, colorMask);
        finalCol += uColAccent * waveRing * 0.68;

        gl_FragColor = vec4(finalCol, 1.0);
      }
    `,
  });
  const bgPlane = new THREE.Mesh(new THREE.PlaneGeometry(14, 24), bgMat);
  bgPlane.position.z = -6.0;
  group.add(bgPlane);

  // B. 3D 复古黑胶唱盘组件（曜石深黑质感 + 各向异性旋转沟槽反光 + 完整银金属唱臂）
  const deckGroup = new THREE.Group();
  deckGroup.position.set(0, 0.42, 0);
  deckGroup.rotation.x = 0.18;
  group.add(deckGroup);

  // 动态绘制中心旋转艺术唱标贴图（复古深红金胶片质感）
  const labelCanvas = document.createElement("canvas");
  labelCanvas.width = 512;
  labelCanvas.height = 512;
  const lctx = labelCanvas.getContext("2d");
  const lgrad = lctx.createRadialGradient(256, 256, 24, 256, 256, 256);
  lgrad.addColorStop(0, "#140c0a");
  lgrad.addColorStop(0.32, "#9f1239");
  lgrad.addColorStop(0.78, "#b45309");
  lgrad.addColorStop(1, "#1c1917");
  lctx.fillStyle = lgrad;
  lctx.fillRect(0, 0, 512, 512);
  lctx.strokeStyle = "rgba(254, 243, 199, 0.65)";
  lctx.lineWidth = 5;
  lctx.beginPath();
  lctx.arc(256, 256, 212, 0, Math.PI * 2);
  lctx.stroke();
  lctx.fillStyle = "#fef3c7";
  lctx.textAlign = "center";
  lctx.font = '800 46px "Microsoft YaHei UI", sans-serif';
  lctx.fillText((config.songTitle || "VIBE VINYL").slice(0, 8), 256, 178);
  lctx.font = '600 24px "Cascadia Code", monospace';
  lctx.fillStyle = "rgba(254, 243, 199, 0.88)";
  lctx.fillText("33 1/3 RPM · HI-FI", 256, 362);
  lctx.fillStyle = "#09090b";
  lctx.beginPath();
  lctx.arc(256, 256, 24, 0, Math.PI * 2);
  lctx.fill();
  const labelTex = new THREE.CanvasTexture(labelCanvas);
  labelTex.colorSpace = THREE.SRGBColorSpace;

  const vinylUniforms = {
    uTime: { value: 0 },
    uSpin: { value: 0 },
    uBass: { value: 0.4 },
    uColorize: { value: 0.0 },
    uLabelTex: { value: labelTex },
    uAccent: { value: palette.accent.clone() },
    uPrimary: { value: palette.primary.clone() },
  };
  const vinylMat = new THREE.ShaderMaterial({
    uniforms: vinylUniforms,
    transparent: true,
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform float uSpin;
      uniform float uBass;
      uniform float uColorize;
      uniform sampler2D uLabelTex;
      uniform vec3 uAccent;
      uniform vec3 uPrimary;
      varying vec2 vUv;

      void main() {
        vec2 p = vUv * 2.0 - 1.0;
        float r = length(p);
        if (r > 1.0) discard;

        // 旋转 UV
        float cs = cos(uSpin);
        float sn = sin(uSpin);
        vec2 rp = vec2(p.x * cs - p.y * sn, p.x * sn + p.y * cs);
        float ang = atan(p.y, p.x);

        // 内圆艺术唱标 vs 外圈深邃黑胶微米沟槽
        vec3 col;
        if (r < 0.34) {
          vec2 luv = rp / 0.68 + 0.5;
          col = texture2D(uLabelTex, clamp(luv, 0.0, 1.0)).rgb * 0.72;
          float lum = dot(col, vec3(0.299, 0.587, 0.114));
          col = mix(vec3(lum), col, smoothstep(0.05, 0.55, uColorize));
        } else {
          // 细密深黑胶同心沟槽（保持真黑胶高级暗黑质感！）
          float grooves = 0.5 + 0.5 * sin(r * 235.0 + sin(r * 42.0) * 1.4);
          float trackGap = smoothstep(0.008, 0.0, abs(r - 0.58)) + smoothstep(0.008, 0.0, abs(r - 0.78));
          vec3 baseVinyl = vec3(0.018, 0.018, 0.024) + grooves * 0.022 - trackGap * 0.014;

          // 双扇形各向异性高光（精细克制，高级感拉满）
          float sheen = pow(max(0.0, cos((ang - 0.72) * 2.0)), 9.0);
          float sheen2 = pow(max(0.0, cos((ang + 2.35) * 2.0)), 14.0);
          vec3 hiColor = mix(vec3(0.55), mix(uPrimary, uAccent, 0.45), uColorize);
          col = baseVinyl + hiColor * (sheen * (0.24 + 0.18 * grooves) + sheen2 * 0.14) * (0.82 + 0.25 * uBass);
        }

        // 外缘暖金霓虹细边
        float rimGlow = smoothstep(0.968, 0.996, r) * (0.45 + 0.35 * uBass);
        col += mix(vec3(0.65), uAccent, uColorize) * rimGlow;
        // 中心金属主轴孔
        if (r < 0.04) col = vec3(0.015);

        gl_FragColor = vec4(col, smoothstep(1.0, 0.985, r));
      }
    `,
  });
  const vinylDisc = new THREE.Mesh(new THREE.PlaneGeometry(2.75, 2.75), vinylMat);
  deckGroup.add(vinylDisc);

  // 金属唱臂与发光唱头（完整处于镜头构图内）
  const armPivot = new THREE.Group();
  armPivot.position.set(1.24, 1.12, 0.16);
  deckGroup.add(armPivot);
  const armMat = new THREE.MeshBasicMaterial({ color: 0xcbd5e1 });
  const armShaft = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.032, 1.72, 16), armMat);
  armShaft.position.set(0, -0.84, 0);
  armPivot.add(armShaft);
  const pivotBase = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.20, 0.12, 24), new THREE.MeshBasicMaterial({ color: 0x475569 }));
  pivotBase.rotation.x = Math.PI / 2;
  armPivot.add(pivotBase);
  const stylusGlow = new THREE.Mesh(
    new THREE.SphereGeometry(0.06, 16, 16),
    new THREE.MeshBasicMaterial({ color: 0xfb7185 })
  );
  stylusGlow.position.set(-0.06, -1.70, 0.03);
  armPivot.add(stylusGlow);

  // C. 环绕黑胶的 64 根 3D 水晶发光频谱柱
  const ringBars = [];
  const barGeo = new THREE.BoxGeometry(0.034, 1.0, 0.034);
  for (let i = 0; i < 64; i++) {
    const ang = (i / 64) * Math.PI * 2;
    const mat = new THREE.MeshBasicMaterial({
      color: palette.primary.clone().lerp(palette.secondary, (i % 16) / 16),
      transparent: true,
      opacity: 0.62,
      blending: THREE.AdditiveBlending,
    });
    const m = new THREE.Mesh(barGeo, mat);
    const rad = 1.58;
    m.position.set(Math.cos(ang) * rad, Math.sin(ang) * rad, -0.04);
    m.rotation.z = ang - Math.PI / 2;
    deckGroup.add(m);
    ringBars.push(m);
  }

  // D. 10,000 颗丁达尔金色浮游散景尘埃粒子
  const DUST_COUNT = 10000;
  const dustPos = new Float32Array(DUST_COUNT * 3);
  const dustPhase = new Float32Array(DUST_COUNT);
  for (let i = 0; i < DUST_COUNT; i++) {
    dustPos[i * 3 + 0] = (rng() * 2 - 1) * 4.0;
    dustPos[i * 3 + 1] = (rng() * 2 - 1) * 6.0;
    dustPos[i * 3 + 2] = -3.5 + rng() * 5.0;
    dustPhase[i] = rng() * Math.PI * 2;
  }
  const dustGeo = new THREE.BufferGeometry();
  dustGeo.setAttribute("position", new THREE.BufferAttribute(dustPos, 3));
  dustGeo.setAttribute("aPhase", new THREE.BufferAttribute(dustPhase, 1));
  const dustUniforms = {
    uTime: { value: 0 },
    uColorize: { value: 0.0 },
    uColor: { value: palette.accent.clone() },
  };
  const dustMat = new THREE.ShaderMaterial({
    uniforms: dustUniforms,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    vertexShader: /* glsl */ `
      attribute float aPhase;
      uniform float uTime;
      varying float vTwinkle;
      void main() {
        vec3 p = position;
        p.y = mod(p.y + uTime * 0.16 + 6.0, 12.0) - 6.0;
        p.x += sin(uTime * 0.45 + aPhase) * 0.25;
        vTwinkle = 0.45 + 0.55 * sin(uTime * 2.2 + aPhase);
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        gl_Position = projectionMatrix * mv;
        gl_PointSize = clamp((190.0 / max(1.0, -mv.z)) * (0.04 + 0.05 * vTwinkle), 1.5, 16.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uColorize;
      uniform vec3 uColor;
      varying float vTwinkle;
      void main() {
        float d = length(gl_PointCoord - 0.5);
        if (d > 0.5) discard;
        vec3 col = mix(vec3(0.85), uColor, uColorize);
        gl_FragColor = vec4(col * 1.2, smoothstep(0.5, 0.0, d) * 0.42 * vTwinkle);
      }
    `,
  });
  group.add(new THREE.Points(dustGeo, dustMat));

  return {
    bloomParams: { strength: 0.44, radius: 0.52, threshold: 0.60 },
    update(t, duration, audio, bloomPass, gradePass, posterMode) {
      // colorize 黑白→全彩丁达尔旋焦揭示：第 3.2s 起爆裂染色至 6.8s 完成全彩
      const colorizeProg = posterMode ? 1.0 : smoothstep(3.0, 7.2, t);
      const tyndallBurst = posterMode
        ? 0.85
        : Math.exp(-Math.pow((t - 4.8) * 0.65, 2)) * 0.95 + 0.3 * colorizeProg;

      bgUniforms.uTime.value = t;
      bgUniforms.uColorize.value = colorizeProg;
      bgUniforms.uTyndallBurst.value = tyndallBurst;
      bgUniforms.uBass.value = audio.bass;

      vinylUniforms.uTime.value = t;
      vinylUniforms.uSpin.value = -t * 1.35; // 经典黑胶顺时针匀速自转
      vinylUniforms.uBass.value = audio.bass;
      vinylUniforms.uColorize.value = colorizeProg;

      dustUniforms.uTime.value = t;
      dustUniforms.uColorize.value = colorizeProg;

      // 唱盘轻柔立体呼吸悬浮 + 唱针精准压在黑胶沟槽纹路上随节奏微振
      deckGroup.rotation.y = Math.sin(t * 0.42) * (posterMode ? 0.14 : 0.22);
      deckGroup.rotation.x = 0.18 + Math.cos(t * 0.35) * 0.08;
      deckGroup.position.y = 0.42 + Math.sin(t * 0.85) * 0.05;
      armPivot.rotation.z = -0.34 + Math.sin(t * 1.8) * 0.012 - audio.mid * 0.025;

      for (let i = 0; i < 64; i++) {
        const val = audio.bands[i % 16] || 0.3;
        const h = 0.10 + val * 0.55;
        ringBars[i].scale.y = h;
      }

      // Shotcraft 电影缓推运镜：完整居中展示整张黑胶盘、金属唱臂与 360° 环形水晶频谱
      const zDist = posterMode ? 6.8 : 7.35 - 0.55 * easeInOutQuart(clamp(t / Math.max(1, duration), 0, 1));
      camera.position.set(Math.sin(t * 0.22) * 0.28, 0.28, zDist);
      camera.lookAt(0, 0.28, 0);

      bloomPass.strength = 0.36 + 0.22 * tyndallBurst + 0.18 * audio.bass;
      gradePass.uniforms.uTime.value = t;
      gradePass.uniforms.uChromatic.value = 0.0012 + 0.0028 * audio.kick;
      gradePass.uniforms.uFlash.value = tyndallBurst * 0.14 + audio.kick * 0.2;
    },
  };
}

// ---------------------------------------------------------------------------
// 8. 顶层 1080×1920 高清 2D 电影合成层
//    融合：claude-typer 终端开场 + light-spotlight-render 聚光灯扫字 + fisheye 标注块 + 安全区歌词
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

// A. claude-typer 极客打字机开场钩子 (0.0s ~ 2.55s)
function drawClaudeTyperIntro(ctx, t, config, palette) {
  if (t > 2.65) return;
  const enter = easeOutCubic(clamp(t / 0.35, 0, 1));
  const exit = smoothstep(2.05, 2.58, t);
  const alpha = enter * (1.0 - exit);
  if (alpha <= 0.01) return;

  const scale = t > 1.85 ? anticipationPop((t - 1.85) / 0.7) * (1.0 + exit * 0.14) : 0.94 + 0.06 * enter;
  const yLift = -exit * 90;

  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.translate(WIDTH / 2, 720 + yLift);
  ctx.scale(scale, scale);

  const w = 880;
  const h = 320;
  const x = -w / 2;
  const y = -h / 2;

  // 磨砂黑玻璃终端外框 + 细腻发光描边
  ctx.shadowColor = "rgba(0, 0, 0, 0.65)";
  ctx.shadowBlur = 42;
  drawRoundedRect(ctx, x, y, w, h, 24);
  ctx.fillStyle = "rgba(9, 13, 24, 0.84)";
  ctx.fill();
  ctx.shadowBlur = 0;

  ctx.lineWidth = 2;
  ctx.strokeStyle = "rgba(255, 255, 255, 0.18)";
  ctx.stroke();

  // 顶栏 3 色呼吸灯 + 标签
  const dots = ["#fb7185", "#fbbf24", "#34d399"];
  dots.forEach((c, idx) => {
    ctx.fillStyle = c;
    ctx.beginPath();
    ctx.arc(x + 36 + idx * 28, y + 34, 7.5, 0, Math.PI * 2);
    ctx.fill();
  });
  ctx.fillStyle = "rgba(226, 232, 240, 0.58)";
  ctx.font = '600 22px "Cascadia Code", "Consolas", monospace';
  ctx.textAlign = "right";
  ctx.fillText(`vibe-cinema v5.0 // ${config.engine}`, x + w - 32, y + 41);

  ctx.strokeStyle = "rgba(255, 255, 255, 0.09)";
  ctx.beginPath();
  ctx.moveTo(x + 20, y + 66);
  ctx.lineTo(x + w - 20, y + 66);
  ctx.stroke();

  // 逐字高速敲击命令与实时编译反馈
  const cmd1 = `$ vibe render --song "${config.songTitle || "发如雪"}" --engine ${config.engine}`;
  const cmd2 = `> GPU Shader: ${config.engine === "chladni_cosmic" ? "52,000 Chladni 3D Particles" : config.engine === "cyber_fisheye_3d" ? "3D Cyber Grid + Fisheye Moire" : "3D Vinyl + Tyndall Colorize"}`;
  const cmd3 = `> Audio FFT: 30fps · 16 bands synced · [ENTER]`;

  const chars1 = Math.floor(clamp(t / 0.022, 0, cmd1.length));
  const chars2 = Math.floor(clamp((t - 0.72) / 0.018, 0, cmd2.length));
  const chars3 = Math.floor(clamp((t - 1.32) / 0.015, 0, cmd3.length));

  ctx.textAlign = "left";
  ctx.font = '600 26px "Cascadia Code", "Consolas", "Microsoft YaHei UI", monospace';
  ctx.fillStyle = "#f8fafc";
  const line1Txt = cmd1.slice(0, chars1);
  ctx.fillText(line1Txt, x + 36, y + 126);

  if (chars2 > 0) {
    ctx.fillStyle = palette.hudCyan;
    ctx.fillText(cmd2.slice(0, chars2), x + 36, y + 186);
  }
  if (chars3 > 0) {
    ctx.fillStyle = palette.hudGold;
    ctx.fillText(cmd3.slice(0, chars3), x + 36, y + 246);
  }

  // Claude 风格亮色方块光标
  const blink = Math.floor(t * 8) % 2 === 0 || t < 1.9;
  if (blink) {
    const activeLine = chars3 > 0 ? cmd3.slice(0, chars3) : chars2 > 0 ? cmd2.slice(0, chars2) : line1Txt;
    const activeY = chars3 > 0 ? y + 224 : chars2 > 0 ? y + 164 : y + 104;
    const tw = ctx.measureText(activeLine).width;
    ctx.fillStyle = palette.hudAccent;
    ctx.fillRect(x + 42 + tw, activeY, 14, 28);
  }

  ctx.restore();
}

// B. light-spotlight-render 摆动聚光灯扫字揭示（2.5s ~ 6.6s 主标题惊艳登场；留白模式下 1.8s~5.4s 极简纯宋体揭示）
function drawSpotlightTitleReveal(ctx, t, config, palette, audio) {
  const restrained = config.artisanRestraint !== false;
  const startT = restrained ? 1.65 : 2.45;
  const endT = restrained ? 5.25 : 6.9;
  if (t < startT || t > endT) return;

  const fadeIn = easeOutCubic(clamp((t - startT) / 0.55, 0, 1));
  const fadeOut = 1.0 - smoothstep(endT - 0.75, endT, t);
  const alpha = fadeIn * fadeOut;
  if (alpha <= 0.01) return;

  const rawTitle = String(config.songTitle || "发如雪").replace(/^《|》$/g, "").trim();
  const title = restrained ? rawTitle.split("").join(" ") : (config.heroHeadline || `《${rawTitle}》`);
  const sub = restrained ? String(config.artist || "").trim() : (config.artistSubtitle || `${config.artist || "周杰伦"} · PURE CODE 3D MV`);
  const isLandscape = WIDTH > HEIGHT;
  const centerY = isLandscape ? Math.round(HEIGHT * 0.24) : (restrained ? 360 : 395);
  const pivotX = WIDTH / 2;
  const pivotY = isLandscape ? Math.round(HEIGHT * 0.08) : 175;
  const swingAngle = Math.sin((t - startT) * (restrained ? 1.55 : 2.15)) * (restrained ? 0.34 : 0.44);

  ctx.save();
  ctx.globalAlpha = alpha;

  // 1. 暗金属底字（未被光照到的高冷轮廓）
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = restrained
    ? '400 76px "SimSun", "Songti SC", "STSong", "Noto Serif SC", serif'
    : '900 94px "Microsoft YaHei UI", "PingFang SC", sans-serif';
  ctx.fillStyle = restrained ? "rgba(226, 232, 240, 0.36)" : "rgba(148, 163, 184, 0.24)";
  ctx.fillText(title, WIDTH / 2, centerY);

  // 2. 聚光灯光锥几何路径（由顶部悬挂灯罩向下展开）
  const coneLen = 420;
  const halfSpread = 165;
  const sinA = Math.sin(swingAngle);
  const cosA = Math.cos(swingAngle);
  const tipX = pivotX + sinA * coneLen;
  const tipY = pivotY + cosA * coneLen;
  const perpX = cosA;
  const perpY = -sinA;

  ctx.save();
  ctx.beginPath();
  ctx.moveTo(pivotX - perpX * 22, pivotY - perpY * 22);
  ctx.lineTo(pivotX + perpX * 22, pivotY + perpY * 22);
  ctx.lineTo(tipX + perpX * halfSpread, tipY + perpY * halfSpread);
  ctx.lineTo(tipX - perpX * halfSpread, tipY - perpY * halfSpread);
  ctx.closePath();

  // 柔和体积光锥雾感
  const coneGrad = ctx.createLinearGradient(pivotX, pivotY, tipX, tipY);
  coneGrad.addColorStop(0.0, restrained ? "rgba(255, 255, 255, 0.16)" : "rgba(255, 255, 255, 0.34)");
  coneGrad.addColorStop(0.55, restrained ? "rgba(254, 240, 138, 0.06)" : "rgba(254, 240, 138, 0.12)");
  coneGrad.addColorStop(1.0, "rgba(254, 240, 138, 0.0)");
  ctx.fillStyle = coneGrad;
  ctx.fill();

  // 3. 用光锥裁剪出被瞬间点亮的辉光流金字 (light-spotlight-render 核心魔法)
  ctx.clip();
  ctx.shadowColor = palette.spotlightGlow;
  ctx.shadowBlur = restrained ? 22 : (38 + audio.bass * 24);
  ctx.fillStyle = "#ffffff";
  ctx.fillText(title, WIDTH / 2, centerY);
  if (!restrained) {
    ctx.shadowBlur = 14;
    ctx.fillStyle = palette.spotlightGlow;
    ctx.fillText(title, WIDTH / 2, centerY);
  }
  ctx.restore();

  if (!restrained) {
    // 顶部灯罩微发光轮廓（非留白极客版）
    ctx.fillStyle = "rgba(255, 255, 255, 0.85)";
    ctx.beginPath();
    ctx.arc(pivotX, pivotY, 8, 0, Math.PI * 2);
    ctx.fill();
  }

  // 优雅副标题
  if (sub) {
    ctx.font = restrained
      ? '400 28px "SimSun", "Songti SC", "Microsoft YaHei UI", serif'
      : '600 28px "Cascadia Code", "Microsoft YaHei UI", sans-serif';
    ctx.fillStyle = restrained ? "rgba(226, 232, 240, 0.68)" : "rgba(226, 232, 240, 0.82)";
    ctx.letterSpacing = restrained ? "6px" : "4px";
    ctx.fillText(sub, WIDTH / 2, centerY + 72);
  }
  ctx.restore();
}

// C. fisheye-motion 标志性荧光高亮聚焦标注块（cyber_fisheye_3d 高潮拍触发）
function drawFisheyeHighlightCallout(ctx, t, audio, config) {
  if (config.engine !== "cyber_fisheye_3d") return;
  const cycle = t % 8.0;
  if (cycle < 3.2 || cycle > 6.4) return;
  const enter = easeOutBack(clamp((cycle - 3.2) / 0.45, 0, 1), 1.9);
  const exit = 1.0 - smoothstep(5.9, 6.4, cycle);
  const alpha = clamp(enter, 0, 1) * exit;
  if (alpha <= 0.02) return;

  const bx = 250 + Math.sin(t * 0.8) * 30;
  const by = 690 + Math.cos(t * 0.6) * 20;
  const bw = 580 * (0.94 + 0.06 * enter);
  const bh = 310 * (0.94 + 0.06 * enter);

  ctx.save();
  ctx.globalAlpha = alpha * 0.92;
  ctx.globalCompositeOperation = "screen";

  // 荧光柠檬黄高亮框 + 四角瞄准卡口
  ctx.strokeStyle = "#FFE800";
  ctx.lineWidth = 4;
  ctx.strokeRect(bx, by, bw, bh);
  ctx.fillStyle = "rgba(255, 232, 0, 0.11)";
  ctx.fillRect(bx, by, bw, bh);

  // 极客指标角标牌
  ctx.globalCompositeOperation = "source-over";
  ctx.fillStyle = "#FFE800";
  ctx.fillRect(bx, by - 42, 330, 42);
  ctx.fillStyle = "#09090b";
  ctx.font = '800 24px "Cascadia Code", monospace';
  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  ctx.fillText(`FFT LOCK · BASS ${(audio.bass * 100).toFixed(0)}%`, bx + 16, by - 21);
  ctx.restore();
}

// D. 抖音黄金安全区电影级歌词（artisanRestraint=true 启用极简无框留白电影字幕，彻底去除顶栏软件徽章/KTV声波条/黑框胶囊）
function drawCinemaHUD(ctx, t, duration, audio, config, palette) {
  const restrained = config.artisanRestraint !== false;

  if (!restrained) {
    // 1. 顶部极简电影徽章（仅非留白模式展示）
    ctx.save();
    const badgeText = `${palette.tagText}  ·  ${config.songTitle || "VIBE MV"}`;
    ctx.font = '600 22px "Cascadia Code", "Microsoft YaHei UI", monospace';
    const tw = ctx.measureText(badgeText).width;
    const bw = tw + 66;
    const bx = (WIDTH - bw) / 2;
    drawRoundedRect(ctx, bx, 102, bw, 46, 23);
    ctx.fillStyle = "rgba(6, 10, 20, 0.56)";
    ctx.fill();
    ctx.strokeStyle = "rgba(255, 255, 255, 0.16)";
    ctx.lineWidth = 1.5;
    ctx.stroke();

    ctx.fillStyle = palette.hudAccent;
    ctx.shadowColor = palette.hudAccent;
    ctx.shadowBlur = 12;
    ctx.beginPath();
    ctx.arc(bx + 26, 125, 5.5 + audio.kick * 2.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.shadowBlur = 0;

    ctx.fillStyle = "rgba(241, 245, 249, 0.88)";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(badgeText, bx + 44, 126);
    ctx.restore();

    // 2. 底部 64 阶对称镜像发光声波丝带（仅非留白模式展示）
    ctx.save();
    const isLandscape = WIDTH > HEIGHT;
    const waveY = isLandscape ? Math.round(HEIGHT * 0.86) : 1545;
    const waveW = isLandscape ? 920 : 760;
    const startX = (WIDTH - waveW) / 2;
    const segs = 48;
    const stepX = waveW / segs;

    const grad = ctx.createLinearGradient(startX, waveY, startX + waveW, waveY);
    grad.addColorStop(0, "rgba(255,255,255,0.0)");
    grad.addColorStop(0.2, palette.hudCyan);
    grad.addColorStop(0.5, palette.hudGold);
    grad.addColorStop(0.8, palette.hudAccent);
    grad.addColorStop(1, "rgba(255,255,255,0.0)");

    ctx.strokeStyle = grad;
    ctx.lineWidth = 3.2;
    ctx.shadowColor = palette.hudCyan;
    ctx.shadowBlur = 14;
    const pts = [];
    for (let i = 0; i <= segs; i++) {
      const mirIdx = Math.abs(i - segs / 2);
      const bandVal = audio.bands[Math.floor(mirIdx) % 16] || 0.3;
      const envWin = Math.sin((i / segs) * Math.PI);
      const amp = bandVal * envWin * (44 + 22 * audio.bass);
      pts.push({ x: startX + i * stepX, y: waveY - amp * Math.sin(t * 6.5 + i * 0.35) });
    }
    ctx.beginPath();
    ctx.moveTo(pts[0].x, pts[0].y);
    for (let i = 1; i < pts.length - 1; i++) {
      const midX = (pts[i].x + pts[i + 1].x) * 0.5;
      const midY = (pts[i].y + pts[i + 1].y) * 0.5;
      ctx.quadraticCurveTo(pts[i].x, pts[i].y, midX, midY);
    }
    ctx.lineTo(pts[pts.length - 1].x, pts[pts.length - 1].y);
    ctx.stroke();

    const prog = clamp(t / Math.max(0.1, duration), 0, 1);
    const barY = WIDTH > HEIGHT ? Math.round(HEIGHT * 0.90) : 1592;
    ctx.shadowBlur = 0;
    ctx.fillStyle = "rgba(255,255,255,0.16)";
    ctx.fillRect(startX, barY, waveW, 3);
    ctx.fillStyle = palette.hudAccent;
    ctx.fillRect(startX, barY, waveW * prog, 3);
    ctx.restore();
  }

  // 3. 黄金安全区电影级歌词（留白模式下开场 1.5s 静默空镜呼吸，且采用无框细体电影字幕）
  if (restrained && t < 1.5) return;
  const lyrics = config.lyrics || [];
  let active = null;
  for (let i = 0; i < lyrics.length; i++) {
    if (t >= lyrics[i].start && t <= lyrics[i].end) {
      active = lyrics[i];
      break;
    }
  }
  if (!active) return;

  const localIn = easeOutQuint(clamp((t - active.start) / 0.42, 0, 1));
  const localOut = 1.0 - smoothstep(active.end - 0.38, active.end, t);
  const alpha = localIn * localOut;
  if (alpha <= 0.01) return;

  const mainTxt = active.line1 || "";
  if (!mainTxt) return;

  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";

  if (restrained) {
    // 独立电影无框留白细字字幕（横竖屏自适应安全高度）
    const lyricY = (WIDTH > HEIGHT ? Math.round(HEIGHT * 0.885) : 1520) + (1.0 - localIn) * 14;
    ctx.font = '400 40px "SimSun", "Songti SC", "Microsoft YaHei UI", serif';
    ctx.shadowColor = "rgba(0, 0, 0, 0.92)";
    ctx.shadowBlur = 16;
    ctx.shadowOffsetY = 2;
    ctx.fillStyle = "rgba(248, 250, 252, 0.94)";
    ctx.fillText(mainTxt, WIDTH / 2, lyricY);
  } else {
    const slideY = (1.0 - localIn) * 26;
    const lyricY = (WIDTH > HEIGHT ? Math.round(HEIGHT * 0.84) : 1412) + slideY;
    ctx.font = '700 54px "Microsoft YaHei UI", "PingFang SC", sans-serif';
    const mw = ctx.measureText(mainTxt).width;
    const pillW = Math.min(WIDTH - 140, mw + 76);
    drawRoundedRect(ctx, (WIDTH - pillW) / 2, lyricY - 46, pillW, 128, 22);
    ctx.fillStyle = "rgba(4, 7, 18, 0.62)";
    ctx.fill();
    ctx.strokeStyle = "rgba(255, 255, 255, 0.14)";
    ctx.lineWidth = 1.5;
    ctx.stroke();

    ctx.shadowColor = "rgba(0, 0, 0, 0.85)";
    ctx.shadowBlur = 18;
    ctx.fillStyle = "#f8fafc";
    ctx.fillText(mainTxt, WIDTH / 2, lyricY);

    if (active.line2) {
      ctx.shadowBlur = 10;
      ctx.font = '600 24px "Cascadia Code", "Consolas", monospace';
      ctx.fillStyle = palette.hudGold;
      ctx.fillText(active.line2, WIDTH / 2, lyricY + 50);
    }
  }
  ctx.restore();
}

// ---------------------------------------------------------------------------
// 9. 统一电影级主控制器：window.VibeCinema
// ---------------------------------------------------------------------------
class VibeCinemaController {
  constructor() {
    this.initialized = false;
    this.config = null;
    this.envelope = null;
    this.renderer = null;
    this.composer = null;
    this.scene = null;
    this.camera = null;
    this.bloomPass = null;
    this.postPass = null;
    this.directorPass = null;
    this.directorCfg = Object.assign({}, DEFAULT_DIRECTOR_CFG);
    this.engineImpl = null;
    this.palette = PALETTES.crimson_snow;
    this.lastGhostFrame = -999;

    this.webglCanvas = document.getElementById("webgl-canvas");
    this.compositeCanvas = document.getElementById("composite-canvas");
    this.ctx2d = this.compositeCanvas.getContext("2d", { alpha: false });
    this.ghostCanvas = document.createElement("canvas");
    this.ghostCanvas.width = WIDTH;
    this.ghostCanvas.height = HEIGHT;
    this.ghostCtx = this.ghostCanvas.getContext("2d", { alpha: false });
  }

  init(config, envelope) {
    this.config = Object.assign(
      {
        engine: "chladni_cosmic",
        palette: "crimson_snow",
        aspectRatio: "16:9",
        width: 1920,
        height: 1080,
        fps: 30,
        durationSec: 15.0,
        songTitle: "发如雪",
        artist: "周杰伦",
        heroHeadline: "《发如雪》",
        artistSubtitle: "周杰伦 · 3D CHLADNI VIBE MV",
        posterMode: false,
        artisanRestraint: true,
        showIntro: true,
        seed: 20261210,
        lyrics: [],
        directorConfig: DEFAULT_DIRECTOR_CFG,
      },
      config || {}
    );
    const reqAr = String(this.config.aspectRatio || "16:9").trim().toLowerCase();
    const isPortrait = reqAr === "9:16" || reqAr === "portrait" || (Number(this.config.height) > Number(this.config.width));
    WIDTH = Number(this.config.width) || (isPortrait ? 1080 : 1920);
    HEIGHT = Number(this.config.height) || (isPortrait ? 1920 : 1080);
    this.aspectRatio = WIDTH >= HEIGHT ? "16:9" : "9:16";
    this.webglCanvas.width = WIDTH;
    this.webglCanvas.height = HEIGHT;
    this.webglCanvas.style.width = `${WIDTH}px`;
    this.webglCanvas.style.height = `${HEIGHT}px`;
    this.compositeCanvas.width = WIDTH;
    this.compositeCanvas.height = HEIGHT;
    this.compositeCanvas.style.width = `${WIDTH}px`;
    this.compositeCanvas.style.height = `${HEIGHT}px`;
    this.ghostCanvas.width = WIDTH;
    this.ghostCanvas.height = HEIGHT;

    this.directorCfg = Object.assign({}, DEFAULT_DIRECTOR_CFG, this.config.directorConfig || {});
    this.lastGhostFrame = -999;
    this.envelope = envelope || null;
    this.palette = PALETTES[this.config.palette] || PALETTES.crimson_snow;

    // 清理旧实例
    if (this.renderer) {
      this.renderer.dispose();
    }

    this.renderer = new THREE.WebGLRenderer({
      canvas: this.webglCanvas,
      antialias: true,
      alpha: false,
      powerPreference: "high-performance",
      preserveDrawingBuffer: true,
    });
    this.renderer.setSize(WIDTH, HEIGHT, false);
    this.renderer.setPixelRatio(1);
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.88;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;

    const gl = this.renderer.getContext();
    const glInfo = {
      isWebGL2: this.renderer.capabilities.isWebGL2,
      version: gl.getParameter(gl.VERSION),
      renderer: gl.getParameter(gl.RENDERER),
      engine: this.config.engine,
      palette: this.config.palette,
      directorVersion: "6.4",
      directorStyle: this.directorCfg.directorStyle || "shinkai_makoto",
      artisanRestraint: this.config.artisanRestraint !== false,
      aspectRatio: this.aspectRatio,
      outputResolution: `${WIDTH}x${HEIGHT}`,
    };
    window.__VIBE_WEBGL_INFO__ = glInfo;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(this.palette.bg);

    this.camera = new THREE.PerspectiveCamera(48, WIDTH / HEIGHT, 0.1, 100);
    this.camera.position.set(0, 0, 5.2);

    // 实例化选中的视觉主引擎
    const engName = this.config.engine;
    if (engName === "cyber_fisheye_3d") {
      this.engineImpl = createCyberFisheyeEngine(this.scene, this.camera, this.palette, this.config.seed);
    } else if (engName === "vinyl_tyndall_cinema") {
      this.engineImpl = createVinylTyndallEngine(this.scene, this.camera, this.palette, this.config, this.config.seed);
    } else {
      this.engineImpl = createChladniCosmicEngine(this.scene, this.camera, this.palette, this.config.seed);
    }

    // WebGL2 EffectComposer 后期通道链：RenderPass -> UnrealBloomPass -> EnginePass -> MasterDirectorPass -> OutputPass
    this.composer = new EffectComposer(this.renderer);
    this.composer.setSize(WIDTH, HEIGHT);
    this.composer.addPass(new RenderPass(this.scene, this.camera));

    const bp = this.engineImpl.bloomParams || { strength: 0.9, radius: 0.55, threshold: 0.25 };
    this.bloomPass = new UnrealBloomPass(new THREE.Vector2(WIDTH, HEIGHT), bp.strength, bp.radius, bp.threshold);
    this.composer.addPass(this.bloomPass);

    if (this.engineImpl.usesFisheyePass) {
      this.postPass = new ShaderPass(FisheyeMoireShader);
      this.postPass.uniforms.uAspect.value = WIDTH / Math.max(1, HEIGHT);
    } else {
      this.postPass = new ShaderPass(CinemaGradeShader);
    }
    this.composer.addPass(this.postPass);

    this.directorPass = new ShaderPass(MasterDirectorShader);
    this.composer.addPass(this.directorPass);
    this.composer.addPass(new OutputPass());

    this.initialized = true;
    return glInfo;
  }

  _renderWebGLAt(frameIdx, posterMode) {
    const fps = this.config.fps || 30;
    const t = frameIdx / fps;
    const duration = this.config.durationSec || 15.0;
    const rawAudio = getAudioSample(this.envelope, frameIdx);
    const dc = this.directorCfg || DEFAULT_DIRECTOR_CFG;

    // R4 审美防狂震护栏：存在 slamTimesSec 时，大冲击 kick 仅在指定高潮拍窗口全释放，其余节拍克制在 0.28×
    const slamList = Array.isArray(dc.slamTimesSec) && dc.slamTimesSec.length > 0 ? dc.slamTimesSec : [];
    let inSlamWindow = true;
    if (slamList.length > 0 && !posterMode) {
      inSlamWindow = slamList.some((st) => Math.abs(t - Number(st)) <= 0.38);
    }
    const audio = inSlamWindow
      ? rawAudio
      : Object.assign({}, rawAudio, { kick: rawAudio.kick * 0.28 });

    this.engineImpl.update(t, duration, audio, this.bloomPass, this.postPass, posterMode);

    // 驱动六大电影大师光学后期参数（LUT + 13-tap 甩镜模糊 + 希区柯克心理拉伸 + 宽银幕黑边）
    const du = this.directorPass.uniforms;
    du.uFilmGrade.value = Number(dc.gradeId || 0.0);
    du.uVignetteBoost.value = Number(dc.vignetteBoost || 0.0);
    du.uLetterbox.value = (!posterMode && Number(dc.letterboxScale || 0.0) > 1.02) ? 0.046 : 0.0;
    const whipPulse = (!posterMode && dc.whipPanEnabled && inSlamWindow && audio.kick > 0.45) ? (audio.kick * 0.9) : 0.0;
    du.uWhipPan.value = whipPulse;
    const vertBase = Number(dc.vertigoStrength || 0.0);
    du.uVertigo.value = vertBase > 0.01 ? (vertBase * (posterMode ? 0.35 : (0.5 + 0.5 * Math.sin(t * 1.1)))) : 0.0;

    this.composer.render();
    return { t, duration, audio };
  }

  renderFrame(frameIdx) {
    if (!this.initialized) {
      throw new Error("VibeCinema not initialized");
    }
    const posterMode = Boolean(this.config.posterMode);
    const dc = this.directorCfg || DEFAULT_DIRECTOR_CFG;
    const stepPrintAmt = Number(dc.stepPrint || 0.0);

    // 王家卫确定性抽帧拖影：先渲染 4 帧前的锚点残影
    if (stepPrintAmt > 0.02 && !posterMode && frameIdx >= 4) {
      const ghostIdx = Math.max(0, Math.floor((frameIdx - 4) / 3) * 3);
      if (this.lastGhostFrame !== ghostIdx) {
        this._renderWebGLAt(ghostIdx, false);
        this.ghostCtx.clearRect(0, 0, WIDTH, HEIGHT);
        this.ghostCtx.drawImage(this.webglCanvas, 0, 0, WIDTH, HEIGHT);
        this.lastGhostFrame = ghostIdx;
      }
    }

    // 1. 渲染当前帧 WebGL2 完整大师后期通道
    const { t, duration, audio } = this._renderWebGLAt(frameIdx, posterMode);

    // 2. 合成到最终 1080×1920 零锯齿输出画布（含可选王家卫残影叠合）
    this.ctx2d.clearRect(0, 0, WIDTH, HEIGHT);
    this.ctx2d.drawImage(this.webglCanvas, 0, 0, WIDTH, HEIGHT);
    if (stepPrintAmt > 0.02 && !posterMode && frameIdx >= 4) {
      this.ctx2d.save();
      this.ctx2d.globalAlpha = clamp(stepPrintAmt * 0.40, 0.06, 0.32);
      this.ctx2d.globalCompositeOperation = "screen";
      this.ctx2d.drawImage(this.ghostCanvas, 10, 0, WIDTH, HEIGHT);
      this.ctx2d.restore();
    }

    // 3. 非 Poster 模式叠加文字层；留白模式 (artisanRestraint=true) 剥离终端黑框与荧光工程仪表盘
    if (!posterMode) {
      const restrained = this.config.artisanRestraint !== false;
      if (!restrained && this.config.showIntro !== false) {
        drawClaudeTyperIntro(this.ctx2d, t, this.config, this.palette);
      }
      drawSpotlightTitleReveal(this.ctx2d, t, this.config, this.palette, audio);
      if (!restrained) {
        drawFisheyeHighlightCallout(this.ctx2d, t, audio, this.config);
      }
      drawCinemaHUD(this.ctx2d, t, duration, audio, this.config, this.palette);
    }

    return true;
  }

  captureJpegDataUrl(frameIdx, quality = 0.93) {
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

window.VibeCinema = new VibeCinemaController();
window.__VIBE_MODULE_READY__ = true;
