import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import print_result  # noqa: E402
from github_release import GitHubReleaseSource  # noqa: E402


class ModrinthPackageSource(GitHubReleaseSource):
    REPO = "modrinth/code"
    APP_ID = "modrinth"
    APP_NAME = "Modrinth APP"
    PACKAGE_NAMES = ("modrinth-app",)


def main() -> None:
    parser = argparse.ArgumentParser(description="获取 Modrinth APP Linux 下载地址")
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

    source = ModrinthPackageSource()
    if args.list:
        raise SystemExit(print_result(source.get_result(), args.url_only))

    result = source.get_result(args.arch, args.package_format)
    raise SystemExit(print_result(result, args.url_only))


if __name__ == "__main__":
    main()
