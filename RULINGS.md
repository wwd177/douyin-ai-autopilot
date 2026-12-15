# Douyin AI Autopilot 架构裁决台账（RULINGS）

## R-001 — 抖音业务规则下沉为项目级 AGENTS.md + 按需 Skill
- **Date**: 2026-12-07
- **Status**: Active
- **Decision**: 移除全局常驻 `plugins/douyin-autopilot/rules/AGENTS.md`，改由工作区根目录 `AGENTS.md`（进入工作区自动生效）与 `douyin-autopilot` Skill（任意会话按需唤醒）共同承载。
- **Rationale**: 避免无关开发任务每轮白背抖音发布规则，保持通用对话清爽度。
- **Rejected Alternatives**: 永久保留全局常驻 Rule。

## R-002 — 禁止写死绝对工作区路径
- **Date**: 2026-12-07
- **Status**: Active
- **Decision**: `workflow.py` 统一使用 `Path(__file__).resolve().parent` 动态解析项目根目录。
- **Rationale**: 防止目录迁移或切换磁盘后流水线路径断裂。
- **Rejected Alternatives**: 硬编码 `scratch` 绝对路径。

## R-003 — Studio v3.0 持久化 Playwright 零弹窗直发与热歌 DSP 双轨合一架构
- **Date**: 2026-12-09
- **Status**: Active
- **Decision**:
  1. 在项目隔离目录 `data/creator_profile/` 维护专属持久化 Playwright 创作者会话（`scripts/douyin_publisher.py`，复用系统 Chrome/Edge、严禁触碰个人浏览器凭据目录），首次扫码一次永久绑定，取代每次需点 3~6 次 `UPLOAD_NEEDS_PERMISSION` 弹窗的沙箱 webview 上传；
  2. 针对抖音 PC 网页端「添加音乐」仅挂底部音乐卡不修改视频声音的官方限制，确立「本地缓存 / 抖音同源曲库采集 + 纯 `numpy` DSP 副歌高潮裁切母带内嵌（`scripts/smart_bgm.py`） + 线上同名官方音乐卡自动挂载」双轨合一架构；
  3. 在 `scripts/inspect_media.py` 与 `scripts/studio_ops.py` 增设真音乐谐波硬门禁（`BGM_NOISE_ONLY_GATE`），从物理频谱层拦截仅有雨声/白噪底噪的无旋律假 BGM 裸发。
- **Rationale**: 彻底消除人工反复确认上传弹窗、手动剪映拖歌与无 BGM 乌龙，实现最大限度无人监管自动化，同时严守不绕过 CAPTCHA 的安全合规底线。
- **Rejected Alternatives**: 依赖沙箱 webview 逐次确认文件上传；指望抖音 PC 网页端「添加音乐」自动混入原曲音频。

## R-004 — Studio v4.0 全自主闭环无人值守与安全护栏架构
- **Date**: 2026-12-09
- **Status**: Active
- **Decision**:
  1. **桌面可见 Chrome CDP 接管与零 `wait out` 安全验证合规协议**：当点击发布触发抖音本人短信/滑块/扫码安全验证（`SECURITY_VERIFICATION_REQUIRED`）时，绝不轮询死等或触碰验证框，立即断开 CDP 连接保留桌面可见 Chrome 窗口交由用户亲自验证，验证放行后通过 `verify-publish`（自愈 DOM 等待 `_wait_manage_list_ready` + 悬停安全归位）自动核验上线、清理旧私密稿并归档截图；
  2. **成片全维自主质检官（`scripts/quality_audit.py`）**：单遍 FFmpeg 同时扫描黑屏段与冻帧卡死，联动真音乐谐波门禁并生成 5 幕 + 双封面一图流接触表（`qa_contact_sheet.jpg`）与轻量试听音频；
  3. **热歌鼓点提取 × 自动卡拍混剪**：对包括 26s 官方高潮切片在内的所有音频提取 BPM 与 `beat_times`，打通 `fast_edit_cli.py` 实现分镜切点自动吸附鼓点；
  4. **线上作品全闭环管家与防误删双锁**：新增 `list_creator_works`（全量采集公开/私密作品与 8 项运营指标）与 `manage_creator_work`（支持私密转公开 / 安全清理旧私密稿，默认 `allow_delete_public=False` 硬锁严禁误删公开作品，全程记入 `data/audit_log.jsonl`）；
  5. **SHA-256 幂等防重发 + 无人批量队列 + MCP 文件 `mtime` 自动热重载**：`mcp_server.py` 升级至 v4.0.0（22 工具），按文件时间戳自动热重载底层业务模块，杜绝常驻进程缓存旧代码。
- **Rationale**: 把实战中暴露的加载骨架屏假超时、悬停菜单遮挡、无线上闭环管理、缺成片黑屏/冻帧质检、MCP 缓存旧代码及重复发布风险一次根治，使无人化监管动手能力达到闭环最优状态。
- **Rejected Alternatives**: 靠固定 `sleep` 等待页面加载；在脚本内死等验证码；允许无硬锁直接删除线上任意作品。

