import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from zulu_source import ZuluSource  # noqa: E402


class ZuluJdk27Source(ZuluSource):
    APP_ID = "zulu27"
    APP_NAME = "Azul Zulu JDK 27"
    JAVA_MAJOR = 27
    PACKAGE_NAMES: tuple[str, ...] = ("zulu-27",)


if __name__ == "__main__":
    from common import print_result

    print_result(ZuluJdk27Source().get_result())
