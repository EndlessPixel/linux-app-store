import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import (  # noqa: E402
    error_result,
    format_size,
    make_package,
    normalize_arch,
    ok_result,
    print_result,
)

APT_APPS: dict[str, dict[str, str]] = {
    "vlc": {"name": "VLC media player", "package": "vlc"},
    "gimp": {"name": "GIMP", "package": "gimp"},
    "krita": {"name": "Krita", "package": "krita"},
    "obs-studio": {"name": "OBS Studio", "package": "obs-studio"},
    "blender": {"name": "Blender", "package": "blender"},
    "libreoffice": {"name": "LibreOffice", "package": "libreoffice"},
    "thunderbird": {"name": "Thunderbird", "package": "thunderbird"},
    "qbittorrent": {"name": "qBittorrent", "package": "qbittorrent"},
    "timeshift": {"name": "Timeshift", "package": "timeshift"},
    "gparted": {"name": "GParted", "package": "gparted"},
    "virt-manager": {"name": "Virtual Machine Manager", "package": "virt-manager"},
    "virtualbox": {"name": "VirtualBox", "package": "virtualbox"},
    "vim": {"name": "Vim", "package": "vim"},
    "python3": {"name": "Python 3", "package": "python3"},
    "python3-pip": {"name": "pip for Python 3", "package": "python3-pip"},
    "python3-venv": {"name": "Python 3 venv", "package": "python3-venv"},
    "python3-dev": {"name": "Python 3 headers", "package": "python3-dev"},
    "build-essential": {"name": "build-essential", "package": "build-essential"},
    "gcc": {"name": "GCC", "package": "gcc"},
    "gpp": {"name": "G++", "package": "g++"},
    "cmake": {"name": "CMake", "package": "cmake"},
    "gdb": {"name": "GDB", "package": "gdb"},
    "clang": {"name": "Clang", "package": "clang"},
    "openjdk17": {"name": "OpenJDK 17 JDK", "package": "openjdk-17-jdk"},
    "openjdk21": {"name": "OpenJDK 21 JDK", "package": "openjdk-21-jdk"},
    "maven": {"name": "Maven", "package": "maven"},
    "gradle": {"name": "Gradle", "package": "gradle"},
    "golang": {"name": "Go", "package": "golang-go"},
    "php-cli": {"name": "PHP CLI", "package": "php-cli"},
    "php": {"name": "PHP", "package": "php"},
    "composer": {"name": "Composer", "package": "composer"},
    "rustc": {"name": "Rust compiler", "package": "rustc"},
    "cargo": {"name": "Cargo", "package": "cargo"},
    "git": {"name": "Git", "package": "git"},
    "make": {"name": "Make", "package": "make"},
    "jq": {"name": "jq", "package": "jq"},
    "tree": {"name": "Tree", "package": "tree"},
    "ruby": {"name": "Ruby", "package": "ruby"},
    "ruby-dev": {"name": "Ruby headers", "package": "ruby-dev"},
    "mono": {"name": "Mono / C#", "package": "mono-devel"},
    "scala": {"name": "Scala", "package": "scala"},
    "lua": {"name": "Lua", "package": "lua5.4"},
    "r": {"name": "R", "package": "r-base"},
    "perl": {"name": "Perl", "package": "perl"},
    "ipython3": {"name": "IPython", "package": "ipython3"},
    "python3-tk": {"name": "Python 3 Tkinter", "package": "python3-tk"},
    "pypy3": {"name": "PyPy 3", "package": "pypy3"},
    "python3-docutils": {"name": "Python docutils", "package": "python3-docutils"},
    "ninja-build": {"name": "Ninja", "package": "ninja-build"},
    "ccache": {"name": "ccache", "package": "ccache"},
    "valgrind": {"name": "Valgrind", "package": "valgrind"},
    "meson": {"name": "Meson", "package": "meson"},
    "clang-format": {"name": "clang-format", "package": "clang-format"},
    "clang-tidy": {"name": "clang-tidy", "package": "clang-tidy"},
    "libc6-dev": {"name": "libc6-dev", "package": "libc6-dev"},
    "openjdk25": {"name": "OpenJDK 25 JDK", "package": "openjdk-25-jdk"},
    "ant": {"name": "Ant", "package": "ant"},
    "groovy": {"name": "Groovy", "package": "groovy"},
    "kotlin": {"name": "Kotlin", "package": "kotlin"},
    "default-jdk": {"name": "Default JDK", "package": "default-jdk"},
    "golang-doc": {"name": "Go documentation", "package": "golang-doc"},
    "gccgo": {"name": "gccgo", "package": "gccgo"},
    "golang-tools": {"name": "Go tools", "package": "golang-golang-x-tools"},
    "php-dev": {"name": "PHP headers", "package": "php-dev"},
    "php-fpm": {"name": "PHP FPM", "package": "php-fpm"},
    "php-mysql": {"name": "PHP MySQL", "package": "php-mysql"},
    "php-curl": {"name": "PHP cURL", "package": "php-curl"},
    "php-xml": {"name": "PHP XML", "package": "php-xml"},
    "php-mbstring": {"name": "PHP mbstring", "package": "php-mbstring"},
    "php-zip": {"name": "PHP Zip", "package": "php-zip"},
    "php-gd": {"name": "PHP GD", "package": "php-gd"},
    "php-intl": {"name": "PHP intl", "package": "php-intl"},
    "php-sqlite3": {"name": "PHP SQLite3", "package": "php-sqlite3"},
    "rustfmt": {"name": "rustfmt", "package": "rustfmt"},
    "rust-src": {"name": "Rust source", "package": "rust-src"},
    "rust-gdb": {"name": "rust-gdb", "package": "rust-gdb"},
    "ruby-bundler": {"name": "Bundler", "package": "ruby-bundler"},
    "luarocks": {"name": "LuaRocks", "package": "luarocks"},
    "r-base-dev": {"name": "R headers", "package": "r-base-dev"},
    "cpanminus": {"name": "cpanminus", "package": "cpanminus"},
    "ghc": {"name": "GHC", "package": "ghc"},
    "cabal-install": {"name": "Cabal", "package": "cabal-install"},
    "erlang": {"name": "Erlang", "package": "erlang"},
    "elixir": {"name": "Elixir", "package": "elixir"},
    "ocaml": {"name": "OCaml", "package": "ocaml"},
    "racket": {"name": "Racket", "package": "racket"},
    "zig": {"name": "Zig", "package": "zig"},
    "nim": {"name": "Nim", "package": "nim"},
    "crystal": {"name": "Crystal", "package": "crystal"},
}


