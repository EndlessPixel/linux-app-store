import argparse
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import (  # noqa: E402
    error_result,
    filter_packages,
    format_size,
    make_package,
    normalize_arch,
    ok_result,
    print_result,
)

RELEASES_API = (
    "https://api.github.com/repos/Axolotl-Launcher/Axolotl/releases/latest"
)
APP_ID = "axolotl"
APP_NAME = "Axolotl Launcher"


class AxolotlPackageSource:
    PACKAGE_NAMES = ("axolotl-launcher",)

    def __init__(self, url: str = RELEASES_API, timeout: float = 15.0) -> None:
        self.url = url
        self.timeout = timeout

    async def resolve_download_url(self, url: str) -> str:
        return url

    def fetch_release(self) -> dict[str, Any]:
        request = urllib.request.Request(
            self.url,
            headers={
                "User-Agent": "linux-app-store/0.1",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return json.load(response)

    def list_packages(self) -> list[dict[str, str]]:
        release = self.fetch_release()
        version = str(release.get("tag_name") or "").lstrip("vV")
        published = str(release.get("published_at") or "")
        release_date = published[:10]

        packages: list[dict[str, str]] = []
        for asset in release.get("assets", []):
            name = str(asset.get("name") or "")
            lowered = name.lower()
            if not lowered.endswith(".deb") or lowered.endswith(".sig"):
                continue

            if "x86_64" in lowered or "amd64" in lowered:
                arch = "amd64"
            elif "aarch64" in lowered or "arm64" in lowered:
                arch = "arm64"
            else:
                continue

            packages.append(
                make_package(
                    APP_ID,
                    APP_NAME,
                    version,
                    release_date,
                    arch,
                    "deb",
                    str(asset.get("browser_download_url") or ""),
                    format_size(int(asset.get("size") or 0)),
                )
            )

        if not packages:
            raise RuntimeError("Axolotl Launcher 最新 release 中没有可用 deb 包")
        return packages

    def get_package(self, arch: str = "x64", package_format: str = "deb") -> dict[str, str]:
        matched = filter_packages(self.list_packages(), arch, package_format)
        if matched:
            return matched[0]

        normalized_arch = normalize_arch(arch)
        raise LookupError(f"未找到 Axolotl Launcher {normalized_arch} 的 {package_format} 安装包")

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
            return error_result(APP_ID, APP_NAME, "未找到匹配的 Axolotl Launcher 安装包")
        return ok_result(APP_ID, APP_NAME, packages)

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        return self.get_package(arch, package_format)["download_url"]


def main() -> None:
    parser = argparse.ArgumentParser(description="获取 Axolotl Launcher Linux 下载地址")
    parser.add_argument(
        "--arch",
        default="x64",
        help="架构别名：x64/x86_64/amd64/arm64/aarch64",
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

    source = AxolotlPackageSource()
    if args.list:
        raise SystemExit(print_result(source.get_result(), args.url_only))

    result = source.get_result(args.arch, args.package_format)
    raise SystemExit(print_result(result, args.url_only))


if __name__ == "__main__":
    main()
