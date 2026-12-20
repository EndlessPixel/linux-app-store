import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from zulu_source import ZuluSource  # noqa: E402


class ZuluJdk21Source(ZuluSource):
    APP_ID = "zulu21"
    APP_NAME = "Azul Zulu JDK 21 LTS"
    JAVA_MAJOR = 21
    PACKAGE_NAMES: tuple[str, ...] = ("zulu-21",)


if __name__ == "__main__":
    from common import print_result

    print_result(ZuluJdk21Source().get_result())