## R-005 — Studio v5.0 电影级三合一离线 WebGL2 Vibe Cinema 多引擎融合架构
- **Date**: 2026-12-10
- **Status**: Active
- **Decision**:
  1. 彻底淘汰低分辨率 2D `180×320` 像素方块手绘作为默认 Vibe Coding MV 引擎；在 `vendor/webgl_studio/` 安装本地离线 `Three.js 0.170.0`（含 `EffectComposer` / `UnrealBloomPass` / `ShaderPass` / `OutputPass`，零外网 CDN 依赖），实现 `cinema_engine.js` 与 `scripts/vibe_cinema_studio.py`；
  2. 深度融合本机九大视觉/动效 Skill 精髓为三大可路由电影级 WebGL2 引擎：`chladni_cosmic`（52,000 颗 3D 球谐克拉尼驻波粒子 + 3D 星轨频谱 + 摆动聚光灯扫字）、`cyber_fisheye_3d`（3D 赛博光影地形柱阵 + 屏摄鱼眼弯曲扫描线摩尔纹 + 荧光高亮标注块）、`vinyl_tyndall_cinema`（3D 各向异性高光复古黑胶唱盘 + 黑白→丁达尔旋焦全彩揭示 + Shotcraft 缓推运镜），全部统一叠加 `claude-typer` 极客终端打字机开场钩子、迪士尼 12 法则缓动与 30fps 原唱 FFT 物理共振；
  3. 确立 `select_vibe_engine` 情绪自动路由 + 结合 `data/daily_mv_history.json` 隔日防审美疲劳轮换机制，直接通过内存 JPEG 管道喂入 FFmpeg 一步封装 1080×1920 电影级成片与纯净大师封面 `poster_clean.png`，同步升级 `mcp_server.py` 至 v5.0.0（23 工具，新增 `dy_vibe_cinema_mv`）与每日 12:00 定时自动化工作流。
- **Rationale**: 一举将 Vibe Coding MV 的视觉呈现从低像素 2D 简笔画跃升至 IMAX 级 3D 实时着色器与物理后期质感，且 100% 本地离线可确定性逐帧渲染，兼顾高画质、多风格防疲劳与无人值守稳定性。
- **Rejected Alternatives**: 继续沿用 2D `180×320` 像素方块；依赖外部 CDN 导致无网或波动时渲染白屏；仅做单一视觉模板导致连续多日审美疲劳。

## R-006 — Studio v5.1 HD-2D 唯美映画像素小人互动剧场设为默认主视觉引擎
- **Date**: 2026-12-10
- **Status**: Active
- **Decision**:
  1. 依据用户审片反馈（明确偏好「像素小人互动风格」而非抽象 3D 几何粒子，并选定「HD-2D 唯美映画像素风 + 双人精细动作与气泡互动 + 电影级光影氛围 + 去掉黑框终端开场」），新增并默认锁定 `hd2d_pixel_story`（`vendor/webgl_studio/hd2d_pixel_engine.js` & `.html`）；
  2. 采用 `360×640` 逻辑高精像素舞台（面积为旧版 `180×320` 的 4 倍，角色达 26×42 细密像素带眨眼/微红脸颊/飘动发丝/6大互动姿态/头顶弹性气泡）经 WebGL2 `NearestFilter` 锐利送入自定义 HD-2D 光学后期管线（移轴浅景深 + 多光源暖金丁达尔体积光 + 实时波动镜面湖面倒影 + 克制 Bloom + 1080×1920 前景景深花瓣雪粒）；
  3. 内置 `snow_pavilion`（江南雪夜红梅水榭）、`rain_station`（霓虹雨夜复古车站）、`sunset_seaside`（落日橘子海灯塔）三大双人像素互动剧场，每日 12:00 定时自动化统一锁定 `hd2d_pixel_story` 并按曲风在三大剧场间隔日轮换；原 3 套抽象 WebGL2 引擎保留为显式可选引擎；
  4. **v5.2 电影导演级运镜 × 三大特殊转场 × 艺术特效升级**：引入 4 层独立视差摄像机（开场星河俯摇、心动特写推镜、副歌跟拍横移+荷式微倾+重鼓微震、结尾随天灯仰摇升空）、三大物理/光学转场（35° 斜风弯月绯红梅瓣风暴横扫遮罩、东方水墨黑白抽色→360° GPU 径向时空水波折射+丁达尔旋焦燃彩爆发、暖金胶片漏光光幕溶解）以及琵琶流体发光音浪彩带、变形镜头水平拉丝炫光、弯曲垂坠前景虚化梅枝与星瀑像素烟花流星雨。
- **Rationale**: 兼得用户最爱的“像素小人浪漫互动叙事灵魂”与电影级 HD-2D 顶级画质，避免无故事感的纯抽象特效偏离受众喜好。
- **Rejected Alternatives**: 强推抽象 3D 克拉尼粒子球作为默认风格；退回粗糙 `180×320` 无光影老版本。

