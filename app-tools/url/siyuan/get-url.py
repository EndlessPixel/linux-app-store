import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from common import print_result  # noqa: E402
from github_release import GitHubReleaseSource  # noqa: E402


class SiyuanPackageSource(GitHubReleaseSource):
    REPO = "siyuan-note/siyuan"
    APP_ID = "siyuan"
    APP_NAME = "思源笔记"
    PACKAGE_NAMES = ("siyuan",)

    @staticmethod
    def arch_from_asset_name(name: str) -> str:
        lowered = name.lower()
        if not lowered.endswith(".deb"):
            return ""
        if "aarch64" in lowered or "arm64" in lowered:
            return "arm64"
        return "x64"


def main() -> None:
    parser = argparse.ArgumentParser(description="获取思源笔记 Linux 下载地址")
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

    source = SiyuanPackageSource()
    if args.list:
        raise SystemExit(print_result(source.get_result(), args.url_only))

    result = source.get_result(args.arch, args.package_format)
    raise SystemExit(print_result(result, args.url_only))


if __name__ == "__main__":
    main()
