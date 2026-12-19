import asyncio

import flet as ft

ACCENT = "#3B6CFF"
TEXT_PRIMARY = "#1F2937"
TEXT_SECONDARY = "#6B7280"
TEXT_MUTED = "#9CA3AF"
SURFACE = "#FFFFFF"
BACKGROUND = "#F7F8FC"

APPS = [
    {
        "name": "QQ",
        "description": "与好友随时聊天、分享文件",
        "category": "社交通讯",
        "size": "89 MB",
        "version": "9.9.8",
        "apt_name": "qq",
        "icon": ft.Icons.CHAT,
        "color": "#3B82F6",
    },
    {
        "name": "微信",
        "description": "连接生活与工作的沟通工具",
        "category": "社交通讯",
        "size": "126 MB",
        "version": "8.0.44",
        "apt_name": "wechat",
        "icon": ft.Icons.CHAT,
        "color": "#22C55E",
    },
    {
        "name": "Chrome",
        "description": "快速、安全的网页浏览器",
        "category": "网络浏览",
        "size": "112 MB",
        "version": "126.0.6478",
        "apt_name": "google-chrome-stable",
        "icon": ft.Icons.LANGUAGE,
        "color": "#F59E0B",
    },
    {
        "name": "Visual Studio Code",
        "description": "轻量而强大的代码编辑器",
        "category": "开发工具",
        "size": "95 MB",
        "version": "1.91.1",
        "apt_name": "code",
        "icon": ft.Icons.CODE,
        "color": "#6366F1",
    },
    {
        "name": "网易云音乐",
        "description": "发现好音乐，收听电台与播客",
        "category": "影音娱乐",
        "size": "78 MB",
        "version": "3.1.12",
        "apt_name": "netease-cloud-music",
        "icon": ft.Icons.PLAY_ARROW,
        "color": "#EF4444",
    },
    {
        "name": "文件管理器",
        "description": "整理、浏览和快速查找本地文件",
        "category": "实用工具",
        "size": "24 MB",
        "version": "1.48.0",
        "apt_name": "nautilus",
        "icon": ft.Icons.FOLDER,
        "color": "#0EA5E9",
    },
]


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

    progress_bar = ft.ProgressBar(
        value=0,
        width=360,
        height=6,
        color=ACCENT,
        bgcolor="#E8ECF5",
    )
    progress_text = ft.Text("准备安装…", size=13, color=TEXT_SECONDARY)
    log_text = ft.Text(
        value="",
        font_family="monospace",
        size=11,
        color="#4B5563",
    )
    log_panel = ft.Container(
        content=log_text,
        width=360,
        height=118,
        bgcolor="#F7F8FC",
        border_radius=12,
        padding=ft.Padding(12, 10, 12, 10),
    )
    install_dialog = ft.AlertDialog(
        modal=True,
        open=False,
        title=ft.Text("正在安装", size=18, weight=ft.FontWeight.W_600),
        content=ft.Column(
            controls=[
                progress_text,
                progress_bar,
                log_panel,
            ],
            spacing=12,
            tight=True,
        ),
    )

    async def start_install(app: dict, button: ft.Button) -> None:
        name = app["name"]
        if name in installing_names or name in installed_names:
            return

        apt_name = app["apt_name"]
        version = app["version"]
        size = app["size"]
        log_lines = [f"$ sudo apt-get install -y {apt_name}"]
        stages = [
            "Reading package lists... Done",
            "Building dependency tree... Done",
            "Reading state information... Done",
            f"The following NEW package will be installed: {apt_name}",
            f"Need to get {size} of archives.",
            f"After this operation, {size} of disk space will be used.",
            f"Get:1 http://archive.ubuntu.com/ubuntu noble/main amd64 {apt_name} {version} [{size}]",
            f"Fetched {size} in 2s",
            f"Selecting previously unselected package {apt_name}.",
            "(Reading database ... 123456 files and directories currently installed.)",
            f"Preparing to unpack .../archives/{apt_name}.deb ...",
            f"Unpacking {apt_name} ({version}) ...",
            f"Setting up {apt_name} ({version}) ...",
            "Processing triggers for desktop-database ...",
        ]
        total_steps = len(stages) + 1

        installing_names.add(name)
        button.disabled = True
        button.content = ft.Text("安装中", size=13, color=ACCENT)
        button.bgcolor = "#EEF2FF"
        button.color = ACCENT
        install_dialog.title.value = f"正在安装 {name}"
        progress_text.value = "准备安装…"
        progress_bar.value = 0
        log_text.value = "\n".join(log_lines)
        install_dialog.open = True
        page.update()

        for step in range(1, total_steps + 1):
            value = step / total_steps
            progress_bar.value = value
            progress_text.value = f"正在安装 {name} · {int(value * 100)}%"
            if step <= len(stages):
                log_lines.append(stages[step - 1])
            else:
                log_lines.append(f"Done: {apt_name} installed successfully.")
            log_text.value = "\n".join(log_lines[-6:])
            page.update()
            await asyncio.sleep(0.15)

        install_dialog.open = False
        installed_names.add(name)
        installing_names.discard(name)
        button.content = ft.Text("已安装", size=13, color="#16803C")
        button.bgcolor = "#E7F7ED"
        button.color = "#16803C"
        page.update()

    def build_card(app: dict) -> ft.Container:
        name = app["name"]
        installed = name in installed_names

        button = ft.Button(
            content=(
                ft.Text("已安装", size=13, color="#16803C")
                if installed
                else ft.Text("安装", size=13, color=SURFACE)
            ),
            bgcolor="#E7F7ED" if installed else ACCENT,
            color="#16803C" if installed else SURFACE,
            width=108,
            height=38,
            elevation=0,
            disabled=installed,
        )

        async def on_install(event: ft.ControlEvent) -> None:
            await start_install(app, button)

        if not installed:
            button.on_click = on_install

        icon_box = ft.Container(
            content=ft.Icon(app["icon"], color=SURFACE, size=22),
            width=46,
            height=46,
            border_radius=13,
            bgcolor=app["color"],
            alignment=ft.Alignment(0, 0),
        )

        version_badge = ft.Container(
            content=ft.Text(
                f'v{app["version"]}',
                size=11,
                color=ACCENT,
                weight=ft.FontWeight.W_600,
            ),
            bgcolor="#EEF2FF",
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

        info = ft.Column(
            controls=[
                title_row,
                ft.Text(app["description"], size=13, color=TEXT_SECONDARY),
                ft.Text(
                    f'{app["category"]}  ·  {app["size"]}',
                    size=12,
                    color=TEXT_MUTED,
                ),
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
            for app in APPS
            if not keyword
            or keyword in app["name"].casefold()
            or keyword in app["description"].casefold()
            or keyword in app["category"].casefold()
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


if __name__ == "__main__":
    ft.run(main)