## R-007 — Studio v6.0 60 秒 8 幕大师级专业剧情 HD-2D 像素微电影标准
- **Date**: 2026-12-10
- **Status**: Active
- **Decision**:
  1. 响应用户「时长太短且缺少大师级专业剧情」的核心反馈，将 `hd2d_pixel_engine.js` 全面升级为 **v6.0 Epic Master Story Edition（`directorVersion: "6.0"`, `actsCount: 8`）**，从原本 36s 甜宠 4 幕短片跃升为 **60 秒完整 8 幕电影级起承转合微电影**（以《发如雪 · 拾年》为代表作：白首焚香观镜序幕 → 十年前红梅初逢抚琵琶 → 烽烟骤起披甲泪别冲突 → 孤亭十载四季轮转青丝染成雪 → 戏腔急奏 4 段双线快切狂奔与万灯齐升 → 古筝骤停 `0.18×` 子弹时间飞雪悬浮 → 狼牙弯月白首相拥 × 水中十年前黑发少年跨时空镜面倒影情感核爆 → 举杯饮尽风雪三色星瀑烟花电影落款）；
  2. 新增核心视觉技术原语：角色实时发色霜白插值 `hairFrost (0→1)`、玄甲绯红披风 `armorMode`、十年褪色旧伞 `umbrellaWeathered`、`embrace`/`toast` 等 9 大剧情姿态、跨时空倒影钩子 `reflectionOverrideDrawer` 以及 8 幕东方细金线电影章节小标；将字幕移至 `y=1636`、液态声波移至 `y=1698` 以彻底避开并完整呈现湖面跨时空倒影奇观；
  3. 同步在 `vibe_cinema_studio.py` 为 `>45s` 长成片自动启用 `crf=22 / maxrate=5.5M / bufsize=11M` 流控（60s 1080×1920 稳落 ~34 MiB 一步直通抖音 `<45 MiB` 硬门禁零二次压损），并将每日 12:00 定时自动化升级为优先拉取 50~60s 完整原唱匹配 8 幕微电影标准。
- **Rationale**: 彻底拉开与普通“单镜头无剧情音乐卡点视频”的代差，用具备电影叙事张力、信物回收（红梅旧伞/发如雪）与视觉奇观（跨时空倒影）的 60 秒大师剧情微电影最大化完播率与情绪共鸣。
- **Rejected Alternatives**: 继续把 60 秒完整原唱人为砍短至 24~36 秒；维持缺乏戏剧冲突与时间跨度的单调重复互动镜头。

## R-008 — Studio v6.1 大师级导演运镜、光学转场与非线性剪辑 Skill 全栈接入
- **Date**: 2026-12-10
- **Status**: Active
- **Decision**:
  1. 新建全局可发现大师技能 `~/.gemini/config/skills/cinematic-director-craft/`（含 `SKILL.md`、`references/master-directors.md`、`references/camera-and-transitions.md`），系统融合 Walter Murch 电影剪辑六法则、`video-shotcraft` 判例审美铁律（R1/R2/R4/Q3/Q11）与三频段卡拍、`disney-animation-rule-skill` 12 法则非对称运动学、`perspective-illusion` 希区柯克变焦、`colorize` 丁达尔旋焦与开源导演剪辑技能最佳实践；
  2. 打造纯离线可执行内核 `scripts/director_craft.py`：内置 6 大电影大师导演预设（新海诚 / 王家卫 / 诺兰 IMAX / 希区柯克 / 黑泽明 / 韦斯·安德森）情绪路由与隔日轮换、三频段（Kick/Snare/HiHat）最小二乘节拍网格拟合、**R4 整画面大冲击 ≤3 处硬护栏**、Walter Murch 逐镜头分镜编排与量化审美自检官；
  3. 代码级深度赋能双生产引擎：`fast_edit_cli.py` 淘汰线性匀速缩放，升级 12 种余弦/加速非线性电影运镜 + 14 种逐切点异构 `xfade` 转场 + 6 套广播级电影调色 LUT + 王家卫 `tblend` 抽帧拖影 + 2.39:1 宽银幕黑边 + `sidechaincompress` 广播级人声闪避；`hd2d_pixel_engine.js` 升级至 `directorVersion: "6.1"`，新增 WebGL2 水平甩镜模糊 `uWhipPan`、希区柯克边缘透视拉伸 `uVertigo`、6 大电影大师 LUT `uFilmGrade`、确定性王家卫抽帧残影及 R4 防狂震窗口锁；
  4. 全栈贯通至 `studio_ops.py`、`autopilot_cli.py`（新增 `director-plan` 与 `--director-style`）、`mcp_server.py`（升级 24 热重载原生工具，新增 `dy_director_plan`）及每日 12:00 定时自动化 `sidecar.json`。
- **Rationale**: 不流于空洞的提示词口号，而是将电影大师级运镜、转场、色彩、节奏与防狂震护栏全部编译进真实代码管线，使全自动 MV 与实拍混剪双引擎均达到电影级剪辑工业水准。
- **Rejected Alternatives**: 仅新增纯文本 Prompt 而不升级底层 FFmpeg/WebGL2 渲染与剪辑代码；放任全片单调线性 `zoompan` 和逐拍全画面乱抖。

