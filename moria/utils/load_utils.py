"""Load YAML configuration files used by the pipeline stages."""

from os import PathLike
from typing import Any

import yaml


def load_yaml(filepath: str | PathLike[str]) -> dict[str, Any]:
    """Load a YAML file.

    Args:
        filepath: Path to the YAML file.

    Returns:
        The parsed YAML content.

    Raises:
        FileNotFoundError: If the file does not exist.
    """
    with open(filepath, "r") as f:
        return yaml.safe_load(f)
