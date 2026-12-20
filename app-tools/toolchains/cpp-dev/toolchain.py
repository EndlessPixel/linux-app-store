import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apt_bundle_source import AptBundleSource  # noqa: E402


class CppDevSource(AptBundleSource):
    APP_ID = "cpp-dev"
    APP_NAME = "C/C++ 编译工具链"
    PACKAGES = ("build-essential", "gcc", "g++", "cmake", "gdb", "clang")
    VERSION_PACKAGE = "build-essential"


if __name__ == "__main__":
    from common import print_result

    print_result(CppDevSource().get_result())
