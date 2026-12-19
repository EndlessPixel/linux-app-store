# 拉取https://qq-web.cdn-go.cn/im.qq.com_new/latest/rainbow/pcConfig.json获得软件包列表
# 格式
'''
{
    "Windows": {
        "version": "9.9.38",
        "updateDate": "2026-12-16",
        "downloadUrl": "https://qqdl.gtimg.cn/qqfile/qq/PCQQ/PCQQ9.7.25/QQ9.7.25.29417.exe",
        "ntDownloadUrl": "https://qqdl.gtimg.cn/qqfile/QQNTV2/9.9.38/release/4bf75e37/QQ_9.9.38_261216_x86_01.exe",
        "ntDownloadX64Url": "https://qqdl.gtimg.cn/qqfile/QQNTV2/9.9.38/release/4bf75e37/QQ_9.9.38_261216_x64_01.exe",
        "ntDownloadARMUrl": "https://qqdl.gtimg.cn/qqfile/QQNTV2/9.9.38/release/4bf75e37/QQ_9.9.38_261216_arm64_01.exe"
    },
    "Linux": {
        "version": "3.2.36",
        "x64DownloadUrl": {
            "deb": "https://qqdl.gtimg.cn/qqfile/QQNTV2/9.9.38/release/1f13231a/QQ_3.2.36_261216_amd64_01.deb",
            "appimage": "https://qqdl.gtimg.cn/qqfile/QQNTV2/9.9.38/release/1f13231a/QQ_3.2.36_261216_x86_64_01.AppImage",
            "rpm": "https://qqdl.gtimg.cn/qqfile/QQNTV2/9.9.38/release/1f13231a/QQ_3.2.36_261216_x86_64_01.rpm"
        },
        "armDownloadUrl": {
            "deb": "https://qqdl.gtimg.cn/qqfile/QQNTV2/9.9.38/release/1f13231a/QQ_3.2.36_261216_arm64_01.deb",
            "rpm": "https://qqdl.gtimg.cn/qqfile/QQNTV2/9.9.38/release/1f13231a/QQ_3.2.36_261216_aarch64_01.rpm",
            "appimage": "https://qqdl.gtimg.cn/qqfile/QQNTV2/9.9.38/release/1f13231a/QQ_3.2.36_261216_arm64_01.AppImage"
        },
        "updateDate": "2026-12-16",
        "loongarchDownloadUrl": "https://qqdl.gtimg.cn/qqfile/QQNTV2/9.9.38/release/1f13231a/QQ_3.2.36_261216_loongarch64_01.deb",
        "mipsDownloadUrl": "https://qqdl.gtimg.cn/qqfile/QQNTV2/9.9.33/release/3f89efc5/QQ_3.2.32_260812_mips64el_01.deb"
    },
    "macOS": {
        "version": "7.0.6 (Intel+Apple Silicon)",
        "updateDate": "2026-12-16",
        "downloadUrl": "https://qqdl.gtimg.cn/qqfile/QQNTV2/9.9.38/release/0c113845/QQ_7.0.6_261216_01.dmg"
    }
}
'''

import argparse
import json
import urllib.request
from typing import Any

CONFIG_URL = "https://qq-web.cdn-go.cn/im.qq.com_new/latest/rainbow/pcConfig.json"


class QQPackageSource:
    def __init__(self, url: str = CONFIG_URL, timeout: float = 15.0) -> None:
        self.url = url
        self.timeout = timeout

    def fetch_config(self) -> dict[str, Any]:
        request = urllib.request.Request(
            self.url,
            headers={"User-Agent": "linux-app-store/0.1"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return json.load(response)

    def list_packages(self) -> list[dict[str, str]]:
        linux = self.fetch_config().get("Linux", {})
        version = str(linux.get("version", ""))
        update_date = str(linux.get("updateDate", ""))
        packages: list[dict[str, str]] = []

        x64_urls = linux.get("x64DownloadUrl", {})
        for package_format, url in x64_urls.items():
            packages.append(
                {
                    "name": "QQ",
                    "version": version,
                    "update_date": update_date,
                    "arch": "x64",
                    "format": package_format,
                    "url": url,
                }
            )

        arm_urls = linux.get("armDownloadUrl", {})
        for package_format, url in arm_urls.items():
            packages.append(
                {
                    "name": "QQ",
                    "version": version,
                    "update_date": update_date,
                    "arch": "arm64",
                    "format": package_format,
                    "url": url,
                }
            )

        for arch_key, arch in (
            ("loongarchDownloadUrl", "loongarch64"),
            ("mipsDownloadUrl", "mips64el"),
        ):
            url = linux.get(arch_key)
            if url:
                packages.append(
                    {
                        "name": "QQ",
                        "version": version,
                        "update_date": update_date,
                        "arch": arch,
                        "format": "deb",
                        "url": url,
                    }
                )

        return packages

    def get_package(self, arch: str = "x64", package_format: str = "deb") -> dict[str, str]:
        normalized_arch = arch.lower().replace("amd64", "x64").replace("x86_64", "x64")
        normalized_arch = normalized_arch.replace("aarch64", "arm64")

        for package in self.list_packages():
            if package["arch"] == normalized_arch and package["format"] == package_format:
                return package

        raise LookupError(f"未找到 QQ {normalized_arch} 的 {package_format} 安装包")

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        return self.get_package(arch, package_format)["url"]


def main() -> None:
    parser = argparse.ArgumentParser(description="获取 QQ Linux 最新版下载地址")
    parser.add_argument("--arch", default="x64", help="架构：x64/arm64/loongarch64/mips64el")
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

    source = QQPackageSource()
    if args.list:
        print(json.dumps(source.list_packages(), ensure_ascii=False, indent=2))
        return

    package = source.get_package(args.arch, args.package_format)
    print(package["url"] if args.url_only else json.dumps(package, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