class AptPackageSource:
    APP_ID = ""
    APP_NAME = ""
    APT_PACKAGE = ""
    PACKAGE_NAMES: tuple[str, ...] = ()

    def __init__(self, timeout: float = 20.0) -> None:
        self.timeout = timeout
        if not self.APT_PACKAGE:
            raise RuntimeError("apt 来源未配置 APT_PACKAGE")
        self.PACKAGE_NAMES = (self.APT_PACKAGE,)

    def _run(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        environment = dict(os.environ, LC_ALL="C")
        return subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=self.timeout,
            check=False,
            env=environment,
        )

    def candidate_version(self) -> str:
        result = self._run(["apt-cache", "policy", self.APT_PACKAGE])
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(detail or f"apt-cache 查询 {self.APT_PACKAGE} 失败")

        version = ""
        for line in result.stdout.splitlines():
            stripped = line.strip()
            if stripped.startswith("Candidate:"):
                version = stripped.split(":", 1)[1].strip()
                break
            if stripped.startswith("候选："):
                version = stripped.split("：", 1)[1].strip()
                break

        if not version or version == "(none)":
            raise LookupError(f"apt 源中未找到 {self.APT_PACKAGE}")
        return version

    def printable_uri(self) -> tuple[str, int, str]:
        result = self._run(
            ["apt-get", "download", "--print-uris", self.APT_PACKAGE]
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise LookupError(detail or f"apt 未找到 {self.APT_PACKAGE} 的 deb 包")

        for line in result.stdout.splitlines():
            try:
                parts = shlex.split(line)
            except ValueError:
                continue
            if len(parts) < 3 or not parts[0].startswith(("http://", "https://")):
                continue
            try:
                size = int(parts[2])
            except ValueError:
                size = 0
            return parts[0], size, parts[1]

        raise RuntimeError(f"apt-get 未返回 {self.APT_PACKAGE} 的下载地址")

    @staticmethod
    def arch_from_filename(filename: str) -> str:
        value = filename.rsplit("_", 1)[-1]
        if value.endswith(".deb"):
            value = value[:-4]
        return normalize_arch(value)

    def list_packages(self) -> list[dict[str, str]]:
        version = self.candidate_version()
        url, size, filename = self.printable_uri()
        return [
            make_package(
                self.APP_ID,
                self.APP_NAME,
                version,
                "",
                self.arch_from_filename(filename),
                "deb",
                url,
                format_size(size),
            )
        ]

    async def resolve_download_url(self, url: str) -> str:
        return url

    def get_package(self, arch: str = "x64", package_format: str = "deb") -> dict[str, str]:
        matched = [
            package
            for package in self.list_packages()
            if package["arch"] in {normalize_arch(arch), "all"}
            and package["format"] == package_format
        ]
        if matched:
            return matched[0]
        packages = self.list_packages()
        if packages and package_format == "deb":
            return packages[0]
        raise LookupError(f"未找到 {self.APP_NAME} 的 {package_format} 安装包")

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
            return error_result(self.APP_ID, self.APP_NAME, "apt 来源仅支持 deb 包")
        return ok_result(self.APP_ID, self.APP_NAME, packages)

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        return self.get_package(arch, package_format)["download_url"]


def _source_class(app_id: str, class_name: str) -> type[AptPackageSource]:
    config = APT_APPS[app_id]
    return type(
        class_name,
        (AptPackageSource,),
        {
            "APP_ID": app_id,
            "APP_NAME": config["name"],
            "APT_PACKAGE": config["package"],
        },
    )


VlcAptSource = _source_class("vlc", "VlcAptSource")
GimpAptSource = _source_class("gimp", "GimpAptSource")
KritaAptSource = _source_class("krita", "KritaAptSource")
ObsStudioAptSource = _source_class("obs-studio", "ObsStudioAptSource")
BlenderAptSource = _source_class("blender", "BlenderAptSource")
LibreOfficeAptSource = _source_class("libreoffice", "LibreOfficeAptSource")
ThunderbirdAptSource = _source_class("thunderbird", "ThunderbirdAptSource")
QBittorrentAptSource = _source_class("qbittorrent", "QBittorrentAptSource")
TimeshiftAptSource = _source_class("timeshift", "TimeshiftAptSource")
GpartedAptSource = _source_class("gparted", "GpartedAptSource")
VirtManagerAptSource = _source_class("virt-manager", "VirtManagerAptSource")
VirtualBoxAptSource = _source_class("virtualbox", "VirtualBoxAptSource")
VimAptSource = _source_class("vim", "VimAptSource")
Python3AptSource = _source_class("python3", "Python3AptSource")
Python3PipAptSource = _source_class("python3-pip", "Python3PipAptSource")
Python3VenvAptSource = _source_class("python3-venv", "Python3VenvAptSource")
Python3DevAptSource = _source_class("python3-dev", "Python3DevAptSource")
BuildEssentialAptSource = _source_class("build-essential", "BuildEssentialAptSource")
GccAptSource = _source_class("gcc", "GccAptSource")
GppAptSource = _source_class("gpp", "GppAptSource")
CmakeAptSource = _source_class("cmake", "CmakeAptSource")
GdbAptSource = _source_class("gdb", "GdbAptSource")
ClangAptSource = _source_class("clang", "ClangAptSource")
Openjdk17AptSource = _source_class("openjdk17", "Openjdk17AptSource")
Openjdk21AptSource = _source_class("openjdk21", "Openjdk21AptSource")
MavenAptSource = _source_class("maven", "MavenAptSource")
GradleAptSource = _source_class("gradle", "GradleAptSource")
GolangAptSource = _source_class("golang", "GolangAptSource")
PhpCliAptSource = _source_class("php-cli", "PhpCliAptSource")
PhpAptSource = _source_class("php", "PhpAptSource")
ComposerAptSource = _source_class("composer", "ComposerAptSource")
RustcAptSource = _source_class("rustc", "RustcAptSource")
CargoAptSource = _source_class("cargo", "CargoAptSource")
GitAptSource = _source_class("git", "GitAptSource")
MakeAptSource = _source_class("make", "MakeAptSource")
JqAptSource = _source_class("jq", "JqAptSource")
TreeAptSource = _source_class("tree", "TreeAptSource")
RubyAptSource = _source_class("ruby", "RubyAptSource")
RubyDevAptSource = _source_class("ruby-dev", "RubyDevAptSource")
MonoAptSource = _source_class("mono", "MonoAptSource")
ScalaAptSource = _source_class("scala", "ScalaAptSource")
LuaAptSource = _source_class("lua", "LuaAptSource")
RAptSource = _source_class("r", "RAptSource")
PerlAptSource = _source_class("perl", "PerlAptSource")
Ipython3AptSource = _source_class("ipython3", "Ipython3AptSource")
Python3TkAptSource = _source_class("python3-tk", "Python3TkAptSource")
Pypy3AptSource = _source_class("pypy3", "Pypy3AptSource")
Python3DocutilsAptSource = _source_class("python3-docutils", "Python3DocutilsAptSource")
NinjaBuildAptSource = _source_class("ninja-build", "NinjaBuildAptSource")
CcacheAptSource = _source_class("ccache", "CcacheAptSource")
ValgrindAptSource = _source_class("valgrind", "ValgrindAptSource")
MesonAptSource = _source_class("meson", "MesonAptSource")
ClangFormatAptSource = _source_class("clang-format", "ClangFormatAptSource")
ClangTidyAptSource = _source_class("clang-tidy", "ClangTidyAptSource")
Libc6DevAptSource = _source_class("libc6-dev", "Libc6DevAptSource")
Openjdk25AptSource = _source_class("openjdk25", "Openjdk25AptSource")
AntAptSource = _source_class("ant", "AntAptSource")
GroovyAptSource = _source_class("groovy", "GroovyAptSource")
KotlinAptSource = _source_class("kotlin", "KotlinAptSource")
DefaultJdkAptSource = _source_class("default-jdk", "DefaultJdkAptSource")
GolangDocAptSource = _source_class("golang-doc", "GolangDocAptSource")
GccgoAptSource = _source_class("gccgo", "GccgoAptSource")
GolangToolsAptSource = _source_class("golang-tools", "GolangToolsAptSource")
PhpDevAptSource = _source_class("php-dev", "PhpDevAptSource")
PhpFpmAptSource = _source_class("php-fpm", "PhpFpmAptSource")
PhpMysqlAptSource = _source_class("php-mysql", "PhpMysqlAptSource")
PhpCurlAptSource = _source_class("php-curl", "PhpCurlAptSource")
PhpXmlAptSource = _source_class("php-xml", "PhpXmlAptSource")
PhpMbstringAptSource = _source_class("php-mbstring", "PhpMbstringAptSource")
PhpZipAptSource = _source_class("php-zip", "PhpZipAptSource")
PhpGdAptSource = _source_class("php-gd", "PhpGdAptSource")
PhpIntlAptSource = _source_class("php-intl", "PhpIntlAptSource")
PhpSqlite3AptSource = _source_class("php-sqlite3", "PhpSqlite3AptSource")
RustfmtAptSource = _source_class("rustfmt", "RustfmtAptSource")
RustSrcAptSource = _source_class("rust-src", "RustSrcAptSource")
RustGdbAptSource = _source_class("rust-gdb", "RustGdbAptSource")
RubyBundlerAptSource = _source_class("ruby-bundler", "RubyBundlerAptSource")
LuarocksAptSource = _source_class("luarocks", "LuarocksAptSource")
RBaseDevAptSource = _source_class("r-base-dev", "RBaseDevAptSource")
CpanminusAptSource = _source_class("cpanminus", "CpanminusAptSource")
GhcAptSource = _source_class("ghc", "GhcAptSource")
CabalInstallAptSource = _source_class("cabal-install", "CabalInstallAptSource")
ErlangAptSource = _source_class("erlang", "ErlangAptSource")
ElixirAptSource = _source_class("elixir", "ElixirAptSource")
OcamlAptSource = _source_class("ocaml", "OcamlAptSource")
RacketAptSource = _source_class("racket", "RacketAptSource")
ZigAptSource = _source_class("zig", "ZigAptSource")
NimAptSource = _source_class("nim", "NimAptSource")
CrystalAptSource = _source_class("crystal", "CrystalAptSource")


if __name__ == "__main__":
    import sys

    source_name = sys.argv[1] if len(sys.argv) > 1 else "vlc"
    source = globals()[source_name]
    print_result(source().get_result())
