import json
import urllib.request
from pathlib import Path
from typing import Any

from common import (
    error_result,
    filter_packages,
    format_size,
    make_package,
    normalize_arch,
    ok_result,
)

GITHUB_API = "https://api.github.com"


class GitHubReleaseSource:
    REPO: str = ""
    APP_ID: str = ""
    APP_NAME: str = ""
    PACKAGE_NAMES: tuple[str, ...] = ()

    def __init__(self, url: str | None = None, timeout: float = 15.0) -> None:
        self.url = url or f"{GITHUB_API}/repos/{self.REPO}/releases/latest"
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

    @staticmethod
    def arch_from_asset_name(name: str) -> str:
        lowered = name.lower()
        if "x86_64" in lowered or "amd64" in lowered:
            return "x64"
        if "aarch64" in lowered or "arm64" in lowered:
            return "arm64"
        return ""

    def list_packages(self) -> list[dict[str, str]]:
        release = self.fetch_release()
        version = str(release.get("tag_name") or "").lstrip("vV")
        published = str(release.get("published_at") or "")
        release_date = published[:10]

        packages: list[dict[str, str]] = []
        for asset in release.get("assets", []):
            name = str(asset.get("name") or "")
            if not name.lower().endswith(".deb"):
                continue

            arch = self.arch_from_asset_name(name)
            if not arch:
                continue

            packages.append(
                make_package(
                    self.APP_ID,
                    self.APP_NAME,
                    version,
                    release_date,
                    arch,
                    "deb",
                    str(asset.get("browser_download_url") or ""),
                    format_size(int(asset.get("size") or 0)),
                )
            )

        if not packages:
            raise RuntimeError(f"{self.APP_NAME} 最新 release 中没有可用 deb 包")
        return packages

    def get_package(self, arch: str = "x64", package_format: str = "deb") -> dict[str, str]:
        matched = filter_packages(self.list_packages(), arch, package_format)
        if matched:
            return matched[0]

        normalized_arch = normalize_arch(arch)
        raise LookupError(
            f"未找到 {self.APP_NAME} {normalized_arch} 的 {package_format} 安装包"
        )

    def get_result(
        self,
        arch: str | None = None,
        package_format: str | None = None,
    ) -> dict[str, Any]:
        try:
            packages = filter_packages(self.list_packages(), arch, package_format)
        except Exception as error:
            return error_result(self.APP_ID, self.APP_NAME, str(error))

        if not packages:
            return error_result(self.APP_ID, self.APP_NAME, "未找到匹配的安装包")
        return ok_result(self.APP_ID, self.APP_NAME, packages)

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        return self.get_package(arch, package_format)["download_url"]
