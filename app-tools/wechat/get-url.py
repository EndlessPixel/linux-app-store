# 正在逆向中，暂时没有获取方案

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import print_result, unavailable_result  # noqa: E402

NOT_READY = "微信 Linux 下载源仍在逆向中，暂不可用"
APP_ID = "wechat"
APP_NAME = "微信"


class WechatPackageSource:
    def get_result(
        self,
        arch: str | None = None,
        package_format: str | None = None,
    ) -> dict[str, Any]:
        return unavailable_result(APP_ID, APP_NAME, NOT_READY)

    def list_packages(self) -> list[dict[str, str]]:
        raise NotImplementedError(NOT_READY)

    def get_package(self, arch: str = "x64", package_format: str = "deb") -> dict[str, str]:
        raise NotImplementedError(NOT_READY)

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        raise NotImplementedError(NOT_READY)


def main() -> None:
    parser = argparse.ArgumentParser(description="获取微信 Linux 最新版下载地址")
    parser.add_argument("--arch", default="x64", help="预留参数")
    parser.add_argument("--format", dest="package_format", default="deb", help="预留参数")
    parser.add_argument("--list", action="store_true", help="预留参数")
    parser.add_argument("--url-only", action="store_true", help="只输出 URL")
    args = parser.parse_args()

    result = WechatPackageSource().get_result(args.arch, args.package_format)
    raise SystemExit(print_result(result, args.url_only))


if __name__ == "__main__":
    main()
