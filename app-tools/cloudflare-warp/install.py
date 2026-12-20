import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from command_source import CommandPackageSource  # noqa: E402


class CloudflareWarpCommandSource(CommandPackageSource):
    APP_ID = "cloudflare-warp"
    APP_NAME = "Cloudflare WARP"
    PACKAGE_NAMES: tuple[str, ...] = ("cloudflare-warp",)
    INSTALL_COMMAND = """install -d /usr/share/keyrings
curl -fsSL https://pkg.cloudflareclient.com/pubkey.gpg | gpg --yes --dearmor --output /usr/share/keyrings/cloudflare-warp-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/cloudflare-warp-archive-keyring.gpg] https://pkg.cloudflareclient.com/ $(lsb_release -cs) main" > /etc/apt/sources.list.d/cloudflare-client.list
apt-get update
apt-get install -y cloudflare-warp"""
    CHECK_COMMAND = "dpkg-query -W -f='${Version}' cloudflare-warp 2>/dev/null"
    VERSION_COMMAND = "apt-cache policy cloudflare-warp"
    UNINSTALL_COMMAND = ""
    SOURCE_MESSAGE = "安装命令会添加 Cloudflare apt 仓库"


if __name__ == "__main__":
    from common import print_result

    print_result(CloudflareWarpCommandSource().get_result())
