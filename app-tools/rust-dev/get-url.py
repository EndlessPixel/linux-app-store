import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apt_bundle_source import AptBundleSource  # noqa: E402


class RustDevSource(AptBundleSource):
    APP_ID = "rust-dev"
    APP_NAME = "Rust 开发环境"
    PACKAGES = ("rustc", "cargo")
    VERSION_PACKAGE = "rustc"


if __name__ == "__main__":
    from common import print_result

    print_result(RustDevSource().get_result())
