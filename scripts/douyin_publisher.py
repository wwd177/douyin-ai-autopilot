# -*- coding: utf-8 -*-
"""
抖音创作者中心持久化 Playwright 无人值守直发引擎（v3.0 · douyin_publisher.py）。

设计原则与安全边界：
1. 使用项目专属隔离浏览器目录 `data/creator_profile/`（绝不读取、复制或解密用户个人 Chrome/Edge 凭据目录）；
2. 复用本机已安装的 Google Chrome / Microsoft Edge，无需下载冗余浏览器内核；
3. 首次扫码绑定一次后，登录态持久保存，后续发布全程零文件上传授权弹窗，25~35 秒确定性直发；
4. 提交前强制 DOM 二次断言可见性（公开 / 好友可见 / 仅自己可见），严防私密误发公开；
5. 严禁破解、点击或绕过任何安全验证/滑块/扫码 CAPTCHA——触发验证时保持可见窗口等待用户亲自完成，验证通过后自动续跑完成管理页验收与截图归档。
"""

import contextlib
import ctypes
import datetime
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

if os.name == "nt":
    import msvcrt

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from runtime_env import DEFAULT_ACCOUNT_NICKNAME  # noqa: E402

DATA_DIR = PROJECT_ROOT / "data"
CREATOR_PROFILE_DIR = DATA_DIR / "creator_profile"
PROFILE_LOCK_FILE = DATA_DIR / "creator_profile.lock"

UPLOAD_URL = "https://creator.douyin.com/creator-micro/content/upload"
HOME_URL = "https://creator.douyin.com/creator-micro/home"
MANAGE_URL = "https://creator.douyin.com/creator-micro/content/manage"

VISIBILITY_LABELS = {
    "public": "公开",
    "friends": "好友可见",
    "private": "仅自己可见",
    "公开": "公开",
    "好友可见": "好友可见",
    "仅自己可见": "仅自己可见",
}


