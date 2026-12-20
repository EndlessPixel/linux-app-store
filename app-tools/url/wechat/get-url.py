import argparse
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from common import (  # noqa: E402
    error_result,
    fetch_content_length,
    filter_packages,
    format_size,
    make_package,
    normalize_arch,
    ok_result,
    print_result,
)

PAGE_URL = "https://linux.weixin.qq.com/"
APP_ID = "wechat"
APP_NAME = "微信"
URL_PATTERN = re.compile(r'https://[^"\']*WeChatLinux[^"\']*\.(?:deb|rpm|AppImage)')


class WechatPackageSource:
    PACKAGE_NAMES = ("wechat",)

    def __init__(self, url: str = PAGE_URL, timeout: float = 15.0) -> None:
        self.url = url
        self.timeout = timeout

    async def resolve_download_url(self, url: str) -> str:
        return url

    def fetch_html(self) -> str:
        request = urllib.request.Request(
            self.url,
            headers={"User-Agent": "linux-app-store/0.1"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return response.read().decode("utf-8", errors="replace")

    def list_packages(self) -> list[dict[str, str]]:
        html = self.fetch_html()
        version = self._parse_version(html)
        packages: list[dict[str, str]] = []
        seen: set[str] = set()

        for url in URL_PATTERN.findall(html):
            if url in seen:
                continue
            seen.add(url)

            filename = url.rsplit("/", 1)[-1].lower()
            arch_match = re.search(r"x86_64|amd64|arm64|aarch64|loongarch", filename)
            if not arch_match:
                continue

            suffix = filename.rsplit(".", 1)[-1]
            package_format = "appimage" if suffix == "appimage" else suffix
            packages.append(
                make_package(
                    APP_ID,
                    APP_NAME,
                    version,
                    "",
                    normalize_arch(arch_match.group(0)),
                    package_format,
                    url,
                    format_size(fetch_content_length(url, self.timeout)),
                )
            )

        if not packages:
            raise RuntimeError("页面中未解析到微信 Linux 下载链接")
        return packages

    @staticmethod
    def _parse_version(html: str) -> str:
        match = re.search(r'class="main-section__bd-version"[^>]*>\s*([0-9][^<]+)', html)
        if not match:
            match = re.search(r'class="version"[^>]*>\s*([0-9][^<]+)', html)
        return match.group(1).strip() if match else ""

    def get_package(self, arch: str = "x64", package_format: str = "deb") -> dict[str, str]:
        matched = filter_packages(self.list_packages(), arch, package_format)
        if matched:
            return matched[0]

        normalized_arch = normalize_arch(arch)
        raise LookupError(f"未找到微信 {normalized_arch} 的 {package_format} 安装包")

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
            return error_result(APP_ID, APP_NAME, "未找到匹配的微信安装包")
        return ok_result(APP_ID, APP_NAME, packages)

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        return self.get_package(arch, package_format)["download_url"]


def main() -> None:
    parser = argparse.ArgumentParser(description="获取微信 Linux 最新版下载地址")
    parser.add_argument(
        "--arch",
        default="x64",
        help="架构别名：x64/x86_64/amd64/arm64/aarch64/loongarch64",
    )
    parser.add_argument(
        "--format",
        dest="package_format",
        default="deb",
        choices=("deb", "rpm", "appimage"),
        help="包格式",
    )
    parser.add_argument("--list", action="store_true", help="列出全部可用包")
    parser.add_argument("--url-only", action="store_true", help="只输出 URL")
    args = parser.parse_args()

    source = WechatPackageSource()
    if args.list:
        raise SystemExit(print_result(source.get_result(), args.url_only))

    result = source.get_result(args.arch, args.package_format)
    raise SystemExit(print_result(result, args.url_only))


if __name__ == "__main__":
    main()