## R-009 — Studio v6.2 真人创作者去 AI 味门禁与电影留白美学（借鉴 GitHub 多源开源方案）
- **Date**: 2026-12-10
- **Status**: Active
- **Decision**:
  1. 深刻复盘公开发布作品暴露的“机器感”（文案泄露 `v6.1`/`BPM`/`13-tap`/`R4`、自夸“大师导演版”、提前剧透倒影彩蛋；视频底部粘 KTV 声波条、每幕 PPT 报幕、黑框 UI 胶囊字幕缺乏留白），系统调研并融合 GitHub 开源项目 `blader/humanizer`、`hardikpandya/stop-slop`、`meikis/remove-ai-flavor-writing-skill`、`evoworkAI/xiaoci-skill`、`MrGeDiao/shuorenhua` 及 `smixs/visual-skills`（负空间与静默帧法则），建立全局技能 `~/.gemini/config/skills/human-creator-craft/` 与可执行内核 `scripts/humanizer_craft.py`；
  2. 在 `studio_ops.py`、`autopilot_cli.py`（新增 `humanize-copy`）、`mcp_server.py`（升级 25 工具新增 `dy_humanize_copy`）与每日 12:00 自动化 `sidecar.json` 中内置中文去 AI 味密度审计门禁（`human_copy_score >= 85`），彻底替换机器人默认文案与版本号贴纸封面（默认首选纯净无字电影原画 `cover_style: "none"`）；
  3. 在 `hd2d_pixel_engine.js`（升级至 `directorVersion: "6.2"`）默认开启 `artisanRestraint: true`（真人独立作者留白模式）：彻底移除底部 KTV 声波条、移除中间 6 幕 PPT 章节报幕、将黑框 UI 歌词胶囊升级为无框电影细字微投影字幕、增加开场 1.5s 静雪空镜与关键彩蛋揭示瞬间主动停字留白、加入两处暗场呼吸停顿（Breath Cut）并稀疏化头顶气泡。
- **Rationale**: 真正高完播、有观众缘的独立动画/Vibe Coding 作品胜在“人情味、克制与画面留白”，而不是像软件发版公告一样堆砌技术名词与满屏 UI 挂件；严守平台合规底线，绝不引入灰色反爬绕过手段，专注于作品内容与表达层面的真人质感跃升。
- **Rejected Alternatives**: 引入违规反检测浏览器补丁；继续在抖音文案里暴露工程参数、版本号与剧透说明书；继续在湖面倒影下方常驻跳动声波条。

## R-010 — Studio v6.3 全链路性能优化、GPU 硬件加速与零重编码直通架构
- **Date**: 2026-12-10
- **Status**: Active
- **Decision**:
  1. **统一 GPU 硬件编码探活与智能兜底（`scripts/inspect_media.py`）**：新增进程内缓存探活函数 `detect_best_h264_encoder()`（通过真实 0.1s 编码测试按 `h264_nvenc` → `h264_qsv` → `h264_amf` → `libx264` 优先级自动选优，本机实测命中 `h264_nvenc` 并识别 `h264_amf`），同步接入 `vibe_cinema_studio.py`、`prepare_publish_package.py`、`fast_edit_cli.py` 与 `studio_ops.py` 体检汇报；其中 `prepare_publish_package.py` 在 `strict_cbr_cap=True`（极严小体积上限或二压兜底）时自动切换高压缩比 `libx264`，兼得 GPU 极速与极限体积 100% 达标；
  2. **媒体探测单遍 `-vn` PCM 向量化 + 文件指纹缓存**：彻底根治 `inspect_video()` 遗漏 `-vn` 导致每次探测软解整条 1080p 视频及二次重解码音频的性能黑洞，改为单遍 `-vn` 16kHz PCM 一次性算出 `mean_volume_db`、`max_volume_db`、`has_valid_audio` 与谐波 `tonal_score`/`is_noise_only`，叠加基于 `(abs_path, mtime_ns, size, thresholds)` 的线程安全深拷贝缓存 `_INSPECT_CACHE`（60s 成片冷测 `1.845s → 0.235s` 提速 **7.9×**，热测 `0.59ms` 提速 **3,100×+**）；
  3. **消除 `yuvj420p` 误重编码实现零代损 `fast_remux`**：渲染端 `vibe_cinema_studio.py` 强制 `-vf scale=in_range=full:out_range=tv,format=yuv420p -color_range tv` 产出标准 tv-range `yuv420p`，入包端 `prepare_publish_package.py` 的 `can_fast_copy` 同时放行合法 `yuv420p` 与 `yuvj420p`，60s 40.7 MiB 成片入包耗时由 ~25s 骤降至 **`0.42s`**（提速 **~59×**，零二次压损）；
  4. **WebGL2 / HD-2D 渲染流水线并发化与软件模糊清零**：在 `hd2d_pixel_engine.js` 将每帧 207 万像素软件高斯模糊的前景梅枝预渲染至 `360×380` 离屏缓存 `_getFgBranchCache()`、缓存水波渐变并采用 3px 步进；在 `hd2d_pixel_engine.js` 与 `cinema_engine.js` 新增 `captureJpegBatch` 6 帧微批 IPC；`vibe_cinema_studio.py` 引入有界异步队列写线程（`queue.Queue(maxsize=32)` + `cancel_evt`）与 `h264_nvenc`（`-b:v 0 -rc vbr -cq`）实现渲染与 GPU 编码流水线并发（4s/120 帧总耗时 `8.735s → 7.006s`，推流吞吐达 `20.1 fps`）；
  5. **DSP 向量化、混剪单遍合流并发、质检全并发与队列缓存**：`extract_30fps_audio_envelope`（`0.391s → 0.185s`）与 `analyze_director_beat_plan`（`0.243s → 0.182s`）改为 NumPy 批量矩阵 `np.fft.rfft(..., axis=1)`；`fast_edit_cli.py` 升级多核线程池并发渲染各分镜 + 自适应 `1.25×~1.35×` 运镜缓冲 + **单遍合流 `xfade` / 调色 / 拖影 / 黑边 / ASS 字幕** + GPU 硬件编码（消灭 2 遍全片重编码）；`quality_audit.py` 复用单遍谐波结果 + `360p` 降采黑屏冻帧扫描 + 8 线程同池并发执行黑屏冻帧/5 幕抽帧/双封面体检/试听音频导出（60s 质检 `5.972s → 2.990s` 提速 **2.0×**）；`studio_ops.py` 增加 `_RUN_ENTRY_CACHE` 文件指纹缓存（10 次 `list_runs` `3.558s → 0.044s` 提速 **80.7×**）；`douyin_publisher.py` 发布后增加最多 2 次 3.2s 温和刷新复查，减少二次拉起浏览器成本。
