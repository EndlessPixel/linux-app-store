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
    "kubectl": {"name": "kubectl", "package": "kubectl"},
    "virtualbox": {"name": "VirtualBox", "package": "virtualbox"},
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
KubectlAptSource = _source_class("kubectl", "KubectlAptSource")
VirtualBoxAptSource = _source_class("virtualbox", "VirtualBoxAptSource")


if __name__ == "__main__":
    import sys

    source_name = sys.argv[1] if len(sys.argv) > 1 else "vlc"
    source = globals()[source_name]
    print_result(source().get_result())
