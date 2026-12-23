"""Packages that only some commands need, as extras of the installation."""

REPOSITORY = "https://github.com/M-Colley/dv-standardization-tool"


def install_hint(package: str, extra: str) -> str:
    """What to do without a usable *package*. The address is needed because opendv-hci is not on PyPI."""
    return (f"The package {package} is missing or too old. The extra {extra} installs it: "
            f'pip install "opendv-hci[{extra}] @ git+{REPOSITORY}"')
