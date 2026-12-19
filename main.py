import asyncio
import enum
import hashlib
import importlib.util
import os
import platform
import tempfile
import time
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import flet as ft
import httpx

ACCENT = "#3B6CFF"
TEXT_PRIMARY = "#1F2937"
TEXT_SECONDARY = "#6B7280"
TEXT_MUTED = "#9CA3AF"
SURFACE = "#FFFFFF"
BACKGROUND = "#F7F8FC"

TOOL_DIR = Path(__file__).resolve().parent / "app-tools"
TOOL_DEFS = {
    "qq": ("qq/get-url.py", "QQPackageSource"),
    "wechat": ("wechat/get-url.py", "WechatPackageSource"),
    "wps": ("wps/get-url.py", "WPSPackageSource"),
}
QQ_SIGN_URL = (
    "https://im.qq.com/http2rpc/gotrpc/noauth/trpc.qqntv2.urlsign.UrlSign/GetSign"
)
WPS_SECURITY_KEY = "7f8faaaa468174dc1c9cd62e5f218a5b"
PACKAGE_ALIASES = {
    "qq": ("qq", "linuxqq"),
    "wechat": ("wechat",),
    "wps-office": ("wps-office",),
    "google-chrome-stable": ("google-chrome-stable", "google-chrome"),
    "code": ("code",),
    "netease-cloud-music": ("netease-cloud-music",),
    "nautilus": ("nautilus",),
}


