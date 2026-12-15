---
name: douyin-autopilot
description: >-
  当用户要求制作、剪辑、配乐、做封面、检查桌面工作台批注/审批队列、写入剪映多轨草稿或自动发布抖音作品，或输入 /douyin-autopilot 时启用本技能。
---

# 抖音 AI 创作者工作台 · 原生操控全手册（Studio v2.2）

本能力已封装为 Antigravity 原生插件 `douyin-autopilot`（附带常驻 `AGENTS.md` 肌肉记忆规则 + 12 个原生 `dy_*` MCP 工具 + 全局 5 个 `jy_*` 剪映草稿 MCP 工具 + 实时无感热同步桌面工作台 `DouyinAutopilotInspector.exe`）。

## 一、 原生 MCP 工具箱速查（第一优先级，直接结构化调用）

### 1. 抖音工作台原生 MCP（`douyin-autopilot`）
| 工具名 | 典型触发场景 |
| :--- | :--- |
| `dy_studio_status` | 开局 0.1s 感知全局 10 项健康、桌面窗口状态、待审/已批准/需修改队列与用户批注 |
| `dy_queue_list` / `dy_queue_show` | 筛选队列批次或查看单条批次完整音画门禁、双封面尺寸与风险词预警 |
| `dy_fast_create_video` | **零 GUI 极速创作**：2~4 秒将本地图片/视频分镜（或无素材时自动绘制 1080p 视觉卡）+ 运镜 + 转场 + 中文 `ASS` 花字 + 免版权/本地 BGM + 花字双封面一键入队 |
| `dy_import_video` | 把任意已有视频（可选一键混音 + 花字双封面）导入桌面工作台 |
| `dy_edit_run` | 在线修改标题、简介、`#话题`、可见性、定时发布、审批状态与批注（桌面端自动热刷新） |
| `dy_reframe_cover` | 指定秒数抓帧或换底图 + 5 套花字模板（`none`/`cyber`/`gold`/`cinema`/`warm`）重绘 `4:3` & `3:4` 双封面 |
| `dy_mix_bgm` | 0.5 秒混入 4 首免版权曲风（`cyber_neon`/`healing_piano`/`upbeat_tech`/`epic_cinematic`）或本地音乐 |
| `dy_to_jianying_draft` | 0.08 秒把批次直写进本机剪映 `11.6` 草稿箱（含视频轨与字幕轨） |
| `dy_stage_for_publish` | **发抖音前必调**：校验 6 项硬门禁与审批锁、原子暂存 3 份纯 ASCII 文件并直接返回 `browser_subagent_prompt` |
| `dy_record_publish` | 发布完成后回写状态与截图，桌面窗口实时变绿 |
| `dy_open_workbench` | 非阻塞弹出/聚焦桌面工作台并自动选中目标 `run_id` |

### 2. 剪映草稿直写 MCP（`jianying-draft`）
- `jy_status` / `jy_list_drafts`：查看本机剪映 `JianyingPro Drafts` 草稿箱状态；
- `jy_build_storyboard_draft` / `jy_quick_video_draft`：0.09 秒绕过 GUI 直接写出含视频/音频/粗体描边字幕三轨的剪映明文工程；
- `jy_launch_jianying`：非阻塞打开剪映专业版供用户换商业热歌或 `Ctrl+E` 一键导出。

## 二、 复杂多智能体全自动编排（`run_workflow`）
当需要多阶段并行深度策划 + 自定义 HTML5 Canvas / AI 原画制作 + 端到端全自动发布时，调用 `run_workflow`：
- **`ScriptPath`**：`<project-root>/workflow.py`
- 支持三种运行范式：
  1. **全自动直发**：传 `topic` 或 `video_path`，默认 `music_mode="auto"`（无声自动 0.5s 免版权混音，零慢速 GUI）；
  2. **先做完停桌面待审**：传 `require_approval=true`（停在 `PENDING_APPROVAL`）；
  3. **按用户锁定批次原样续发**：传 `resume_run_id="<run_id>"`（跳过重复策划与渲染，100% 保留桌面端改好的标题、花字双封面与定时时间）。

## 三、 兜底 CLI 路径（仅在原生 MCP 未加载时使用）
- 严禁裸调 `python`，必须使用：
  `& "<python-venv-exe>" "<project-root>\scripts\autopilot_cli.py" <subcommand>`
