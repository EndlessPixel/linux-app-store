# 正在逆向中，暂时没有获取方案

NOT_READY = "微信 Linux 下载源仍在逆向中，暂不可用"


class WechatPackageSource:
    def list_packages(self) -> list[dict[str, str]]:
        raise NotImplementedError(NOT_READY)

    def get_package(self, arch: str = "x64", package_format: str = "deb") -> dict[str, str]:
        raise NotImplementedError(NOT_READY)

    def get_url(self, arch: str = "x64", package_format: str = "deb") -> str:
        raise NotImplementedError(NOT_READY)


def main() -> None:
    raise SystemExit(NOT_READY)


if __name__ == "__main__":
    main()
