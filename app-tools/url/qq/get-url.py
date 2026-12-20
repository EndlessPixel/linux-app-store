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
import asyncio
import json
import ssl
import sys
import urllib.request
from pathlib import Path
from typing import Any

import httpx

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

CONFIG_URL = "https://qq-web.cdn-go.cn/im.qq.com_new/latest/rainbow/pcConfig.json"
SIGN_URL = (
    "https://im.qq.com/http2rpc/gotrpc/noauth/trpc.qqntv2.urlsign.UrlSign/GetSign"
)
_system_ca = ssl.get_default_verify_paths().openssl_cafile
VERIFY = _system_ca if _system_ca and Path(_system_ca).is_file() else True
APP_ID = "qq"
APP_NAME = "QQ"


class QQPackageSource:
    PACKAGE_NAMES = ("qq", "linuxqq")

    def __init__(self, url: str = CONFIG_URL, timeout: float = 15.0) -> None:
        self.url = url
        self.timeout = timeout

    async def resolve_download_url(self, url: str) -> str:
        return await asyncio.to_thread(self._signed_url, url)

    def _signed_url(self, url: str) -> str:
        headers = {
            "content-type": "application/json",
            "x-oidb": '{"uint32_command":"0x9b8e","uint32_service_type":1}',
            "Origin": "https://im.qq.com",
            "Referer": "https://im.qq.com/",
        }
        with httpx.Client(
            timeout=httpx.Timeout(15.0, connect=10.0),
            headers=headers,
            verify=VERIFY,
        ) as client:
            response = client.post(SIGN_URL, json={"url": url})
            response.raise_for_status()
            payload = response.json()

        if payload.get("retcode") != 0:
            raise RuntimeError("QQ 下载地址签名失败")
        signed_url = (payload.get("data") or {}).get("url")
        if not signed_url:
            raise RuntimeError("QQ 签名接口未返回下载地址")
        return signed_url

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
                make_package(
                    APP_ID,
                    APP_NAME,
                    version,
                    update_date,
                    "x64",
                    package_format,
                    url,
                    format_size(fetch_content_length(self._signed_url(url), self.timeout)),
                )
            )

        arm_urls = linux.get("armDownloadUrl", {})
        for package_format, url in arm_urls.items():
            packages.append(
                make_package(
                    APP_ID,
                    APP_NAME,
                    version,
                    update_date,
                    "arm64",
                    package_format,
                    url,
                    format_size(fetch_content_length(self._signed_url(url), self.timeout)),
                )
            )

        for arch_key, arch in (
            ("loongarchDownloadUrl", "loongarch64"),
            ("mipsDownloadUrl", "mips64el"),
        ):
            url = linux.get(arch_key)
            if url:
                packages.append(
                    make_package(
                        APP_ID,
                        APP_NAME,
                        version,
                        update_date,
                        arch,
                        "deb",
                        url,
                        format_size(fetch_content_length(self._signed_url(url), self.timeout)),
                    )
                )

        return packages

    def get_package(self, arch: str = "x64", package_format: str = "deb") -> dict[str, str]:
        matched = filter_packages(self.list_packages(), arch, package_format)
        if matched:
            return matched[0]

        normalized_arch = normalize_arch(arch)
        raise LookupError(f"未找到 QQ {normalized_arch} 的 {package_format} 安装包")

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
            return error_result(APP_ID, APP_NAME, "未找到匹配的 QQ 安装包")
        return ok_result(APP_ID, APP_NAME, packages)

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        return self.get_package(arch, package_format)["download_url"]


def main() -> None:
    parser = argparse.ArgumentParser(description="获取 QQ Linux 最新版下载地址")
    parser.add_argument(
        "--arch",
        default="x64",
        help="架构别名：x64/x86_64/amd64/arm64/aarch64/loongarch64/mips64el",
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

    source = QQPackageSource()
    if args.list:
        raise SystemExit(print_result(source.get_result(), args.url_only))

    result = source.get_result(args.arch, args.package_format)
    raise SystemExit(print_result(result, args.url_only))


if __name__ == "__main__":
    main()
