import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apt_bundle_source import AptBundleSource  # noqa: E402


class JavaDevSource(AptBundleSource):
    APP_ID = "java-dev"
    APP_NAME = "Java 开发环境"
    PACKAGES = ("openjdk-21-jdk", "maven", "gradle")
    VERSION_PACKAGE = "openjdk-21-jdk"


if __name__ == "__main__":
    from common import print_result

    print_result(JavaDevSource().get_result())