- **Rationale**: 在不牺牲一分画质、留白美学与安全合规门禁的前提下，系统性清除此前多轮实战中暴露的软件全解、重复重编码、逐帧高斯模糊与串行等待瓶颈，全面释放本机 16 核 CPU + NVIDIA NVENC GPU 算力。
- **Rejected Alternatives**: 降低输出分辨率至 720p 换速度；跳过音频谐波或黑屏质检；在极限低码率压缩中强用 NVENC 导致超体积上限。

## R-011 — Studio v6.4 全模块大师级 Skill 100% 大一统贯通架构
- **Date**: 2026-12-10
- **Status**: Active
- **Decision**:
  1. **3D 抽象三引擎补齐大师导演与留白模式（`vendor/webgl_studio/cinema_engine.js`）**：新增与 `hd2d_pixel_engine.js` 同源的 `MasterDirectorShader` 后期通道（6 大电影大师 LUT + 13-tap 甩镜模糊 + 希区柯克心理拉伸 + 2.39:1 宽银幕黑边）、R4 最强冲击拍点窗口锁、王家卫确定性抽帧拖影，并默认开启 `artisanRestraint=true` 剥离终端黑框、顶栏软件徽章、荧光工程仪表盘与底部 KTV 声波条，升级无框留白电影字幕与宋体扫光片名；
  2. **混剪留白与质检双审（`scripts/fast_edit_cli.py`、`scripts/quality_audit.py`、`scripts/studio_ops.py`）**：`fast_edit_cli` 新增 `minimal` 无框留白电影字幕风格与首幕 0.8s 呼吸空镜；`studio_ops.run_fast_edit_and_import` 默认启用 `director_style="auto"` 与真人起草；`quality_audit.audit_video_package` 同步执行物理体检 + `humanizer_craft` 真人度审计（检出 `ROBOTIC_COPY_DETECTED`）+ `director_craft` 剪辑审美审计（检出 `DIRECTOR_AESTHETIC_WARN`）；
  3. **桌面工作台前后端原生接入（`desktop_app/server.py`、`app.js`、`index.html`）**：新增 `POST /api/runs/humanize-copy`、`POST /api/humanize-copy`、`POST /api/director-plan` 接口，升级 `/api/vibe-cinema` 透传 `director_style` 与 `artisan_restraint`（默认纯净封面 `none`）；前端展示导演流派徽章、真人度评分卡片、一键去 AI 味重写按钮及指令生成器导演/留白控件；强化 `humanizer_craft.sanitize_cover_text` 彻底剥离脏标题与封面工程黑话；
  4. **通用编排器与临发布最后一道硬守门（`workflow.py`、`scripts/douyin_publisher.py`）**：`workflow.py` 支持 `director_style`/`artisan_restraint` 参数并在 `sanitize_plan` 自动洗白 `ROBOTIC` 脏文案；`douyin_publisher.publish_run_unattended` 在拉起浏览器前增设 `ROBOTIC_COPY_BLOCKED` 零开销硬拦截守门，杜绝脏文案绕过外泄。
- **Rationale**: 彻底消除此前仅主渲染链路融合大师级 Skill、而 3D 副引擎/质检/混剪/桌面台/编排器/发布器存在断点的架构割裂，使任意入口创作、审片与发布均享有统一的大师电影美学与真人留白防线。
- **Rejected Alternatives**: 仅在 HD-2D 单一引擎维持大师级能力而放任其他模块沿用模板 UI 与机器人默认文案。

