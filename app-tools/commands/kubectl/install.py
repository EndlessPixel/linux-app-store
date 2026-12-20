import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from command_source import CommandPackageSource  # noqa: E402


class KubectlCommandSource(CommandPackageSource):
    APP_ID = "kubectl"
    APP_NAME = "kubectl"
    PACKAGE_NAMES: tuple[str, ...] = ("kubectl",)
    INSTALL_COMMAND = """install -d -m 755 /etc/apt/keyrings
curl -fsSL https://pkgs.k8s.io/core:/stable:/v1.38/deb/Release.key | gpg --dearmor --yes -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg
chmod 644 /etc/apt/keyrings/kubernetes-apt-keyring.gpg
cat > /etc/apt/sources.list.d/kubernetes.list <<'EOF'
deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/v1.38/deb/ /
EOF
chmod 644 /etc/apt/sources.list.d/kubernetes.list
apt-get update
apt-get install -y kubectl"""
    CHECK_COMMAND = "dpkg-query -W -f='${Version}' kubectl 2>/dev/null"
    VERSION_COMMAND = "apt-cache policy kubectl"
    UNINSTALL_COMMAND = ""
    SOURCE_MESSAGE = "安装命令会添加 Kubernetes apt 仓库"


if __name__ == "__main__":
    from common import print_result

    print_result(KubectlCommandSource().get_result())
