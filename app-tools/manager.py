import asyncio
import hashlib
import importlib.util
import json
import platform
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any, Awaitable, Callable, Mapping

import httpx

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

from common import normalize_arch  # noqa: E402

TOOL_DEFS = {
    "qq": ("qq/get-url.py", "QQPackageSource"),
    "wechat": ("wechat/get-url.py", "WechatPackageSource"),
    "wps": ("wps/get-url.py", "WPSPackageSource"),
}

QQ_SIGN_URL = (
    "https://im.qq.com/http2rpc/gotrpc/noauth/trpc.qqntv2.urlsign.UrlSign/GetSign"
)
WPS_SECURITY_KEY = "7f8faaaa468174dc1c9cd62e5f218a5b"

PACKAGE_ALIASES: dict[str, tuple[str, ...]] = {
    "qq": ("qq", "linuxqq"),
    "wechat": ("wechat",),
    "wps-office": ("wps-office",),
}

CATALOG_PATH = TOOL_DIR / "apps.json"


def get_local_arch() -> str:
    return normalize_arch(platform.machine() or "x64")


def load_app_catalog() -> list[dict[str, Any]]:
    with CATALOG_PATH.open("r", encoding="utf-8") as catalog_file:
        raw_apps = json.load(catalog_file)

    apps: list[dict[str, Any]] = []
    for item in raw_apps:
        if not item.get("source"):
            continue
        apps.append(
            {
                "id": item["id"],
                "name": item["name"],
                "description": item["description"],
                "category": item["category"],
                "size": item.get("size", "—"),
                "apt_name": item["apt_name"],
                "source": item["source"],
                "icon": item.get("icon", "APPS"),
                "color": item.get("color", "#3B82F6"),
                "version": "…",
                "available": False,
                "loading": True,
                "arch": "x64",
                "format": "deb",
                "download_url": "",
                "source_message": "正在获取最新版…",
            }
        )
    return apps


def _load_module(module_name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(module_name, path)
    if not spec or not spec.loader:
        raise RuntimeError(f"无法加载模块：{path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_source(tool_id: str) -> Any:
    relative_path, class_name = TOOL_DEFS[tool_id]
    module = _load_module(f"app_tool_{tool_id}", TOOL_DIR / relative_path)
    return getattr(module, class_name)()


def _select_package(result: dict[str, Any], arch: str) -> dict[str, str] | None:
    packages = result.get("packages") or []
    if not packages:
        return None

    for package in packages:
        if package.get("arch") == arch and package.get("format") == "deb":
            return package
    for package in packages:
        if package.get("format") == "deb":
            return package
    for package in packages:
        if package.get("arch") == arch:
            return package
    return packages[0]


async def fetch_package(
    tool_id: str,
    arch: str,
    package_format: str = "deb",
) -> tuple[dict[str, str] | None, str]:
    try:
        source = await asyncio.to_thread(_load_source, tool_id)
        result = await asyncio.to_thread(source.get_result, arch, package_format)
    except Exception as error:
        return None, str(error)

    package = _select_package(result, arch)
    if not package:
        return None, result.get("message") or "暂无可用安装包"
    return package, ""


async def resolve_download_url(source: str, url: str) -> str:
    if source == "wps" and "wpscdn.cn" in url:
        parsed = urllib.parse.urlsplit(url)
        timestamp = int(time.time())
        token = hashlib.md5(
            (WPS_SECURITY_KEY + parsed.path + str(timestamp)).encode("utf-8")
        ).hexdigest()
        separator = "&" if parsed.query else "?"
        return f"{url}{separator}t={timestamp}&k={token}"

    if source == "qq" and "qqdl.gtimg.cn" in url:
        headers = {
            "content-type": "application/json",
            "x-oidb": '{"uint32_command":"0x9b8e","uint32_service_type":1}',
            "Origin": "https://im.qq.com",
            "Referer": "https://im.qq.com/",
        }
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(15.0, connect=10.0), headers=headers
        ) as client:
            response = await client.post(QQ_SIGN_URL, json={"url": url})
            response.raise_for_status()
            payload = response.json()

        if payload.get("retcode") != 0:
            raise RuntimeError("QQ 下载地址签名失败")
        signed_url = (payload.get("data") or {}).get("url")
        if not signed_url:
            raise RuntimeError("QQ 签名接口未返回下载地址")
        return signed_url

    return url


async def download_file(
    url: str,
    destination: str,
    on_progress: Callable[[int, int], Awaitable[None]] | None = None,
) -> int:
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(30.0, connect=10.0),
        follow_redirects=True,
        headers={"User-Agent": "linux-app-store/0.1"},
    ) as client:
        async with client.stream("GET", url) as response:
            response.raise_for_status()
            total = int(response.headers.get("content-length") or 0)
            downloaded = 0
            with open(destination, "wb") as target:
                async for chunk in response.aiter_bytes(64 * 1024):
                    target.write(chunk)
                    downloaded += len(chunk)
                    if on_progress:
                        await on_progress(downloaded, total)
    return downloaded


async def scan_installed_packages(
    aliases: Mapping[str, tuple[str, ...]],
) -> dict[str, str]:
    try:
        process = await asyncio.create_subprocess_exec(
            "dpkg-query",
            "-W",
            r"-f=${Package}\t${Status}\t${Version}\n",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        stdout, _ = await process.communicate()
    except FileNotFoundError:
        return {}

    if process.returncode != 0:
        return {}

    system_packages: dict[str, str] = {}
    for line in stdout.decode("utf-8", errors="replace").splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        package, status, version = parts
        if status == "install ok installed":
            system_packages[package] = version

    result: dict[str, str] = {}
    for key, package_names in aliases.items():
        for package_name in package_names:
            if package_name in system_packages:
                result[key] = system_packages[package_name]
                break
    return result
