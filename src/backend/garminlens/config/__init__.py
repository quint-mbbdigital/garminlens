"""
Configuration package for GarminLens.

Public API:
    load_config(config_dir) -> ConfigModel
    ConfigModel — top-level typed config container

See docs/CONFIGURATION.md for full schema reference.
"""

from garminlens.config.loader import load_config
from garminlens.config.models import ConfigModel

__all__ = ["load_config", "ConfigModel"]
