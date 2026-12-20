import os
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import make_package, ok_result, print_result  # noqa: E402


class CommandPackageSource:
    APP_ID = ""
    APP_NAME = ""
    PACKAGE_NAMES: tuple[str, ...] = ()
    FORMAT = "command"
    INSTALL_COMMAND = ""
    UNINSTALL_COMMAND = ""
    CHECK_COMMAND = ""
    VERSION_COMMAND = ""
    RUN_AS_USER = False
    SOURCE_MESSAGE = "使用官方安装命令"

    def __init__(self, timeout: float = 20.0) -> None:
        self.timeout = timeout

    def candidate_version(self) -> str:
        if not self.VERSION_COMMAND:
            return ""
        environment = dict(os.environ, LC_ALL="C")
        try:
            result = subprocess.run(
                ["/bin/sh", "-c", self.VERSION_COMMAND],
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
                env=environment,
            )
        except (OSError, subprocess.TimeoutExpired):
            return ""

        for line in result.stdout.splitlines():
            stripped = line.strip()
            if stripped.startswith("Candidate:"):
                return stripped.split(":", 1)[1].strip()
            if stripped.startswith("候选："):
                return stripped.split("：", 1)[1].strip()
        return ""

    def list_packages(self) -> list[dict[str, str]]:
        package = make_package(
            self.APP_ID,
            self.APP_NAME,
            self.candidate_version(),
            "",
            "x64",
            self.FORMAT,
            "",
            "",
        )
        package.update(
            {
                "install_command": self.INSTALL_COMMAND,
                "uninstall_command": self.UNINSTALL_COMMAND,
                "check_command": self.CHECK_COMMAND,
                "run_as_user": "1" if self.RUN_AS_USER else "0",
                "source_message": self.SOURCE_MESSAGE,
            }
        )
        return [package]

    async def resolve_download_url(self, url: str) -> str:
        return url

    def get_result(
        self,
        arch: str | None = None,
        package_format: str | None = None,
    ) -> dict[str, Any]:
        return ok_result(self.APP_ID, self.APP_NAME, self.list_packages())

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        return ""


if __name__ == "__main__":
    print_result(CommandPackageSource().get_result())
