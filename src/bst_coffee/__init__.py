from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _metadata_version

try:
    __version__: str = _metadata_version("bst_coffee")
except (
    PackageNotFoundError
):  # pragma: no cover — only when running from a non-installed source tree
    __version__ = "0+unknown"

__all__ = ["__version__"]
