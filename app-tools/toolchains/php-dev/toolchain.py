import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apt_bundle_source import AptBundleSource  # noqa: E402


class PhpDevSource(AptBundleSource):
    APP_ID = "php-dev"
    APP_NAME = "PHP 开发环境"
    PACKAGES = ("php-cli", "composer")
    VERSION_PACKAGE = "php-cli"


if __name__ == "__main__":
    from common import print_result

    print_result(PhpDevSource().get_result())
