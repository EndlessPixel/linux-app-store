import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from zulu_source import ZuluSource  # noqa: E402


class ZuluJdk17Source(ZuluSource):
    APP_ID = "zulu17"
    APP_NAME = "Azul Zulu JDK 17"
    JAVA_MAJOR = 17
    PACKAGE_NAMES: tuple[str, ...] = ("zulu-17",)


if __name__ == "__main__":
    from common import print_result

    print_result(ZuluJdk17Source().get_result())
