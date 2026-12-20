import argparse
import io
import json
import sys
import tarfile
import urllib.request
from email.utils import parsedate_to_datetime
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

VERSION_URL = "https://api.trae.cn/icube/api/v1/native/version/trae/cn/latest"
CONTROL_BYTES = 64 * 1024
APP_ID = "trae"
APP_NAME = "Trae IDE"


class TraePackageSource:
    PACKAGE_NAMES = ("trae-cn", "trae")

    def __init__(self, url: str = VERSION_URL, timeout: float = 15.0) -> None:
        self.url = url
        self.timeout = timeout

    async def resolve_download_url(self, url: str) -> str:
        return url

    def fetch_manifest(self) -> dict[str, Any]:
        request = urllib.request.Request(
            self.url,
            headers={"User-Agent": "linux-app-store/0.1"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return json.load(response)

    def fetch_control(self, url: str) -> tuple[dict[str, str], str]:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "linux-app-store/0.1",
                "Range": f"bytes=0-{CONTROL_BYTES - 1}",
            },
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            data = response.read(CONTROL_BYTES)
            last_modified = str(response.headers.get("Last-Modified") or "")

        if not data.startswith(b"!<arch>\n"):
            raise RuntimeError("Trae deb 格式无效")

        position = 8
        while position + 60 <= len(data):
            header = data[position : position + 60]
            name = header[:16].decode(errors="replace").strip()
            try:
                size = int(header[48:58].decode().strip())
            except ValueError:
                break
            body = data[position + 60 : position + 60 + size]

            if name.startswith("control.tar"):
                with tarfile.open(fileobj=io.BytesIO(body), mode="r:*") as archive:
                    member = next(
                        (item for item in archive.getmembers() if item.name.endswith("control")),
                        None,
                    )
                    if member is None:
                        raise RuntimeError("Trae deb 中未找到 control 文件")
                    control_file = archive.extractfile(member)
                    if control_file is None:
                        raise RuntimeError("Trae deb 中的 control 文件无法读取")
                    text = control_file.read().decode("utf-8", errors="replace")

                fields: dict[str, str] = {}
                for line in text.splitlines():
                    if ":" in line:
                        key, value = line.split(":", 1)
                        fields[key.strip()] = value.strip()
                return fields, last_modified

            position += 60 + size + (size % 2)

        raise RuntimeError("Trae deb 前部未找到 control 元数据")

    @staticmethod
    def parse_release_date(last_modified: str) -> str:
        if not last_modified:
            return ""
        try:
            return parsedate_to_datetime(last_modified).date().isoformat()
        except (TypeError, ValueError):
            return last_modified[:10]

    def list_packages(self) -> list[dict[str, str]]:
        payload = self.fetch_manifest()
        linux = ((payload.get("data") or {}).get("manifest") or {}).get("linux") or {}
        downloads = linux.get("download") or []
        versions = linux.get("versions") or []
        if not downloads:
            raise RuntimeError("Trae 版本接口未返回 Linux 下载信息")

        entry = next((item for item in downloads if item.get("region") == "cn"), downloads[0])
        packages: list[dict[str, str]] = []

        for arch_key, arch in (("x64.deb", "x64"), ("arm64.deb", "arm64")):
            url = str(entry.get(arch_key) or "")
            if not url:
                continue

            control, last_modified = self.fetch_control(url)
            api_version = next(
                (
                    str(item.get("version") or "")
                    for item in versions
                    if item.get("region") == "cn" and item.get("arch") == arch_key
                ),
                "",
            )
            version = control.get("Version") or api_version

            packages.append(
                make_package(
                    APP_ID,
                    APP_NAME,
                    version,
                    self.parse_release_date(last_modified),
                    arch,
                    "deb",
                    url,
                    format_size(fetch_content_length(url, self.timeout)),
                )
            )

        if not packages:
            raise RuntimeError("Trae 版本接口未返回可用 deb 包")
        return packages

    def get_package(self, arch: str = "x64", package_format: str = "deb") -> dict[str, str]:
        matched = filter_packages(self.list_packages(), arch, package_format)
        if matched:
            return matched[0]

        normalized_arch = normalize_arch(arch)
        raise LookupError(f"未找到 Trae IDE {normalized_arch} 的 {package_format} 安装包")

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
            return error_result(APP_ID, APP_NAME, "未找到匹配的 Trae IDE 安装包")
        return ok_result(APP_ID, APP_NAME, packages)

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        return self.get_package(arch, package_format)["download_url"]


def main() -> None:
    parser = argparse.ArgumentParser(description="获取 Trae IDE Linux 下载地址")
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

    source = TraePackageSource()
    if args.list:
        raise SystemExit(print_result(source.get_result(), args.url_only))

    result = source.get_result(args.arch, args.package_format)
    raise SystemExit(print_result(result, args.url_only))


if __name__ == "__main__":
    main()
