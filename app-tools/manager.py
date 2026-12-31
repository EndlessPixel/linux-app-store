import asyncio
import fcntl
import importlib.util
import json
import os
import platform
import ssl
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Awaitable, Callable, Iterable

import httpx

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

from common import normalize_arch  # noqa: E402

TOOL_DEFS = {
    "axolotl": ("url/axolotl/get-url.py", "AxolotlPackageSource"),
    "curseforge": ("url/curseforge/get-url.py", "CurseForgePackageSource"),
    "cursor": ("url/cursor/get-url.py", "CursorPackageSource"),
    "discord": ("url/discord/get-url.py", "DiscordPackageSource"),
    "drawio": ("url/drawio/get-url.py", "DrawioPackageSource"),
    "figma": ("url/figma/get-url.py", "FigmaPackageSource"),
    "modrinth": ("url/modrinth/get-url.py", "ModrinthPackageSource"),
    "obsidian": ("url/obsidian/get-url.py", "ObsidianPackageSource"),
    "siyuan": ("url/siyuan/get-url.py", "SiyuanPackageSource"),
    "dockerdesktop": ("url/docker-desktop/get-url.py", "DockerDesktopPackageSource"),
    "codebuddy": ("url/codebuddy/get-url.py", "CodeBuddyPackageSource"),
    "gopeed": ("url/gopeed/get-url.py", "GopeedPackageSource"),
    "qq": ("url/qq/get-url.py", "QQPackageSource"),
    "rustdesk": ("url/rustdesk/get-url.py", "RustDeskPackageSource"),
    "steam": ("url/steam/get-url.py", "SteamPackageSource"),
    "wechat": ("url/wechat/get-url.py", "WechatPackageSource"),
    "wps": ("url/wps/get-url.py", "WPSPackageSource"),
    "trae": ("url/trae/get-url.py", "TraePackageSource"),
    "vscode": ("url/vscode/get-url.py", "VSCodePackageSource"),
    "vutronmusic": ("url/vutronmusic/get-url.py", "VutronMusicPackageSource"),
    "vlc": ("apt/apps.py", "VlcAptSource"),
    "gimp": ("apt/apps.py", "GimpAptSource"),
    "krita": ("apt/apps.py", "KritaAptSource"),
    "obsstudio": ("apt/apps.py", "ObsStudioAptSource"),
    "blender": ("apt/apps.py", "BlenderAptSource"),
    "libreoffice": ("apt/apps.py", "LibreOfficeAptSource"),
    "thunderbird": ("apt/apps.py", "ThunderbirdAptSource"),
    "qbittorrent": ("apt/apps.py", "QBittorrentAptSource"),
    "timeshift": ("apt/apps.py", "TimeshiftAptSource"),
    "gparted": ("apt/apps.py", "GpartedAptSource"),
    "virtmanager": ("apt/apps.py", "VirtManagerAptSource"),
    "kubectl": ("commands/kubectl/install.py", "KubectlCommandSource"),
    "virtualbox": ("apt/apps.py", "VirtualBoxAptSource"),
    "unityhub": ("commands/unityhub/install.py", "UnityHubCommandSource"),
    "ollama": ("commands/ollama/install.py", "OllamaCommandSource"),
    "tailscale": ("commands/tailscale/install.py", "TailscaleCommandSource"),
    "cloudflare-warp": ("commands/cloudflare-warp/install.py", "CloudflareWarpCommandSource"),
    "cloudflare-mesh": ("commands/cloudflare-mesh/install.py", "CloudflareMeshCommandSource"),
    "vim": ("apt/apps.py", "VimAptSource"),
    "python3": ("apt/apps.py", "Python3AptSource"),
    "python3-pip": ("apt/apps.py", "Python3PipAptSource"),
    "python3-venv": ("apt/apps.py", "Python3VenvAptSource"),
    "python3-dev": ("apt/apps.py", "Python3DevAptSource"),
    "build-essential": ("apt/apps.py", "BuildEssentialAptSource"),
    "gcc": ("apt/apps.py", "GccAptSource"),
    "gpp": ("apt/apps.py", "GppAptSource"),
    "cmake": ("apt/apps.py", "CmakeAptSource"),
    "gdb": ("apt/apps.py", "GdbAptSource"),
    "clang": ("apt/apps.py", "ClangAptSource"),
    "openjdk17": ("apt/apps.py", "Openjdk17AptSource"),
    "openjdk21": ("apt/apps.py", "Openjdk21AptSource"),
    "maven": ("apt/apps.py", "MavenAptSource"),
    "gradle": ("apt/apps.py", "GradleAptSource"),
    "golang": ("apt/apps.py", "GolangAptSource"),
    "php-cli": ("apt/apps.py", "PhpCliAptSource"),
    "php": ("apt/apps.py", "PhpAptSource"),
    "composer": ("apt/apps.py", "ComposerAptSource"),
    "rustc": ("apt/apps.py", "RustcAptSource"),
    "cargo": ("apt/apps.py", "CargoAptSource"),
    "git": ("apt/apps.py", "GitAptSource"),
    "make": ("apt/apps.py", "MakeAptSource"),
    "jq": ("apt/apps.py", "JqAptSource"),
    "tree": ("apt/apps.py", "TreeAptSource"),
    "ruby": ("apt/apps.py", "RubyAptSource"),
    "ruby-dev": ("apt/apps.py", "RubyDevAptSource"),
    "mono": ("apt/apps.py", "MonoAptSource"),
    "scala": ("apt/apps.py", "ScalaAptSource"),
    "lua": ("apt/apps.py", "LuaAptSource"),
    "r": ("apt/apps.py", "RAptSource"),
    "perl": ("apt/apps.py", "PerlAptSource"),
    "node-nvm": ("commands/node-nvm/install.py", "NodeNvmSource"),
    "zulu17": ("url/zulu-jdk17/get-url.py", "ZuluJdk17Source"),
    "zulu21": ("url/zulu-jdk21/get-url.py", "ZuluJdk21Source"),
    "zulu27": ("url/zulu-jdk27/get-url.py", "ZuluJdk27Source"),
    "ipython3": ("apt/apps.py", "Ipython3AptSource"),
    "python3-tk": ("apt/apps.py", "Python3TkAptSource"),
    "pypy3": ("apt/apps.py", "Pypy3AptSource"),
    "python3-docutils": ("apt/apps.py", "Python3DocutilsAptSource"),
    "ninja-build": ("apt/apps.py", "NinjaBuildAptSource"),
    "ccache": ("apt/apps.py", "CcacheAptSource"),
    "valgrind": ("apt/apps.py", "ValgrindAptSource"),
    "meson": ("apt/apps.py", "MesonAptSource"),
    "clang-format": ("apt/apps.py", "ClangFormatAptSource"),
    "clang-tidy": ("apt/apps.py", "ClangTidyAptSource"),
    "libc6-dev": ("apt/apps.py", "Libc6DevAptSource"),
    "openjdk25": ("apt/apps.py", "Openjdk25AptSource"),
    "ant": ("apt/apps.py", "AntAptSource"),
    "groovy": ("apt/apps.py", "GroovyAptSource"),
    "kotlin": ("apt/apps.py", "KotlinAptSource"),
    "default-jdk": ("apt/apps.py", "DefaultJdkAptSource"),
    "golang-doc": ("apt/apps.py", "GolangDocAptSource"),
    "gccgo": ("apt/apps.py", "GccgoAptSource"),
    "golang-tools": ("apt/apps.py", "GolangToolsAptSource"),
    "php-dev": ("apt/apps.py", "PhpDevAptSource"),
    "php-fpm": ("apt/apps.py", "PhpFpmAptSource"),
    "php-mysql": ("apt/apps.py", "PhpMysqlAptSource"),
    "php-curl": ("apt/apps.py", "PhpCurlAptSource"),
    "php-xml": ("apt/apps.py", "PhpXmlAptSource"),
    "php-mbstring": ("apt/apps.py", "PhpMbstringAptSource"),
    "php-zip": ("apt/apps.py", "PhpZipAptSource"),
    "php-gd": ("apt/apps.py", "PhpGdAptSource"),
    "php-intl": ("apt/apps.py", "PhpIntlAptSource"),
    "php-sqlite3": ("apt/apps.py", "PhpSqlite3AptSource"),
    "rustfmt": ("apt/apps.py", "RustfmtAptSource"),
    "rust-src": ("apt/apps.py", "RustSrcAptSource"),
    "rust-gdb": ("apt/apps.py", "RustGdbAptSource"),
    "ruby-bundler": ("apt/apps.py", "RubyBundlerAptSource"),
    "luarocks": ("apt/apps.py", "LuarocksAptSource"),
    "r-base-dev": ("apt/apps.py", "RBaseDevAptSource"),
    "cpanminus": ("apt/apps.py", "CpanminusAptSource"),
    "ghc": ("apt/apps.py", "GhcAptSource"),
    "cabal-install": ("apt/apps.py", "CabalInstallAptSource"),
    "erlang": ("apt/apps.py", "ErlangAptSource"),
    "elixir": ("apt/apps.py", "ElixirAptSource"),
    "ocaml": ("apt/apps.py", "OcamlAptSource"),
    "racket": ("apt/apps.py", "RacketAptSource"),
    "zig": ("apt/apps.py", "ZigAptSource"),
    "nim": ("apt/apps.py", "NimAptSource"),
    "crystal": ("apt/apps.py", "CrystalAptSource"),
}

