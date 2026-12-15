# -*- coding: utf-8 -*-
"""
跨环境运行时配置与可执行文件动态探测模块 (runtime_env.py)

设计目标：
1. 零个人硬编码路径与账号昵称，开箱适配 Windows / macOS / Linux 任意开发者环境；
2. 自动读取项目根目录可选 `.env`（已加入 `.gitignore`，严禁提交至公网仓库），
   允许本地用户通过环境变量覆盖账号昵称、FFmpeg、Python 与剪映路径。
"""

import os
import shutil
import sys
from pathlib import Path
from typing import Dict, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent


def _load_dotenv_once(dotenv_path: Path) -> Dict[str, str]:
    """轻量零依赖加载项目根目录 .env（仅填充尚未设置的环境变量，绝不覆盖显式 env）。"""
    loaded: Dict[str, str] = {}
    if not dotenv_path.is_file():
        return loaded
    try:
        for raw_line in dotenv_path.read_text(encoding="utf-8-sig").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            key = k.strip()
            val = v.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
                loaded[key] = val
    except OSError:
        pass
    return loaded


_load_dotenv_once(PROJECT_ROOT / ".env")

USER_HOME = Path.home()
GEMINI_HOME = Path(os.environ.get("GEMINI_HOME") or (USER_HOME / ".gemini"))

DEFAULT_ACCOUNT_NICKNAME: str = (
    os.environ.get("DOUYIN_ACCOUNT_NICKNAME", "").strip() or "MyCreator"
)


def resolve_binary(env_var: str, binary_name: str, extra_candidates: Optional[list] = None) -> str:
    """按 环境变量 -> 本地候选 -> 系统 PATH 顺序动态定位可执行文件。"""
    explicit = os.environ.get(env_var, "").strip()
    if explicit and os.path.isfile(explicit):
        return explicit

    for cand in (extra_candidates or []):
        p = Path(cand)
        if p.is_file():
            return str(p)

    found = shutil.which(binary_name)
    if found:
        return found

    if extra_candidates:
        return str(extra_candidates[0])
    return binary_name


def resolve_ffmpeg_exe() -> str:
    ext = ".exe" if os.name == "nt" else ""
    return resolve_binary(
        "DOUYIN_AUTOPILOT_FFMPEG",
        "ffmpeg",
        extra_candidates=[
            USER_HOME / ".dsh" / "bin" / f"ffmpeg{ext}",
            PROJECT_ROOT / "bin" / f"ffmpeg{ext}",
        ],
    )


def resolve_ffprobe_exe() -> str:
    ext = ".exe" if os.name == "nt" else ""
    return resolve_binary(
        "DOUYIN_AUTOPILOT_FFPROBE",
        "ffprobe",
        extra_candidates=[
            USER_HOME / ".dsh" / "bin" / f"ffprobe{ext}",
            PROJECT_ROOT / "bin" / f"ffprobe{ext}",
        ],
    )


def resolve_python_exe() -> str:
    explicit = os.environ.get("DOUYIN_AUTOPILOT_PYTHON", "").strip()
    if explicit and os.path.isfile(explicit):
        return explicit

    for cand in (
        PROJECT_ROOT / ".venv" / "Scripts" / "python.exe",
        PROJECT_ROOT / ".venv" / "bin" / "python",
        GEMINI_HOME / "config" / "skills" / "computer-use" / ".venv" / "Scripts" / "python.exe",
    ):
        if cand.is_file():
            return str(cand)
    return sys.executable


def resolve_jianying_exe() -> str:
    """动态探测本机最新版剪映专业版可执行文件，兼容官方版本迭代与多盘安装位置。"""
    explicit = os.environ.get("DOUYIN_AUTOPILOT_JIANYING_EXE", "").strip()
    if explicit and os.path.isfile(explicit):
        return explicit

    candidates = []
    local_app = os.environ.get("LOCALAPPDATA", "")
    base_dirs = []
    if local_app:
        base_dirs.append(Path(local_app) / "JianyingPro" / "Apps")
        base_dirs.append(Path(local_app) / "JianyingPro")

    if os.name == "nt":
        for drive in ("C:", "D:", "E:", "F:"):
            for rel in (
                r"Program Files\JianyingPro",
                r"JianyingPro",
                r"LenovoSoftstore\Install\jianyangzhuanyeban",
            ):
                d = Path(f"{drive}\\{rel}")
                if d.is_dir():
                    base_dirs.append(d)

    for base in base_dirs:
        if not base.is_dir():
            continue
        direct = base / "JianyingPro.exe"
        if direct.is_file():
            candidates.append(direct)
        try:
            sub_exes = sorted(
                (p for p in base.glob("*/JianyingPro.exe") if p.is_file()),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            candidates.extend(sub_exes)
        except OSError:
            pass

    for cand in candidates:
        if cand.is_file():
            return str(cand)

    if local_app:
        return str(Path(local_app) / "JianyingPro" / "Apps" / "JianyingPro.exe")
    return "JianyingPro.exe"


FFMPEG_EXE = resolve_ffmpeg_exe()
FFPROBE_EXE = resolve_ffprobe_exe()
PYTHON_EXE = resolve_python_exe()
JIANYING_EXE = resolve_jianying_exe()

CU_EXE = str(GEMINI_HOME / "config" / "skills" / "computer-use" / "scripts" / "cu.exe")
DOUYIN_CLI_EXE = os.path.expandvars(r"%LOCALAPPDATA%\douyin-open-cli\bin\douyin-open-cli.exe")
NATIVE_PLUGIN_DIR = GEMINI_HOME / "config" / "plugins" / "douyin-autopilot"
LEGACY_SKILL_MD = GEMINI_HOME / "config" / "skills" / "douyin-autopilot" / "SKILL.md"
SKILL_DIRECTOR_MD = GEMINI_HOME / "config" / "skills" / "cinematic-director-craft" / "SKILL.md"
SKILL_HUMAN_CREATOR_MD = GEMINI_HOME / "config" / "skills" / "human-creator-craft" / "SKILL.md"
JY_MCP_PYTHON = str(GEMINI_HOME / "config" / "mcp" / "jianying-draft-mcp" / ".venv" / "Scripts" / "python.exe")
JY_DRAFT_ENGINE = str(GEMINI_HOME / "config" / "mcp" / "jianying-draft-mcp" / "draft_engine.py")
JY_MCP_SERVER = str(GEMINI_HOME / "config" / "mcp" / "jianying-draft-mcp" / "server.py")
SIDECAR_DAILY_MV_JSON = GEMINI_HOME / "config" / "sidecars" / "daily-douyin-trending-mv" / "sidecar.json"
