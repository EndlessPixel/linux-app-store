import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from command_source import CommandPackageSource  # noqa: E402


class NodeNvmSource(CommandPackageSource):
    APP_ID = "node-nvm"
    APP_NAME = "Node Version Manager (nvm)"
    PACKAGE_NAMES: tuple[str, ...] = ()
    INSTALL_COMMAND = (
        "curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.42.0/install.sh | bash"
    )
    CHECK_COMMAND = """test -s "$HOME/.nvm/nvm.sh" && bash -lc 'source "$HOME/.nvm/nvm.sh" && nvm --version' | head -n 1"""
    VERSION_COMMAND = CHECK_COMMAND
    UNINSTALL_COMMAND = """nvm_dir="$HOME/.nvm"
rm -rf "$nvm_dir"
for f in "$HOME/.bashrc" "$HOME/.zshrc" "$HOME/.profile" "$HOME/.bash_profile"; do
  if [ -f "$f" ]; then
    sed -i '/NVM_DIR/d' "$f"
  fi
done"""
    RUN_AS_USER = True
    SOURCE_MESSAGE = "使用 nvm 官方安装脚本"


if __name__ == "__main__":
    from common import print_result

    print_result(NodeNvmSource().get_result())
