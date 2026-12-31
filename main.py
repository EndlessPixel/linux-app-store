import asyncio
import enum
import os
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import flet as ft

TOOLS_DIR = Path(__file__).resolve().parent / "app-tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from manager import (  # noqa: E402
    download_file,
    fetch_package,
    get_local_arch,
    has_cache,
    is_version_older,
    load_app_catalog,
    resolve_download_url,
    scan_installed_commands,
    scan_installed_packages,
)

ACCENT = "#3B6CFF"
TEXT_PRIMARY = "#1F2937"
TEXT_SECONDARY = "#6B7280"
TEXT_MUTED = "#9CA3AF"
SURFACE = "#FFFFFF"
BACKGROUND = "#F7F8FC"
CATEGORY_ORDER = (
    "全部",
    "AI",
    "社交",
    "工作",
    "代码",
    "编程专区",
    "游戏",
    "影音",
    "工具",
)
PROGRAMMING_GROUPS = (
    "Python",
    "C/C++",
    "Java",
    "Go",
    "PHP",
    "Node",
    "Rust",
    "其他",
)


class Phase(enum.Enum):
    IDLE = "idle"
    RESOLVING = "resolving"
    DOWNLOADING = "downloading"
    INSTALLING = "installing"
    COMPLETE = "complete"


STEP_LABELS = ("解析", "下载", "安装", "完成")
UNINSTALL_STEP_LABELS = ("解析", "准备", "卸载", "完成")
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
    is_update: bool = False
    is_uninstall: bool = False
    step_labels: tuple[str, ...] = STEP_LABELS
    error_message: str = ""
    conflicts: list[dict] = field(default_factory=list)
    buttons: list[ft.Button] = field(default_factory=list)


