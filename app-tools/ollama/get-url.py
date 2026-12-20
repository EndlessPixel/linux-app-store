import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from command_source import CommandPackageSource  # noqa: E402


class OllamaCommandSource(CommandPackageSource):
    APP_ID = "ollama"
    APP_NAME = "Ollama"
    PACKAGE_NAMES: tuple[str, ...] = ()
    INSTALL_COMMAND = "curl -fsSL https://ollama.com/install.sh | sh"
    CHECK_COMMAND = (
        "command -v ollama >/dev/null 2>&1 && ollama --version | head -n 1"
    )
    UNINSTALL_COMMAND = """systemctl stop ollama 2>/dev/null || true
systemctl disable ollama 2>/dev/null || true
rm -f /etc/systemd/system/ollama.service /usr/lib/systemd/system/ollama.service /usr/local/bin/ollama
userdel ollama 2>/dev/null || true
systemctl daemon-reload"""
    SOURCE_MESSAGE = "使用官方 Linux 安装脚本"


if __name__ == "__main__":
    from common import print_result

    print_result(OllamaCommandSource().get_result())
