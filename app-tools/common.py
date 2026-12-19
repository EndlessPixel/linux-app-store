import json
import sys
from typing import Any

SCHEMA_VERSION = 1
STATUS_OK = "ok"
STATUS_UNAVAILABLE = "unavailable"
STATUS_ERROR = "error"


def normalize_arch(arch: str) -> str:
    normalized = arch.lower().replace("amd64", "x64").replace("x86_64", "x64")
    return normalized.replace("aarch64", "arm64")


def make_package(
    app_id: str,
    name: str,
    version: str,
    release_date: str,
    arch: str,
    package_format: str,
    url: str,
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
