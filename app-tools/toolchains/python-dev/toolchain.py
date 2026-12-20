import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apt_bundle_source import AptBundleSource  # noqa: E402


class PythonDevSource(AptBundleSource):
    APP_ID = "python-dev"
    APP_NAME = "Python 开发环境"
    PACKAGES = ("python3-pip", "python3-venv", "python3-dev")
    VERSION_PACKAGE = "python3-pip"


if __name__ == "__main__":
    from common import print_result

    print_result(PythonDevSource().get_result())
