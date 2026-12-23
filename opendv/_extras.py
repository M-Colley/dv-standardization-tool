"""Packages that only some commands need, as extras of the installation."""

REPOSITORY = "https://github.com/M-Colley/dv-standardization-tool"


def install_hint(package: str, extra: str) -> str:
    """What to do when *package* is missing. The address is needed because opendv-hci is not on PyPI."""
    return (f"The package {package} is missing. The extra {extra} installs it: "
            f'pip install "opendv-hci[{extra}] @ git+{REPOSITORY}"')
