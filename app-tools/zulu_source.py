import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (  # noqa: E402
    error_result,
    format_size,
    make_package,
    ok_result,
    print_result,
)

API_URL = "https://api.azul.com/metadata/v1/zulu/packages"
INCLUDE_FIELDS = ",".join(
    (
        "java_package_features",
        "release_status",
        "support_term",
        "os",
        "arch",
        "hw_bitness",
        "abi",
        "java_package_type",
        "javafx_bundled",
        "sha256_hash",
        "cpu_gen",
        "size",
        "archive_type",
        "certifications",
        "lib_c_type",
        "crac_supported",
    )
)


class ZuluSource:
    APP_ID = ""
    APP_NAME = ""
    JAVA_MAJOR = 0
    PACKAGE_NAMES: tuple[str, ...] = ()

    def __init__(self, timeout: float = 20.0) -> None:
        self.timeout = timeout

    def api_url(self) -> str:
        params = {
            "java_version": str(self.JAVA_MAJOR),
            "java_package_type": "jdk",
            "os": "linux",
            "archive_type": "deb",
            "release_status": "ga",
            "availability_types": "ca",
            "latest": "true",
            "page_size": "1000",
            "include_fields": INCLUDE_FIELDS,
            "azul_com": "true",
        }
        return f"{API_URL}?{urllib.parse.urlencode(params)}"

    def fetch_packages(self) -> list[dict[str, Any]]:
        request = urllib.request.Request(
            self.api_url(),
            headers={"User-Agent": "linux-app-store/0.1"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            data = json.load(response)
        if not isinstance(data, list):
            raise RuntimeError("Azul API 返回格式异常")
        return data

    @staticmethod
    def package_arch(item: dict[str, Any]) -> str:
        arch = str(item.get("arch") or "").lower()
        bits = item.get("hw_bitness")
        if arch == "x86" and bits == 64:
            return "x64"
        if arch in ("arm", "aarch64") and bits == 64:
            return "arm64"
        return ""

    @staticmethod
    def is_plain_jdk(item: dict[str, Any]) -> bool:
        name = str(item.get("name") or "").lower()
        return (
            not item.get("javafx_bundled")
            and not item.get("crac_supported")
            and "-fx-" not in name
            and "-crac-" not in name
        )

    @staticmethod
    def version_text(item: dict[str, Any]) -> str:
        version = item.get("java_version") or []
        if isinstance(version, list):
            return ".".join(str(part) for part in version)
        return str(version)

    def select_package(self, packages: list[dict[str, Any]], arch: str) -> dict[str, Any] | None:
        candidates = [
            item
            for item in packages
            if self.package_arch(item) == arch
            and str(item.get("download_url") or "").endswith(".deb")
        ]
        plain = [item for item in candidates if self.is_plain_jdk(item)]
        return (plain or candidates)[0] if (plain or candidates) else None

    def list_packages(self) -> list[dict[str, str]]:
        packages = self.fetch_packages()
        result: list[dict[str, str]] = []
        for arch in ("x64", "arm64"):
            item = self.select_package(packages, arch)
            if item is None:
                continue
            result.append(
                make_package(
                    self.APP_ID,
                    self.APP_NAME,
                    self.version_text(item),
                    "",
                    arch,
                    "deb",
                    str(item.get("download_url") or ""),
                    format_size(int(item.get("size") or 0)),
                )
            )
        if not result:
            raise RuntimeError(f"未找到 Zulu JDK {self.JAVA_MAJOR} 的 Linux deb 包")
        return result

    async def resolve_download_url(self, url: str) -> str:
        return url

    def get_result(
        self,
        arch: str | None = None,
        package_format: str | None = None,
    ) -> dict[str, Any]:
        try:
            packages = self.list_packages()
        except Exception as error:
            return error_result(self.APP_ID, self.APP_NAME, str(error))
        if package_format and any(
            package["format"] != package_format for package in packages
        ):
            return error_result(self.APP_ID, self.APP_NAME, "Zulu 来源仅支持 deb 包")
        return ok_result(self.APP_ID, self.APP_NAME, packages)

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        for package in self.list_packages():
            if package["arch"] == arch and package["format"] == package_format:
                return package["download_url"]
        raise LookupError(f"未找到 Zulu JDK {self.JAVA_MAJOR} {arch} 的 deb 包")


if __name__ == "__main__":
    print_result(ZuluSource().get_result())