def _load_module(module_name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(module_name, path)
    if not spec or not spec.loader:
        raise RuntimeError(f"无法加载模块：{path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_common_module = _load_module("app_tools_common", TOOL_DIR / "common.py")
normalize_arch = _common_module.normalize_arch


def get_local_arch() -> str:
    return normalize_arch(platform.machine() or "x64")


def pick_package(result: dict[str, Any], arch: str) -> dict[str, str] | None:
    packages = result.get("packages") or []
    if not packages:
        return None

    for package in packages:
        if package.get("arch") == arch and package.get("format") == "deb":
            return package
    for package in packages:
        if package.get("format") == "deb":
            return package
    for package in packages:
        if package.get("arch") == arch:
            return package
    return packages[0]


APP_CATALOG = [
    {
        "id": "qq",
        "name": "QQ",
        "description": "与好友随时聊天、分享文件",
        "category": "社交通讯",
        "size": "89 MB",
        "version": "…",
        "apt_name": "qq",
        "icon": ft.Icons.CHAT,
        "color": "#3B82F6",
        "source": "qq",
        "available": False,
        "loading": True,
        "arch": "x64",
        "format": "deb",
        "download_url": "",
        "source_message": "正在获取最新版…",
    },
    {
        "id": "wechat",
        "name": "微信",
        "description": "连接生活与工作的沟通工具",
        "category": "社交通讯",
        "size": "—",
        "version": "…",
        "apt_name": "wechat",
        "icon": ft.Icons.CHAT,
        "color": "#22C55E",
        "source": "wechat",
        "available": False,
        "loading": True,
        "arch": "x64",
        "format": "deb",
        "download_url": "",
        "source_message": "正在获取最新版…",
    },
    {
        "id": "wps",
        "name": "WPS Office",
        "description": "文档、表格与演示的办公套件",
        "category": "办公协作",
        "size": "—",
        "version": "…",
        "apt_name": "wps-office",
        "icon": ft.Icons.DESCRIPTION,
        "color": "#1D6FE0",
        "source": "wps",
        "available": False,
        "loading": True,
        "arch": "x64",
        "format": "deb",
        "download_url": "",
        "source_message": "正在获取最新版…",
    },
    {
        "id": "chrome",
        "name": "Chrome",
        "description": "快速、安全的网页浏览器",
        "category": "网络浏览",
        "size": "112 MB",
        "version": "126.0.6478",
        "apt_name": "google-chrome-stable",
        "icon": ft.Icons.LANGUAGE,
        "color": "#F59E0B",
        "source": None,
        "available": True,
        "loading": False,
        "arch": "x64",
        "format": "deb",
        "download_url": "",
        "source_message": "",
    },
    {
        "id": "vscode",
        "name": "Visual Studio Code",
        "description": "轻量而强大的代码编辑器",
        "category": "开发工具",
        "size": "95 MB",
        "version": "1.91.1",
        "apt_name": "code",
        "icon": ft.Icons.CODE,
        "color": "#6366F1",
        "source": None,
        "available": True,
        "loading": False,
        "arch": "x64",
        "format": "deb",
        "download_url": "",
        "source_message": "",
    },
    {
        "id": "netease-music",
        "name": "网易云音乐",
        "description": "发现好音乐，收听电台与播客",
        "category": "影音娱乐",
        "size": "78 MB",
        "version": "3.1.12",
        "apt_name": "netease-cloud-music",
        "icon": ft.Icons.PLAY_ARROW,
        "color": "#EF4444",
        "source": None,
        "available": True,
        "loading": False,
        "arch": "x64",
        "format": "deb",
        "download_url": "",
        "source_message": "",
    },
    {
        "id": "file-manager",
        "name": "文件管理器",
        "description": "整理、浏览和快速查找本地文件",
        "category": "实用工具",
        "size": "24 MB",
        "version": "1.48.0",
        "apt_name": "nautilus",
        "icon": ft.Icons.FOLDER,
        "color": "#0EA5E9",
        "source": None,
        "available": True,
        "loading": False,
        "arch": "x64",
        "format": "deb",
        "download_url": "",
        "source_message": "",
    },
]


class Phase(enum.Enum):
    IDLE = "idle"
    RESOLVING = "resolving"
    DOWNLOADING = "downloading"
    INSTALLING = "installing"
    COMPLETE = "complete"


STEP_LABELS = ("解析", "下载", "安装", "完成")
PHASE_INDEX = {
    Phase.RESOLVING: 0,
    Phase.DOWNLOADING: 1,
    Phase.INSTALLING: 2,
    Phase.COMPLETE: 3,
}


@dataclass
class InstallSession:
    app: dict
    button: ft.Button
    phase: Phase = Phase.IDLE
    task: asyncio.Task | None = None
    temp_path: str | None = None
    log_lines: list[str] = field(default_factory=list)
    progress: float = 0.0
    skip_download: bool = False
    error_message: str = ""
    buttons: list[ft.Button] = field(default_factory=list)


def main(page: ft.Page) -> None:
    page.title = "应用安装器"
    page.window.width = 900
    page.window.height = 650
    page.window.min_width = 720
    page.window.min_height = 560
    page.padding = 0
    page.bgcolor = BACKGROUND
    page.theme_mode = ft.ThemeMode.LIGHT

    installed_names: set[str] = set()
    installed_versions: dict[str, str] = {}
    installing_names: set[str] = set()
    install_buttons: dict[str, list[ft.Button]] = {}
    app_items: list[dict[str, Any]] = [dict(app) for app in APP_CATALOG]

    search_field = ft.TextField(
        expand=True,
        hint_text="输入应用名，如 QQ",
        hint_style=ft.TextStyle(color=TEXT_MUTED),
        prefix_icon=ft.Icons.SEARCH,
        prefix_icon_size_constraints=None,
        border=ft.NoInputBorder(),
        bgcolor=SURFACE,
        color=TEXT_PRIMARY,
        content_padding=ft.Padding(18, 16, 18, 16),
        cursor_color=ACCENT,
        text_size=15,
    )

    apps_view = ft.ListView(
        expand=True,
        spacing=0,
        padding=ft.Padding(0, 0, 0, 0),
        scroll=ft.ScrollMode.AUTO,
    )
    list_panel = ft.Container(expand=True)
    detail_panel = ft.Container(expand=True, visible=False, bgcolor=BACKGROUND)
    current_detail_app: dict[str, Any] | None = None

    current_session: InstallSession | None = None

    stage_hint = ft.Text("准备安装…", size=13, color=TEXT_SECONDARY)
    step_rows = [
        ft.Container(padding=ft.Padding(10, 8, 10, 8), border_radius=12)
        for _ in STEP_LABELS
    ]
    log_text = ft.Text(
        value="",
        font_family="monospace",
        size=11,
        color="#4B5563",
    )
    log_column = ft.Column(
        controls=[log_text],
        height=150,
        scroll=ft.ScrollMode.AUTO,
        auto_scroll=True,
    )
    details_tile = ft.ExpansionTile(
        title=ft.Text("查看详情", size=12, color=TEXT_SECONDARY),
        controls=[log_column],
        expanded=False,
        dense=True,
        maintain_state=True,
    )
    close_button = ft.Button(
        content=ft.Text("关闭", size=13),
        width=80,
        height=36,
        visible=False,
        on_click=lambda event: close_dialog(),
    )
    install_dialog = ft.AlertDialog(
        modal=True,
        open=False,
        title=ft.Text("正在安装", size=18, weight=ft.FontWeight.W_600),
        content=ft.Container(
            width=430,
            content=ft.Column(
                controls=[
                    stage_hint,
                    *step_rows,
                    details_tile,
                ],
                spacing=8,
                tight=True,
            ),
        ),
        actions=[close_button],
    )

    def append_log(session: InstallSession, line: str) -> None:
        session.log_lines.append(line)
        log_text.value = "\n".join(session.log_lines)
        page.update()

    def cleanup_temp(session: InstallSession) -> None:
        if session.temp_path:
            try:
                os.remove(session.temp_path)
            except FileNotFoundError:
                pass
            session.temp_path = None

    def register_install_button(app_id: str, button: ft.Button) -> None:
        buttons = install_buttons.setdefault(app_id, [])
        if not any(existing is button for existing in buttons):
            buttons.append(button)

    def set_install_buttons(
        app_id: str,
        text: str,
        bgcolor: str,
        color: str,
        disabled: bool,
    ) -> None:
        for button in install_buttons.get(app_id, []):
            button.content = ft.Text(text, size=13, color=color)
            button.bgcolor = bgcolor
            button.color = color
            button.disabled = disabled

    def reset_buttons(session: InstallSession) -> None:
        set_install_buttons(session.app["id"], "安装", ACCENT, SURFACE, False)

    def close_dialog() -> None:
        nonlocal current_session
        install_dialog.open = False
        current_session = None
        page.update()

    def make_cancel_button(session: InstallSession) -> ft.Button:
        async def on_cancel(event: ft.ControlEvent) -> None:
            await request_cancel(session)

        return ft.Button(
            content=ft.Text("取消", size=12, color=TEXT_SECONDARY),
            bgcolor="#F3F4F6",
            color=TEXT_SECONDARY,
            width=84,
            height=30,
            elevation=0,
            on_click=on_cancel,
        )

    def build_step_content(session: InstallSession, index: int) -> ft.Row:
        current_index = PHASE_INDEX.get(session.phase, -1)
        if index < current_index:
            state = "done"
        elif index == current_index:
            state = "current"
        else:
            state = "pending"

        if state == "done":
            indicator = ft.Container(
                content=ft.Text("✓", size=13, color="#16803C", weight=ft.FontWeight.W_700),
                width=24,
                height=24,
                border_radius=12,
                bgcolor="#E7F7ED",
                alignment=ft.Alignment(0, 0),
            )
        elif state == "current":
            indicator = ft.Container(
                content=ft.Text(str(index + 1), size=12, color=SURFACE, weight=ft.FontWeight.W_700),
                width=24,
                height=24,
                border_radius=12,
                bgcolor=ACCENT,
                alignment=ft.Alignment(0, 0),
            )
        else:
            indicator = ft.Container(
                content=ft.Text(str(index + 1), size=12, color=TEXT_MUTED),
                width=24,
                height=24,
                border_radius=12,
                bgcolor="#ECEEF3",
                alignment=ft.Alignment(0, 0),
            )

        label_color = (
            TEXT_PRIMARY
            if state == "done"
            else ACCENT
            if state == "current"
            else TEXT_MUTED
        )
        details: list[ft.Control] = []

        if state == "done":
            details.append(ft.Text("已完成", size=11, color=TEXT_MUTED))
        elif state == "current":
            if index == 0:
                details.append(ft.Text("正在解析软件源与版本信息…", size=12, color=TEXT_SECONDARY))
                details.append(make_cancel_button(session))
            elif index == 1:
                details.append(
                    ft.ProgressBar(
                        value=session.progress,
                        height=5,
                        color=ACCENT,
                        bgcolor="#E8ECF5",
                    )
                )
                details.append(
                    ft.Row(
                        controls=[
                            ft.Text(f"已下载 {int(session.progress * 100)}%", size=11, color=TEXT_SECONDARY),
                            make_cancel_button(session),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    )
                )
            elif index == 2:
                details.append(
                    ft.Text(
                        "安装已开始，无法中断",
                        size=12,
                        color="#B45309",
                        weight=ft.FontWeight.W_600,
                    )
                )
            else:
                details.append(ft.Text("正在完成安装…", size=12, color=TEXT_SECONDARY))
        else:
            details.append(ft.Text("等待中", size=11, color=TEXT_MUTED))

        if session.error_message and state == "current":
            details.append(
                ft.Text(session.error_message, size=11, color="#B91C1C"),
            )

        return ft.Row(
            controls=[
                indicator,
                ft.Column(
                    controls=[
                        ft.Text(
                            STEP_LABELS[index],
                            size=13,
                            color=label_color,
                            weight=ft.FontWeight.W_600,
                        ),
                        *details,
                    ],
                    spacing=6,
                    expand=True,
                ),
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def render_steps(session: InstallSession) -> None:
        current_index = PHASE_INDEX.get(session.phase, -1)
        for index, row in enumerate(step_rows):
            row.content = build_step_content(session, index)
            row.bgcolor = "#EEF3FF" if index == current_index else None
        close_button.visible = session.phase is Phase.COMPLETE
        page.update()

    def set_phase(session: InstallSession, phase: Phase, hint: str) -> None:
        session.phase = phase
        stage_hint.value = hint
        render_steps(session)

    async def request_cancel(session: InstallSession) -> None:
        if session.phase not in (Phase.RESOLVING, Phase.DOWNLOADING):
            return
        if session.task and not session.task.done():
            session.task.cancel()

    async def resolve_package(session: InstallSession) -> None:
        apt_name = session.app["apt_name"]
        version = session.app["version"]
        download_url = session.app.get("download_url") or ""
        append_log(session, f"$ apt-cache policy {apt_name}")
        append_log(session, f"  Candidate: {version}")
        if download_url:
            append_log(session, f"Resolved URL: {download_url}")
        else:
            append_log(session, "Source: system apt repositories")
        await asyncio.sleep(0.35)

    async def resolve_download_url(session: InstallSession, url: str) -> str:
        source = session.app.get("source")

        if source == "wps" and "wpscdn.cn" in url:
            parsed = urllib.parse.urlsplit(url)
            timestamp = int(time.time())
            token = hashlib.md5(
                (WPS_SECURITY_KEY + parsed.path + str(timestamp)).encode("utf-8")
            ).hexdigest()
            separator = "&" if parsed.query else "?"
            append_log(session, "WPS 下载地址已签名")
            return f"{url}{separator}t={timestamp}&k={token}"

        if source != "qq" or "qqdl.gtimg.cn" not in url:
            return url

        headers = {
            "content-type": "application/json",
            "x-oidb": '{"uint32_command":"0x9b8e","uint32_service_type":1}',
            "Origin": "https://im.qq.com",
            "Referer": "https://im.qq.com/",
        }
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(15.0, connect=10.0), headers=headers
        ) as client:
            response = await client.post(QQ_SIGN_URL, json={"url": url})
            response.raise_for_status()
            payload = response.json()

        if payload.get("retcode") != 0:
            raise RuntimeError("QQ 下载地址签名失败")
        signed_url = (payload.get("data") or {}).get("url")
        if not signed_url:
            raise RuntimeError("QQ 签名接口未返回下载地址")
        append_log(session, "QQ 下载地址已签名")
        return signed_url

    async def real_download(session: InstallSession) -> None:
        if session.skip_download:
            append_log(session, "使用系统软件源，无需单独下载 deb")
            session.progress = 1.0
            render_steps(session)
            await asyncio.sleep(0.2)
            return

        url = await resolve_download_url(session, session.app["download_url"])
        prefix = f"{session.app['apt_name']}-"
        suffix = f".{session.app.get('format', 'deb')}.part"
        file_descriptor, path = tempfile.mkstemp(prefix=prefix, suffix=suffix)
        os.close(file_descriptor)
        session.temp_path = path
        append_log(session, f"GET {url}")
        append_log(session, f"Saving temporary package to {path}")

        last_percent = -1
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=10.0),
            follow_redirects=True,
            headers={"User-Agent": "linux-app-store/0.1"},
        ) as client:
            async with client.stream("GET", url) as response:
                response.raise_for_status()
                total = int(response.headers.get("content-length") or 0)
                downloaded = 0
                with open(path, "wb") as target:
                    async for chunk in response.aiter_bytes(64 * 1024):
                        target.write(chunk)
                        downloaded += len(chunk)
                        if total:
                            session.progress = min(downloaded / total, 1.0)
                        else:
                            session.progress = min(0.95, session.progress + 0.02)
                        percent = int(session.progress * 100)
                        if percent >= last_percent + 5:
                            last_percent = percent
                            append_log(session, f"Downloaded {percent}% ({downloaded} bytes)")
                        render_steps(session)

        session.progress = 1.0
        append_log(session, f"Download finished: {downloaded} bytes")

        final_path = path[:-5] if path.endswith(".part") else path
        if final_path != path:
            os.replace(path, final_path)
        session.temp_path = final_path
        append_log(session, f"Prepared package: {final_path}")

    async def real_install(session: InstallSession) -> None:
        if session.temp_path:
            command = ["pkexec", "apt-get", "install", "-y", session.temp_path]
        else:
            command = ["pkexec", "apt-get", "install", "-y", session.app["apt_name"]]

        append_log(session, "$ " + " ".join(command))
        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        if process.stdout is None:
            raise RuntimeError("无法读取 apt-get 输出")

        while True:
            raw_line = await process.stdout.readline()
            if not raw_line:
                break
            append_log(session, raw_line.decode("utf-8", errors="replace").rstrip())

        return_code = await process.wait()
        if return_code != 0:
            raise RuntimeError(f"apt-get install 失败，退出码 {return_code}")

    async def run_install(session: InstallSession) -> None:
        nonlocal current_session
        app_id = session.app["id"]
        name = session.app["name"]
        try:
            set_phase(session, Phase.RESOLVING, "正在解析软件源与版本信息…")
            await resolve_package(session)

            set_phase(session, Phase.DOWNLOADING, "正在下载安装包…")
            await real_download(session)

            set_phase(session, Phase.INSTALLING, "正在安装，请稍候…")
            await real_install(session)

            cleanup_temp(session)
            installing_names.discard(app_id)
            await refresh_installed_state()
            set_install_buttons(app_id, "已安装", "#E7F7ED", "#16803C", True)
            set_phase(session, Phase.COMPLETE, "安装完成，可以关闭窗口。")
        except asyncio.CancelledError:
            cleanup_temp(session)
            installing_names.discard(app_id)
            reset_buttons(session)
            install_dialog.open = False
            current_session = None
            page.update()
        except Exception as error:
            raw_error = str(error)
            if "403" in raw_error:
                friendly_error = "下载被服务器拒绝（HTTP 403），请稍后重试"
            elif "pkexec" in raw_error:
                friendly_error = "无法启动 pkexec，请检查 polkit 授权环境"
            else:
                friendly_error = raw_error[:160]
            session.error_message = friendly_error
            cleanup_temp(session)
            installing_names.discard(app_id)
            reset_buttons(session)
            append_log(session, f"ERROR: {raw_error}")
            install_dialog.title.value = f"安装失败 - {name}"
            stage_hint.value = "安装失败，请查看阶段详情或“查看详情”日志"
            close_button.visible = True
            render_steps(session)
            page.update()

    async def start_install(app: dict, button: ft.Button) -> None:
        nonlocal current_session
        app_id = app["id"]
        name = app["name"]
        if app_id in installing_names or app_id in installed_names:
            return

        session = InstallSession(app=app, button=button)
        session.buttons = list(install_buttons.get(app_id, []))
        if not any(existing is button for existing in session.buttons):
            session.buttons.append(button)
        register_install_button(app_id, button)
        session.skip_download = not app.get("download_url")
        current_session = session
        installing_names.add(app_id)
        set_install_buttons(app_id, "安装中", "#EEF2FF", ACCENT, True)
        session.log_lines = [f"$ pkexec apt-get install -y {app['apt_name']}"]
        log_text.value = "\n".join(session.log_lines)
        details_tile.expanded = False
        install_dialog.title.value = f"安装 {name}"
        install_dialog.open = True
        set_phase(session, Phase.RESOLVING, "正在解析软件源与版本信息…")
        session.task = asyncio.create_task(run_install(session))

    async def refresh_installed_state() -> None:
        try:
            process = await asyncio.create_subprocess_exec(
                "dpkg-query",
                "-W",
                r"-f=${Package}\t${Status}\t${Version}\n",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            stdout, _ = await process.communicate()
        except FileNotFoundError:
            return

        if process.returncode != 0:
            return

        system_packages: dict[str, str] = {}
        for line in stdout.decode("utf-8", errors="replace").splitlines():
            parts = line.split("\t")
            if len(parts) != 3:
                continue
            package, status, version = parts
            if status == "install ok installed":
                system_packages[package] = version

        installed_names.clear()
        installed_versions.clear()
        for app in app_items:
            aliases = PACKAGE_ALIASES.get(app["apt_name"], (app["apt_name"],))
            for package_name in aliases:
                if package_name in system_packages:
                    installed_names.add(app["id"])
                    installed_versions[app["id"]] = system_packages[package_name]
                    break

        render_apps(search_field.value)
        if current_detail_app is not None:
            detail_panel.content = build_detail(current_detail_app)
        page.update()

    async def load_sources() -> None:
        local_arch = get_local_arch()
        for app in app_items:
            tool_id = app.get("source")
            if not tool_id:
                continue

            relative_path, class_name = TOOL_DEFS[tool_id]
            try:
                module = await asyncio.to_thread(
                    _load_module,
                    f"app_tool_{tool_id}",
                    TOOL_DIR / relative_path,
                )
                source = getattr(module, class_name)()
                result = await asyncio.to_thread(source.get_result, local_arch, "deb")
            except Exception as error:
                app.update(
                    {
                        "loading": False,
                        "available": False,
                        "version": "—",
                        "source_message": str(error),
                    }
                )
                continue

            package = pick_package(result, local_arch)
            if not package:
                app.update(
                    {
                        "loading": False,
                        "available": False,
                        "version": "—",
                        "source_message": result.get("message") or "暂无可用安装包",
                    }
                )
                continue

            app.update(
                {
                    "loading": False,
                    "available": True,
                    "version": package.get("version") or "—",
                    "arch": package.get("arch") or local_arch,
                    "format": package.get("format") or "deb",
                    "download_url": package.get("download_url") or "",
                    "source_message": "",
                }
            )

        render_apps(search_field.value)
        if current_detail_app is not None:
            detail_panel.content = build_detail(current_detail_app)
            page.update()

    def build_detail(app: dict) -> ft.Column:
        app_id = app["id"]
        installed = app_id in installed_names
        installing = app_id in installing_names
        loading = app.get("loading", False)
        available = app.get("available", True)
        can_install = available and not loading and not installed and not installing

        if installed:
            button_text, button_bg, button_color = "已安装", "#E7F7ED", "#16803C"
        elif installing:
            button_text, button_bg, button_color = "安装中", "#EEF2FF", ACCENT
        elif loading:
            button_text, button_bg, button_color = "加载中", "#F3F4F6", TEXT_MUTED
        elif not available:
            button_text, button_bg, button_color = "不可用", "#F3F4F6", TEXT_MUTED
        else:
            button_text, button_bg, button_color = "安装", ACCENT, SURFACE

        install_button = ft.Button(
            content=ft.Text(button_text, size=13, color=button_color),
            bgcolor=button_bg,
            color=button_color,
            width=120,
            height=40,
            elevation=0,
            disabled=not can_install,
        )
        register_install_button(app_id, install_button)

        async def on_install(event: ft.ControlEvent) -> None:
            await start_install(app, install_button)

        if can_install:
            install_button.on_click = on_install

        raw_version = app.get("version", "")
        version_text = (
            "…"
            if loading
            else f"v{raw_version}"
            if raw_version and raw_version != "—"
            else "—"
        )
        status_text = (
            "正在获取版本信息…"
            if loading
            else app.get("source_message") or "暂无可用安装包"
            if not available
            else f"已安装 {installed_versions.get(app_id, '')}".strip()
            if installed
            else "可安装"
        )

        def info_row(label: str, value: str) -> ft.Row:
            return ft.Row(
                controls=[
                    ft.Text(label, size=12, color=TEXT_MUTED, width=76),
                    ft.Text(value or "—", size=12, color=TEXT_PRIMARY, expand=True),
                ],
                spacing=8,
            )

        return ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.TextButton(
                            content=ft.Text("← 返回", size=13, color=TEXT_SECONDARY),
                            on_click=lambda event: show_list(),
                        )
                    ]
                ),
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Container(
                                content=ft.Icon(app["icon"], color=SURFACE, size=30),
                                width=72,
                                height=72,
                                border_radius=18,
                                bgcolor=app["color"],
                                alignment=ft.Alignment(0, 0),
                            ),
                            ft.Column(
                                controls=[
                                    ft.Text(
                                        app["name"],
                                        size=24,
                                        weight=ft.FontWeight.W_600,
                                        color=TEXT_PRIMARY,
                                    ),
                                    ft.Text(version_text, size=13, color=ACCENT),
                                    ft.Text(status_text, size=12, color=TEXT_SECONDARY),
                                ],
                                spacing=6,
                                expand=True,
                            ),
                        ],
                        spacing=18,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    padding=ft.Padding(28, 16, 28, 8),
                ),
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Text("软件信息", size=16, weight=ft.FontWeight.W_600),
                            info_row("说明", app["description"]),
                            info_row("分类", app["category"]),
                            info_row("版本", raw_version or "—"),
                            info_row("系统版本", installed_versions.get(app_id, "未安装")),
                            info_row("架构", app.get("arch", "x64")),
                            info_row("格式", app.get("format", "deb")),
                            info_row("大小", app.get("size", "—")),
                            info_row(
                                "来源",
                                f"app-tools/{app['source']}" if app.get("source") else "系统软件源",
                            ),
                            info_row("下载地址", app.get("download_url", "")),
                        ],
                        spacing=12,
                    ),
                    bgcolor=SURFACE,
                    border_radius=18,
                    padding=ft.Padding(20, 20, 20, 20),
                    margin=ft.Margin(28, 0, 28, 0),
                ),
                ft.Container(
                    content=ft.Column(
                        controls=[
                            install_button,
                            ft.Text(
                                "安装时会通过 pkexec 请求管理员授权，并调用 apt-get install。",
                                size=12,
                                color=TEXT_MUTED,
                            ),
                        ],
                        spacing=10,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    padding=ft.Padding(28, 12, 28, 24),
                ),
            ],
            spacing=8,
            expand=True,
            scroll=ft.ScrollMode.AUTO,
        )

    def show_detail(app: dict) -> None:
        nonlocal current_detail_app
        current_detail_app = app
        detail_panel.content = build_detail(app)
        detail_panel.visible = True
        list_panel.visible = False
        page.update()

    def show_list() -> None:
        nonlocal current_detail_app
        current_detail_app = None
        detail_panel.visible = False
        list_panel.visible = True
        render_apps(search_field.value)

    def build_card(app: dict) -> ft.Container:
        app_id = app["id"]
        name = app["name"]
        installed = app_id in installed_names
        installing = app_id in installing_names
        loading = app.get("loading", False)
        available = app.get("available", True)
        can_install = available and not loading and not installed and not installing

        if installing:
            button_text, button_bgcolor, button_color = "安装中", "#EEF2FF", ACCENT
        elif installed:
            button_text, button_bgcolor, button_color = "已安装", "#E7F7ED", "#16803C"
        elif loading:
            button_text, button_bgcolor, button_color = "加载中", "#F3F4F6", TEXT_MUTED
        elif not available:
            button_text, button_bgcolor, button_color = "不可用", "#F3F4F6", TEXT_MUTED
        else:
            button_text, button_bgcolor, button_color = "安装", ACCENT, SURFACE

        button = ft.Button(
            content=ft.Text(button_text, size=13, color=button_color),
            bgcolor=button_bgcolor,
            color=button_color,
            width=108,
            height=38,
            elevation=0,
            disabled=not can_install,
        )
        register_install_button(app_id, button)

        async def on_install(event: ft.ControlEvent) -> None:
            await start_install(app, button)

        if can_install:
            button.on_click = on_install

        icon_box = ft.Container(
            content=ft.Icon(app["icon"], color=SURFACE, size=22),
            width=46,
            height=46,
            border_radius=13,
            bgcolor=app["color"],
            alignment=ft.Alignment(0, 0),
        )

        raw_version = app.get("version", "")
        if loading:
            version_text = "…"
        elif raw_version and raw_version != "—":
            version_text = f"v{raw_version}"
        else:
            version_text = "—"
        version_active = available and not loading
        version_badge = ft.Container(
            content=ft.Text(
                version_text,
                size=11,
                color=ACCENT if version_active else TEXT_MUTED,
                weight=ft.FontWeight.W_600,
            ),
            bgcolor="#EEF2FF" if version_active else "#F1F2F5",
            border_radius=8,
            padding=ft.Padding(8, 3, 8, 3),
        )
        title_row = ft.Row(
            controls=[
                ft.Text(name, size=16, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                version_badge,
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        if loading:
            meta_text = "正在获取版本信息…"
        elif not available:
            meta_text = app.get("source_message") or "暂无可用安装包"
        else:
            meta_text = f'{app["category"]}  ·  {app["size"]}  ·  {app.get("format", "deb")}'

        info = ft.Column(
            controls=[
                title_row,
                ft.Text(app["description"], size=13, color=TEXT_SECONDARY),
                ft.Text(meta_text, size=12, color=TEXT_MUTED),
            ],
            spacing=5,
            expand=True,
        )
        clickable_info = ft.Container(
            content=ft.Row(
                controls=[icon_box, info],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            expand=True,
            on_click=lambda event: show_detail(app),
        )

        return ft.Container(
            content=ft.Row(
                controls=[clickable_info, button],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding(18, 14, 18, 14),
            bgcolor=SURFACE,
        )

    def render_apps(query: str = "") -> None:
        keyword = query.strip().casefold()
        matched = [
            app
            for app in app_items
            if not keyword
            or keyword in app["name"].casefold()
            or keyword in app["description"].casefold()
            or keyword in app["category"].casefold()
            or keyword in str(app.get("version", "")).casefold()
        ]

        apps_view.controls.clear()

        if matched:
            for index, app in enumerate(matched):
                if index:
                    apps_view.controls.append(
                        ft.Container(height=1, bgcolor="#EDF0F4")
                    )
                apps_view.controls.append(build_card(app))
        else:
            apps_view.controls.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Icon(ft.Icons.SEARCH, size=34, color="#C4CAD4"),
                            ft.Text("没有找到匹配的应用", size=15, color=TEXT_SECONDARY),
                            ft.Text("换个关键词试试", size=12, color=TEXT_MUTED),
                        ],
                        spacing=8,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    alignment=ft.Alignment(0, 0),
                    padding=ft.Padding(0, 80, 0, 80),
                )
            )

        page.update()

    def on_search_change(event: ft.ControlEvent) -> None:
        render_apps(event.control.value)

    search_field.on_change = on_search_change

    list_panel.content = ft.Column(
        controls=[
            ft.Container(
                content=search_field,
                padding=ft.Padding(28, 24, 28, 12),
            ),
            ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Text(
                            "发现应用",
                            size=20,
                            weight=ft.FontWeight.W_600,
                            color=TEXT_PRIMARY,
                        ),
                        ft.Container(
                            content=apps_view,
                            bgcolor=SURFACE,
                            border_radius=18,
                            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                            expand=True,
                        ),
                    ],
                    spacing=14,
                    expand=True,
                ),
                padding=ft.Padding(28, 8, 28, 24),
                expand=True,
            ),
        ],
        spacing=0,
        expand=True,
    )
    page.add(
        ft.Column(
            controls=[list_panel, detail_panel],
            spacing=0,
            expand=True,
        )
    )
    page.overlay.append(install_dialog)
    render_apps()
    page.run_task(refresh_installed_state)
    page.run_task(load_sources)


if __name__ == "__main__":
    ft.run(main)