## R-012 — Studio v6.5 多模块深度猎虫与跨模块边界加固架构
- **Date**: 2026-12-10
- **Status**: Active
- **Decision**:
  1. **根治短音源 × 长微电影 `[Errno 32] Broken pipe` 崩溃（`scripts/vibe_cinema_studio.py`）**：当输入音频短于目标时长（如 26s 官方高潮切片配 60s 八幕微电影）时，自动无缝循环扩展 30fps 频谱包络至 `total_frames`，FFmpeg 音频输入启用 `-stream_loop -1` + 片尾自适应 `afade=out` 并移除截断视频流的 `-shortest`，彻底杜绝管道提前关闭崩溃与后半程剧情丢失；
  2. **根治奇数分辨率 `libx264` 压制崩溃（`scripts/prepare_publish_package.py`、`scripts/fast_edit_cli.py`）**：压制链统一施加 `scale=trunc(iw/2)*2:trunc(ih/2)*2` 偶数对齐，混剪入口强制宽高向下取偶，兼容任意手机截屏/剪裁源片；
  3. **根治短音源母带裁切截断与丢 BPM（`scripts/smart_bgm.py`）**：`find_best_chorus_window` 与 `cut_and_master_bgm` 在短音源请求长目标时长时自动切换 `looped_track`、平铺真实鼓点时间戳并通过 `-stream_loop -1` 完整输出目标时长 `-14 LUFS` 渐弱母带；
  4. **统一跨模块大师导演 ID 与 MCP/CLI/BOM/缓存契约**：新增 `director_craft.normalize_director_style()` 统一新海诚正统 ID `shinkai_makoto` 并兼容 `shinkai_poetic` 等简写别名，修复前端 `index.html`、`cinema_engine.js`、`autopilot_cli.py`、`workflow.py` 跨模块分裂；修复 `mcp_server.py` `dy_vibe_cinema_mv` 封面花字枚举错配及 `dy_fast_create_video` 空串覆盖大师默认路由与 `minimal` 留白字幕；全仓外部 JSON 读取统一升级 `encoding="utf-8-sig"` 兼容 Windows PowerShell 5.1 BOM；`autopilot_cli.py` 新增 `vibe-cinema-mv` 别名；桌面端删除批次同步调用 `studio_ops.evict_run_cache` 驱逐内存缓存。
- **Rationale**: 通过主动拉网契约扫描与极限边界探针，将日常无人值守运行中最易在午间定时任务或异构素材导入时爆发的跨模块隐患一次性清零。
- **Rejected Alternatives**: 要求输入音源必须长于微电影时长；拒绝奇数宽高视频导入。

## R-013 — Studio v7.0「一歌一世界」反流水线定制导演架构
- **Date**: 2026-12-12
- **Status**: Active
- **Decision**:
  1. **单曲创意圣经引擎（`scripts/song_director_bible.py`）**：彻底告别「无论什么歌都套用水平地平线双人 + 湖面倒影 + 固定 8 幕《发如雪》烟花重逢」单一模具。根据歌名、歌手、完整歌词意象、情绪提示与真实音频能量段落（`director_craft.analyze_director_beat_plan`），自动路由至 6 大空间透视骨架完全不同的像素电影世界（`subway_empty_seat` 深夜地铁车厢空座位 / `seaside_highway_ride` 海岸公路破晓骑行 / `classroom_summer_window` 午后课桌斜阳窗景 / `rooftop_city_dawn` 深夜天台城市灯海 / `midnight_convenience_rain` 零点便利店雨巷与避雨橘猫 / `snow_pavilion` 仅用于古风武侠）+ 5 大情感结局弧（错身退场 / 破风逐光 / 青春切片 / 深夜独行 / 宿命轮回），并叠加四维反重复护栏防止连续撞景、撞结局、撞导演色调；
  2. **五大全新独立空间像素剧场与单曲 JS 热插拔（`vendor/webgl_studio/bespoke_worlds.js`、`hd2d_pixel_engine.js`）**：手工雕琢 5 套迥异透视构图、专属道具与角色动态演绎的 360×640 高精像素世界，新增专属呼吸运镜器 `evaluateBespokeCamera` 替代硬编码闪电/红梅花瓣风暴，剥离现代场景中违和的左上角红梅垂枝与终幕写死「拾 年」落款；柔化 `HD2DCinemaFXShader` 非太阳/满月光源的放射状星芒消除光斑生硬感；开放 `window.VibeCinema.loadCustomScene('/custom_scene.js')` 单曲 ES Module 热插拔接口实现任意特化曲目的零复用定制渲染；保留 `directorVersion: "6.2"` 历史契约并新增 `worldEngineVersion: "7.0"` 确保老测试零破坏；
  3. **全栈贯通与每日 12:00 无人自动化升级**：`vibe_cinema_studio.py`、6 世界专属口语文案库 `humanizer_craft.py`、`studio_ops.py`、`autopilot_cli.py`（新增 `song-bible` 子命令与 `--world`/`--narrative-arc`/`--custom-scene-js`）、`mcp_server.py`（热重载加入 `song_director_bible`、扩展 `dy_vibe_cinema_mv` / `dy_director_plan` / `dy_humanize_copy` 保持 25 工具契约）、桌面工作台前后端（`/api/song-bible` + 审片世界观与结局弧徽章 + 指令生成器世界观选择）及 `daily-douyin-trending-mv/sidecar.json` 全部打通。
- **Rationale**: 根治不同音乐产出高度雷同的“换色换皮”流水线感，经真机渲染 5 大新世界实图二次目视精修与数学像素校验（5 世界最小像素平均绝对差 `min_MAD=58.95`），确保每一首不同音乐在构图透视、道具细节、情绪结局与口语文案上均为独立作品。
- **Rejected Alternatives**: 仅靠替换 3 套湖面旧场景的调色板或随机滤镜充当差异化。