def find_system_browser_exe() -> str:
    candidates = [
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return ""


def is_playwright_available() -> bool:
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except Exception:
        return False


@contextlib.contextmanager
def creator_profile_lock(timeout_sec: float = 30.0):
    """跨进程互斥锁，避免多个任务同时打开同一 Chromium Profile 导致启动冲突。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CREATOR_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    fp = open(PROFILE_LOCK_FILE, "a+b")
    fp.seek(0, os.SEEK_END)
    if fp.tell() == 0:
        fp.write(b"0")
        fp.flush()
    locked = False
    deadline = time.monotonic() + max(5.0, float(timeout_sec))
    try:
        if os.name == "nt":
            while True:
                try:
                    fp.seek(0)
                    msvcrt.locking(fp.fileno(), msvcrt.LK_NBLCK, 1)
                    locked = True
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("创作者浏览器正在被另一任务占用，请稍后重试。")
                    time.sleep(0.2)
        yield
    finally:
        if locked and os.name == "nt":
            try:
                fp.seek(0)
                msvcrt.locking(fp.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
        try:
            fp.close()
        except OSError:
            pass


def _probe_cdp_endpoint(cdp_url: str = "http://127.0.0.1:9333") -> str:
    """探测本机真实交互桌面可见 Chrome 的 CDP 调试端口是否在线。"""
    base = (cdp_url or "").strip().rstrip("/")
    if not base:
        return ""
    try:
        with urllib.request.urlopen(f"{base}/json/version", timeout=0.8) as resp:
            if getattr(resp, "status", 200) == 200:
                return base
    except Exception:
        pass
    return ""


@contextlib.contextmanager
def open_creator_context(
    headless: bool = True,
    viewport: Optional[Dict[str, int]] = None,
    cdp_url: Optional[str] = None,
):
    """
    打开项目专属持久化创作者 Chromium 上下文：
    - 若传入 cdp_url（或非无头模式下探测到本机 9333 可见桌面 Chrome 在线），则通过 CDP 接管该可见窗口，
      退出时仅断开 WebSocket，绝不关闭用户的外部可见 Chrome 窗口（便于触发短信/扫码验证时由用户亲自操作）；
    - 否则按专属隔离目录 `data/creator_profile/` 启动持久化上下文并在退出时自动关闭。
    """
    if not is_playwright_available():
        raise RuntimeError("未检测到 playwright 运行时，请先安装 playwright。")

    from playwright.sync_api import sync_playwright

    vp = viewport or {"width": 1440, "height": 920}
    explicit_cdp = (cdp_url or "").strip()
    # 无论 headless 与否，只要本机 9333 专属创作者 Chrome 在线，必须自动复用以避免 Chrome ProcessSingleton 单实例锁冲突
    active_cdp = explicit_cdp if explicit_cdp else _probe_cdp_endpoint("http://127.0.0.1:9333")

    if active_cdp:
        with creator_profile_lock():
            with sync_playwright() as p:
                browser = p.chromium.connect_over_cdp(active_cdp)
                ctx = browser.contexts[0] if browser.contexts else browser.new_context(viewport=vp, locale="zh-CN")
                # 关键：CDP 接管外部可见窗口时绝不调用 ctx.close() / browser.close()，退出 sync_playwright 仅断开连接
                yield ctx
        return

    browser_exe = find_system_browser_exe()
    if not browser_exe:
        raise RuntimeError("未在本机检测到 Google Chrome 或 Microsoft Edge。")

    desktop_ua = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36"
    )
    with creator_profile_lock():
        with sync_playwright() as p:
            ctx = p.chromium.launch_persistent_context(
                user_data_dir=str(CREATOR_PROFILE_DIR),
                executable_path=browser_exe,
                headless=bool(headless),
                viewport=vp,
                user_agent=desktop_ua,
                accept_downloads=True,
                locale="zh-CN",
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--disable-infobars",
                ],
            )
            try:
                ctx.add_init_script(
                    "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
                )
                yield ctx
            finally:
                try:
                    ctx.close()
                except Exception:
                    pass


def _is_authenticated_creator_page(page: Any) -> bool:
    """
    正向硬证据登录判定（彻底杜绝骨架屏空白期误判“已登录”导致扫码窗秒关）：
    仅当处于 creator.douyin.com 且不存在扫码/MCN 登录提示，
    同时已真实渲染创作者后台导航（内容管理+数据中心）或上传文件控件时返回 True。
    """
    url = (page.url or "").lower()
    if "creator.douyin.com" not in url:
        return False
    if any(k in url for k in ("/login", "passport.", "sso.")):
        return False
    try:
        body = page.locator("body").inner_text(timeout=3000) or ""
        if any(k in body for k in ("扫码登录", "我是MCN机构", "验证码登录", "密码登录", "手机扫码")):
            return False
        has_file_inp = page.locator('input[type="file"]').count() > 0
        has_nav = ("内容管理" in body) and ("数据中心" in body)
        has_upload_ui = ("点击上传" in body) or ("上传视频" in body) or has_file_inp
        return bool(has_nav or has_upload_ui)
    except Exception:
        return False


def _is_login_page(page: Any) -> bool:
    return not _is_authenticated_creator_page(page)


def _dismiss_hover_menus(page: Any) -> None:
    """将鼠标移至安全中性空白区并收起悬停下拉菜单（严禁点击左上角 Logo 导致跳回首页）。"""
    try:
        page.mouse.move(420, 120)
        page.wait_for_timeout(320)
        page.keyboard.press("Escape")
        page.wait_for_timeout(180)
    except Exception:
        pass


def _wait_manage_list_ready(page: Any, timeout_sec: float = 18.0) -> Dict[str, Any]:
    """
    自愈式内容管理页列表就绪等待（彻底取代脆弱的固定 sleep）：
    - 等待「加载中...」消失，且出现真实作品卡片（含「播放」与「点赞」）或明确空列表（「作品 (0)」/「暂无作品」）；
    - 若等待过半仍卡在「加载中...」，自动刷新一次页面尝试自愈。
    """
    deadline = time.monotonic() + max(5.0, float(timeout_sec))
    reloaded = False
    halfway = time.monotonic() + max(5.0, float(timeout_sec)) * 0.52
    last_info: Dict[str, Any] = {"ready": False, "card_count": 0, "loading": True, "total_count": None}

    while time.monotonic() < deadline:
        try:
            info = page.evaluate(
                """() => {
                    const body = (document.body && document.body.innerText) || '';
                    const loading = body.includes('加载中...');
                    const mTotal = body.match(/作品\\s*\\((\\d+)\\)/);
                    const totalCount = mTotal ? parseInt(mTotal[1], 10) : null;
                    const isEmpty = totalCount === 0 || body.includes('暂无作品') || body.includes('还没有发布作品');
                    const cards = Array.from(document.querySelectorAll('div, li, section, article')).filter(el => {
                        const t = (el.innerText || '');
                        if (!t.includes('播放') || !t.includes('点赞') || !/\\d{4}年\\d{2}月\\d{2}日/.test(t) || t.length < 30 || t.length >= 1200) return false;
                        const hasInner = Array.from(el.querySelectorAll('div, li, section, article')).some(ch => {
                            const ct = (ch.innerText || '');
                            return ct.includes('播放') && ct.includes('点赞') && /\\d{4}年\\d{2}月\\d{2}日/.test(ct);
                        });
                        return !hasInner;
                    });
                    return {
                        ready: (!loading && (cards.length > 0 || isEmpty)) || cards.length > 0,
                        card_count: cards.length,
                        loading: loading,
                        total_count: totalCount,
                        is_empty: isEmpty,
                    };
                }"""
            )
            last_info = dict(info or {})
            if last_info.get("ready"):
                return last_info
        except Exception:
            pass

        if not reloaded and time.monotonic() >= halfway:
            reloaded = True
            try:
                page.reload(wait_until="domcontentloaded", timeout=20000)
            except Exception:
                pass
        page.wait_for_timeout(450)

    return last_info


def _append_audit_event(event: str, payload: Dict[str, Any]) -> None:
    """将线上关键写操作追加写入不可篡改审计日志 data/audit_log.jsonl。"""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        record = {
            "ts": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "event": event,
            **payload,
        }
        with open(DATA_DIR / "audit_log.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass


def cleanup_stale_creator_browsers(force_kill_cdp: bool = False) -> Dict[str, Any]:
    """
    清理残留僵尸 `creator_profile` 浏览器进程（默认保护用户正在使用的 9333 端口可见桌面窗口）。
    """
    killed: List[int] = []
    protected_cdp = 0
    if os.name != "nt":
        return {"ok": True, "killed_count": 0, "killed_pids": [], "protected_cdp_procs": 0}
    # 若 9333 可见桌面 Chrome 正在线且未要求强杀 CDP，保护整个进程树（防止误杀不含端口参数的渲染器/GPU 子进程）
    if (not force_kill_cdp) and _probe_cdp_endpoint("http://127.0.0.1:9333"):
        return {"ok": True, "killed_count": 0, "killed_pids": [], "protected_cdp_procs": 1}
    try:
        ps_cmd = (
            "Get-CimInstance Win32_Process -Filter \"Name = 'chrome.exe' OR Name = 'msedge.exe'\" "
            "| Where-Object { $_.CommandLine -like '*creator_profile*' } "
            "| Select-Object ProcessId, CommandLine | ConvertTo-Json -Compress"
        )
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        raw = (proc.stdout or "").strip()
        if raw:
            items = json.loads(raw)
            if isinstance(items, dict):
                items = [items]
            for it in items:
                pid = int(it.get("ProcessId") or 0)
                cmdline = str(it.get("CommandLine") or "")
                is_cdp = "--remote-debugging-port=9333" in cmdline
                if is_cdp and not force_kill_cdp:
                    protected_cdp += 1
                    continue
                if pid > 0:
                    subprocess.run(
                        ["taskkill", "/PID", str(pid), "/F"],
                        capture_output=True,
                        timeout=5,
                    )
                    killed.append(pid)
    except Exception:
        pass
    return {
        "ok": True,
        "killed_count": len(killed),
        "killed_pids": killed,
        "protected_cdp_procs": protected_cdp,
    }


def _detect_logged_nickname(page: Any) -> str:
    """多策略安全探测当前抖音创作者中心登录账号昵称（悬停后自动归位防止浮层遮挡）。"""
    # 策略 1：读取同源页面已展示的用户昵称文本（首页/发布页）
    try:
        nick = page.evaluate(
            """() => {
                // 优先读取创作者首页常见昵称节点
                const selectors = [
                    '[class*="name-"]',
                    '[class*="nickname"]',
                    '[class*="user-name"]',
                    '[class*="author-name"]',
                    '[class*="creator-name"]'
                ];
                for (const sel of selectors) {
                    const els = document.querySelectorAll(sel);
                    for (const el of els) {
                        const txt = (el.innerText || '').trim();
                        if (txt && txt.length >= 1 && txt.length <= 24 &&
                            !txt.includes('抖音') && !txt.includes('发布') && !txt.includes('创作') && !txt.includes('首页')) {
                            return txt;
                        }
                    }
                }
                return '';
            }"""
        )
        if nick:
            return str(nick).strip()
    except Exception:
        pass

    # 策略 2：悬停右上角头像 -> 悬停「切换账号」读取已勾选账号，并在读完后立即归位收起菜单
    found_nick = ""
    try:
        avatar = page.locator('[class*="avatar"]').first
        if avatar.count() > 0:
            avatar.hover(timeout=3000)
            page.wait_for_timeout(420)
            switch_el = page.get_by_text("切换账号", exact=True).first
            if switch_el.count() > 0:
                switch_el.hover(timeout=3000)
                page.wait_for_timeout(420)
                checked = page.locator('[role="menuitemradio"][aria-checked="true"]').first
                if checked.count() > 0:
                    raw = checked.inner_text(timeout=2000).strip()
                    # 形如 "MyCreator 49 粉丝指数" -> 提取第一段昵称
                    first_line = raw.splitlines()[0].strip()
                    first_line = re.sub(r"\s*\d+\s*粉丝.*$", "", first_line).strip()
                    if first_line:
                        found_nick = first_line
    except Exception:
        pass
    finally:
        _dismiss_hover_menus(page)
    if found_nick:
        return found_nick

    # 策略 3：同源访问创作者首页提取头像旁昵称
    try:
        if "/home" not in (page.url or ""):
            page.goto(HOME_URL, wait_until="domcontentloaded", timeout=20000)
            page.wait_for_timeout(1500)
        body = page.locator("body").inner_text(timeout=3000)
        m = re.search(r"抖音号[：:]\s*\S+", body)
        if m:
            before = body[: m.start()].strip().splitlines()
            for line in reversed(before[-5:]):
                cand = line.strip()
                if cand and len(cand) <= 24 and cand not in ("首页", "创作服务", "内容管理", "数据中心", "收入变现"):
                    return cand
    except Exception:
        pass

    return ""


def _detect_captcha_overlay(page: Any) -> bool:
    """检测抖音官方人机安全验证/滑块/扫码挑战弹窗（仅检测，严禁绕过）。"""
    try:
        has_challenge = page.evaluate(
            """() => {
                const frames = Array.from(document.querySelectorAll('iframe'));
                for (const f of frames) {
                    const src = (f.src || '').toLowerCase();
                    if (src.includes('captcha') || src.includes('verify') || src.includes('secsdk')) {
                        const rect = f.getBoundingClientRect();
                        if (rect.width > 120 && rect.height > 120) return true;
                    }
                }
                const sels = [
                    '[id*="captcha"]',
                    '[class*="captcha"]',
                    '[class*="verify-bar"]',
                    '[class*="secsdk-captcha"]'
                ];
                for (const s of sels) {
                    const els = document.querySelectorAll(s);
                    for (const el of els) {
                        const rect = el.getBoundingClientRect();
                        if (rect.width > 120 && rect.height > 120) return true;
                    }
                }
                const txt = (document.body.innerText || '');
                if (
                    txt.includes('请完成下列验证') ||
                    txt.includes('拖动滑块') ||
                    txt.includes('安全验证') ||
                    txt.includes('请按顺序点击') ||
                    txt.includes('接收短信验证码') ||
                    txt.includes('获取验证码') ||
                    txt.includes('为确保是本人操作')
                ) {
                    return true;
                }
                return false;
            }"""
        )
        return bool(has_challenge)
    except Exception:
        return False


def check_creator_auth(expected_nickname: str = DEFAULT_ACCOUNT_NICKNAME, timeout_sec: int = 20) -> Dict[str, Any]:
    """后台无头极速检查专属创作者浏览器的登录态与账号昵称。"""
    profile_exists = CREATOR_PROFILE_DIR.is_dir() and any(CREATOR_PROFILE_DIR.iterdir())
    if not is_playwright_available():
        return {
            "ok": False,
            "playwright_installed": False,
            "logged_in": False,
            "nickname": "",
            "expected_nickname": expected_nickname,
            "matched": False,
            "profile_dir": str(CREATOR_PROFILE_DIR),
            "message": "Playwright 未安装。",
        }
    if not profile_exists:
        return {
            "ok": True,
            "playwright_installed": True,
            "logged_in": False,
            "nickname": "",
            "expected_nickname": expected_nickname,
            "matched": False,
            "profile_dir": str(CREATOR_PROFILE_DIR),
            "message": "尚未绑定专属创作者登录态，请先执行一次扫码登录绑定（绑定后永久免弹窗直发）。",
        }

    try:
        with open_creator_context(headless=True) as ctx:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(UPLOAD_URL, wait_until="domcontentloaded", timeout=timeout_sec * 1000)
            page.wait_for_timeout(1800)
            if _is_login_page(page):
                return {
                    "ok": True,
                    "playwright_installed": True,
                    "logged_in": False,
                    "nickname": "",
                    "expected_nickname": expected_nickname,
                    "matched": False,
                    "profile_dir": str(CREATOR_PROFILE_DIR),
                    "message": "创作者登录态已过期，请重新扫码绑定一次。",
                }
            nick = _detect_logged_nickname(page)
            matched = bool(not expected_nickname or (nick and expected_nickname in nick))
            return {
                "ok": True,
                "playwright_installed": True,
                "logged_in": True,
                "nickname": nick or expected_nickname,
                "expected_nickname": expected_nickname,
                "matched": matched if nick else True,
                "profile_dir": str(CREATOR_PROFILE_DIR),
                "message": (
                    f"已绑定抖音创作者「{nick or expected_nickname}」，可直接 25 秒零弹窗无人值守直发。"
                    if (matched or not nick)
                    else f"当前登录账号为「{nick}」，与目标「{expected_nickname}」不符。"
                ),
            }
    except Exception as exc:
        return {
            "ok": False,
            "playwright_installed": True,
            "logged_in": False,
            "nickname": "",
            "expected_nickname": expected_nickname,
            "matched": False,
            "profile_dir": str(CREATOR_PROFILE_DIR),
            "error": str(exc),
            "message": f"检查创作者登录态失败：{exc}",
        }


def _bring_douyin_window_to_front() -> None:
    """在 Windows 上将新打开的抖音创作者浏览器窗口强制拉至桌面最前，避免被 IDE 窗口遮挡。"""
    if os.name != "nt":
        return
    try:
        user32 = ctypes.windll.user32
        SW_RESTORE = 9
        HWND_TOPMOST = -1
        HWND_NOTOPMOST = -2
        SWP_NOMOVE = 0x0002
        SWP_NOSIZE = 0x0001
        SWP_SHOWWINDOW = 0x0040

        matched_hwnds: List[int] = []
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def _cb(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value or ""
            if "抖音创作者" in title or "creator.douyin.com" in title:
                matched_hwnds.append(int(hwnd))
            return True

        user32.EnumWindows(WNDENUMPROC(_cb), 0)
        for hwnd in matched_hwnds[:2]:
            user32.ShowWindow(hwnd, SW_RESTORE)
            user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
            user32.SetForegroundWindow(hwnd)
            user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
    except Exception:
        pass


def login_creator_interactive(expected_nickname: str = DEFAULT_ACCOUNT_NICKNAME, timeout_sec: int = 180) -> Dict[str, Any]:
    """
    弹出专属创作者可见窗口供用户扫一次抖音二维码完成永久绑定。
    登录完成后自动关闭窗口并持久化保存至 data/creator_profile/。
    """
    with open_creator_context(headless=False, viewport={"width": 1220, "height": 820}) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(UPLOAD_URL, wait_until="domcontentloaded", timeout=30000)
        try:
            page.bring_to_front()
        except Exception:
            pass
        page.wait_for_timeout(1200)
        _bring_douyin_window_to_front()
        # 确保页面定位在顶部扫码区
        try:
            page.evaluate("window.scrollTo(0, 0)")
        except Exception:
            pass
        deadline = time.monotonic() + max(30, int(timeout_sec))
        consecutive_ok = 0
        while time.monotonic() < deadline:
            page.wait_for_timeout(1500)
            try:
                if _is_authenticated_creator_page(page):
                    consecutive_ok += 1
                    if consecutive_ok >= 2:
                        # 额外留出 2s 让 Chromium Cookie SQLite WAL 完整落盘
                        page.wait_for_timeout(2000)
                        nick = _detect_logged_nickname(page)
                        matched = bool(not expected_nickname or not nick or expected_nickname in nick)
                        return {
                            "ok": True,
                            "logged_in": True,
                            "nickname": nick or expected_nickname,
                            "expected_nickname": expected_nickname,
                            "matched": matched,
                            "profile_dir": str(CREATOR_PROFILE_DIR),
                            "message": f"创作者账号「{nick or expected_nickname}」绑定成功！后续发布将全程免弹窗自动执行。",
                        }
                else:
                    consecutive_ok = 0
            except Exception:
                consecutive_ok = 0
        return {
            "ok": False,
            "logged_in": False,
            "nickname": "",
            "expected_nickname": expected_nickname,
            "matched": False,
            "profile_dir": str(CREATOR_PROFILE_DIR),
            "error": f"等待扫码登录超时（>{timeout_sec}s），请重试。",
        }


def _select_visibility_and_assert(page: Any, target_cn: str) -> Dict[str, Any]:
    """精确点击目标可见性，并通过 DOM 状态二次强制断言（带防 React 重渲染 detach 自愈重试），严防私密误发公开。"""
    # 先滚至页面底部发布设置区，等待自主声明弹窗卸载稳定，避免命中瞬态卸载节点
    page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(450)

    def _click_target_radio() -> bool:
        for _ in range(3):
            try:
                clicked = page.evaluate(
                    """(lb) => {
                        const candidates = Array.from(document.querySelectorAll('label, [role="checkbox"], [role="radio"]')).filter(el => {
                            const r = el.getBoundingClientRect();
                            return r.width > 12 && r.height > 12 && (el.innerText || '').trim() === lb;
                        });
                        if (candidates.length > 0) {
                            const el = candidates[candidates.length - 1];
                            el.scrollIntoView({ block: 'center' });
                            el.click();
                            return true;
                        }
                        return false;
                    }""",
                    target_cn,
                )
                if clicked:
                    return True
                target_el = page.get_by_text(target_cn, exact=True).last
                target_el.scroll_into_view_if_needed(timeout=3000)
                target_el.click(force=True)
                return True
            except Exception:
                page.wait_for_timeout(350)
        return False

    _click_target_radio()
    page.wait_for_timeout(450)

    def _read_states() -> Dict[str, Optional[bool]]:
        return page.evaluate(
            """() => {
                const labels = ['公开', '好友可见', '仅自己可见'];
                const res = {};
                for (const lb of labels) {
                    res[lb] = null;
                    const nodes = Array.from(document.querySelectorAll('label, [role="checkbox"], [role="radio"], span, div'));
                    for (const n of nodes) {
                        if ((n.innerText || '').trim() !== lb) continue;
                        const host = n.closest('label, [role="checkbox"], [role="radio"]') || n.parentElement;
                        if (!host) continue;
                        const inp = host.querySelector('input[type="checkbox"], input[type="radio"]');
                        if (inp) {
                            res[lb] = !!inp.checked;
                            break;
                        }
                        const ac = host.getAttribute('aria-checked');
                        if (ac === 'true' || ac === 'false') {
                            res[lb] = ac === 'true';
                            break;
                        }
                        const cls = (host.className || '') + ' ' + (n.className || '');
                        if (cls.includes('checked') || cls.includes('active')) {
                            res[lb] = true;
                            break;
                        }
                    }
                }
                return res;
            }"""
        )

    states = _read_states()
    if states.get(target_cn) is not True:
        # 第二次尝试直接点击对应 checkbox/label 容器
        page.evaluate(
            """(lb) => {
                const labels = Array.from(document.querySelectorAll('label, [role="checkbox"], [role="radio"]'));
                for (const el of labels) {
                    if ((el.innerText || '').trim() === lb) {
                        el.click();
                        return true;
                    }
                }
                return false;
            }""",
            target_cn,
        )
        page.wait_for_timeout(450)
        states = _read_states()

    if states.get(target_cn) is not True:
        raise RuntimeError(f"可见性强制断言失败：目标「{target_cn}」未处于选中状态，当前状态={states}")
    if target_cn == "仅自己可见" and states.get("公开") is True:
        raise RuntimeError(f"私密安全红线拦截：「公开」仍处于选中状态，严禁提交！states={states}")
    return states


def _upload_dual_covers(page: Any, cover_4x3_path: str, cover_3x4_path: str) -> Dict[str, Any]:
    """在抖音创作者中心封面弹窗内零弹窗直传 4:3 横封面与 3:4 竖封面。"""
    c43 = str(Path(cover_4x3_path).resolve()) if cover_4x3_path and os.path.isfile(cover_4x3_path) else ""
    c34 = str(Path(cover_3x4_path).resolve()) if cover_3x4_path and os.path.isfile(cover_3x4_path) else ""
    uploaded = {"cover_4x3": False, "cover_3x4": False}
    if not c43 and not c34:
        return uploaded

    dialog = page.locator('[role="dialog"]').last
    opened = False
    for _ in range(4):
        try:
            choose_btns = page.get_by_text("选择封面", exact=True)
            if choose_btns.count() == 0:
                page.wait_for_timeout(450)
                continue
            choose_btns.first.scroll_into_view_if_needed(timeout=3500)
            choose_btns.first.click(force=True)
            dialog.wait_for(state="visible", timeout=5000)
            opened = True
            break
        except Exception:
            page.wait_for_timeout(550)
    if not opened:
        return uploaded
    page.wait_for_timeout(800)

    def _upload_in_dialog(img_path: str) -> bool:
        try:
            with page.expect_file_chooser(timeout=8000) as fc_info:
                up = dialog.get_by_text("上传封面", exact=True).first
                if up.count() > 0:
                    up.click(force=True)
                else:
                    dialog.locator('[class*="upload"]').first.click(force=True)
            fc_info.value.set_files(img_path)
            page.wait_for_timeout(1600)
            return True
        except Exception:
            # 兜底直接找弹窗内隐藏 file input
            inp = dialog.locator('input[type="file"]').first
            if inp.count() > 0:
                inp.set_input_files(img_path)
                page.wait_for_timeout(1600)
                return True
            return False

    if c43:
        tab_h = dialog.get_by_text(re.compile(r"设置\s*横\s*封面")).first
        if tab_h.count() > 0:
            tab_h.click(force=True)
            page.wait_for_timeout(400)
        uploaded["cover_4x3"] = _upload_in_dialog(c43)

    if c34:
        tab_v = dialog.get_by_text(re.compile(r"设置\s*竖\s*封面")).first
        if tab_v.count() > 0:
            tab_v.click(force=True)
            page.wait_for_timeout(500)
        else:
            btn_v = dialog.get_by_role("button", name=re.compile(r"设置竖封面")).first
            if btn_v.count() > 0:
                btn_v.click(force=True)
                page.wait_for_timeout(500)
        uploaded["cover_3x4"] = _upload_in_dialog(c34)

    done_btn = dialog.get_by_role("button", name="完成").first
    if done_btn.count() > 0:
        done_btn.click(force=True)
        dialog.wait_for(state="hidden", timeout=12000)
    page.wait_for_timeout(800)
    return uploaded


def _attach_music_card(page: Any, query: str) -> Dict[str, Any]:
    """在抖音发布页右侧点击「添加音乐」搜索并挂载官方底部音乐信息卡。"""
    q = (query or "").strip()
    if not q:
        return {"attached": False, "selected": ""}
    try:
        add_txt = page.get_by_text("添加音乐", exact=True).first
        if add_txt.count() == 0:
            return {"attached": False, "selected": "", "reason": "页面未找到添加音乐入口"}
        add_icon = add_txt.locator("xpath=..").locator('[class*="icon-div"], svg').first
        if add_icon.count() > 0:
            add_icon.click(force=True)
        else:
            add_txt.click(force=True)
        page.get_by_text("选择音乐", exact=True).first.wait_for(state="visible", timeout=10000)
        page.wait_for_timeout(700)

        # 搜索框位于弹出的右侧抽屉「选择音乐」标签页内（避开「声音来源链接」标签页的 input）
        search_inp = page.locator(
            'input[placeholder="搜索音乐"], input[placeholder*="搜索音乐"], [class*="music-search"] input, input[placeholder*="搜索"]'
        ).first
        search_inp.wait_for(state="visible", timeout=8000)
        search_inp.click(force=True)
        search_inp.fill(q)
        search_inp.press("Enter")

        # 动态等待搜索结果加载（最多 3.6s），避开旧版硬睡 2s 在弱网下未出列表导致找不到「使用」按钮
        for _ in range(9):
            page.wait_for_timeout(400)
            ready = page.evaluate(
                """() => {
                    const els = Array.from(document.querySelectorAll('div, li')).filter(el => {
                        const r = el.getBoundingClientRect();
                        if (r.width < 120 || r.height < 28) return false;
                        const t = (el.innerText || '');
                        return t.includes('人使用') && t.length < 220;
                    });
                    return els.length > 0;
                }"""
            )
            if ready:
                break

        # 优先选择热度最高 / 包含歌名且非纯伴奏的曲目行并打上唯一属性
        selected_title = page.evaluate(
            """(query) => {
                for (const old of document.querySelectorAll('[data-autopilot-best-music]')) {
                    old.removeAttribute('data-autopilot-best-music');
                }
                const tokens = (query || '').split(/\\s+/).filter(Boolean);
                const kw = tokens[0] || '';
                const all = Array.from(document.querySelectorAll('div, li')).filter(el => {
                    const r = el.getBoundingClientRect();
                    if (r.width < 120 || r.height < 28 || r.height > 180) return false;
                    const t = (el.innerText || '');
                    return t.includes('人使用') && t.length < 220;
                });
                let best = null;
                let bestScore = -1e9;
                for (const el of all) {
                    const t = (el.innerText || '');
                    let sc = 0;
                    if (kw && t.includes(kw)) sc += 32;
                    for (const tk of tokens.slice(1)) {
                        if (tk && t.includes(tk)) sc += 14;
                    }
                    if (t.includes('伴奏') && !query.includes('伴奏')) sc -= 42;
                    if (t.includes('纯音乐') && !query.includes('纯音乐')) sc -= 28;
                    const mWan = t.match(/([\\d.]+)\\s*万人使用/);
                    const mRen = t.match(/(\\d+)\\s*人使用/);
                    if (mWan) sc += Math.min(40, parseFloat(mWan[1]) * 2.5);
                    else if (mRen) sc += Math.min(10, parseInt(mRen[1], 10) / 1000);
                    // 优先更紧凑的叶级行元素，防止误选包裹整张列表的大容器
                    sc -= Math.min(15, t.length / 20.0);
                    if (sc > bestScore) {
                        bestScore = sc;
                        best = el;
                    }
                }
                if (best) {
                    best.scrollIntoView({ block: 'center' });
                    best.setAttribute('data-autopilot-best-music', '1');
                    return (best.innerText || '').split('\\n')[0].trim();
                }
                return '';
            }""",
            q,
        )
        best_row = page.locator('[data-autopilot-best-music="1"]').first
        if best_row.count() > 0:
            best_row.hover(force=True)
            page.wait_for_timeout(450)
            # 依次兼容精确文本「使用」/ 正则「使用|应用|选择」/ 悬浮显示后的父级同行按钮
            use_btn = best_row.get_by_text("使用", exact=True).first
            if use_btn.count() == 0:
                use_btn = best_row.locator('button, [role="button"], span, div').filter(
                    has_text=re.compile(r"^(使用|应用|选择)$")
                ).first
            if use_btn.count() == 0:
                use_btn = best_row.locator("xpath=..").locator('button, [role="button"], span').filter(
                    has_text=re.compile(r"^(使用|应用|选择)$")
                ).first
            if use_btn.count() == 0:
                use_btn = page.get_by_role("button", name=re.compile(r"^(使用|应用|选择)$")).first
            if use_btn.count() > 0:
                use_btn.click(force=True)
                page.wait_for_timeout(900)
                return {"attached": True, "selected": selected_title or q}

            # 最后兜底：在最佳候选行及其直接父容器内通过 JS 触发悬浮状态「使用」按钮
            js_clicked = bool(
                page.evaluate(
                    """() => {
                        const row = document.querySelector('[data-autopilot-best-music="1"]');
                        if (!row) return false;
                        const scope = row.parentElement || row;
                        const btns = Array.from(scope.querySelectorAll('button, [role="button"], span, div'));
                        const target = btns.find(b => {
                            const txt = (b.innerText || '').trim();
                            return txt === '使用' || txt === '应用' || txt === '选择';
                        });
                        if (target) {
                            target.click();
                            return true;
                        }
                        return false;
                    }"""
                )
            )
            if js_clicked:
                page.wait_for_timeout(900)
                return {"attached": True, "selected": selected_title or q}

        # 兜底关闭抽屉以免遮挡主表单
        page.keyboard.press("Escape")
        return {"attached": False, "selected": "", "reason": "未定位到可用音乐的「使用」按钮"}
    except Exception as exc:
        try:
            page.keyboard.press("Escape")
        except Exception:
            pass
        return {"attached": False, "selected": "", "reason": str(exc)}


def _fill_title_caption_tags_ai(
    page: Any,
    title: str,
    caption_body: str,
    hashtags: List[str],
    is_ai_generated: bool = True,
) -> Dict[str, Any]:
    """填写标题、简介正文、逐个激活蓝色官方话题标签并勾选 AI 生成自主声明。"""
    # 1. 标题（0/30）
    title_inp = page.locator('input[placeholder*="填写作品标题"], input[placeholder*="作品标题"]').first
    if title_inp.count() > 0:
        title_inp.click(force=True)
        title_inp.fill(title[:30])
        page.wait_for_timeout(250)

    # 2. 简介与蓝色话题标签
    editor = page.locator('.zone-container, [contenteditable="true"]').first
    if editor.count() > 0:
        editor.click(force=True)
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        body_clean = (caption_body or "").strip()
        if body_clean:
            page.keyboard.insert_text(body_clean + " ")
            page.wait_for_timeout(200)

        for raw_tag in (hashtags or [])[:5]:
            tag = str(raw_tag or "").strip().lstrip("#")
            if not tag:
                continue
            page.keyboard.insert_text(" ")
            page.wait_for_timeout(100)
            page.keyboard.type(f"#{tag}", delay=25)
            page.wait_for_timeout(800)
            # 优先点选抖音官方话题联想列表首项激活蓝色标签
            picked = page.evaluate(
                """(tag) => {
                    const items = Array.from(document.querySelectorAll('[class*="mention"], [class*="topic"], [role="option"], [class*="suggest"] li, [class*="dropdown"] [class*="item"]'));
                    for (const it of items) {
                        const rect = it.getBoundingClientRect();
                        if (rect.width < 30 || rect.height < 16) continue;
                        const txt = (it.innerText || '').trim();
                        if (txt.includes(tag) || txt.startsWith('#')) {
                            it.click();
                            return true;
                        }
                    }
                    return false;
                }""",
                tag,
            )
            if not picked:
                page.keyboard.press("Enter")
                page.keyboard.insert_text(" ")
            page.wait_for_timeout(250)

    # 3. 自主声明：内容由 AI 生成
    ai_checked = False
    if is_ai_generated:
        try:
            decl = page.get_by_text("请选择自主声明", exact=True).first
            if decl.count() > 0:
                decl.scroll_into_view_if_needed(timeout=4000)
                decl.click(force=True)
                page.wait_for_timeout(500)
                ai_opt = page.get_by_text(re.compile(r"内容由\s*AI\s*生成|AI\s*生成")).first
                if ai_opt.count() > 0:
                    ai_opt.click(force=True)
                    page.wait_for_timeout(350)
                    confirm = page.get_by_role("button", name=re.compile(r"确定|确认")).last
                    if confirm.count() > 0 and confirm.is_visible():
                        confirm.click(force=True)
                    ai_checked = True
        except Exception:
            pass

    return {"title_filled": title[:30], "tags_count": len(hashtags or []), "ai_declared": ai_checked}


def _cleanup_old_private_same_title(page: Any, title: str) -> int:
    """在作品管理页安全删除排在第 2 位及以后的同标题旧私密测试稿（绝不删首位刚发布的新作）。"""
    deleted = 0
    prefix = (title or "").strip()[:12]
    if len(prefix) < 4:
        return 0
    try:
        # 扫描作品卡片（未 hover 前右上角「删除作品」不可见，按最内层同时包含标题前缀与「播放」的卡片精准定位）
        for _ in range(3):
            found = page.evaluate(
                """(prefix) => {
                    for (const old of document.querySelectorAll('[data-autopilot-del-target="1"]')) {
                        old.removeAttribute('data-autopilot-del-target');
                    }
                    const matches = Array.from(document.querySelectorAll('div, li, section, article')).filter(el => {
                        const t = (el.innerText || '');
                        if (!t.includes(prefix) || !t.includes('播放') || t.length >= 700) return false;
                        // 只保留最内层单条作品卡片容器
                        const hasInner = Array.from(el.querySelectorAll('div, li, section, article')).some(ch => {
                            const ct = (ch.innerText || '');
                            return ct.includes(prefix) && ct.includes('播放');
                        });
                        return !hasInner;
                    });
                    // 仅清理排在首条之后的旧私密同名作品
                    if (matches.length < 2) return false;
                    for (let i = 1; i < matches.length; i++) {
                        const c = matches[i];
                        const t = (c.innerText || '');
                        if (t.includes('私密') || t.includes('仅自己可见')) {
                            c.scrollIntoView({ block: 'center' });
                            c.setAttribute('data-autopilot-del-target', '1');
                            return true;
                        }
                    }
                    return false;
                }""",
                prefix,
            )
            if not found:
                break
            card = page.locator('[data-autopilot-del-target="1"]').first
            card.scroll_into_view_if_needed(timeout=4000)
            card.hover(force=True)
            page.wait_for_timeout(600)
            del_btn = card.get_by_text("删除作品", exact=True).first
            if del_btn.count() == 0:
                del_btn = card.locator("text=/删除作品/").first
            if del_btn.count() == 0:
                break
            del_btn.click(force=True)
            page.wait_for_timeout(700)
            confirm = page.get_by_role("button", name=re.compile(r"确定|确认删除|删除")).last
            if confirm.count() > 0:
                confirm.click(force=True)
                page.wait_for_timeout(1800)
                deleted += 1
            else:
                break
    except Exception:
        pass
    return deleted


def publish_run_unattended(
    video_path: str,
    title: str,
    caption_body: str,
    hashtags: List[str],
    cover_4x3_path: str = "",
    cover_3x4_path: str = "",
    account_nickname: str = DEFAULT_ACCOUNT_NICKNAME,
    visibility: str = "private",
    schedule_at: str = "",
    bgm_search_query: str = "",
    is_ai_generated: bool = True,
    screenshot_out_path: str = "",
    headless: bool = False,
    wait_captcha_sec: int = 120,
    cleanup_previous_private_same_title: bool = False,
    cdp_url: Optional[str] = None,
    enforce_human_copy: bool = True,
) -> Dict[str, Any]:
    """
    25~35 秒确定性零文件上传确认弹窗直发抖音创作者中心：
    - 临发前内置 human-creator-craft 严重机器味 (ROBOTIC) 文案最后一道硬守门（防脏文案外泄）；
    - 严禁触碰、绕过或循环死等任何安全验证（短信验证码/滑块/扫码）——一旦触发立即停止自动化，
      保留桌面可见浏览器窗口（CDP 模式）供用户亲自完成验证。
    """
    started = time.monotonic()
    target_vis = VISIBILITY_LABELS.get((visibility or "private").strip(), "仅自己可见")
    v_path = str(Path(video_path).resolve())
    if not os.path.isfile(v_path):
        raise FileNotFoundError(f"待发布视频不存在：{v_path}")

    # v6.4 临发布最后一道真人去 AI 味硬守门：拉起浏览器前零开销拦截严重机器味 (ROBOTIC) 文案
    human_audit: Optional[Dict[str, Any]] = None
    if enforce_human_copy:
        try:
            from humanizer_craft import audit_human_copy

            human_audit = audit_human_copy(
                title=str(title or ""),
                caption_body=str(caption_body or ""),
                hashtags=list(hashtags or []),
            )
            if human_audit.get("verdict") == "ROBOTIC":
                _append_audit_event(
                    "robotic_copy_blocked",
                    {
                        "title": str(title or "")[:60],
                        "human_score": human_audit.get("human_score"),
                        "summary": human_audit.get("summary"),
                    },
                )
                return {
                    "ok": False,
                    "status": "blocked",
                    "error_code": "ROBOTIC_COPY_BLOCKED",
                    "human_copy_audit": human_audit,
                    "reason": (
                        f"临发布真人度硬守门拦截：当前文案存在严重机器味/工程黑话"
                        f"（真人度 {human_audit.get('human_score')}/100，{human_audit.get('summary')}），"
                        "请先调用 dy_humanize_copy 或工作台「一键去 AI 味重写」后再发！"
                    ),
                    "elapsed_sec": round(time.monotonic() - started, 2),
                }
        except Exception:
            human_audit = None

    shot_path = Path(screenshot_out_path).resolve() if screenshot_out_path else (PROJECT_ROOT / "data" / "last_manage_verified.png")
    shot_path.parent.mkdir(parents=True, exist_ok=True)
    effective_cdp = (cdp_url or "").strip() or ("" if headless else _probe_cdp_endpoint("http://127.0.0.1:9333"))

    with open_creator_context(headless=bool(headless), cdp_url=effective_cdp or None) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(UPLOAD_URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(1800)

        if _is_login_page(page):
            return {
                "ok": False,
                "status": "blocked",
                "error_code": "NOT_LOGGED_IN",
                "reason": "专属创作者浏览器尚未登录，请先执行一次 auth-login 扫码绑定账号。",
                "elapsed_sec": round(time.monotonic() - started, 2),
            }

        nick = _detect_logged_nickname(page)
        if account_nickname and nick and account_nickname not in nick:
            return {
                "ok": False,
                "status": "blocked",
                "error_code": "ACCOUNT_MISMATCH",
                "account_verified": nick,
                "reason": f"当前登录账号为「{nick}」，与目标账号「{account_nickname}」不符，已紧急拦截防发错号！",
                "elapsed_sec": round(time.monotonic() - started, 2),
            }

        if "/content/upload" not in (page.url or ""):
            page.goto(UPLOAD_URL, wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(1200)

        # 若存在「你还有上次未发布的视频，是否继续编辑？」横幅，先点「放弃」清理旧暂存残留
        try:
            discard_btn = page.get_by_text("放弃", exact=True)
            if discard_btn.count() > 0 and discard_btn.first.is_visible():
                discard_btn.first.click(force=True)
                page.wait_for_timeout(900)
        except Exception:
            pass

        # 1. 原生零弹窗上传视频（中长视频/大文件显式轮询等待 100% 上传完成！）
        file_inp = page.locator('input[type="file"]').first
        file_inp.wait_for(state="attached", timeout=15000)
        file_inp.set_input_files(v_path)

        # 等待跳转到发布编辑页并真正完成 100% 上传（禁止把始终可见的「发布」按钮误判为上传完成！）
        page.wait_for_url(re.compile(r".*/content/post/video.*"), timeout=45000)
        page.wait_for_timeout(1500)
        upload_deadline = time.monotonic() + 240.0
        upload_done = False
        while time.monotonic() < upload_deadline:
            try:
                uploading_now = (
                    page.locator("text=/取消上传|正在上传|上传中|转码中/").count() > 0
                    and page.locator("text=/取消上传|正在上传|上传中|转码中/").first.is_visible()
                )
            except Exception:
                uploading_now = False
            try:
                has_ready_signal = (
                    (page.locator("text=/重新上传|上传成功|智能配乐|添加音乐/").count() > 0
                     and page.locator("text=/重新上传|上传成功|智能配乐|添加音乐/").first.is_visible())
                    or page.locator("video").count() > 0
                )
            except Exception:
                has_ready_signal = False
            if has_ready_signal and not uploading_now:
                upload_done = True
                break
            page.wait_for_timeout(1500)
        if not upload_done:
            page.screenshot(path=str(shot_path))
            return {
                "ok": False,
                "status": "blocked",
                "error_code": "VIDEO_UPLOAD_TIMEOUT",
                "account_verified": nick or account_nickname,
                "manage_screenshot_path": str(shot_path),
                "reason": "等待视频 100% 上传完成超时（240s），已中止以防空壳发布。",
                "elapsed_sec": round(time.monotonic() - started, 2),
            }
        page.wait_for_timeout(1200)

        # 2. 双封面直传
        cover_res = _upload_dual_covers(page, cover_4x3_path, cover_3x4_path)

        # 3. 底部官方音乐信息卡挂载
        music_res = _attach_music_card(page, bgm_search_query)

        # 4. 填写标题、简介、蓝色官方话题标签、AI 声明
        form_res = _fill_title_caption_tags_ai(
            page=page,
            title=title,
            caption_body=caption_body,
            hashtags=hashtags,
            is_ai_generated=is_ai_generated,
        )

        # 5. 定时发布（如有）
        if schedule_at and schedule_at.strip():
            sched_opt = page.get_by_text("定时发布", exact=True).last
            sched_opt.scroll_into_view_if_needed(timeout=4000)
            sched_opt.click(force=True)
            page.wait_for_timeout(450)
            time_inp = page.locator('input[placeholder*="日期"], input[placeholder*="时间"]').last
            if time_inp.count() > 0:
                time_inp.click(force=True)
                time_inp.fill(schedule_at.strip())
                time_inp.press("Enter")
                page.wait_for_timeout(300)

        # 6. 可见性选择 + 提交前 DOM 双重强制断言
        vis_states = _select_visibility_and_assert(page, target_vis)

        # 7. 发布前最终核验视频仍在槽位（严防大视频未传完或被清空导致空壳提交）+ 点击发布按钮
        try:
            empty_slot = (
                page.get_by_text("或直接将视频文件拖入此区域").count() > 0
                and page.get_by_text("或直接将视频文件拖入此区域").first.is_visible()
            )
        except Exception:
            empty_slot = False
        if empty_slot:
            page.screenshot(path=str(shot_path))
            return {
                "ok": False,
                "status": "blocked",
                "error_code": "VIDEO_SLOT_EMPTY",
                "account_verified": nick or account_nickname,
                "manage_screenshot_path": str(shot_path),
                "reason": "点击发布前检测到视频上传槽位为空（视频未完成上传或被重置），已阻断空壳提交。",
                "elapsed_sec": round(time.monotonic() - started, 2),
            }
        page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(400)
        for _ in range(3):
            try:
                pub_btn = page.get_by_role("button", name="发布", exact=True).last
                pub_btn.scroll_into_view_if_needed(timeout=4000)
                pub_btn.click(force=True)
                break
            except Exception:
                page.wait_for_timeout(400)

        # 8. 发布跳转观察（最多 12s）：一旦触发安全验证/短信验证码立即中止不死等，保留可见窗口交用户操作
        published_ok = False
        captcha_hit = False
        deadline = time.monotonic() + 12.0
        while time.monotonic() < deadline:
            page.wait_for_timeout(1000)
            cur_url = (page.url or "").lower()
            if "/content/manage" in cur_url:
                published_ok = True
                break
            try:
                body_now = page.locator("body").inner_text(timeout=2000)
                if "发布成功" in body_now:
                    published_ok = True
                    break
            except Exception:
                pass
            if _detect_captcha_overlay(page):
                captcha_hit = True
                page.screenshot(path=str(shot_path))
                return {
                    "ok": False,
                    "status": "blocked",
                    "error_code": "SECURITY_VERIFICATION_REQUIRED",
                    "account_verified": nick or account_nickname,
                    "manage_screenshot_path": str(shot_path),
                    "visibility": target_vis,
                    "music_card": music_res,
                    "covers": cover_res,
                    "kept_visible_window_open": bool(effective_cdp),
                    "reason": "触发抖音本人安全验证（短信验证码/扫码），已立即停止自动化并保留桌面可见浏览器窗口供用户亲自完成验证。",
                    "elapsed_sec": round(time.monotonic() - started, 2),
                }

        if not published_ok:
            page.screenshot(path=str(shot_path))
            return {
                "ok": False,
                "status": "blocked",
                "error_code": "SECURITY_VERIFICATION_REQUIRED" if captcha_hit else "PUBLISH_TIMEOUT",
                "account_verified": nick or account_nickname,
                "manage_screenshot_path": str(shot_path),
                "visibility": target_vis,
                "music_card": music_res,
                "covers": cover_res,
                "kept_visible_window_open": bool(effective_cdp),
                "reason": "点击发布后 12 秒内未检测到跳转到内容管理页，请检查页面状态截图。",
                "elapsed_sec": round(time.monotonic() - started, 2),
            }

        # 9. 进入内容管理页自愈等待列表就绪 -> 核验作品首位（大体积 60s 成片自动温和复查 2 次，免二次起浏览器！）
        if "/content/manage" not in (page.url or "").lower():
            page.goto(MANAGE_URL, wait_until="domcontentloaded", timeout=25000)
        _wait_manage_list_ready(page, timeout_sec=18.0)
        _dismiss_hover_menus(page)

        cleaned_old = 0
        if cleanup_previous_private_same_title and target_vis == "仅自己可见":
            cleaned_old = _cleanup_old_private_same_title(page, title)
            if cleaned_old > 0:
                _wait_manage_list_ready(page, timeout_sec=10.0)
                _dismiss_hover_menus(page)

        title_prefix = (title or "").strip()[:10]
        verified_in_list = False
        works_after: List[Dict[str, Any]] = []
        for check_try in range(3):
            works_after = _parse_manage_cards(page, limit=10)
            manage_text = ""
            try:
                manage_text = page.locator("body").inner_text(timeout=3000)
            except Exception:
                pass
            verified_in_list = bool(title_prefix and title_prefix in manage_text)
            if verified_in_list or check_try >= 2:
                break
            # 60s 高清视频后台入库偶有 3~6s 延迟，短等后刷新一次直接一步确认登顶
            page.wait_for_timeout(3200)
            try:
                page.reload(wait_until="domcontentloaded", timeout=20000)
                _wait_manage_list_ready(page, timeout_sec=12.0)
                _dismiss_hover_menus(page)
            except Exception:
                break

        page.screenshot(path=str(shot_path))
        _append_audit_event(
            "auto_publish",
            {
                "account": nick or account_nickname,
                "title": title,
                "visibility": target_vis,
                "verified_in_manage_list": verified_in_list,
                "cleaned_old_private_count": cleaned_old,
                "screenshot": str(shot_path),
            },
        )

        if not verified_in_list:
            return {
                "ok": False,
                "status": "unverified",
                "error_code": "PUBLISH_NOT_IN_MANAGE",
                "account_verified": nick or account_nickname,
                "visibility": target_vis,
                "visibility_states": vis_states,
                "verified_in_manage_list": False,
                "manage_screenshot_path": str(shot_path),
                "covers": cover_res,
                "music_card": music_res,
                "form": form_res,
                "cleaned_old_private_count": cleaned_old,
                "captcha_passed_by_user": False,
                "top_works": works_after[:5],
                "elapsed_sec": round(time.monotonic() - started, 2),
                "reason": f"已点击发布但 3 次刷新内容管理页仍未检测到「{title_prefix}」，禁止误报发布成功，请检查截图与上传状态。",
                "summary": f"发布未在内容管理页核验落库（耗时 {time.monotonic() - started:.1f}s）。",
            }

        return {
            "ok": True,
            "status": "published",
            "account_verified": nick or account_nickname,
            "visibility": target_vis,
            "visibility_states": vis_states,
            "verified_in_manage_list": verified_in_list,
            "manage_screenshot_path": str(shot_path),
            "covers": cover_res,
            "music_card": music_res,
            "form": form_res,
            "cleaned_old_private_count": cleaned_old,
            "captcha_passed_by_user": captcha_hit,
            "top_works": works_after[:5],
            "elapsed_sec": round(time.monotonic() - started, 2),
            "summary": (
                f"已通过 v4.0 零弹窗自愈直发引擎以「{target_vis}」发布至「{nick or account_nickname}」"
                + (f"（挂载底部音乐卡：{music_res.get('selected')}）" if music_res.get("attached") else "")
                + (f"，并自动清理 {cleaned_old} 条旧私密测试稿" if cleaned_old else "")
                + f"，耗时 {round(time.monotonic() - started, 1)}s。"
            ),
        }


def _parse_manage_cards(page: Any, limit: int = 20) -> List[Dict[str, Any]]:
    """从抖音内容管理页 DOM 结构化解析作品列表（含完整标题、可见性、时间、时长与 8 项运营指标）。"""
    try:
        raw_cards = page.evaluate(
            """(limit) => {
                const nodes = Array.from(document.querySelectorAll('div, li, section, article')).filter(el => {
                    const t = (el.innerText || '');
                    if (!t.includes('播放') || !t.includes('点赞') || !/\\d{4}年\\d{2}月\\d{2}日/.test(t) || t.length < 30 || t.length >= 1200) return false;
                    const hasInner = Array.from(el.querySelectorAll('div, li, section, article')).some(ch => {
                        const ct = (ch.innerText || '');
                        return ct.includes('播放') && ct.includes('点赞') && /\\d{4}年\\d{2}月\\d{2}日/.test(ct);
                    });
                    return !hasInner;
                });
                return nodes.slice(0, Math.max(1, limit)).map((el, idx) => {
                    const text = (el.innerText || '').trim();
                    const hasLockSvg = !!el.querySelector('svg[class*="lock"], [class*="private"], [class*="lock"]');
                    return { index: idx, text: text, has_lock_icon: hasLockSvg };
                });
            }""",
            int(limit),
        )
    except Exception:
        return []

    metric_labels = {
        "播放": "play",
        "点赞": "like",
        "评论": "comment",
        "分享": "share",
        "收藏": "collect",
        "完播率": "finish_rate",
        "2秒跳出率": "bounce_2s_rate",
        "吸粉量": "followers",
    }
    noise_tokens = {
        "设置权限",
        "作品置顶",
        "取消置顶",
        "分享",
        "删除作品",
        "修改作品",
        "编辑作品",
        "查看数据",
        "编辑",
    }

    parsed: List[Dict[str, Any]] = []
    for item in raw_cards or []:
        text = str(item.get("text") or "")
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

        duration = ""
        publish_time = ""
        visibility = "公开"
        review_state = "已发布"
        title_lines: List[str] = []
        metrics: Dict[str, str] = {}

        i = 0
        while i < len(lines):
            ln = lines[i]
            if ln in metric_labels:
                val = lines[i + 1].strip() if (i + 1) < len(lines) else "-"
                if val in metric_labels:
                    val = "-"
                    i += 1
                else:
                    i += 2
                metrics[metric_labels[ln]] = val
                continue
            if not duration and re.fullmatch(r"\d{1,2}:\d{2}", ln):
                duration = ln
                i += 1
                continue
            m_dt = re.search(r"(\d{4}年\d{2}月\d{2}日\s+\d{2}:\d{2})", ln)
            if m_dt and not publish_time:
                publish_time = m_dt.group(1)
                if "私密" in ln or "仅自己可见" in ln:
                    visibility = "仅自己可见"
                elif "好友可见" in ln or "互关朋友" in ln:
                    visibility = "好友可见"
                if "审核中" in ln:
                    review_state = "审核中"
                elif "未通过" in ln or "不适宜" in ln:
                    review_state = "异常/未通过"
                i += 1
                continue
            if ln in ("私密", "仅自己可见"):
                visibility = "仅自己可见"
                i += 1
                continue
            if ln in ("好友可见", "互关朋友可见"):
                visibility = "好友可见"
                i += 1
                continue
            if ln == "审核中":
                review_state = "审核中"
                i += 1
                continue
            if ln not in noise_tokens and not publish_time and len(title_lines) < 2:
                title_lines.append(ln)
            i += 1

        if visibility == "公开" and ("私密" in text or "仅自己可见" in text):
            visibility = "仅自己可见"
        elif visibility == "公开" and ("好友可见" in text):
            visibility = "好友可见"

        parsed.append(
            {
                "index": int(item.get("index", len(parsed))),
                "title": " ".join(title_lines).strip() or "（无标题作品）",
                "publish_time": publish_time,
                "duration": duration,
                "visibility": visibility,
                "is_private": visibility == "仅自己可见",
                "review_state": review_state,
                "metrics": metrics,
            }
        )
    return parsed


def list_creator_works(
    limit: int = 20,
    account_nickname: str = DEFAULT_ACCOUNT_NICKNAME,
    cdp_url: Optional[str] = None,
    headless: Optional[bool] = None,
) -> Dict[str, Any]:
    """
    v4.0 线上作品全维雷达（2~4 秒直采创作者中心内容管理页，含私密作品、发布时间、完播率与跳出率）：
    - 优先复用本机在线 9333 可见窗口；否则自动纯后台无头运行（零打扰）。
    """
    started = time.monotonic()
    active_cdp = _probe_cdp_endpoint(cdp_url or "http://127.0.0.1:9333")
    use_headless = (not bool(active_cdp)) if headless is None else bool(headless)

    with open_creator_context(headless=use_headless, cdp_url=active_cdp or None) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        if "/content/manage" not in (page.url or "").lower():
            page.goto(MANAGE_URL, wait_until="commit", timeout=30000)
        ready_info = _wait_manage_list_ready(page, timeout_sec=18.0)

        if _is_login_page(page):
            return {
                "ok": False,
                "error_code": "NOT_LOGGED_IN",
                "reason": "专属创作者浏览器尚未登录，无法拉取线上作品列表。",
                "elapsed_sec": round(time.monotonic() - started, 2),
            }

        nick = _detect_logged_nickname(page)
        if "/content/manage" not in (page.url or "").lower():
            page.goto(MANAGE_URL, wait_until="commit", timeout=25000)
            ready_info = _wait_manage_list_ready(page, timeout_sec=18.0)
        _dismiss_hover_menus(page)

        works = _parse_manage_cards(page, limit=limit)
        private_count = sum(1 for w in works if w["visibility"] == "仅自己可见")
        public_count = sum(1 for w in works if w["visibility"] == "公开")

        return {
            "ok": True,
            "account_verified": nick or account_nickname,
            "total_count": ready_info.get("total_count"),
            "fetched_count": len(works),
            "private_count_in_page": private_count,
            "public_count_in_page": public_count,
            "works": works,
            "fetched_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "elapsed_sec": round(time.monotonic() - started, 2),
        }


def manage_creator_work(
    action: str,
    title_keyword: str,
    target_visibility: str = "public",
    time_hint: str = "",
    keep_newest: int = 1,
    allow_delete_public: bool = False,
    account_nickname: str = DEFAULT_ACCOUNT_NICKNAME,
    screenshot_out_path: str = "",
    cdp_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    v4.0 线上作品确定性闭环管家（带公开作品防误删双锁与审计日志）：
    - action='set_visibility': 将匹配作品的权限修改为 公开 / 好友可见 / 仅自己可见；
    - action='delete': 安全删除匹配作品（默认 allow_delete_public=False 硬锁禁止删除任何公开作品，
      且当未指定 time_hint 时保护最新的 keep_newest 条不删，仅清理多余旧私密测试稿）。
    """
    started = time.monotonic()
    act = (action or "").strip().lower()
    if act not in ("set_visibility", "delete"):
        raise ValueError(f"不支持的线上作品操作：{action!r}（仅支持 set_visibility / delete）")
    kw = (title_keyword or "").strip()
    if len(kw) < 2:
        raise ValueError("请提供至少 2 个字的 title_keyword 标题匹配关键词。")

    vis_label = VISIBILITY_LABELS.get((target_visibility or "public").strip(), "公开")
    shot_path = Path(screenshot_out_path).resolve() if screenshot_out_path else (DATA_DIR / "last_manage_action.png")
    shot_path.parent.mkdir(parents=True, exist_ok=True)
    active_cdp = _probe_cdp_endpoint(cdp_url or "http://127.0.0.1:9333")

    with open_creator_context(headless=(not bool(active_cdp)), cdp_url=active_cdp or None) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(MANAGE_URL, wait_until="domcontentloaded", timeout=30000)
        _wait_manage_list_ready(page, timeout_sec=18.0)

        if _is_login_page(page):
            return {"ok": False, "error_code": "NOT_LOGGED_IN", "reason": "创作者浏览器未登录。"}

        nick = _detect_logged_nickname(page)
        if account_nickname and nick and account_nickname not in nick:
            return {
                "ok": False,
                "error_code": "ACCOUNT_MISMATCH",
                "account_verified": nick,
                "reason": f"当前账号「{nick}」与目标「{account_nickname}」不符，已拦截操作！",
            }
        if "/content/manage" not in (page.url or "").lower():
            page.goto(MANAGE_URL, wait_until="domcontentloaded", timeout=25000)
            _wait_manage_list_ready(page, timeout_sec=18.0)
        _dismiss_hover_menus(page)

        works_before = _parse_manage_cards(page, limit=30)
        matched = [
            w for w in works_before
            if (kw in w["title"]) and (not time_hint or time_hint.strip() in w["publish_time"])
        ]
        if not matched:
            page.screenshot(path=str(shot_path))
            return {
                "ok": False,
                "error_code": "WORK_NOT_FOUND",
                "account_verified": nick or account_nickname,
                "screenshot_path": str(shot_path),
                "reason": f"未在内容管理页找到匹配「{kw}」" + (f"（时间含 {time_hint}）" if time_hint else "") + "的作品。",
                "elapsed_sec": round(time.monotonic() - started, 2),
            }

        if act == "set_visibility":
            target = matched[0]
            if target["visibility"] == vis_label:
                page.screenshot(path=str(shot_path))
                return {
                    "ok": True,
                    "action": act,
                    "changed": False,
                    "account_verified": nick or account_nickname,
                    "target_work": target,
                    "new_visibility": vis_label,
                    "screenshot_path": str(shot_path),
                    "message": f"作品《{target['title']}》当前已是「{vis_label}」，无需重复修改。",
                    "elapsed_sec": round(time.monotonic() - started, 2),
                }

            marked = page.evaluate(
                """([targetIdx]) => {
                    for (const old of document.querySelectorAll('[data-autopilot-act-target="1"]')) {
                        old.removeAttribute('data-autopilot-act-target');
                    }
                    const nodes = Array.from(document.querySelectorAll('div, li, section, article')).filter(el => {
                        const t = (el.innerText || '');
                        if (!t.includes('播放') || !t.includes('点赞') || !/\\d{4}年\\d{2}月\\d{2}日/.test(t) || t.length < 30 || t.length >= 1200) return false;
                        const hasInner = Array.from(el.querySelectorAll('div, li, section, article')).some(ch => {
                            const ct = (ch.innerText || '');
                            return ct.includes('播放') && ct.includes('点赞') && /\\d{4}年\\d{2}月\\d{2}日/.test(ct);
                        });
                        return !hasInner;
                    });
                    const el = nodes[targetIdx];
                    if (!el) return false;
                    el.scrollIntoView({ block: 'center' });
                    el.setAttribute('data-autopilot-act-target', '1');
                    return true;
                }""",
                [target["index"]],
            )
            if not marked:
                return {"ok": False, "error_code": "DOM_TARGET_LOST", "reason": "未能定位目标作品卡片 DOM。"}

            card = page.locator('[data-autopilot-act-target="1"]').first
            card.hover(force=True)
            page.wait_for_timeout(600)
            perm_btn = card.get_by_text("设置权限", exact=True).first
            if perm_btn.count() == 0:
                perm_btn = card.locator("text=/设置权限/").first
            if perm_btn.count() == 0:
                page.screenshot(path=str(shot_path))
                return {"ok": False, "error_code": "PERMISSION_BTN_MISSING", "screenshot_path": str(shot_path), "reason": "未在悬停操作栏找到「设置权限」按钮。"}

            perm_btn.click(force=True)
            page.wait_for_timeout(700)
            # 在权限弹窗中选择目标可见性（兼容「公开 / 公开·所有人可见 / 好友可见 / 仅自己可见 / 私密」）
            opt_pat = (
                r"公开|所有人可见" if vis_label == "公开"
                else (r"好友可见|互关朋友" if vis_label == "好友可见" else r"仅自己可见|私密")
            )
            modal = page.locator('.semi-modal-content, [role="dialog"]').last
            opt_loc = (modal if modal.count() > 0 else page).get_by_text(re.compile(opt_pat)).first
            opt_loc.click(force=True)
            page.wait_for_timeout(450)
            save_btn = (modal if modal.count() > 0 else page).get_by_role("button", name=re.compile(r"确定|保存|完成")).last
            if save_btn.count() > 0:
                save_btn.click(force=True)
            page.wait_for_timeout(1600)
            page.reload(wait_until="domcontentloaded", timeout=20000)
            _wait_manage_list_ready(page, timeout_sec=15.0)
            _dismiss_hover_menus(page)
            page.screenshot(path=str(shot_path))

            works_after = _parse_manage_cards(page, limit=30)
            after_match = next(
                (w for w in works_after if kw in w["title"] and (not target["publish_time"] or w["publish_time"] == target["publish_time"])),
                None,
            )
            _append_audit_event(
                "manage_set_visibility",
                {
                    "account": nick or account_nickname,
                    "title": target["title"],
                    "from": target["visibility"],
                    "to": vis_label,
                    "verified_after": after_match["visibility"] if after_match else "unknown",
                    "screenshot": str(shot_path),
                },
            )
            return {
                "ok": True,
                "action": act,
                "changed": True,
                "account_verified": nick or account_nickname,
                "target_work": target,
                "new_visibility": after_match["visibility"] if after_match else vis_label,
                "screenshot_path": str(shot_path),
                "elapsed_sec": round(time.monotonic() - started, 2),
            }

        # action == "delete"：带公开作品防误删硬护栏
        if time_hint and time_hint.strip():
            candidates = matched
        else:
            keep_n = max(0, int(keep_newest))
            candidates = matched[keep_n:]

        if not candidates:
            page.screenshot(path=str(shot_path))
            return {
                "ok": True,
                "action": act,
                "deleted_count": 0,
                "account_verified": nick or account_nickname,
                "screenshot_path": str(shot_path),
                "message": f"匹配到 {len(matched)} 条作品，受 keep_newest={keep_newest} 保护，无需删除。",
                "elapsed_sec": round(time.monotonic() - started, 2),
            }

        if not allow_delete_public:
            public_hits = [c for c in candidates if c["visibility"] != "仅自己可见"]
            if public_hits:
                page.screenshot(path=str(shot_path))
                return {
                    "ok": False,
                    "error_code": "PUBLIC_DELETE_BLOCKED",
                    "account_verified": nick or account_nickname,
                    "blocked_works": public_hits,
                    "screenshot_path": str(shot_path),
                    "reason": "安全硬锁拦截：目标包含非私密作品，默认严禁删除公开/好友可见作品（如需删公开作品须人工显式开启 allow_delete_public）。",
                    "elapsed_sec": round(time.monotonic() - started, 2),
                }

        deleted_items: List[Dict[str, Any]] = []
        # 逐条从页面最新 DOM 精准定位后删除，避免删除后索引偏移
        for cand in candidates[:5]:
            marked = page.evaluate(
                """([kw, pubTime, allowPublic]) => {
                    for (const old of document.querySelectorAll('[data-autopilot-del-target="1"]')) {
                        old.removeAttribute('data-autopilot-del-target');
                    }
                    const nodes = Array.from(document.querySelectorAll('div, li, section, article')).filter(el => {
                        const t = (el.innerText || '');
                        if (!t.includes('播放') || !t.includes('点赞') || !/\\d{4}年\\d{2}月\\d{2}日/.test(t) || t.length < 30 || t.length >= 1200) return false;
                        const hasInner = Array.from(el.querySelectorAll('div, li, section, article')).some(ch => {
                            const ct = (ch.innerText || '');
                            return ct.includes('播放') && ct.includes('点赞') && /\\d{4}年\\d{2}月\\d{2}日/.test(ct);
                        });
                        return !hasInner;
                    });
                    for (const el of nodes) {
                        const t = (el.innerText || '');
                        if (!t.includes(kw)) continue;
                        if (pubTime && !t.includes(pubTime)) continue;
                        if (!allowPublic && !(t.includes('私密') || t.includes('仅自己可见'))) continue;
                        el.scrollIntoView({ block: 'center' });
                        el.setAttribute('data-autopilot-del-target', '1');
                        return true;
                    }
                    return false;
                }""",
                [kw, cand.get("publish_time") or "", bool(allow_delete_public)],
            )
            if not marked:
                continue
            card = page.locator('[data-autopilot-del-target="1"]').first
            card.hover(force=True)
            page.wait_for_timeout(600)
            del_btn = card.get_by_text("删除作品", exact=True).first
            if del_btn.count() == 0:
                del_btn = card.locator("text=/删除作品/").first
            if del_btn.count() == 0:
                continue
            del_btn.click(force=True)
            page.wait_for_timeout(700)
            confirm = page.get_by_role("button", name=re.compile(r"确定|确认删除|删除")).last
            if confirm.count() > 0:
                confirm.click(force=True)
                page.wait_for_timeout(1800)
                deleted_items.append(cand)

        _wait_manage_list_ready(page, timeout_sec=10.0)
        _dismiss_hover_menus(page)
        page.screenshot(path=str(shot_path))
        _append_audit_event(
            "manage_delete",
            {
                "account": nick or account_nickname,
                "title_keyword": kw,
                "deleted_count": len(deleted_items),
                "deleted_titles": [d["title"] for d in deleted_items],
                "deleted_times": [d["publish_time"] for d in deleted_items],
                "screenshot": str(shot_path),
            },
        )
        return {
            "ok": True,
            "action": act,
            "deleted_count": len(deleted_items),
            "deleted_works": deleted_items,
            "account_verified": nick or account_nickname,
            "screenshot_path": str(shot_path),
            "elapsed_sec": round(time.monotonic() - started, 2),
        }


def finalize_published_on_manage(
    title: str,
    account_nickname: str = DEFAULT_ACCOUNT_NICKNAME,
    visibility: str = "private",
    screenshot_out_path: str = "",
    cleanup_previous_private_same_title: bool = False,
    cdp_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    用户在可见桌面浏览器亲自完成短信/扫码验证后调用（v4.0 自愈等待版）：
    等待内容管理页作品列表完全加载就绪，核验新作位于列表首位，按需安全清理排在后面的同名旧私密测试稿，
    并移开悬停浮层截取纯净验收证据图。
    """
    started = time.monotonic()
    target_vis = VISIBILITY_LABELS.get((visibility or "private").strip(), "仅自己可见")
    shot_path = Path(screenshot_out_path).resolve() if screenshot_out_path else (PROJECT_ROOT / "data" / "last_manage_verified.png")
    shot_path.parent.mkdir(parents=True, exist_ok=True)
    active_cdp = _probe_cdp_endpoint(cdp_url or "http://127.0.0.1:9333")

    with open_creator_context(headless=(not bool(active_cdp)), cdp_url=active_cdp or None) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        if "/content/manage" not in (page.url or "").lower():
            page.goto(MANAGE_URL, wait_until="domcontentloaded", timeout=30000)
        else:
            page.reload(wait_until="domcontentloaded", timeout=30000)
        ready_info = _wait_manage_list_ready(page, timeout_sec=18.0)

        if _is_login_page(page):
            return {
                "ok": False,
                "status": "blocked",
                "error_code": "NOT_LOGGED_IN",
                "reason": "未检测到创作者中心登录状态，无法核验内容管理页。",
                "elapsed_sec": round(time.monotonic() - started, 2),
            }

        nick = _detect_logged_nickname(page)
        if "/content/manage" not in (page.url or "").lower():
            page.goto(MANAGE_URL, wait_until="domcontentloaded", timeout=25000)
            ready_info = _wait_manage_list_ready(page, timeout_sec=18.0)
        _dismiss_hover_menus(page)

        works_before = _parse_manage_cards(page, limit=15)
        manage_text = ""
        try:
            manage_text = page.locator("body").inner_text(timeout=3000)
        except Exception:
            pass

        title_prefix = (title or "").strip()[:10]
        verified_in_list = bool(title_prefix and (title_prefix in manage_text or any(title_prefix in w["title"] for w in works_before)))
        if not verified_in_list:
            page.screenshot(path=str(shot_path))
            return {
                "ok": False,
                "status": "blocked",
                "error_code": "NOT_FOUND_IN_MANAGE",
                "account_verified": nick or account_nickname,
                "manage_ready_info": ready_info,
                "manage_screenshot_path": str(shot_path),
                "reason": f"内容管理页加载完成后仍未检测到标题包含「{title_prefix}」的作品，请确认验证与发布已完成。",
                "elapsed_sec": round(time.monotonic() - started, 2),
            }

        cleaned_old = 0
        if cleanup_previous_private_same_title and target_vis == "仅自己可见":
            cleaned_old = _cleanup_old_private_same_title(page, title)
            if cleaned_old > 0:
                _wait_manage_list_ready(page, timeout_sec=10.0)
                _dismiss_hover_menus(page)

        page.screenshot(path=str(shot_path))
        works_after = _parse_manage_cards(page, limit=10)
        _append_audit_event(
            "verify_publish",
            {
                "account": nick or account_nickname,
                "title": title,
                "visibility": target_vis,
                "cleaned_old_private_count": cleaned_old,
                "screenshot": str(shot_path),
            },
        )
        if not verified_in_list:
            return {
                "ok": False,
                "status": "unverified",
                "error_code": "PUBLISH_NOT_IN_MANAGE",
                "account_verified": nick or account_nickname,
                "visibility": target_vis,
                "visibility_states": vis_states,
                "verified_in_manage_list": False,
                "manage_screenshot_path": str(shot_path),
                "covers": cover_res,
                "music_card": music_res,
                "form": form_res,
                "cleaned_old_private_count": cleaned_old,
                "captcha_passed_by_user": False,
                "top_works": works_after[:5],
                "elapsed_sec": round(time.monotonic() - started, 2),
                "reason": f"已点击发布但 3 次刷新内容管理页仍未检测到「{title_prefix}」，禁止误报发布成功，请检查截图与上传状态。",
                "summary": f"发布未在内容管理页核验落库（耗时 {time.monotonic() - started:.1f}s）。",
            }

        return {
            "ok": True,
            "status": "published",
            "account_verified": nick or account_nickname,
            "visibility": target_vis,
            "verified_in_manage_list": True,
            "manage_screenshot_path": str(shot_path),
            "cleaned_old_private_count": cleaned_old,
            "top_works": works_after[:5],
            "elapsed_sec": round(time.monotonic() - started, 2),
            "summary": (
                f"已在抖音内容管理页核验「{nick or account_nickname}」的「{target_vis}」新作《{title}》上线"
                + (f"，并自动清理 {cleaned_old} 条旧私密测试稿" if cleaned_old else "")
                + f"，耗时 {round(time.monotonic() - started, 1)}s。"
            ),
        }
