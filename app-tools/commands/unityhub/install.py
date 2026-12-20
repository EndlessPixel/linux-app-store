import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from command_source import CommandPackageSource  # noqa: E402


class UnityHubCommandSource(CommandPackageSource):
    APP_ID = "unityhub"
    APP_NAME = "Unity Hub"
    PACKAGE_NAMES: tuple[str, ...] = ("unityhub",)
    INSTALL_COMMAND = """install -d /etc/apt/keyrings
curl -fsSL https://hub.unity3d.com/linux/keys/public | gpg --dearmor --yes -o /etc/apt/keyrings/unityhub.gpg
cat > /etc/apt/sources.list.d/unityhub.sources <<'EOF'
Types: deb
URIs: https://hub.unity3d.com/linux/repos/deb
Suites: stable
Components: main
Signed-By: /etc/apt/keyrings/unityhub.gpg
EOF
apt-get update
apt-get install -y unityhub"""
    CHECK_COMMAND = "dpkg-query -W -f='${Version}' unityhub 2>/dev/null"
    VERSION_COMMAND = "apt-cache policy unityhub"
    UNINSTALL_COMMAND = ""
    SOURCE_MESSAGE = "安装命令会添加 Unity apt 仓库"


if __name__ == "__main__":
    from common import print_result

    print_result(UnityHubCommandSource().get_result())
