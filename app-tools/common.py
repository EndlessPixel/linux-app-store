import json
import re
import sys
import urllib.request
from typing import Any

SCHEMA_VERSION = 1
STATUS_OK = "ok"
STATUS_UNAVAILABLE = "unavailable"
STATUS_ERROR = "error"

ARCH_ALIASES = {
    "x64": "x64",
    "x86-64": "x64",
    "x86_64": "x64",
    "amd64": "x64",
    "amd-64": "x64",
    "64bit": "x64",
    "64-bit": "x64",
    "64位": "x64",
    "win64": "x64",
    "x86": "x86",
    "x86-32": "x86",
    "i86": "x86",
    "i386": "x86",
    "i486": "x86",
    "i586": "x86",
    "i686": "x86",
    "32bit": "x86",
    "32-bit": "x86",
    "32位": "x86",
    "win32": "x86",
    "arm64": "arm64",
    "aarch64": "arm64",
    "armv8": "arm64",
    "arm-v8": "arm64",
    "arm": "armv7",
    "armv7": "armv7",
    "armv7l": "armv7",
    "armhf": "armv7",
    "loongarch64": "loongarch64",
    "loongarch": "loongarch64",
    "mips64el": "mips64el",
    "mips": "mips64el",
}


def normalize_arch(arch: str) -> str:
    value = arch.strip().lower().replace("_", "-").replace(" ", "-")
    value = re.sub(r"-+", "-", value)

    if value in ARCH_ALIASES:
        return ARCH_ALIASES[value]
    if "arm" in value:
        return "arm64" if "64" in value else "armv7"
    if "64位" in value or "64bit" in value:
        return "x64"
    if "32位" in value or "32bit" in value:
        return "x86"
    return value


def format_size(total_bytes: int) -> str:
    if not total_bytes:
        return "—"
    if total_bytes >= 1024**3:
        return f"{total_bytes / 1024**3:.1f} GB"
    return f"{total_bytes / 1024**2:.0f} MB"


def fetch_content_length(
    url: str,
    timeout: float = 15.0,
    headers: dict[str, str] | None = None,
) -> int:
    request = urllib.request.Request(
        url,
        method="HEAD",
        headers=headers or {"User-Agent": "linux-app-store/0.1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            value = response.headers.get("Content-Length")
            return int(value) if value else 0
    except Exception:
        return 0


def make_package(
    app_id: str,
    name: str,
    version: str,
    release_date: str,
    arch: str,
    package_format: str,
    url: str,
    size: str = "",
) -> dict[str, str]:
    normalized_arch = normalize_arch(arch)
    return {
        "id": f"{app_id}-{normalized_arch}-{package_format}",
        "app_id": app_id,
        "name": name,
        "version": version,
        "release_date": release_date,
        "arch": normalized_arch,
        "format": package_format,
        "download_url": url,
        "size": size,
    }


def make_result(
    app_id: str,
    app_name: str,
    packages: list[dict[str, str]] | None = None,
    status: str = STATUS_OK,
    message: str = "",
) -> dict[str, Any]:
    items = packages or []
    return {
        "schema_version": SCHEMA_VERSION,
        "app_id": app_id,
        "app_name": app_name,
        "status": status,
        "available": status == STATUS_OK and bool(items),
        "message": message,
        "packages": items,
    }


def ok_result(app_id: str, app_name: str, packages: list[dict[str, str]]) -> dict[str, Any]:
    return make_result(app_id, app_name, packages, STATUS_OK)


def unavailable_result(app_id: str, app_name: str, message: str) -> dict[str, Any]:
    return make_result(app_id, app_name, [], STATUS_UNAVAILABLE, message)


def error_result(app_id: str, app_name: str, message: str) -> dict[str, Any]:
    return make_result(app_id, app_name, [], STATUS_ERROR, message)


def filter_packages(
    packages: list[dict[str, str]],
    arch: str | None = None,
    package_format: str | None = None,
) -> list[dict[str, str]]:
    normalized_arch = normalize_arch(arch) if arch else None
    return [
        package
        for package in packages
        if (not normalized_arch or package["arch"] == normalized_arch)
        and (not package_format or package["format"] == package_format)
    ]


def print_result(result: dict[str, Any], url_only: bool = False) -> int:
    if not url_only:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    packages = result.get("packages", [])
    if result.get("status") == STATUS_OK and packages:
        print(packages[0]["download_url"])
        return 0

    message = result.get("message") or "没有可用的下载地址"
    print(message, file=sys.stderr)
    return 1