def main(page: ft.Page) -> None:
    page.title = "应用安装器"
    page.padding = 0
    page.bgcolor = BACKGROUND
    page.theme_mode = ft.ThemeMode.LIGHT

    installed_names: set[str] = set()
    installed_versions: dict[str, str] = {}
    installing_names: set[str] = set()
    install_buttons: dict[str, list[ft.Button]] = {}
    uninstall_buttons: dict[str, list[ft.Button]] = {}
    category_buttons: dict[str, ft.Button] = {}
    selected_category = "全部"
    selected_programming_group = "Python"
    programming_buttons: dict[str, ft.Button] = {}
    programming_bar: ft.Container | None = None
    hide_apt = False
    hide_apt_button: ft.Button | None = None
    refresh_button: ft.Button | None = None
    refreshing = False
    app_items: list[dict[str, Any]] = [dict(app) for app in load_app_catalog()]
    for app in app_items:
        icon_path = TOOLS_DIR / app["icon"]
        app["icon"] = icon_path.read_bytes() if icon_path.is_file() else b""

    show_startup_progress = not has_cache()

    def needs_update(app: dict) -> bool:
        installed = installed_versions.get(app["id"])
        latest = app.get("version", "")
        if not installed or latest in ("", "…", "—"):
            return False
        if app.get("loading") or not app.get("available", True):
            return False
        return is_version_older(installed, latest)

    def conflicting_apps(app: dict) -> list[dict]:
        result: list[dict] = []
        for conflict_id in app.get("conflicts_with") or []:
            if conflict_id not in installed_names:
                continue
            conflict = next(
                (item for item in app_items if item["id"] == conflict_id), None
            )
            if conflict is not None:
                result.append(conflict)
        return result

    def build_icon_control(app: dict, size: int) -> ft.Control:
        icon_bytes = app.get("icon")
        if icon_bytes:
            return ft.Image(
                src=icon_bytes,
                width=size,
                height=size,
                fit=ft.BoxFit.CONTAIN,
            )
        return ft.Icon(ft.Icons.APPS, color=SURFACE, size=size)

    def source_badge(app: dict, size: int = 14) -> ft.Container:
        label = app.get("source_label") or (
            "官网" if app.get("source") else "系统软件源"
        )
        palette = {
            "官网": ("#E8F0FF", "#1D4ED8"),
            "GitHub": ("#E9ECEF", "#24292F"),
            "apt": ("#FFF3E0", "#B45309"),
        }
        background, foreground = palette.get(label, ("#F1F2F5", TEXT_SECONDARY))
        return ft.Container(
            content=ft.Text(
                label,
                size=size,
                color=foreground,
                weight=ft.FontWeight.W_700,
            ),
            bgcolor=background,
            border=ft.Border.all(1, foreground),
            border_radius=10,
            padding=ft.Padding(10, 6, 10, 6),
        )

    def conflict_warning(conflicts: list[dict]) -> ft.Container | None:
        if not conflicts:
            return None
        names = "、".join(item["name"] for item in conflicts)
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Icon(ft.Icons.BLOCK, color="#B91C1C", size=18),
                    ft.Text(
                        f"与 {names} 互斥，请先卸载后再安装",
                        size=12,
                        color="#B91C1C",
                        weight=ft.FontWeight.W_700,
                        no_wrap=True,
                    ),
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor="#FEF2F2",
            border=ft.Border.all(1, "#FECACA"),
            border_radius=10,
            padding=ft.Padding(10, 8, 10, 8),
        )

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

    def update_programming_buttons() -> None:
        for name, button in programming_buttons.items():
            active = name == selected_programming_group
            button.content = ft.Text(
                name,
                size=12,
                color=ACCENT if active else TEXT_SECONDARY,
                weight=ft.FontWeight.W_600 if active else ft.FontWeight.NORMAL,
                no_wrap=True,
            )
            button.bgcolor = "#EEF2FF" if active else "#F3F4F6"
            button.color = ACCENT if active else TEXT_SECONDARY
        if programming_bar is not None:
            programming_bar.visible = selected_category == "编程专区"

    def select_programming_group(name: str) -> None:
        nonlocal selected_programming_group
        selected_programming_group = name
        update_programming_buttons()
        render_apps(search_field.value)

    def build_programming_bar() -> ft.Container:
        controls = []
        for name in PROGRAMMING_GROUPS:
            button = ft.Button(
                content=ft.Text(name, size=12, color=TEXT_SECONDARY, no_wrap=True),
                bgcolor="#F3F4F6",
                color=TEXT_SECONDARY,
                width=92,
                height=34,
                elevation=0,
                on_click=lambda event, group=name: select_programming_group(group),
            )
            programming_buttons[name] = button
            controls.append(button)
        update_programming_buttons()
        return ft.Container(
            content=ft.Row(controls=controls, spacing=8, wrap=True),
            padding=ft.Padding(28, 12, 28, 0),
            visible=False,
        )

    def update_category_buttons() -> None:
        for name, button in category_buttons.items():
            active = name == selected_category
            button.content = ft.Text(
                name,
                size=13,
                color=ACCENT if active else TEXT_SECONDARY,
                weight=ft.FontWeight.W_600 if active else ft.FontWeight.NORMAL,
            )
            button.bgcolor = "#EEF2FF" if active else "#F3F4F6"
            button.color = ACCENT if active else TEXT_SECONDARY

    def select_category(name: str) -> None:
        nonlocal selected_category
        selected_category = name
        update_category_buttons()
        update_programming_buttons()
        render_apps(search_field.value)

    def update_hide_apt_button() -> None:
        if hide_apt_button is None:
            return
        label = "显示 apt 软件" if hide_apt else "隐藏 apt 软件"
        color = ACCENT if hide_apt else TEXT_SECONDARY
        hide_apt_button.content = ft.Text(
            label,
            size=13,
            color=color,
            weight=ft.FontWeight.W_600 if hide_apt else ft.FontWeight.NORMAL,
        )
        hide_apt_button.bgcolor = "#EEF2FF" if hide_apt else "#F3F4F6"
        hide_apt_button.color = color

    def toggle_hide_apt(event: ft.ControlEvent) -> None:
        nonlocal hide_apt
        hide_apt = not hide_apt
        update_hide_apt_button()
        render_apps(search_field.value)

    def build_category_sidebar() -> ft.Container:
        nonlocal refresh_button, hide_apt_button
        groups = ["全部"]
        groups.extend(
            group
            for group in CATEGORY_ORDER
            if group != "全部"
            and any(group in app.get("groups", []) for app in app_items)
        )

        controls: list[ft.Control] = []
        for name in groups:
            button = ft.Button(
                content=ft.Text(name, size=13, color=TEXT_SECONDARY),
                bgcolor="#F3F4F6",
                color=TEXT_SECONDARY,
                width=120,
                height=36,
                elevation=0,
                on_click=lambda event, category=name: select_category(category),
            )
            category_buttons[name] = button
            controls.append(button)

        update_category_buttons()
        controls.append(ft.Container(expand=True))
        hide_apt_button = ft.Button(
            content=ft.Text("隐藏 apt 软件", size=13, color=TEXT_SECONDARY),
            bgcolor="#F3F4F6",
            color=TEXT_SECONDARY,
            width=132,
            height=36,
            elevation=0,
            tooltip="隐藏或显示来自 apt 的软件",
            on_click=toggle_hide_apt,
        )
        update_hide_apt_button()
        controls.append(hide_apt_button)
        refresh_button = ft.Button(
            content="刷新缓存",
            icon=ft.Icons.REFRESH,
            icon_color=TEXT_SECONDARY,
            bgcolor="#F3F4F6",
            color=TEXT_SECONDARY,
            width=132,
            height=36,
            elevation=0,
            tooltip="立即重新获取所有软件信息并更新缓存",
            on_click=lambda event: start_cache_refresh(),
        )
        controls.append(refresh_button)
        return ft.Container(
            content=ft.Column(
                controls=controls,
                spacing=8,
                expand=True,
            ),
            width=160,
            bgcolor=SURFACE,
            padding=ft.Padding(14, 20, 14, 20),
        )

    category_sidebar = build_category_sidebar()
    programming_bar = build_programming_bar()
    list_panel = ft.Container(expand=True)
    detail_panel = ft.Container(expand=True, visible=False, bgcolor=BACKGROUND)
    current_detail_app: dict[str, Any] | None = None

    current_session: InstallSession | None = None
    confirm_action: Callable[[], None] | None = None

    stage_hint = ft.Text("准备安装…", size=13, color=TEXT_SECONDARY)
    install_source_text = ft.Text(
        value="",
        size=11,
        color=TEXT_PRIMARY,
        selectable=True,
    )
    install_source_box = ft.Container(
        content=ft.Column(
            controls=[
                ft.Text("下载链接 / apt 命令", size=11, color=TEXT_MUTED),
                install_source_text,
            ],
            spacing=3,
        ),
        bgcolor="#F8FAFC",
        border_radius=10,
        padding=ft.Padding(10, 8, 10, 8),
    )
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
                    install_source_box,
                    *step_rows,
                    details_tile,
                ],
                spacing=8,
                tight=True,
            ),
        ),
        actions=[close_button],
    )

    confirm_title = ft.Text("", size=18, weight=ft.FontWeight.W_600)
    confirm_message = ft.Text("", size=13, color=TEXT_SECONDARY)
    confirm_section_label = ft.Text("执行信息", size=11, color=TEXT_MUTED)
    confirm_detail = ft.Text("", size=11, color=TEXT_PRIMARY, selectable=True)
    confirm_detail_box = ft.Container(
        content=confirm_detail,
        border_radius=10,
        padding=ft.Padding(10, 8, 10, 8),
    )
    confirm_cancel_button = ft.Button(
        content="取消",
        bgcolor="#F3F4F6",
        color=TEXT_SECONDARY,
        width=84,
        height=36,
        elevation=0,
        on_click=lambda event: close_confirm(),
    )
    confirm_ok_button = ft.Button(
        content="确认",
        bgcolor=ACCENT,
        color=SURFACE,
        width=84,
        height=36,
        elevation=0,
        on_click=lambda event: run_confirmed(),
    )
    confirm_dialog = ft.AlertDialog(
        modal=True,
        open=False,
        title=confirm_title,
        content=ft.Container(
            width=430,
            content=ft.Column(
                controls=[
                    confirm_message,
                    confirm_section_label,
                    confirm_detail_box,
                ],
                spacing=8,
                tight=True,
            ),
        ),
        actions=[confirm_cancel_button, confirm_ok_button],
        actions_alignment=ft.MainAxisAlignment.END,
        on_dismiss=lambda event: clear_confirm_state(),
    )

    loading_count = ft.Text("已完成 0/0 个软件包", size=13, color=TEXT_SECONDARY)
    loading_bar = ft.ProgressBar(value=0, color=ACCENT, bgcolor="#E8ECF5")
    loading_dialog = ft.AlertDialog(
        modal=True,
        open=False,
        title=ft.Text("正在获取最新软件包信息", size=18, weight=ft.FontWeight.W_600),
        content=ft.Container(
            width=360,
            content=ft.Column(
                controls=[loading_count, loading_bar],
                spacing=12,
                tight=True,
            ),
        ),
    )

    def set_loading_progress(completed: int, total: int) -> None:
        loading_bar.value = completed / total if total else 1
        loading_count.value = f"已完成 {completed}/{total} 个软件包"
        page.update()

    def append_log(session: InstallSession, line: str) -> None:
        session.log_lines.append(line)
        if current_session is not session:
            return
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

    def register_uninstall_button(app_id: str, button: ft.Button) -> None:
        buttons = uninstall_buttons.setdefault(app_id, [])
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

    def set_uninstall_buttons(app_id: str, disabled: bool) -> None:
        for button in uninstall_buttons.get(app_id, []):
            button.disabled = disabled

    def reset_buttons(session: InstallSession) -> None:
        app_id = session.app["id"]
        if session.is_uninstall:
            set_install_buttons(app_id, "已安装", "#E7F7ED", "#16803C", True)
        else:
            set_install_buttons(app_id, "安装", ACCENT, SURFACE, False)
        set_uninstall_buttons(app_id, app_id in installed_names)

    def apt_command(app: dict, uninstall: bool = False) -> str:
        action = "remove" if uninstall else "install"
        return f"pkexec apt-get {action} -y {app['apt_name']}"

    def install_detail(app: dict, uninstall: bool = False) -> str:
        command_key = "uninstall_command" if uninstall else "install_command"
        command = app.get(command_key) or ""
        if command:
            label = "卸载命令" if uninstall else "安装命令"
            return f"{label}：\n{command}"
        apt = apt_command(app, uninstall=uninstall)
        if uninstall:
            return f"apt 命令：{apt}"
        url = app.get("download_url") or ""
        if url:
            return f"deb 下载链接：{url}\n安装命令：{apt}"
        return f"apt 命令：{apt}"

    def update_install_source(
        session: InstallSession,
        resolved_url: str = "",
    ) -> None:
        if current_session is not session:
            return
        if session.is_uninstall or session.app.get("install_command"):
            install_source_text.value = install_detail(
                session.app, uninstall=session.is_uninstall
            )
        elif resolved_url:
            install_source_text.value = (
                f"deb 下载链接：{resolved_url}\n安装命令：{apt_command(session.app)}"
            )
        else:
            install_source_text.value = install_detail(session.app)
        page.update()

    def close_dialog() -> None:
        nonlocal current_session
        page.pop_dialog()
        current_session = None
        page.update()

    def clear_confirm_state() -> None:
        nonlocal confirm_action
        confirm_action = None

    def close_confirm() -> None:
        clear_confirm_state()
        page.pop_dialog()
        page.update()

    def run_confirmed() -> None:
        nonlocal confirm_action
        action = confirm_action
        clear_confirm_state()
        page.pop_dialog()
        page.update()
        if action is not None:
            action()

    def ask_confirm(
        title: str,
        message: str,
        detail: str,
        on_confirm: Callable[[], None],
        warning: bool = False,
    ) -> None:
        nonlocal confirm_action
        confirm_action = None if warning else on_confirm
        confirm_title.value = title
        confirm_message.value = message
        confirm_message.color = "#B91C1C" if warning else TEXT_SECONDARY
        confirm_section_label.value = "互斥警告" if warning else "执行信息"
        confirm_section_label.color = "#B91C1C" if warning else TEXT_MUTED
        confirm_detail.value = detail
        confirm_detail.color = "#B91C1C" if warning else TEXT_PRIMARY
        confirm_detail.weight = ft.FontWeight.W_700 if warning else ft.FontWeight.NORMAL
        confirm_detail_box.bgcolor = "#FEF2F2" if warning else None
        confirm_detail_box.border = (
            ft.Border.all(1, "#FECACA") if warning else None
        )
        confirm_ok_button.visible = not warning
        confirm_cancel_button.content = ft.Text(
            "知道了" if warning else "取消",
            size=13,
            color=TEXT_SECONDARY,
        )
        page.show_dialog(confirm_dialog)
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
                            session.step_labels[index],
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
        if current_session is not session:
            return
        current_index = PHASE_INDEX.get(session.phase, -1)
        for index, row in enumerate(step_rows):
            row.visible = not (session.is_uninstall and index == 1)
            row.content = build_step_content(session, index)
            row.bgcolor = "#EEF3FF" if index == current_index else None
        close_button.visible = (
            session.phase is Phase.COMPLETE or bool(session.error_message)
        )
        page.update()

    def set_phase(session: InstallSession, phase: Phase, hint: str) -> None:
        session.phase = phase
        if current_session is not session:
            return
        stage_hint.value = hint
        render_steps(session)

    async def request_cancel(session: InstallSession) -> None:
        nonlocal current_session
        if session.phase not in (Phase.RESOLVING, Phase.DOWNLOADING):
            return
        current_session = None
        if session.task and not session.task.done():
            session.task.cancel()
        reset_buttons(session)
        page.pop_dialog()
        page.update()

    async def resolve_package(session: InstallSession) -> None:
        if session.is_uninstall:
            installed = installed_versions.get(session.app["id"], "未知")
            append_log(session, f"已安装版本: {installed}")
            await asyncio.sleep(0.2)
            return

        apt_name = session.app["apt_name"]
        version = session.app["version"]
        download_url = session.app.get("download_url") or ""
        update_install_source(session, download_url)
        append_log(session, f"$ apt-cache policy {apt_name}")
        append_log(session, f"  Candidate: {version}")
        if download_url:
            append_log(session, f"Resolved URL: {download_url}")
        else:
            append_log(session, "Source: system apt repositories")
        await asyncio.sleep(0.35)

    async def real_uninstall(session: InstallSession) -> None:
        command_text = session.app.get("uninstall_command") or ""
        if command_text:
            if session.app.get("run_as_user"):
                command = ["sh", "-c", command_text]
            else:
                command = ["pkexec", "sh", "-c", command_text]
            display = command_text
            label = "卸载命令"
        else:
            command = ["pkexec", "apt-get", "remove", "-y", session.app["apt_name"]]
            display = " ".join(command)
            label = "apt-get remove"

        append_log(session, "$ " + display)
        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        if process.stdout is None:
            raise RuntimeError("无法读取命令输出")

        while True:
            raw_line = await process.stdout.readline()
            if not raw_line:
                break
            append_log(session, raw_line.decode("utf-8", errors="replace").rstrip())

        return_code = await process.wait()
        if return_code != 0:
            raise RuntimeError(f"{label} 失败，退出码 {return_code}")

    async def real_download(session: InstallSession) -> None:
        if session.skip_download:
            if session.app.get("install_command"):
                append_log(session, "使用官方安装命令，无需单独下载 deb")
            else:
                append_log(session, "使用系统软件源，无需单独下载 deb")
            session.progress = 1.0
            render_steps(session)
            await asyncio.sleep(0.2)
            return

        raw_url = session.app["download_url"]
        url = await resolve_download_url(session.app.get("source", ""), raw_url)
        update_install_source(session, url)
        if url != raw_url:
            append_log(session, "下载地址已签名")

        prefix = f"{session.app['apt_name']}-"
        suffix = f".{session.app.get('format', 'deb')}.part"
        file_descriptor, path = tempfile.mkstemp(prefix=prefix, suffix=suffix)
        os.close(file_descriptor)
        session.temp_path = path
        append_log(session, f"GET {url}")
        append_log(session, f"Saving temporary package to {path}")

        last_percent = -1

        async def on_progress(downloaded: int, total: int) -> None:
            nonlocal last_percent
            if total:
                session.progress = min(downloaded / total, 1.0)
            else:
                session.progress = min(0.95, session.progress + 0.02)
            percent = int(session.progress * 100)
            if percent >= last_percent + 5:
                last_percent = percent
                append_log(session, f"Downloaded {percent}% ({downloaded} bytes)")
            render_steps(session)

        downloaded = await download_file(url, path, on_progress)
        session.progress = 1.0
        append_log(session, f"Download finished: {downloaded} bytes")

        final_path = path[:-5] if path.endswith(".part") else path
        if final_path != path:
            os.replace(path, final_path)
        session.temp_path = final_path
        append_log(session, f"Prepared package: {final_path}")

    async def real_install(session: InstallSession) -> None:
        command_text = session.app.get("install_command") or ""
        if command_text:
            if session.app.get("run_as_user"):
                command = ["sh", "-c", command_text]
            else:
                command = ["pkexec", "sh", "-c", command_text]
            display = command_text
            label = "安装命令"
        elif session.temp_path:
            command = ["pkexec", "apt-get", "install", "-y", session.temp_path]
            display = " ".join(command)
            label = "apt-get install"
        else:
            command = ["pkexec", "apt-get", "install", "-y", session.app["apt_name"]]
            display = " ".join(command)
            label = "apt-get install"

        append_log(session, "$ " + display)
        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        if process.stdout is None:
            raise RuntimeError("无法读取命令输出")

        while True:
            raw_line = await process.stdout.readline()
            if not raw_line:
                break
            append_log(session, raw_line.decode("utf-8", errors="replace").rstrip())

        return_code = await process.wait()
        if return_code != 0:
            raise RuntimeError(f"{label} 失败，退出码 {return_code}")

    async def run_install(session: InstallSession) -> None:
        nonlocal current_session
        app_id = session.app["id"]
        name = session.app["name"]
        action = (
            "卸载"
            if session.is_uninstall
            else "更新"
            if session.is_update
            else "安装"
        )
        try:
            set_phase(
                session,
                Phase.RESOLVING,
                "正在确认卸载信息…"
                if session.is_uninstall
                else "正在解析更新信息…"
                if session.is_update
                else "正在解析软件源与版本信息…",
            )
            await resolve_package(session)

            if session.conflicts and not session.is_uninstall:
                names = "、".join(item["name"] for item in session.conflicts)
                raise RuntimeError(f"与 {names} 互斥，请先手动卸载后再安装")

            if session.is_uninstall:
                set_phase(session, Phase.INSTALLING, "正在卸载，请稍候…")
                await real_uninstall(session)
            else:
                set_phase(session, Phase.DOWNLOADING, "正在下载安装包…")
                await real_download(session)

                set_phase(session, Phase.INSTALLING, "正在安装，请稍候…")
                await real_install(session)

            cleanup_temp(session)
            installing_names.discard(app_id)
            await refresh_installed_state()
            if session.is_uninstall:
                set_install_buttons(app_id, "安装", ACCENT, SURFACE, False)
            else:
                set_install_buttons(app_id, "已安装", "#E7F7ED", "#16803C", True)
            set_uninstall_buttons(app_id, app_id in installed_names)
            set_phase(session, Phase.COMPLETE, f"{action}完成，可以关闭窗口。")
        except asyncio.CancelledError:
            cleanup_temp(session)
            installing_names.discard(app_id)
            reset_buttons(session)
            if current_session is session:
                current_session = None
                page.pop_dialog()
            page.update()
        except Exception as error:
            raw_error = str(error)
            if "403" in raw_error:
                friendly_error = "下载被服务器拒绝（HTTP 403），请稍后重试"
            elif "CERTIFICATE_VERIFY_FAILED" in raw_error:
                friendly_error = "下载证书校验失败，请检查系统 CA 证书配置"
            elif "pkexec" in raw_error:
                friendly_error = "无法启动 pkexec，请检查 polkit 授权环境"
            else:
                friendly_error = raw_error[:160]
            session.error_message = friendly_error
            cleanup_temp(session)
            installing_names.discard(app_id)
            reset_buttons(session)
            append_log(session, f"ERROR: {raw_error}")
            install_dialog.title.value = f"{action}失败 - {name}"
            stage_hint.value = f"{action}失败，请查看阶段详情或“查看详情”日志"
            close_button.visible = True
            render_steps(session)
            page.update()

    def request_install(app: dict, button: ft.Button, update: bool = False) -> None:
        action = "更新" if update else "安装"
        conflicts = conflicting_apps(app)
        if conflicts:
            names = "、".join(item["name"] for item in conflicts)
            ask_confirm(
                f"无法{action} {app['name']}",
                f"检测到已安装互斥软件：{names}。请先卸载后再继续。",
                f"互斥软件：{names}\n目标软件：{app['name']}",
                lambda: None,
                warning=True,
            )
            return

        if app.get("install_command"):
            prefix = (
                "确认后将运行官方"
                if app.get("run_as_user")
                else "确认后将通过 pkexec 运行官方"
            )
            message = f"{prefix}{action}命令。"
        else:
            message = f"确认后将通过 pkexec 调用 apt-get 完成{action}。"
        ask_confirm(
            f"确认{action} {app['name']}？",
            message,
            install_detail(app),
            lambda: page.run_task(start_install, app, button, update),
        )

    async def start_install(app: dict, button: ft.Button, update: bool = False) -> None:
        nonlocal current_session
        app_id = app["id"]
        name = app["name"]
        if app_id in installing_names:
            return
        if app_id in installed_names and not update:
            return

        session = InstallSession(app=app, button=button)
        session.buttons = list(install_buttons.get(app_id, []))
        if not any(existing is button for existing in session.buttons):
            session.buttons.append(button)
        register_install_button(app_id, button)
        session.skip_download = bool(app.get("install_command")) or not app.get(
            "download_url"
        )
        session.conflicts = conflicting_apps(app)
        session.is_update = update
        current_session = session
        installing_names.add(app_id)
        set_install_buttons(app_id, "更新中" if update else "安装中", "#EEF2FF", ACCENT, True)
        set_uninstall_buttons(app_id, True)
        session.log_lines = [app.get("install_command") or apt_command(app)]
        log_text.value = "\n".join(session.log_lines)
        details_tile.expanded = False
        update_install_source(session)
        install_dialog.title.value = f"{'更新' if update else '安装'} {name}"
        page.show_dialog(install_dialog)
        set_phase(
            session,
            Phase.RESOLVING,
            "正在解析更新信息…" if update else "正在解析软件源与版本信息…",
        )
        session.task = asyncio.create_task(run_install(session))

    def request_uninstall(app: dict, button: ft.Button) -> None:
        if app.get("uninstall_command"):
            message = (
                "确认后将运行官方卸载命令。"
                if app.get("run_as_user")
                else "确认后将通过 pkexec 运行官方卸载命令。"
            )
        else:
            message = "确认后将通过 pkexec 调用 apt-get remove 卸载该软件。"
        ask_confirm(
            f"确认卸载 {app['name']}？",
            message,
            install_detail(app, uninstall=True),
            lambda: page.run_task(start_uninstall, app, button),
        )

    async def start_uninstall(app: dict, button: ft.Button) -> None:
        nonlocal current_session
        app_id = app["id"]
        name = app["name"]
        if app_id in installing_names or app_id not in installed_names:
            return

        session = InstallSession(
            app=app,
            button=button,
            skip_download=True,
            is_uninstall=True,
            step_labels=UNINSTALL_STEP_LABELS,
        )
        current_session = session
        installing_names.add(app_id)
        set_install_buttons(app_id, "卸载中", "#FEF2F2", "#B91C1C", True)
        set_uninstall_buttons(app_id, True)
        session.log_lines = [app.get("uninstall_command") or apt_command(app, uninstall=True)]
        log_text.value = "\n".join(session.log_lines)
        details_tile.expanded = False
        update_install_source(session)
        install_dialog.title.value = f"卸载 {name}"
        page.show_dialog(install_dialog)
        set_phase(session, Phase.RESOLVING, "正在确认卸载信息…")
        session.task = asyncio.create_task(run_install(session))

    async def refresh_installed_state() -> None:
        tool_ids = [app["source"] for app in app_items if app.get("source")]
        system_packages = await scan_installed_packages(tool_ids)
        command_packages = await scan_installed_commands(tool_ids)
        installed_names.clear()
        installed_versions.clear()
        for app in app_items:
            source = app.get("source")
            version = system_packages.get(source) or command_packages.get(source)
            if version:
                installed_names.add(app["id"])
                installed_versions[app["id"]] = version

        render_apps(search_field.value)
        if current_detail_app is not None:
            detail_panel.content = build_detail(current_detail_app)
        page.update()

    async def load_sources(
        force_refresh: bool = False,
        show_progress: bool | None = None,
    ) -> None:
        nonlocal refreshing
        local_arch = get_local_arch()
        show_dialog = show_startup_progress if show_progress is None else show_progress

        def apply_result(app: dict, package: dict[str, str] | None, message: str) -> None:
            if not package:
                app.update(
                    {
                        "loading": False,
                        "available": False,
                        "version": "—",
                        "source_message": message or "暂无可用安装包",
                    }
                )
            else:
                app.update(
                    {
                        "loading": False,
                        "available": True,
                        "version": package.get("version") or "—",
                        "arch": package.get("arch") or local_arch,
                        "format": package.get("format") or "deb",
                        "size": package.get("size") or app["size"],
                        "download_url": package.get("download_url") or "",
                        "source_message": package.get("source_message") or "",
                    }
                )
                for key in (
                    "install_command",
                    "uninstall_command",
                    "check_command",
                    "run_as_user",
                ):
                    app[key] = package.get(key, "")

        async def load_one(app: dict, tool_id: str) -> tuple[dict, dict[str, str] | None, str]:
            try:
                package, message = await fetch_package(
                    tool_id,
                    local_arch,
                    "deb",
                    use_cache=not force_refresh,
                )
            except Exception as error:
                package, message = None, str(error)
            return app, package, message

        pending = [
            load_one(app, app["source"])
            for app in app_items
            if app.get("source")
        ]
        total = len(pending)
        completed = 0
        loading_dialog_shown = False
        if show_dialog and total:
            page.show_dialog(loading_dialog)
            loading_dialog_shown = True
            set_loading_progress(0, total)

        try:
            for finished in asyncio.as_completed(pending):
                app, package, message = await finished
                apply_result(app, package, message)
                completed += 1
                if show_dialog and (
                    completed % 5 == 0 or completed == total
                ):
                    set_loading_progress(completed, total)
        finally:
            if loading_dialog_shown:
                page.pop_dialog()
            refreshing = False
            if refresh_button is not None:
                refresh_button.disabled = False
            render_apps(search_field.value)
            if current_detail_app is not None:
                detail_panel.content = build_detail(current_detail_app)
            page.update()

    async def start_cache_refresh() -> None:
        nonlocal refreshing
        if refreshing:
            return
        refreshing = True
        if refresh_button is not None:
            refresh_button.disabled = True
        page.update()
        page.run_task(load_sources, True, True)

    def build_detail(app: dict) -> ft.Column:
        app_id = app["id"]
        installed = app_id in installed_names
        installing = app_id in installing_names
        updating = installing and current_session is not None and current_session.is_update
        uninstalling = (
            installing and current_session is not None and current_session.is_uninstall
        )
        update = needs_update(app)
        loading = app.get("loading", False)
        available = app.get("available", True)
        conflicts = conflicting_apps(app)
        conflict_names = "、".join(item["name"] for item in conflicts)
        can_install = (
            available
            and not loading
            and not installing
            and not conflicts
            and (update or not installed)
        )

        if installing:
            button_text, button_bg, button_color = (
                ("卸载中", "#FEF2F2", "#B91C1C")
                if uninstalling
                else ("更新中", "#EEF2FF", ACCENT)
                if updating
                else ("安装中", "#EEF2FF", ACCENT)
            )
        elif conflicts:
            button_text, button_bg, button_color = "互斥", "#FEF2F2", "#B91C1C"
        elif update:
            button_text, button_bg, button_color = "更新", ACCENT, SURFACE
        elif installed:
            button_text, button_bg, button_color = "已安装", "#E7F7ED", "#16803C"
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
            tooltip=(
                f"与 {conflict_names} 互斥，请先卸载后再安装"
                if conflicts
                else None
            ),
        )
        register_install_button(app_id, install_button)

        def on_install(event: ft.ControlEvent) -> None:
            request_install(app, install_button, update=update)

        if can_install:
            install_button.on_click = on_install

        uninstall_button: ft.Button | None = None
        if installed:
            uninstall_button = ft.Button(
                content=ft.Text("卸载", size=13, color="#B91C1C", no_wrap=True),
                bgcolor="#FEF2F2",
                color="#B91C1C",
                width=112,
                height=40,
                elevation=0,
                disabled=installing,
            )
            register_uninstall_button(app_id, uninstall_button)
            uninstall_button.on_click = lambda event: request_uninstall(
                app, uninstall_button
            )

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
            else f"可更新至 {app.get('version', '')}"
            if update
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

        warning = conflict_warning(conflicts)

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
                                content=build_icon_control(app, 30),
                                width=72,
                                height=72,
                                border_radius=18,
                                bgcolor=app["color"],
                                alignment=ft.Alignment(0, 0),
                            ),
                            ft.Column(
                                controls=[
                                    ft.Row(
                                        controls=[
                                            ft.Text(
                                                app["name"],
                                                size=24,
                                                weight=ft.FontWeight.W_600,
                                                color=TEXT_PRIMARY,
                                            ),
                                            source_badge(app, size=15),
                                        ],
                                        spacing=10,
                                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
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
                                app.get("source_label")
                                or ("官网" if app.get("source") else "系统软件源"),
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
                        controls=([warning] if warning else [])
                        + [
                            ft.Row(
                                controls=[install_button]
                                + ([uninstall_button] if uninstall_button else []),
                                spacing=10,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Text(
                                "安装、更新或卸载前都会二次确认；执行时通过 pkexec 调用 apt-get。",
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
        updating = installing and current_session is not None and current_session.is_update
        uninstalling = (
            installing and current_session is not None and current_session.is_uninstall
        )
        update = needs_update(app)
        loading = app.get("loading", False)
        available = app.get("available", True)
        conflicts = conflicting_apps(app)
        conflict_names = "、".join(item["name"] for item in conflicts)
        can_install = (
            available
            and not loading
            and not installing
            and not conflicts
            and (update or not installed)
        )

        if installing:
            button_text, button_bgcolor, button_color = (
                ("卸载中", "#FEF2F2", "#B91C1C")
                if uninstalling
                else ("更新中", "#EEF2FF", ACCENT)
                if updating
                else ("安装中", "#EEF2FF", ACCENT)
            )
        elif conflicts:
            button_text, button_bgcolor, button_color = "互斥", "#FEF2F2", "#B91C1C"
        elif update:
            button_text, button_bgcolor, button_color = "更新", ACCENT, SURFACE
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
            tooltip=(
                f"与 {conflict_names} 互斥，请先卸载后再安装"
                if conflicts
                else None
            ),
        )
        register_install_button(app_id, button)

        def on_install(event: ft.ControlEvent) -> None:
            request_install(app, button, update=update)

        if can_install:
            button.on_click = on_install

        uninstall_button: ft.Button | None = None
        if installed:
            uninstall_button = ft.Button(
                content=ft.Text("卸载", size=13, color="#B91C1C", no_wrap=True),
                bgcolor="#FEF2F2",
                color="#B91C1C",
                width=100,
                height=38,
                elevation=0,
                disabled=installing,
            )
            register_uninstall_button(app_id, uninstall_button)
            uninstall_button.on_click = lambda event: request_uninstall(
                app, uninstall_button
            )

        icon_box = ft.Container(
            content=build_icon_control(app, 22),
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
                source_badge(app, size=13),
                version_badge,
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        if loading:
            meta_text = "正在获取版本信息…"
        elif not available:
            meta_text = app.get("source_message") or "暂无可用安装包"
        else:
            meta_text = f'{app["category"]}  ·  {app["size"]}'

        warning = conflict_warning(conflicts)
        info = ft.Column(
            controls=[
                title_row,
                ft.Text(app["description"], size=13, color=TEXT_SECONDARY),
                ft.Text(meta_text, size=12, color=TEXT_MUTED),
            ]
            + ([warning] if warning else []),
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

        action_controls = [button]
        if uninstall_button is not None:
            action_controls.append(uninstall_button)

        return ft.Container(
            content=ft.Row(
                controls=[
                    clickable_info,
                    ft.Row(
                        controls=action_controls,
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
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
            if (selected_category == "全部" or selected_category in app.get("groups", []))
            and (
                selected_category != "编程专区"
                or app.get("programming_group") == selected_programming_group
            )
            and not (hide_apt and app.get("source_label") == "apt")
            and (
                not keyword
                or keyword in app["name"].casefold()
                or keyword in app["description"].casefold()
                or keyword in app["category"].casefold()
                or keyword in " ".join(app.get("groups", [])).casefold()
                or keyword in str(app.get("version", "")).casefold()
            )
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

    list_panel.content = ft.Row(
        controls=[
            category_sidebar,
            ft.Container(width=1, bgcolor="#EDF0F4"),
            ft.Column(
                controls=[
                    programming_bar,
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
    render_apps()
    loading_total = sum(1 for app in app_items if app.get("source"))
    if show_startup_progress and loading_total > 0:
        page.show_dialog(loading_dialog)
    if show_startup_progress:
        set_loading_progress(0, loading_total)
    page.run_task(refresh_installed_state)
    page.run_task(load_sources)


if __name__ == "__main__":
    ft.run(main)