CATALOG_PATH = TOOL_DIR / "apps.json"
CACHE_DIR = (
    Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "linux-app-store"
)
CACHE_PATH = CACHE_DIR / "package-index.json"
CACHE_TTL_SECONDS = 24 * 60 * 60
_system_ca = ssl.get_default_verify_paths().openssl_cafile
CA_BUNDLE = _system_ca if _system_ca and Path(_system_ca).is_file() else True
_cache_lock = asyncio.Lock()
_cache_data: dict[str, Any] | None = None


def has_cache() -> bool:
    return CACHE_PATH.is_file()


def get_local_arch() -> str:
    return normalize_arch(platform.machine() or "x64")


def is_version_older(installed: str, latest: str) -> bool:
    if not installed or not latest:
        return False
    try:
        result = subprocess.run(
            ["dpkg", "--compare-versions", installed, "lt", latest],
            capture_output=True,
            check=False,
        )
        if result.returncode in (0, 1):
            return result.returncode == 0
    except FileNotFoundError:
        pass
    return installed != latest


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
                "groups": item.get("groups") or [],
                "size": item.get("size", "—"),
                "apt_name": item["apt_name"],
                "source": item["source"],
                "source_label": item.get("source_label") or "官网",
                "conflicts_with": item.get("conflicts_with") or [],
                "programming_group": item.get("programming_group") or "",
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