## R-014 — Studio v8.0 借鉴 GitHub 标杆的多景别总谱、真结构分割、微距特写、Bayer 独立游戏着色与单曲作品集架构
- **Date**: 2026-12-12
- **Status**: Active
- **Decision**:
  1. **真实音乐功能结构分割与歌词节奏对齐（`scripts/music_structure_analyzer.py`）**：借鉴 `mir-aidj/all-in-one`、`urinieto/msaf` 与 `damdavid/music-video-maker`，离线提取 24 维对数梅尔频谱 + 12 维音高色度 + 人声带能量，构建帧间余弦自相似矩阵并卷积 Foote 棋盘核（Checkerboard Novelty Kernel），精准切割 `intro / verse / pre_chorus / chorus / bridge / outro` 功能段落并吸附强拍（实测 9~15s 副歌定位误差仅 0.001s）；支持 LRC 解析与纯文本按人声活动区自动对齐；
  2. **音乐先导多景别总谱、Character Bank 与单曲作品集（`scripts/director_score_engine.py`）**：借鉴 `multimodal-art-projection/AutoMV`、`huangserva/musical-mv-storyboard`、`tjsdyy/MusVideoPrompt` 与 `plasmo310/remotion-mv-studio`，以真实音乐段落为主时间轴编排 5~6 个严格交替不连撞的电影景别（建立远景 → 叙事中景 → 歌词意象微距特写1 → 副歌高潮全景 → 情绪回声特写2 → 尾声留白），强制通过 `validate_director_score()` 合同门禁校验，锁定主角服装/围巾 `Character Bank` 跨镜一致性，并自动归档至 `songs/<slug>/` 单曲作品集插件目录；
  3. **八套歌词微距意象特写与 GPU 4×4 Bayer 有序像素抖动（`vendor/webgl_studio/cinematic_shots.js`、`hd2d_pixel_engine.js`、`bespoke_worlds.js`）**：借鉴 `Borealiscodes` 与 `damdavid/music-video-maker`，手工雕琢 8 套联动 `Character Bank` 主题色的微距特写镜头（遗落地铁票、雨滴车窗、旋转磁带旧信、暖光琴弦、夜空摩天轮、天台热咖啡、雨伞水洼、云海纸飞机），实现单曲内自动景别切镜与呼吸暗场/胶片漏光过渡；在 WebGL2 后处理 Shader 加入 `uBayerStrength` 4×4 Bayer 有序像素抖动，赋予色阶《八方旅人/蔚蓝》独立游戏手工颗粒质感；
  4. **全栈与每日自动化贯通**：全链路打通 `song_director_bible.py`、`vibe_cinema_studio.py`、`studio_ops.py`、`autopilot_cli.py`（新增 `analyze-structure` / `director-score` / `songs-list`）、`mcp_server.py`（保持 25 工具热重载契约）、桌面工作台（`/api/songs`、`/api/director-score` 与多景别徽章）及每日 12:00 定时任务 `sidecar.json`。
- **Rationale**: 彻底突破“单曲 60 秒单机位远景”的视觉天花板，让每一首不同曲风的作品在结构切点、景别变化、专属微距意象、角色服装一致性和像素色彩质感上都具备独立手工动画电影水准。
- **Rejected Alternatives**: 继续依赖固定时间比例切幕与单机位推拉；引入数 GB 级重型外部模型阻断本机秒级离线渲染。

## R-015 — 全程像素小人连续故事交互原则与抗 Bloom 过曝像素规范
- **Date**: 2026-12-12
- **Status**: Active
- **Decision**:
  1. **像素小人连续剧情高于静物特写切换**：用户明确指出无角色纯静物微距特写切图观感像“PPT 演示”，确立「每一幕必须以活生生的高精像素小人动作戏、表情气泡与情感互动为核心」的创作铁律：优先为单曲在 `songs/<slug>/custom_scene.js` 编写 5~6 幕专属零复用像素小人连续剧情微电影，通过 `--custom-scene-js` 热插拔渲染；
  2. **消灭通用世界静物死角（`bespoke_worlds.js`）**：为 5 大内置通用世界中唯一缺少角色的 `classroom_summer_window` 补入靠窗并肩共享耳机与抬头目送纸飞机的双人校园像素小人互动，实现全仓库所有通用世界 100% 均有活角色叙事；
  3. **抗 Bloom 泛白过曝像素色盘标准**：在 WebGL2 `UnrealBloomPass` 管线下，所有非发光主体（人物皮肤、衬衫、情绪气泡、窗框）亮度严格控制在 ≤ 0.80（如温润肤色 `#dfb498`、低饱和衬衫 `#c5ced9`、米杏气泡 `#dcd2c2`），并显式压制冷色雨夜镜头中全局 `cam.lightLeak / cam.tyndallBurst`，仅让真正发光体（落日、路灯芯、回忆折花、指尖心光、烟花）触发柔和辉光，彻底杜绝角色“灯泡泛白”失真。
- **Rationale**: 兼顾「一歌一世界反流水线」与「沉浸式像素动画故事交互」，既不千篇一律，也绝不退化成无角色静物幻灯片。
- **Rejected Alternatives**: 继续在单曲主视觉中以无角色静物微距特写（空桌/旋转磁带/静态雨窗）主导切镜。

