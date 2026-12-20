import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import (  # noqa: E402
    error_result,
    filter_packages,
    make_package,
    normalize_arch,
    ok_result,
    print_result,
)

DEB_URL = "https://media.st.dl.eccdnx.com/client/installer/steam.deb"
APP_ID = "steam"
APP_NAME = "Steam"
PACKAGE_VERSION = "1:1.0.0.87"
RELEASE_DATE = "2026-06-26"
PACKAGE_SIZE = "20 MB"


class SteamPackageSource:
    PACKAGE_NAMES = ("steam-launcher", "steam")

    def __init__(self, url: str = DEB_URL, timeout: float = 15.0) -> None:
        self.url = url
        self.timeout = timeout

    async def resolve_download_url(self, url: str) -> str:
        return url

    def list_packages(self) -> list[dict[str, str]]:
        return [
            make_package(
                APP_ID,
                APP_NAME,
                PACKAGE_VERSION,
                RELEASE_DATE,
                "amd64",
                "deb",
                self.url,
            )
        ]

    def get_package(self, arch: str = "x64", package_format: str = "deb") -> dict[str, str]:
        matched = filter_packages(self.list_packages(), arch, package_format)
        if matched:
            return matched[0]

        normalized_arch = normalize_arch(arch)
        raise LookupError(f"未找到 Steam {normalized_arch} 的 {package_format} 安装包")

    def get_result(
        self,
        arch: str | None = None,
        package_format: str | None = None,
    ) -> dict[str, Any]:
        try:
            packages = filter_packages(self.list_packages(), arch, package_format)
        except Exception as error:
            return error_result(APP_ID, APP_NAME, str(error))

        if not packages:
            return error_result(APP_ID, APP_NAME, "未找到匹配的 Steam 安装包")
        return ok_result(APP_ID, APP_NAME, packages)

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        return self.get_package(arch, package_format)["download_url"]


def main() -> None:
    parser = argparse.ArgumentParser(description="获取 Steam Linux 下载地址")
    parser.add_argument(
        "--arch",
        default="x64",
        help="架构别名：x64/x86_64/amd64",
    )
    parser.add_argument(
        "--format",
        dest="package_format",
        default="deb",
        choices=("deb",),
        help="包格式",
    )
    parser.add_argument("--list", action="store_true", help="列出全部可用包")
    parser.add_argument("--url-only", action="store_true", help="只输出 URL")
    args = parser.parse_args()

    source = SteamPackageSource()
    if args.list:
        raise SystemExit(print_result(source.get_result(), args.url_only))

    result = source.get_result(args.arch, args.package_format)
    raise SystemExit(print_result(result, args.url_only))


if __name__ == "__main__":
    main()
