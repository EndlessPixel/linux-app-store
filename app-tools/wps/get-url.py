# 下载链接在 html > body > div.layout > div.pop > div.box > ul.version_ul 中，为直链
# 页面地址 https://www.wps.cn/product/wpslinux

import argparse
import re
import sys
import urllib.request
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

PAGE_URL = "https://www.wps.cn/product/wpslinux"
APP_ID = "wps"
APP_NAME = "WPS Office"


class WPSPackageSource:
    def __init__(self, url: str = PAGE_URL, timeout: float = 15.0) -> None:
        self.url = url
        self.timeout = timeout

    def fetch_html(self) -> str:
        request = urllib.request.Request(
            self.url,
            headers={"User-Agent": "linux-app-store/0.1"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return response.read().decode("utf-8", errors="replace")

    def list_packages(self) -> list[dict[str, str]]:
        html = self.fetch_html()
        block = re.search(r'<ul class="version_ul[^"]*".*?</ul>', html, re.S)
        if not block:
            raise RuntimeError("页面中未找到 ul.version_ul 版本列表")

        packages: list[dict[str, str]] = []
        for item in re.findall(r"<li>.*?</li>", block.group(0), re.S):
            format_match = re.search(r'<span class="version_class">([^<]+)</span>', item)
            title_match = re.search(r'<h3 class="version_title">([^<]+)</h3>', item)
            code_match = re.search(r'<p class="version_code">([^<]+)</p>', item)
            url_match = re.search(r"downLoad\(\s*['\"](https?://[^'\"]+)", item)
            if not (format_match and title_match and url_match):
                continue

            title = title_match.group(1).strip()
            package_format = format_match.group(1).strip().lower()
            version_text = code_match.group(1).strip() if code_match else ""
            version_match = re.search(r"版本([0-9][0-9A-Za-z.+-]*)", version_text)
            date_match = re.search(r"(\d{4}[.-]\d{1,2}[.-]\d{1,2})", version_text)

            packages.append(
                make_package(
                    APP_ID,
                    APP_NAME,
                    version_match.group(1) if version_match else "",
                    date_match.group(1) if date_match else "",
                    self._parse_arch(title),
                    package_format,
                    url_match.group(1),
                )
            )

        if not packages:
            raise RuntimeError("版本列表中未解析到可用下载链接")
        return packages

    @staticmethod
    def _parse_arch(title: str) -> str:
        if "arm" in title.lower():
            return "arm64"
        if "64位" in title:
            return "x64"
        if "32位" in title:
            return "x86"
        return title.lower()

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
    parser.add_argument("--arch", default="x64", help="架构：x64/x86/arm64")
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
