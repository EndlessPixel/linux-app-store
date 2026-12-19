# 下载链接在 html > body > div.layout > div.pop > div.box > ul.version_ul 中，为直链
# 页面地址 https://www.wps.cn/product/wpslinux

import argparse
import json
import re
import urllib.request

PAGE_URL = "https://www.wps.cn/product/wpslinux"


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
                {
                    "name": "WPS Office",
                    "version": version_match.group(1) if version_match else "",
                    "update_date": date_match.group(1) if date_match else "",
                    "arch": self._parse_arch(title),
                    "format": package_format,
                    "url": url_match.group(1),
                }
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
        normalized_arch = arch.lower().replace("amd64", "x64").replace("x86_64", "x64")
        normalized_arch = normalized_arch.replace("aarch64", "arm64")

        for package in self.list_packages():
            if package["arch"] == normalized_arch and package["format"] == package_format:
                return package

        raise LookupError(f"未找到 WPS {normalized_arch} 的 {package_format} 安装包")

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        return self.get_package(arch, package_format)["url"]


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
        print(json.dumps(source.list_packages(), ensure_ascii=False, indent=2))
        return

    package = source.get_package(args.arch, args.package_format)
    print(package["url"] if args.url_only else json.dumps(package, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
