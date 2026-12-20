import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from command_source import CommandPackageSource  # noqa: E402


class AptBundleSource(CommandPackageSource):
    PACKAGES: tuple[str, ...] = ()
    VERSION_PACKAGE = ""

    @property
    def PACKAGE_NAMES(self) -> tuple[str, ...]:
        return self.PACKAGES

    @property
    def INSTALL_COMMAND(self) -> str:
        return "apt-get install -y " + " ".join(self.PACKAGES)

    @property
    def UNINSTALL_COMMAND(self) -> str:
        return "apt-get remove -y " + " ".join(self.PACKAGES)

    @property
    def CHECK_COMMAND(self) -> str:
        return f"dpkg-query -W -f='${{Version}}' {self.VERSION_PACKAGE} 2>/dev/null"

    @property
    def VERSION_COMMAND(self) -> str:
        return f"apt-cache policy {self.VERSION_PACKAGE}"

    SOURCE_MESSAGE = "使用 Ubuntu apt 软件源"