def _cache_key(tool_id: str, arch: str, package_format: str) -> str:
    return f"{tool_id}:{normalize_arch(arch)}:{package_format}"


def _is_fresh(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    try:
        return float(entry.get("expires_at", 0)) > time.time()
    except (TypeError, ValueError):
        return False


def _load_cache() -> dict[str, Any]:
    global _cache_data
    if _cache_data is not None:
        return _cache_data

    cache: dict[str, Any] = {"entries": {}}
    try:
        raw = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and isinstance(raw.get("entries"), dict):
            cache = raw
    except (OSError, json.JSONDecodeError):
        pass

    cache["entries"] = {
        key: entry for key, entry in cache["entries"].items() if _is_fresh(entry)
    }
    _cache_data = cache
    return cache


def _save_cache(cache: dict[str, Any]) -> None:
    global _cache_data
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    lock_path = CACHE_PATH.with_suffix(".lock")
    with lock_path.open("a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file, fcntl.LOCK_EX)
        try:
            disk_entries: dict[str, Any] = {}
            try:
                raw = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
                if isinstance(raw, dict) and isinstance(raw.get("entries"), dict):
                    disk_entries = raw["entries"]
            except (OSError, json.JSONDecodeError):
                pass

            merged = dict(disk_entries)
            for key, entry in cache.get("entries", {}).items():
                existing = merged.get(key)
                try:
                    fresh = float(entry.get("cached_at", 0)) >= float(
                        existing.get("cached_at", 0)
                    ) if isinstance(existing, dict) else True
                except (TypeError, ValueError):
                    fresh = True
                if fresh:
                    merged[key] = entry

            merged = {
                key: entry
                for key, entry in merged.items()
                if _is_fresh(entry)
            }
            descriptor, temporary_path = tempfile.mkstemp(
                prefix=".package-index-",
                suffix=".tmp",
                dir=CACHE_DIR,
            )
            with os.fdopen(descriptor, "w", encoding="utf-8") as temporary_file:
                json.dump(
                    {"entries": merged},
                    temporary_file,
                    ensure_ascii=False,
                    indent=2,
                )
            os.replace(temporary_path, CACHE_PATH)
            _cache_data = {"entries": merged}
        finally:
            fcntl.flock(lock_file, fcntl.LOCK_UN)


async def fetch_package(
    tool_id: str,
    arch: str,
    package_format: str = "deb",
    use_cache: bool = True,
) -> tuple[dict[str, str] | None, str]:
    key = _cache_key(tool_id, arch, package_format)
    if use_cache:
        cache = _load_cache()
        cached = cache["entries"].get(key)
        if _is_fresh(cached) and isinstance(cached.get("package"), dict):
            return cached["package"], ""

    try:
        source = await asyncio.to_thread(_load_source, tool_id)
        result = await asyncio.to_thread(source.get_result, arch, package_format)
    except Exception as error:
        return None, str(error)

    package = _select_package(result, arch)
    if not package:
        return None, result.get("message") or "暂无可用安装包"

    cached_at = time.time()
    async with _cache_lock:
        cache = _load_cache()
        cache["entries"][key] = {
            "cached_at": cached_at,
            "expires_at": cached_at + CACHE_TTL_SECONDS,
            "package": package,
        }
        try:
            _save_cache(cache)
        except OSError:
            pass
    return package, ""


async def resolve_download_url(tool_id: str, url: str) -> str:
    source = await asyncio.to_thread(_load_source, tool_id)
    resolver = getattr(source, "resolve_download_url", None)
    if resolver is None:
        return url

    resolved = resolver(url)
    if asyncio.iscoroutine(resolved):
        resolved = await resolved
    return resolved


async def download_file(
    url: str,
    destination: str,
    on_progress: Callable[[int, int], Awaitable[None]] | None = None,
) -> int:
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(30.0, connect=10.0),
        follow_redirects=True,
        headers={"User-Agent": "linux-app-store/0.1"},
        verify=CA_BUNDLE,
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


async def scan_installed_packages(tool_ids: Iterable[str]) -> dict[str, str]:
    aliases: dict[str, tuple[str, ...]] = {}
    for tool_id in tool_ids:
        try:
            source = await asyncio.to_thread(_load_source, tool_id)
        except Exception:
            continue
        aliases[tool_id] = tuple(getattr(source, "PACKAGE_NAMES", ()))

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
    for tool_id, package_names in aliases.items():
        for package_name in package_names:
            if package_name in system_packages:
                result[tool_id] = system_packages[package_name]
                break
    return result


async def scan_installed_commands(tool_ids: Iterable[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for tool_id in tool_ids:
        try:
            source = await asyncio.to_thread(_load_source, tool_id)
        except Exception:
            continue

        command = getattr(source, "CHECK_COMMAND", "")
        if not command:
            continue

        try:
            process = await asyncio.create_subprocess_exec(
                "/bin/sh",
                "-c",
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            stdout, _ = await process.communicate()
        except OSError:
            continue

        if process.returncode != 0:
            continue
        version = stdout.decode("utf-8", errors="replace").strip()
        if version:
            result[tool_id] = version.splitlines()[0]
    return result
