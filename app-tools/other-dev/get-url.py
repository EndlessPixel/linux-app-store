import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apt_bundle_source import AptBundleSource  # noqa: E402


class OtherDevSource(AptBundleSource):
    APP_ID = "other-dev"
    APP_NAME = "Git 版本控制"
    PACKAGES = ("git",)
    VERSION_PACKAGE = "git"


if __name__ == "__main__":
    from common import print_result

    print_result(OtherDevSource().get_result())
