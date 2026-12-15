# Douyin AI Autopilot

> 面向独立创作者与 AI Agent 的**一体化代码驱动 16:9 像素音乐电影渲染、智能配乐、多维质检、多平台交付与抖音创作者工作台**。

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)
[![WebGL2 / Three.js](https://img.shields.io/badge/Renderer-WebGL2%20%2F%20Three.js-000000.svg)](vendor/webgl_studio/)
[![MCP Ready](https://img.shields.io/badge/MCP-25%20Native%20Tools-10B981.svg)](scripts/mcp_server.py)

---

## 核心能力一览

### 1. 原生 16:9 WebGL2 像素电影引擎与共享无缝转场库
- **离线 WebGL2 多引擎架构（[vendor/webgl_studio/](vendor/webgl_studio/)）**：内置 `hd2d_pixel_story`（HD-2D 像素剧场 + GPU 4×4 Bayer 有序抖动 + 实时 Bloom/色散/电影暗角）、`chladni_cosmic`（3D 克拉尼声波粒子）、`cyber_fisheye_3d`（屏摄鱼眼与摩尔纹）与 `vinyl_tyndall_cinema`（复古黑胶与丁达尔上色揭示）。
- **单曲定制零复用热插拔（[songs/](songs/)）**：通过 `--custom-scene-js` 为每首歌挂载独立剧情与镜头语言，支持 `1920×1080`（逻辑 `640×360`）原生宽屏与 `1080×1920` 竖屏兼容，内含 4 部实战参考脚本（《跳楼机》《中间人》《把回忆拼好给你》《东京不太热》）。
- **共享物理无缝转场与概念分屏库（[cinema_transitions.js](vendor/webgl_studio/cinema_transitions.js)）**：封装 6 种离屏双缓冲无缝转场（`whip_pan` / `train_wipe` / `iris_zoom` / `glitch_slice` / `diagonal_blade` / `dissolve_glow`），以及 **4 大高阶电影视觉装置**——锯齿状拼图昼夜分屏（`drawPuzzleSplit`）、手绘椭圆木镜景深叠化（`drawMirrorDissolve`）、前奏局部小画框→副歌全屏破框（`drawFrameExpand`）与轻透源码浪漫叠影（`drawCodeGhostOverlay`）。
- **触感材质、大表情特写与 Diegetic 歌词引擎（[tactile_surfaces.js](vendor/webgl_studio/tactile_surfaces.js) & [AESTHETIC_PLAYBOOK.md](docs/AESTHETIC_PLAYBOOK.md)）**：内置 16-bit 显式棋盘网点渐变、4 套离线程序化纸纹肌理（牛皮纸 / 蜡笔颗粒 / 点阵手账纸 / 水彩棉纸）、手工白边剪纸投影包装器（`drawPaperCutout`）、4~6fps 手绘煮线微颤、占屏 70% 含泪微笑面部大特写（`drawPortraitCloseup`）、第一人称桌面折纸星 POV 开局（`drawHandsPOV`）与 **4 套画面内嵌 Diegetic 歌词装置**（`stardew_rpg_box` / `torn_paper_cards` / `kinetic_serif_glow` / `cinema_minimal_serif`）。
- **一歌一世界与导演语法（[director_craft.py](scripts/director_craft.py) / [music_structure_analyzer.py](scripts/music_structure_analyzer.py)）**：结合 Foote 自相似矩阵音乐结构分割、6 套电影大师色彩分级与运镜预设、以及 R4 防狂震拍点护栏。

### 2. 全曲防削波音频母带 + 节拍分析 + 单会话多镜审片网格
- **全曲零截断防削波母带（[smart_bgm.py](scripts/smart_bgm.py)）**：支持 DSP 自动定位副歌高潮或 `full_song=True` 整首零截断标准化（`-14 LUFS` + `alimiter` 真峰值保护，杜绝削波告警），一键分析全曲 BPM、4 拍小节秒数与段落能量突变锚点。
- **单次 WebGL2 会话多镜审片网格（[vibe_cinema_studio.py](scripts/vibe_cinema_studio.py)）**：无需开关多次浏览器，一次抓取任意 8~18 个关键时间戳与转场中点并拼成带标头的高清审片接触表，同时可顺带导出纯净封面。

### 3. 全链路质检门禁、真人去 AI 味文案与剪映草稿直写
- **多维自动质检（[quality_audit.py](scripts/quality_audit.py) / [inspect_media.py](scripts/inspect_media.py)）**：一遍扫描音画响度、真音乐谐波门禁（防纯白噪假 BGM）、画面冻帧与黑屏检测（智能区分片尾 ≤2.5s 自然谢幕渐暗与片中异常黑屏），按视频时长自适应体积上限（≤60s 为 `45 MiB`，>60s 自动放宽至最高 `512 MiB`，长片直走 `fast_remux` 零二压损画质）。
- **真人去 AI 味文案引擎（[humanizer_craft.py](scripts/humanizer_craft.py)）**：过滤版本号、工程黑话、营销自夸腔与剧透说明书，支持 5 种独立创作者自然语感起草与 0–100 真人度打分。
- **双封面工坊与多平台解耦（[cover_designer.py](scripts/cover_designer.py) / [multi_platform_export.py](scripts/multi_platform_export.py)）**：自动生成抖音 `4:3` + `3:4`、B 站 `16:9` 与小红书 `3:4` 投稿交付包。
- **剪映多轨草稿直写与字幕防撞轨（[studio_ops.py](scripts/studio_ops.py)）**：自动将歌词时间轴标准化并消除重叠，毫秒级写入剪映原生多轨工程。

### 4. 同源三端：本地桌面工作台 + JSON CLI + 25 工具原生 MCP Server
- **本地桌面检查台（[desktop_app/](desktop_app/)）**：仅绑定 `127.0.0.1`，支持拖拽导入、HTTP 206 流式播放、双封面抓帧压花字、在线改稿审批与实时热同步。
- **原生 MCP Server（[scripts/mcp_server.py](scripts/mcp_server.py)）**：暴露 25 个带 `mtime` 自动热重载的 `dy_*` 工具，支持 NDJSON 与 Content-Length 双协议。
- **真实数据复盘闭环（[analytics_feedback.py](scripts/analytics_feedback.py)）**：按归一化标题与发布分钟去重追踪播放/点赞/收藏/评论/分享/2s 跳出率/完播率，自动区分短视频留存与 16:9 中长视频高互动范式。

---

## 系统架构

```text
                    +-------------------------------------------+
                    |   AI Agent (MCP 25 Tools) / CLI / Web UI  |
                    +---------------------+---------------------+
                                          |
                                          v
                    +-------------------------------------------+
                    |     scripts/studio_ops.py (同源业务内核)    |
                    +----+----------------+----------------+----+
                         |                |                |
        +----------------+      +---------+--------+       +-------------------+
        v                       v                  v                           v
+---------------+    +--------------------+  +------------------+   +---------------------+
| WebGL2 渲染管线 |    | 音频母带 & 节拍分析 |  | 多维质检 & 封面打包 |   | 发布 / 多平台 / 复盘 |
| hd2d / cinema |    | smart_bgm / FFT    |  | quality_audit    |   | douyin_publisher    |
| transitions   |    | loudnorm+alimiter  |  | inspect_media    |   | multi_platform      |
| NVENC -> MP4  |    | analyze_beats      |  | cover_designer   |   | analytics_feedback  |
+---------------+    +--------------------+  +------------------+   +---------------------+
```

---

## 快速开始

### 1. 环境准备
- **Python 3.10+**
- **FFmpeg & FFprobe**（确保在系统 `PATH` 中，或在 `.env` 指定路径；具备 NVIDIA GPU 时自动启用 `h264_nvenc` 硬件编码，否则自动回退 `libx264`）
- **Node.js / npm**（仅用于安装离线 Three.js 前端依赖）
- **Chrome 或 Edge**（供 Playwright 离线 WebGL2 渲染与创作者中心登录）

```bash
# 1. 克隆仓库
git clone https://github.com/wwd177/douyin-ai-autopilot.git
cd douyin-ai-autopilot

# 2. 创建 Python 虚拟环境并安装依赖
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium

# 3. 安装离线 Three.js 依赖（WebGL2 零外网渲染）
cd vendor/webgl_studio
npm install
cd ../..

# 4. 配置本地环境变量（.env 已被 .gitignore 忽略，绝不入库）
cp .env.example .env
# 编辑 .env 填入 DOUYIN_ACCOUNT_NICKNAME=你的昵称 等配置
```

### 2. 常用 CLI 命令

```bash
# 环境体检与状态查看
python scripts/autopilot_cli.py doctor
python scripts/autopilot_cli.py status

# 分析任意音频的 BPM、4 拍小节与段落能量突变锚点
python scripts/autopilot_cli.py analyze-beats --audio path/to/song.wav

# 一键拉取/处理全曲零截断防削波母带（-14 LUFS + alimiter）
python scripts/autopilot_cli.py fetch-full-bgm --query "歌名 歌手" --out-wav output/master.wav

# 单次 WebGL2 会话批量抓取关键分镜审片网格 + 纯净封面
python scripts/autopilot_cli.py preview-grid \
  --output output/preview_grid.png \
  --song-title "东京不太热" \
  --custom-scene-js songs/dong_jing_bu_tai_re/custom_scene.js \
  --timestamps "0.5,8,18,45,90,120,181.5,222" \
  --poster output/poster_clean.png \
  --poster-ts 181.5

# 渲染完整 16:9 像素音乐电影并入队工作台
python scripts/autopilot_cli.py vibe-cinema \
  --song-title "东京不太热" \
  --artist "封茗囧菌" \
  --audio output/master.wav \
  --custom-scene-js songs/dong_jing_bu_tai_re/custom_scene.js \
  --aspect-ratio 16:9

# 启动本地桌面检查工作台（浏览器访问终端输出的 127.0.0.1 URL）
python desktop_app/server.py --port 0

# （可选，Windows）自行编译原生无黑框桌面启动器 DouyinAutopilotInspector.exe
powershell -ExecutionPolicy Bypass -File desktop_app/build_exe.ps1
```

---

## 编写自己的单曲 `custom_scene.js`

任意单曲只需在 `songs/<your_song>/custom_scene.js` 中导出 `renderCustomScene` 函数，即可直接复用共享转场标准库 `/vendor/cinema_transitions.js`：

```javascript
import {
  lerpHex,
  drawGrad,
  px,
  pxCircle,
  renderTimelineWithTransitions,
  applyOpeningHookCamera,
} from "/vendor/cinema_transitions.js";

export const SCENE_META = {
  name: "my_song_16x9",
  aspectRatio: "16:9",
  shotCount: 3,
};

const SCENES = [
  { t0: 0.0, tr: "none" },
  { t0: 8.0, tr: "whip_pan" },       // 支持 whip_pan / train_wipe / iris_zoom / glitch_slice / diagonal_blade / dissolve_glow
  { t0: 16.0, tr: "diagonal_blade" },
];

function drawShot(ctx, shotIdx, t) {
  const skyMid = lerpHex("rgb(30,64,175)", "#7c3aed", shotIdx * 0.4);
  drawGrad(ctx, 0, 310, "#0f172a", skyMid, "#38bdf8", 0, 640);
  pxCircle(ctx, 320, 140, 36, "#fde047");
  px(ctx, 0, 310, 640, 50, "#090d1a");
}

export function renderCustomScene(ctx, t, duration, audio, state, cam, glowAnchors, posterMode) {
  if (t < 3.0) applyOpeningHookCamera(cam, t, "aerial_dive", 3.0);
  renderTimelineWithTransitions(ctx, SCENES, t, (c, idx, tt) => drawShot(c, idx, tt), {
    posterMode,
    transitionSec: 0.65,
  });
}
```

---

## 运行行为测试

```bash
# 运行最新全链路行为验收（WebGL2 转场 + 音频防削波 + 质检 + 剪映 + 复盘 + CLI）
python tests/test_workflow_evolution_v10.py

# 运行 16:9 宽屏与多平台解耦回归测试
python tests/test_widescreen_16x9_v90.py
python tests/test_growth_and_decoupling.py
```

---

## 项目目录

| 路径 | 说明 |
| :--- | :--- |
| `scripts/runtime_env.py` | 跨平台环境变量、`.env` 自动加载与依赖路径动态探测 |
| `scripts/studio_ops.py` | 桌面端、CLI、MCP 共用的同源业务内核 |
| `scripts/vibe_cinema_studio.py` | 离线 Three.js + Playwright WebGL2 逐帧渲染与多镜审片网格 |
| `scripts/smart_bgm.py` | 全曲/高潮 DSP 配乐、`-14 LUFS + alimiter` 防削波与 BPM/段落分析 |
| `scripts/quality_audit.py` | 音画响度、真音乐谐波、冻帧、黑屏与片尾渐暗自动质检官 |
| `scripts/director_craft.py` | 6 大电影大师运镜、调色与 R4 防狂震节拍编排 |
| `scripts/humanizer_craft.py` | 真人去 AI 味文案审计与自然口语起草 |
| `scripts/analytics_feedback.py` | 播放/跳出/完播/互动复盘与中长视频策略闭环 |
| `scripts/multi_platform_export.py` | 16:9 平台无关多平台（B 站 / 抖音 / 小红书）交付打包器 |
| `scripts/douyin_publisher.py` | 独立隔离配置目录（`data/creator_profile/`）的创作者中心辅助发布器 |
| `scripts/mcp_server.py` | 25 工具原生 MCP Server（支持模块热重载） |
| `vendor/webgl_studio/` | HD-2D 像素引擎、3D 多引擎、6 套电影世界、`cinema_transitions.js` 转场分屏库与 `tactile_surfaces.js` 触感材质/特写原语库 |
| `docs/AESTHETIC_PLAYBOOK.md` | 4 大纯代码视觉流派与 6 条画面高级感实战审美圣经 |
| `songs/` | 单曲定制像素微电影示例脚本库 |
| `desktop_app/` | 本地回环桌面检查台（Python HTTP 服务 + 前端 UI + Windows C# 启动器源码） |
| `tests/` | 18 套真实行为回归测试套件 |

---

## 安全与合规声明

1. **隐私隔离**：登录态目录（`data/creator_profile/`）、个人账号配置（`.env`）、本地音频缓存（`data/bgm_cache/`）与运行产物（`runs/`、`projects/`）均已纳入 `.gitignore`，程序绝不读取或解密系统浏览器个人 Cookie。
2. **平台合规**：任何需要登录、短信校验或人机验证（CAPTCHA）的环节，本工具均严格暂停并交由创作者本人在可见浏览器窗口亲自完成，**严禁也不包含**任何绕过反爬、破解验证码或批量刷量功能。
3. **版权合规**：本仓库仅提供开源渲染与自动化代码，不包含任何第三方商业音频、视频或受版权保护素材；请创作者自行确保所用音乐与发布内容符合平台规范与版权要求。

## 致谢与灵感来源

本项目在工程架构、多平台流程、去 AI 味规则与剪辑审美上借鉴了以下开源社区理念：
- [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) / [dreammis/social-auto-upload](https://github.com/dreammis/social-auto-upload)
- [blader/humanizer](https://github.com/blader/humanizer) / [hardikpandya/stop-slop](https://github.com/hardikpandya/stop-slop)

## License

[MIT License](LICENSE) © 2026 wwd177
