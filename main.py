import asyncio
import enum
import importlib.util
import os
import platform
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import flet as ft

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
    installing_names: set[str] = set()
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

    def reset_button(button: ft.Button) -> None:
        button.disabled = False
        button.content = ft.Text("安装", size=13, color=SURFACE)
        button.bgcolor = ACCENT
        button.color = SURFACE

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

    async def simulate_resolve(session: InstallSession) -> None:
        apt_name = session.app["apt_name"]
        version = session.app["version"]
        download_url = session.app.get("download_url") or ""
        lines = [
            f"$ apt-cache policy {apt_name}",
            f"  Candidate: {version}",
            "  Version table:",
            f" *** {version} 500",
            "        500 http://archive.ubuntu.com/ubuntu noble/main amd64 Packages",
            f"$ apt-get install -s -y {apt_name}",
            "Reading package lists... Done",
            "Building dependency tree... Done",
            "Reading state information... Done",
        ]
        if download_url:
            lines.append(f"Resolved URL: {download_url}")
        for line in lines:
            await asyncio.sleep(0.35)
            append_log(session, line)

    async def simulate_download(session: InstallSession) -> None:
        apt_name = session.app["apt_name"]
        version = session.app["version"]
        size = session.app["size"]
        package_format = session.app.get("format", "deb")
        download_url = session.app.get("download_url") or (
            f"http://archive.ubuntu.com/ubuntu/pool/main/{apt_name}/"
            f"{apt_name}_{version}_amd64.{package_format}"
        )
        file_descriptor, path = tempfile.mkstemp(
            prefix=f"{apt_name}-", suffix=f".{package_format}.part"
        )
        session.temp_path = path
        append_log(session, f"Saving temporary package to {path}")

        with os.fdopen(file_descriptor, "wb") as deb_file:
            total_steps = 20
            for step in range(1, total_steps + 1):
                await asyncio.sleep(0.18)
                deb_file.write(b"0" * 4096)
                deb_file.flush()
                session.progress = step / total_steps
                if step in (5, 10, 15, 20):
                    append_log(
                        session,
                        f"Get:{step} {download_url} [{size}]  {int(session.progress * 100)}%",
                    )
                render_steps(session)
        append_log(session, f"Fetched {size} in 2s")

    async def simulate_install(session: InstallSession) -> None:
        apt_name = session.app["apt_name"]
        version = session.app["version"]
        lines = [
            f"$ sudo dpkg -i {session.temp_path}",
            f"Selecting previously unselected package {apt_name}.",
            "(Reading database ... 123456 files and directories currently installed.)",
            f"Preparing to unpack .../archives/{apt_name}.deb ...",
            f"Unpacking {apt_name} ({version}) ...",
            f"Setting up {apt_name} ({version}) ...",
            "Processing triggers for desktop-database ...",
        ]
        for line in lines:
            await asyncio.sleep(0.22)
            append_log(session, line)

    async def run_install(session: InstallSession) -> None:
        nonlocal current_session
        name = session.app["name"]
        try:
            set_phase(session, Phase.RESOLVING, "正在解析软件源与版本信息…")
            await simulate_resolve(session)

            set_phase(session, Phase.DOWNLOADING, "正在下载安装包…")
            await simulate_download(session)

            set_phase(session, Phase.INSTALLING, "正在安装，请稍候…")
            await simulate_install(session)

            cleanup_temp(session)
            installed_names.add(name)
            installing_names.discard(name)
            session.button.content = ft.Text("已安装", size=13, color="#16803C")
            session.button.bgcolor = "#E7F7ED"
            session.button.color = "#16803C"
            set_phase(session, Phase.COMPLETE, "安装完成，可以关闭窗口。")
        except asyncio.CancelledError:
            cleanup_temp(session)
            installing_names.discard(name)
            reset_button(session.button)
            install_dialog.open = False
            current_session = None
            page.update()

    async def start_install(app: dict, button: ft.Button) -> None:
        nonlocal current_session
        name = app["name"]
        if name in installing_names or name in installed_names:
            return

        session = InstallSession(app=app, button=button)
        current_session = session
        installing_names.add(name)
        button.disabled = True
        button.content = ft.Text("安装中", size=13, color=ACCENT)
        button.bgcolor = "#EEF2FF"
        button.color = ACCENT
        session.log_lines = [f"$ sudo apt-get install -y {app['apt_name']}"]
        log_text.value = "\n".join(session.log_lines)
        details_tile.expanded = False
        install_dialog.title.value = f"安装 {name}"
        install_dialog.open = True
        set_phase(session, Phase.RESOLVING, "正在解析软件源与版本信息…")
        session.task = asyncio.create_task(run_install(session))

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

    def build_card(app: dict) -> ft.Container:
        name = app["name"]
        installed = name in installed_names
        loading = app.get("loading", False)
        available = app.get("available", True)
        can_install = available and not loading and not installed

        if loading:
            button_content = ft.Text("加载中", size=13, color=TEXT_MUTED)
            button_bgcolor = "#F3F4F6"
        elif not available:
            button_content = ft.Text("不可用", size=13, color=TEXT_MUTED)
            button_bgcolor = "#F3F4F6"
        elif installed:
            button_content = ft.Text("已安装", size=13, color="#16803C")
            button_bgcolor = "#E7F7ED"
        else:
            button_content = ft.Text("安装", size=13, color=SURFACE)
            button_bgcolor = ACCENT

        button = ft.Button(
            content=button_content,
            bgcolor=button_bgcolor,
            color="#16803C" if installed else TEXT_MUTED if (loading or not available) else SURFACE,
            width=108,
            height=38,
            elevation=0,
            disabled=not can_install,
        )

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

        return ft.Container(
            content=ft.Row(
                controls=[
                    icon_box,
                    info,
                    button,
                ],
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

    page.add(
        ft.Column(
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
    )
    page.overlay.append(install_dialog)
    render_apps()
    page.run_task(load_sources)


if __name__ == "__main__":
    ft.run(main)
