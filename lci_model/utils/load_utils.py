"""Utility load functions"""

import yaml
from typing import Dict, List


def load_yaml(filepath: str) -> Dict:
    """Load parameter-flow mapping from YAML"""
    with open(filepath, 'r') as f:
        return yaml.safe_load(f)