# 下载链接在 html > body > div.layout > div.pop > div.box > ul.version_ul 中，为直链
# 页面地址 https://www.wps.cn/product/wpslinux

import argparse
import hashlib
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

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

PAGE_URL = "https://www.wps.cn/product/wpslinux"
SECURITY_KEY = "7f8faaaa468174dc1c9cd62e5f218a5b"
APP_ID = "wps"
APP_NAME = "WPS Office"


class WPSPackageSource:
    PACKAGE_NAMES = ("wps-office",)

    def __init__(self, url: str = PAGE_URL, timeout: float = 15.0) -> None:
        self.url = url
        self.timeout = timeout

    async def resolve_download_url(self, url: str) -> str:
        return self._signed_url(url)

    def _signed_url(self, url: str) -> str:
        parsed = urllib.parse.urlsplit(url)
        timestamp = int(time.time())
        token = hashlib.md5(
            (SECURITY_KEY + parsed.path + str(timestamp)).encode("utf-8")
        ).hexdigest()
        separator = "&" if parsed.query else "?"
        return f"{url}{separator}t={timestamp}&k={token}"

    def fetch_html(self) -> str:
        request = urllib.request.Request(
            self.url,
            headers={"User-Agent": "linux-app-store/0.1"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return response.read().decode("utf-8", errors="replace")

    def list_packages(self) -> list[dict[str, str]]:
        soup = BeautifulSoup(self.fetch_html(), "html.parser")
        version_list = soup.select_one("ul.version_ul")
        if not version_list:
            raise RuntimeError("页面中未找到 ul.version_ul 版本列表")

        packages: list[dict[str, str]] = []
        for item in version_list.find_all("li", recursive=False):
            title_node = item.select_one(".version_title")
            code_node = item.select_one(".version_code")
            if not title_node:
                continue

            title = title_node.get_text(" ", strip=True)
            package_format = self._parse_format(title)
            if not package_format:
                continue

            url = self._extract_url(item, package_format)
            if not url:
                continue

            arch = self._arch_from_url(url)
            if not arch:
                continue

            code_text = code_node.get_text(" ", strip=True) if code_node else ""
            packages.append(
                make_package(
                    APP_ID,
                    APP_NAME,
                    self._parse_version(code_text),
                    self._parse_release_date(code_text),
                    arch,
                    package_format,
                    url,
                    format_size(fetch_content_length(self._signed_url(url), self.timeout)),
                )
            )

        if not packages:
            raise RuntimeError("版本列表中未解析到可用下载链接")
        return packages

    @staticmethod
    def _parse_format(title: str) -> str:
        match = re.search(r"(deb|rpm|appimage)", title, re.I)
        return match.group(1).lower() if match else ""

    @staticmethod
    def _extract_url(item: Any, package_format: str) -> str:
        anchors = item.find_all("a")

        for anchor in anchors:
            href = anchor.get("href", "").strip()
            if href.startswith(("http://", "https://")) and f".{package_format}" in href.lower():
                return href

        pattern = re.compile(r"downLoad\(\s*['\"](https?://[^'\"]+)", re.I)
        for anchor in anchors:
            match = pattern.search(anchor.get("onclick", ""))
            if match:
                return match.group(1)

        return ""

    @staticmethod
    def _arch_from_url(url: str) -> str:
        filename = url.rsplit("/", 1)[-1].lower()
        match = re.search(
            r"(?:^|[._-])(amd64|x86_64|x64|arm64|aarch64|i386|i486|i586|i686|x86|loongarch64|mips64el)(?:[._-]|$)",
            filename,
        )
        return normalize_arch(match.group(1)) if match else ""

    @staticmethod
    def _parse_version(text: str) -> str:
        match = re.search(r"版本\s*([0-9][0-9A-Za-z.+-]*)", text)
        return match.group(1) if match else ""

    @staticmethod
    def _parse_release_date(text: str) -> str:
        match = re.search(r"(\d{4}[.-]\d{1,2}[.-]\d{1,2})", text)
        return match.group(1) if match else ""

    def get_package(self, arch: str = "x64", package_format: str = "deb") -> dict[str, str]:
        matched = filter_packages(self.list_packages(), arch, package_format)
        if matched:
            return matched[0]

        normalized_arch = normalize_arch(arch)
        raise LookupError(f"未找到 WPS {normalized_arch} 的 {package_format} 安装包")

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
            return error_result(APP_ID, APP_NAME, "未找到匹配的 WPS 安装包")
        return ok_result(APP_ID, APP_NAME, packages)

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        return self.get_package(arch, package_format)["download_url"]


def main() -> None:
    parser = argparse.ArgumentParser(description="获取 WPS Office Linux 最新版下载地址")
    parser.add_argument(
        "--arch",
        default="x64",
        help="架构别名：x64/x86_64/amd64/x86/i686/arm64/aarch64",
    )
    parser.add_argument(
        "--format",
        dest="package_format",
        default="deb",
        choices=("deb", "rpm"),
        help="包格式",
    )
    parser.add_argument("--list", action="store_true", help="列出全部可用包")
    parser.add_argument("--url-only", action="store_true", help="只输出 URL")
    args = parser.parse_args()

    source = WPSPackageSource()
    if args.list:
        raise SystemExit(print_result(source.get_result(), args.url_only))

    result = source.get_result(args.arch, args.package_format)
    raise SystemExit(print_result(result, args.url_only))


if __name__ == "__main__":
    main()
