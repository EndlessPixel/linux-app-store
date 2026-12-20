import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from command_source import CommandPackageSource  # noqa: E402


class TailscaleCommandSource(CommandPackageSource):
    APP_ID = "tailscale"
    APP_NAME = "Tailscale"
    PACKAGE_NAMES: tuple[str, ...] = ("tailscale",)
    INSTALL_COMMAND = "curl -fsSL https://tailscale.com/install.sh | sh"
    CHECK_COMMAND = (
        "command -v tailscale >/dev/null 2>&1 && tailscale version | head -n 1"
    )
    UNINSTALL_COMMAND = ""
    SOURCE_MESSAGE = "官方安装脚本会添加 apt 仓库"


if __name__ == "__main__":
    from common import print_result

    print_result(TailscaleCommandSource().get_result())
