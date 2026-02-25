"""
Configuration loader for GarminLens.

Reads all YAML files from config/ directory, merges them, and returns a single
validated ConfigModel instance. Fails loudly with precise error messages
(file path + field name) if anything is wrong.

Usage:
    from garminlens.config import load_config
    config = load_config()  # uses GARMINLENS_CONFIG_DIR env var or default

See docs/CONFIGURATION.md for full schema documentation.
See docs/TECHNICAL_STANDARDS.md §3,5 for code standards.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from loguru import logger
from pydantic import ValidationError

from garminlens.config.models import (
    ActivitiesConfig,
    AnalyticsConfig,
    CoachingLeversConfig,
    ConfigModel,
    DefaultsConfig,
    IngestConfig,
    MainConfig,
    MetricConfig,
    MetricFileConfig,
    PoolConfig,
    QualityChecksConfig,
    QualityFlagSeverityConfig,
    SetReconstructionFileConfig,
    UILabelsConfig,
    UIThemesConfig,
    UITokensConfig,
    UnitsConfig,
)
from garminlens.exceptions import ConfigError

# Path two levels above this file: src/backend/garminlens/config/ → project root
_DEFAULT_CONFIG_DIR = Path(__file__).parent.parent.parent.parent.parent / "config"


def _load_yaml_file(file_path: Path) -> dict[str, Any]:
    """
    Load and parse a single YAML file.

    Args:
        file_path: Absolute path to the YAML file.

    Returns:
        Parsed YAML content as a dict.

    Raises:
        ConfigError: If the file is missing, empty, or has invalid YAML syntax.
    """
    if not file_path.exists():
        raise ConfigError(f"Required config file not found: {file_path}")
    try:
        with file_path.open("r", encoding="utf-8") as file_handle:
            content = yaml.safe_load(file_handle)
    except yaml.YAMLError as yaml_error:
        raise ConfigError(
            f"Failed to parse YAML at {file_path}: {yaml_error}"
        ) from yaml_error
    if content is None:
        raise ConfigError(f"Config file is empty: {file_path}")
    return content  # type: ignore[return-value]


def _validate_with_model(file_path: Path, model_class: type, raw: dict[str, Any]) -> Any:
    """
    Validate a raw dict against a Pydantic model, raising ConfigError on failure.

    Args:
        file_path: Source file path (for error messages only).
        model_class: Pydantic model class to validate against.
        raw: Raw dict from YAML parsing.

    Returns:
        Validated model instance.

    Raises:
        ConfigError: If Pydantic validation fails, with exact field errors.
    """
    try:
        return model_class(**raw)
    except ValidationError as validation_error:
        raise ConfigError(
            f"Config validation failed for {file_path}:\n{validation_error}"
        ) from validation_error


def _load_and_validate(config_dir: Path, relative_path: str, model_class: type) -> Any:
    """Load a YAML file and validate it against a Pydantic model in one step."""
    file_path = config_dir / relative_path
    raw = _load_yaml_file(file_path)
    return _validate_with_model(file_path, model_class, raw)


def _load_and_merge_all_metrics(config_dir: Path) -> dict[str, MetricConfig]:
    """
    Load all metrics/*.yaml files and merge into a single flat dict.

    Each file contributes a set of metric IDs. Duplicate IDs across files
    are a fatal configuration error.

    Args:
        config_dir: The config/ directory path.

    Returns:
        Dict mapping metric_id → MetricConfig.

    Raises:
        ConfigError: If metrics/ dir is missing, any file is invalid, or IDs clash.
    """
    metrics_dir = config_dir / "metrics"
    if not metrics_dir.is_dir():
        raise ConfigError(f"config/metrics/ directory not found at {metrics_dir}")

    yaml_files = sorted(metrics_dir.glob("*.yaml"))
    if not yaml_files:
        raise ConfigError(
            f"No YAML files found in config/metrics/. "
            f"At least one metrics file (e.g. swim.yaml) is required."
        )

    merged: dict[str, MetricConfig] = {}

    for yaml_file in yaml_files:
        logger.debug(f"Loading metrics from {yaml_file.name}")
        raw = _load_yaml_file(yaml_file)
        metric_file = _validate_with_model(yaml_file, MetricFileConfig, raw)

        for metric_id, metric_config in metric_file.metrics.items():
            if metric_id in merged:
                raise ConfigError(
                    f"Duplicate metric id '{metric_id}' found in {yaml_file.name}. "
                    f"This metric ID was already defined in a previous metrics file. "
                    f"Metric IDs must be globally unique across all config/metrics/*.yaml files."
                )
            merged[metric_id] = metric_config

    logger.debug(f"Loaded {len(merged)} metrics from {len(yaml_files)} files")
    return merged


def _apply_local_overrides(main_config: MainConfig, config_dir: Path) -> MainConfig:
    """
    Apply user-local overrides from config/local.yaml if it exists.

    local.yaml is git-ignored and allows per-machine overrides (e.g. watched_folder_path).
    Currently only overrides main.yaml fields.

    Args:
        main_config: Already-loaded MainConfig.
        config_dir: The config/ directory (local.yaml lives here).

    Returns:
        Updated MainConfig with overrides applied (or original if no local.yaml).
    """
    local_yaml_path = config_dir / "local.yaml"
    if not local_yaml_path.exists():
        return main_config

    logger.info("Applying local config overrides from config/local.yaml")
    local_raw = _load_yaml_file(local_yaml_path)

    if "main" in local_raw:
        merged_main = {**main_config.model_dump(), **local_raw["main"]}
        return _validate_with_model(local_yaml_path, MainConfig, merged_main)

    return main_config


def load_config(config_dir: Path | None = None) -> ConfigModel:
    """
    Load all configuration YAML files and return a fully validated ConfigModel.

    Resolution order for config_dir:
    1. Explicit argument (if provided)
    2. GARMINLENS_CONFIG_DIR environment variable
    3. Default: <project_root>/config/  (two directories above src/backend/)

    Args:
        config_dir: Optional explicit path to the config/ directory.

    Returns:
        Fully validated ConfigModel instance.

    Raises:
        ConfigError: If any config file is missing, malformed, or fails validation.
    """
    if config_dir is None:
        env_override = os.environ.get("GARMINLENS_CONFIG_DIR")
        config_dir = Path(env_override) if env_override else _DEFAULT_CONFIG_DIR

    config_dir = config_dir.resolve()
    logger.info(f"Loading configuration from {config_dir}")

    if not config_dir.is_dir():
        raise ConfigError(
            f"Configuration directory not found: {config_dir}. "
            f"Set GARMINLENS_CONFIG_DIR or ensure the project config/ directory exists."
        )

    # Load each config file independently so errors are attributed to the right file
    main_config: MainConfig = _load_and_validate(config_dir, "main.yaml", MainConfig)
    main_config = _apply_local_overrides(main_config, config_dir)

    activities_config: ActivitiesConfig = _load_and_validate(
        config_dir, "activities.yaml", ActivitiesConfig
    )
    pool_config: PoolConfig = _load_and_validate(config_dir, "pool.yaml", PoolConfig)
    units_config: UnitsConfig = _load_and_validate(config_dir, "units.yaml", UnitsConfig)
    defaults_config: DefaultsConfig = _load_and_validate(
        config_dir, "defaults.yaml", DefaultsConfig
    )
    quality_checks_config: QualityChecksConfig = _load_and_validate(
        config_dir, "heuristics/quality_checks.yaml", QualityChecksConfig
    )
    set_reconstruction_config: SetReconstructionFileConfig = _load_and_validate(
        config_dir, "heuristics/set_reconstruction.yaml", SetReconstructionFileConfig
    )
    coaching_levers_config: CoachingLeversConfig = _load_and_validate(
        config_dir, "heuristics/coaching_levers.yaml", CoachingLeversConfig
    )
    ui_tokens_config: UITokensConfig = _load_and_validate(
        config_dir, "ui/tokens.yaml", UITokensConfig
    )
    ui_labels_config: UILabelsConfig = _load_and_validate(
        config_dir, "ui/labels.yaml", UILabelsConfig
    )
    ui_themes_config: UIThemesConfig = _load_and_validate(
        config_dir, "ui/themes.yaml", UIThemesConfig
    )
    analytics_config: AnalyticsConfig = _load_and_validate(
        config_dir, "analytics.yaml", AnalyticsConfig
    )

    # Quality flags severity map — optional file, defaults to empty if absent
    quality_flags_path = config_dir / "quality_flags.yaml"
    if quality_flags_path.exists():
        quality_flags_config: QualityFlagSeverityConfig = _load_and_validate(
            config_dir, "quality_flags.yaml", QualityFlagSeverityConfig
        )
    else:
        quality_flags_config = QualityFlagSeverityConfig()

    # Ingest config — optional file, defaults to disabled email ingest if absent
    ingest_yaml_path = config_dir / "ingest.yaml"
    if ingest_yaml_path.exists():
        ingest_config: IngestConfig = _load_and_validate(
            config_dir, "ingest.yaml", IngestConfig
        )
    else:
        ingest_config = IngestConfig()

    merged_metrics = _load_and_merge_all_metrics(config_dir)

    # Build the top-level ConfigModel — cross-file validation runs here
    try:
        config = ConfigModel(
            main=main_config,
            activities=activities_config,
            pool=pool_config,
            units=units_config,
            defaults=defaults_config,
            quality_checks=quality_checks_config,
            quality_flags=quality_flags_config,
            set_reconstruction=set_reconstruction_config,
            coaching_levers=coaching_levers_config,
            ui_tokens=ui_tokens_config,
            ui_labels=ui_labels_config,
            ui_themes=ui_themes_config,
            analytics=analytics_config,
            ingest_config=ingest_config,
            metrics=merged_metrics,
        )
    except ValidationError as validation_error:
        raise ConfigError(
            f"Cross-file config validation failed:\n{validation_error}"
        ) from validation_error

    logger.info(
        f"Configuration loaded — "
        f"activities={list(config.main.enabled_activities)}, "
        f"metrics={len(config.metrics)}, "
        f"theme={config.ui_themes.active_theme}"
    )
    return config