## R-016 — 特色电影分镜变化与高密连续肢体表演标准（反横版平视皮影戏）
- **Date**: 2026-12-12
- **Status**: Active
- **Decision**:
  1. **严禁全片锁定单一平视全景机位**：单曲 60 秒定制像素微电影必须编排 ≥ 8 个高辨识度电影特色分镜，交替组合「2.35:1 宽银幕近景大特写开合」「俯冲航拍追焦（POV/倾角）」「三格斜切动态漫画快剪」「超近眼部/手部特写」「3D 纵深记忆漩涡」「荷式倾角凌空跃起与冲击波」「双时空手绘破屏融镜」「鹤拍缓缓拉远收束」，前 3 秒必须用强动作大特写锁住观众注意力；
  2. **高密度迪士尼物理动作戏**：角色严禁仅做僵硬水平平移，每 2~3 秒必须有清晰可读的肢体事件（预备蓄力后仰、冲刺前倾急刹、弹性形变、弹伞溅水花、单车骑行、雨伞翻飞、单膝跪地、踏浮空阶梯飞跃、屈肘递物、手绘心形、闭眼深情相拥），且手臂长度必须采用自然屈肘与臂长钳制严防穿模。
- **Rationale**: 彻底解决“动作太少、机位平淡像横版皮影戏”的观感痛点，让作品真正具备抖音爆款独立像素动画的停留率与传播记忆点。
- **Rejected Alternatives**: 仅拉长单幕时长至 10 秒以上让小人在画面底部一条直线慢速平移。

## R-017 — 全链路默认画幅正式升级 16:9 电影横屏（1920×1080 / 像素画布 640×360）
- **Date**: 2026-12-12
- **Status**: Active
- **Decision**:
  1. **全局默认 16:9 横屏电影规格**：全链路渲染引擎（`hd2d_pixel_engine.js`、`cinema_engine.js`、`vibe_cinema_studio.py`、`fast_edit_cli.py`、`render_html_canvas_video.ps1`）、业务编排层（`studio_ops.py`、`autopilot_cli.py`、`mcp_server.py`、`desktop_app/server.py`）与每日 12:00 无人自动化任务 `sidecar.json` 统一默认切换为 **`16:9`（`1920×1080`，HD-2D 像素画布 `640×360`，3× 零锯齿整数缩放）**，同时完整保留 `--aspect-ratio 9:16`（`1080×1920` / `360×640`）按需回切能力；
  2. **无畸变真宽屏适配与正圆 Shader 比例**：为 `HD2DCinemaFXShader` 与 `FisheyeMoireShader` 引入动态 `uAspect = OUT_W / OUT_H` 消除横屏椭圆畸变；为内置 5 大世界（`bespoke_worlds.js`）、8 套微距特写（`cinematic_shots.js`）及 3 套经典剧场建立等比 `0.75×` 居中摄影机 + 三向自动宽屏无缝延展（绝不出现黑边或廉价模糊边）；所有新编写的单曲 `custom_scene.js` 均按 `640×360` 原生构图并声明 `SCENE_META.aspectRatio = "16:9"`；
  3. **横屏 3+2 影院质检接触表与自适应字幕**：`quality_audit.py` 自动识别横屏视频切换为 3+2 排布的 480×270 原生 16:9 无黑边审片接触表；前景片名与院线字幕自动切换横屏黄金安全区高度（`y = 0.21*H` / `0.895*H`）。
- **Rationale**: 严格落实用户「以后都做成 16:9 的」长期创作定位，宽银幕电影画幅更适合展现多人物动线、大景深空间透视与斜切漫画特色分镜。
- **Rejected Alternatives**: 仅将竖屏视频加左右模糊黑柱硬凑 16:9；仅在个别脚本覆盖宽高而不升级渲染核与质检接触表。

## R-018 — 停止版本号自嗨、建立真实播放数据闭环与多平台 16:9 解耦交付
- **Date**: 2026-12-12
- **Status**: Active
- **Decision**:
  1. **工程纪律与语义化 Git 提交**：停止无意义的版本号膨胀（不再编造 v10+ 标签），按职责拆分干净的语义化 Git commits，确保 `.gitignore` 严格隔离 `runs/`、`projects/`、`data/creator_profile/`、`data/bgm_cache/`、`data/works_metrics_history.json` 与 `songs/song_*/` 等运行态文件；
  2. **真实播放数据复盘闭环（`scripts/analytics_feedback.py`）**：每次调用 `get_creator_works_radar()` / `autopilot_cli.py metrics-sync` 自动将真实 `play / like / bounce_2s_rate / finish_rate` 幂等写入 `data/works_metrics_history.json` 时间序列台账，并通过 `analyze_works_feedback()` 输出可执行实验策略 `next_experiment`（2s 跳出率 > 45% 强制 0s 进高潮钩子；完播率 < 15% 启动 25s 高密高潮切片 A/B 实验；不再开环盲发）；
  3. **多平台 16:9 解耦交付包（`scripts/multi_platform_export.py`）**：将 16:9 内容创作核与抖音网页 DOM 发布器分层解耦，新增 `autopilot_cli.py export-platforms` 与 `/api/export-platforms`，一键零拷贝（硬链接）产出 B 站（1920×1080 16:9 封面 + 分区与 10 标签 + 投稿清单）、抖音、小红书三平台标准交付包及 SHA-256 资产清单，避免单押抖音网页端单一推荐池。
- **Rationale**: 直面“只有 1 个 Git commit、狂升版本号自嗨、忽略 60.49% 2s 跳出率 / 0% 完播率真实数据、过度依赖抖音单平台”的四大工程短板，将项目从玩具级单向脚本升级为数据驱动、可回滚、跨平台的多媒体创作工程。
- **Rejected Alternatives**: 继续堆叠内部渲染版本号而不接真实线上反馈；仅在抖音单平台做竖屏死绑定。
