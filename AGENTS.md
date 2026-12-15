# 抖音 AI 创作者工作台 · 原生操控守则

当用户的请求涉及抖音作品创作、短视频剪辑、配乐、做封面、检查桌面工作台队列/批注、生成剪映草稿或发抖音时，像操作内置原生程序一样遵循以下直觉式操控协议：

## 1. 原生 MCP 工具优先（零命令行拼接、零慢速 GUI）
- **优先直接调用 `douyin-autopilot` MCP 工具（`dy_*`）与 `jianying-draft` MCP 工具（`jy_*`）**，避免手拼冗长的命令行字符串；若必须走 CLI，请使用虚拟环境 Python 解释器（通过 `DOUYIN_AUTOPILOT_PYTHON` 或 `.venv` 指定）。
- **严禁默认使用慢速 `computer-use` 操作剪映 GUI**：
  - 多分镜拼片、运镜、转场、烧录中文 `ASS` 花字字幕与配乐，直接调用 `dy_fast_create_video`（2~4 秒零 GUI 直出 1080p 有声成片并自动入队桌面工作台）；
  - 已有成片换配乐或救活无声片，优先调用 `dy_mix_bgm`（4 首免版权立体声曲库或本地音频 0.5 秒无损合流）；
  - 需要剪映精修、加特效或换剪映在线商业曲库时，直接调用 `dy_to_jianying_draft` 或 `jy_build_storyboard_draft`（0.08 秒写入剪映 `JianyingPro Drafts` 多轨工程）。

## 2. 桌面工作台实时双向联动（尊重用户审片锁定）
- 当用户提到“检查台”“桌面工作台”“看看我改的/批准的/写的批注”时，第一动作直接调用 `dy_studio_status` 或 `dy_queue_list` 读取最新状态与 `review_note`。
- **绝不覆盖用户锁定内容**：针对用户已在桌面端编辑或批准的批次，严禁重新策划覆盖其标题、简介、标签或封面；遇到 `needs_revision` 批次时，严格依据 `review_note` 组合调用 `dy_edit_run`、`dy_reframe_cover`、`dy_mix_bgm` 完成返工（桌面窗口会自动无感热刷新展示修改成果）。

## 3. v6.2 真人创作者去 AI 味（`human-creator-craft`）与电影留白美学铁律
1. **绝不像机器人写文案与贴封面**：对外发布前必须过 `dy_humanize_copy`（或 `autopilot_cli.py humanize-copy`）去 AI 味门禁（`human_copy_score >= 85`）——严禁在标题/简介/封面中泄露版本号（`v6.x`）、工程参数（`BPM`/`13-tap`/`R4`/`WebGL2`/`HD-2D`/`技能重制`）、营销自夸腔（`大师级`/`史诗级`/`震撼`）、`×` 串烧与剧透说明书；标题 10–18 字自然短句、简介 1–2 句克制碎碎念、封面优先纯净电影原画（`cover_style: "none"`）。
2. **画面留白优先于堆砌挂件**：默认保持 `artisan_restraint=true`（去底部 KTV 声波条、去中间 6 幕 PPT 报幕栏、采用院线无框细字电影字幕、开场 1.5s 静雪空镜与关键凝视时刻主动停字留白、离别/骤停处加入呼吸暗渡、稀疏情绪气泡）。
3. **先策划大师分镜与 R4 节拍，再渲染出片**：创作或混剪前，优先调用 `dy_director_plan`（或 `autopilot_cli.py director-plan`）自动匹配 6 大电影大师导演流派（`shinkai_makoto` / `wong_kar_wai` / `nolan_imax` / `hitchcock_vertigo` / `kurosawa_epic` / `wes_anderson`），执行 Kick/Snare/HiHat 三频段节拍拟合与 **R4 硬护栏（全画面级大冲击 ≤ 3 处、严禁逐拍狂震）**，按 Walter Murch 剪辑六法则编排非线性运镜与逐切点异构转场。
2. **HD-2D 60 秒 8 幕大师级剧情像素微电影与 12 运镜/14 转场 FFmpeg 混剪双引擎协同**：
   - Vibe Coding MV 默认调用 `dy_vibe_cinema_mv`（`hd2d_pixel_story` + `director_style: "auto"`），保留 50~60s 完整原唱匹配 8 幕起承转合剧情，支持 WebGL2 大师胶片 LUT、高速甩镜模糊、希区柯克光学拉伸与王家卫确定性抽帧拖影；
   - 素材/实拍混剪调用 `dy_fast_create_video` 时传入 `director_style`、`letterbox`、`audio_ducking` 与单镜非线性 `motion` / 异构 `transition_out`，彻底告别匀速 PPT 缩放与单一转场。
2. **热歌鼓点双轨合一铁律**：抖音 PC 网页端「添加音乐」仅挂底部标签、不改音频。凡涉及热歌 BGM，必须先用 `dy_smart_bgm`（或在 `dy_fast_create_video` 传 `smart_bgm_query` + `beat_sync: true`）拉取原唱、DSP 截取副歌高潮与鼓点时间轴混入视频，确保通过**真音乐谐波门禁（`BGM_NOISE_ONLY_GATE`）**，发布时同步挂载同名官方底部音乐卡。
3. **先全维质检再无人直发**：发布前优先调用 `dy_audit_run`（检测黑屏、冻帧、响度、真音乐性并输出 5 幕+双封面一图流接触表与轻量试听音频）；随后用 `dy_auto_publish`（内置 SHA-256 内容级幂等防重发护栏与可见性双重 DOM 断言）或 `dy_run_queue` 批量无人推进。
4. **合规验证码接力与线上闭环管家**：遇抖音扫码登录或任何短信/滑块 CAPTCHA 安全验证时，严禁点击、拖动、绕过或死等，必须保留桌面可见 Chrome（CDP 9333）交用户本人完成，验证通过后调 `dy_verify_publish` 自愈核验并清理旧私密测试稿；线上巡检与权限变更直接调用 `dy_creator_works` 与 `dy_creator_work_action`（默认 `allow_delete_public=false` 严防误删公开作品）。
