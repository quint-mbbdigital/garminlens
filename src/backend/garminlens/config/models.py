"""
Pydantic v2 models for all config/ YAML files.

Every configurable value in GarminLens is represented here with full type safety.
No domain defaults live in src/ — they come from config/defaults.yaml.
On startup, loader.py validates all YAML files against these models and fails
loudly with precise file+field error messages if anything is wrong.

See docs/CONFIGURATION.md for full schema documentation.
See docs/TECHNICAL_STANDARDS.md §3,5 for code standards.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


# ── Metric models ─────────────────────────────────────────────────────────────


class UIMetricConfig(BaseModel):
    """UI presentation hints for a single metric (sub-model of MetricConfig)."""

    sparkline: bool = False
    format: str | None = None          # "pace", "duration", "count", "score", etc.
    frontier_axis: str | None = None   # "x" or "y" for efficiency frontier plot


class MetricConfig(BaseModel):
    """
    Definition of a single computed metric from config/metrics/*.yaml.

    source_fields: raw FIT column names used as inputs.
    formula: Polars expression string OR "custom:function_name" for registered UDFs.
    """

    display_name: str
    unit: str
    category: str                      # "length", "set", or "session"
    source_fields: list[str]
    formula: str
    higher_is_better: bool | None = None
    cacheable: bool = True
    trendable: bool = False
    optional: bool = False
    frontier_axis: str | None = None
    ui: UIMetricConfig = Field(default_factory=UIMetricConfig)


class MetricFileConfig(BaseModel):
    """Wrapper model for a single metrics/*.yaml file."""

    config_version: str
    metrics: dict[str, MetricConfig]


# ── Activity models ───────────────────────────────────────────────────────────


class ActivityConfig(BaseModel):
    """
    Definition of a single supported activity type from config/activities.yaml.

    Keys like "swim", "run", "bike" are the canonical activity_type strings
    stored in the activities table and referenced everywhere in the system.
    """

    display_name: str
    icon: str
    primary_table: str                  # DuckDB table for session records
    length_table: str | None = None     # DuckDB table for per-length records (None if supports_lengths=False)
    set_table: str | None = None        # DuckDB table for reconstructed sets (None if supports_lengths=False)
    supports_lengths: bool = True
    supports_hr: bool = False
    supports_gps: bool = False
    default_pool_length_m: float | None = None
    fit_sport_type: str | None = None
    fit_sub_sport_types: list[str] = Field(default_factory=list)


class ActivitiesConfig(BaseModel):
    """Full contents of config/activities.yaml."""

    config_version: str
    activities: dict[str, ActivityConfig]


# ── Pool models ───────────────────────────────────────────────────────────────


class KnownPoolLength(BaseModel):
    """A single known pool length with detection tolerance."""

    name: str
    meters: float
    yards: float | None = None
    fit_pool_length_m: float
    tolerance_m: float
    unit_hint: str                      # "meters" or "yards"


class DeviceQuirk(BaseModel):
    """A device-specific pool-length detection quirk entry."""

    device_id_prefix: str
    extra_tolerance_m: float


class PoolConfig(BaseModel):
    """Full contents of config/pool.yaml."""

    config_version: str
    known_pool_lengths: list[KnownPoolLength]
    pool_confidence_threshold: float
    fit_pool_length_unit: str           # "meters" or "centimeters"
    default_fallback_pool_length_m: float
    device_quirks: list[DeviceQuirk] = Field(default_factory=list)


# ── Units models ──────────────────────────────────────────────────────────────


class UnitsConversionsConfig(BaseModel):
    """Numeric conversion factors from config/units.yaml."""

    yards_to_meters: float
    meters_to_yards: float
    miles_to_meters: float
    kilometers_to_meters: float
    feet_to_meters: float
    pounds_to_kilograms: float | None = None


class UnitsDisplayConfig(BaseModel):
    """Display format string templates from config/units.yaml."""

    pace: dict[str, str]
    distance: dict[str, str]
    duration: dict[str, str]
    hr: dict[str, str] | None = None
    stroke_count: dict[str, str] | None = None


class UnitsConfig(BaseModel):
    """Full contents of config/units.yaml."""

    config_version: str
    canonical_distance_unit: str
    canonical_time_unit: str
    canonical_speed_unit: str
    canonical_hr_unit: str
    conversions: UnitsConversionsConfig
    display: UnitsDisplayConfig


# ── Quality check models ──────────────────────────────────────────────────────


class HardFailuresConfig(BaseModel):
    """Hard quality check thresholds — impossible values that quarantine an activity."""

    min_pace_seconds_per_100m: float
    max_pace_seconds_per_100m: float
    min_distance_m: float
    max_stroke_count_per_length: int
    min_stroke_count_per_length: int
    # Pool-size-independent absolute floor — checked pre-normalization when
    # distance_m is not yet set. 5.0s is impossible for any standard pool length.
    min_active_length_time_seconds: float = 5.0


class SoftFlagsConfig(BaseModel):
    """Soft quality check thresholds — generate flags but do not reject."""

    pool_confidence_below: float
    outlier_iqr_multiplier: float
    overlap_detection_enabled: bool
    mixed_stroke_pct_threshold: float
    min_active_length_seconds: float
    max_hr_bpm: int
    min_hr_bpm: int
    hr_spike_bpm_threshold: int
    timezone_mismatch_check_enabled: bool


class QualityChecksConfig(BaseModel):
    """Full contents of config/heuristics/quality_checks.yaml."""

    config_version: str
    hard_failures: HardFailuresConfig
    soft_flags: SoftFlagsConfig


# ── Set reconstruction models ─────────────────────────────────────────────────


class LabelingRuleConfig(BaseModel):
    """
    A single set-labeling rule from config/heuristics/set_reconstruction.yaml.

    All fields are optional because different rules use different subsets.
    The label field is always required.
    """

    label: str
    max_pace_seconds_per_100m: float | None = None
    min_rest_ratio: float | None = None
    must_be_last_set: bool = False
    must_be_first_set: bool = False
    pace_factor_below_median: float | None = None
    max_length_count: int | None = None
    explicit_drill_flag: bool = False


class RepeatDetectionConfig(BaseModel):
    """Repeat block detection settings."""

    minimum_reps: int
    max_pace_variation_pct: float
    max_distance_variation_pct: float


class SetReconstructionRulesConfig(BaseModel):
    """The nested set_reconstruction object in config/heuristics/set_reconstruction.yaml."""

    max_rest_gap_seconds: int
    pace_change_threshold_pct: float
    stroke_change_counts_as_new_set: bool
    minimum_lengths_per_set: int
    max_active_rest_seconds: int
    labeling_rules: dict[str, LabelingRuleConfig]
    repeat_detection: RepeatDetectionConfig


class SetReconstructionFileConfig(BaseModel):
    """Full contents of config/heuristics/set_reconstruction.yaml."""

    config_version: str
    set_reconstruction: SetReconstructionRulesConfig


# ── Coaching lever models ─────────────────────────────────────────────────────


class CoachingLeverConfig(BaseModel):
    """
    Single coaching lever definition from config/heuristics/coaching_levers.yaml.

    Threshold fields (variance_threshold_std, etc.) are optional because different
    levers use different trigger mechanisms.
    """

    display_name: str
    trigger_condition: str
    priority_weight: float
    prescription_template: str
    evidence_metric: str
    requires_hr: bool = False
    # One-sentence summary shown in the coaching panel after session.
    # Supports {dist_s} (e.g. "1500m") and {swolf_s} (e.g. "SWOLF 39") tokens.
    summary_template: str = ""
    # Lever-specific thresholds (only one will be set per lever)
    variance_threshold_std: float | None = None
    stoppage_threshold_per_km: float | None = None
    rest_creep_threshold_seconds: int | None = None
    drift_threshold_bpm_per_hour: float | None = None
    # Optional workout template for auto-generated next-session plans.
    # Keys: focus, sets (list of {reps, distance_m, rest_seconds, intensity, stroke}).
    # See docs/OPTIONAL_FEATURES_PLAN.md §Phase O5.
    workout_template: dict[str, Any] | None = None


class CoachingLeversConfig(BaseModel):
    """Full contents of config/heuristics/coaching_levers.yaml."""

    config_version: str
    levers: dict[str, CoachingLeverConfig]


# ── UI token models ───────────────────────────────────────────────────────────


class StrokeTokenConfig(BaseModel):
    """Color and icon token for a single stroke type."""

    color: str
    color_muted: str
    icon: str
    short: str
    display_name: str


class SetTokenConfig(BaseModel):
    """Color token for a reconstructed set type."""

    color: str
    display_name: str
    short: str


class RestTokenConfig(BaseModel):
    """Color token for rest periods."""

    color: str
    display_name: str
    short: str


class DashboardMetricToken(BaseModel):
    """
    Configuration for a single KPI sparkline card on the trend-lens dashboard.

    All four KPI cards (SWOLF, Pace, Distance, Consistency) are defined here
    so the frontend receives metric IDs, colors, and format hints from config
    rather than having them hardcoded in TypeScript.

    format_type: one of "score" | "pace" | "distance" | "score_100"
    """

    id: str                # Must match a metric_id in config/metrics/*.yaml
    label: str             # Display label for the KPI card header
    color: str             # Hex color for the sparkline and headline value
    higher_is_better: bool
    format_type: str       # Controls how the frontend formats the value


class ActivityTypeToken(BaseModel):
    """Color and icon token for a single activity type (swim, run, bike…)."""

    icon: str
    color: str


class UITokensConfig(BaseModel):
    """Full contents of config/ui/tokens.yaml."""

    config_version: str
    stroke_tokens: dict[str, StrokeTokenConfig]
    set_tokens: dict[str, SetTokenConfig]
    rest_token: RestTokenConfig
    dashboard_metrics: list[DashboardMetricToken] = Field(default_factory=list)
    activity_type_tokens: dict[str, ActivityTypeToken] = Field(default_factory=dict)


class UILabelsConfig(BaseModel):
    """Full contents of config/ui/labels.yaml."""

    config_version: str
    locale: str
    labels: dict[str, Any]             # Nested label groups — flexible by design


class ThemeChartConfig(BaseModel):
    """Chart-specific colors within a theme."""

    grid_color: str
    axis_color: str
    series_colors: list[str]
    ribbon_fill: str | None = None
    ribbon_stroke: str | None = None


class ThemeColorConfig(BaseModel):
    """All color tokens for a single theme variant."""

    background: str
    surface: str
    surface_elevated: str
    border: str
    text_primary: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_muted: str
    success: str
    warning: str
    error: str
    chart: ThemeChartConfig


class UIThemesConfig(BaseModel):
    """Full contents of config/ui/themes.yaml."""

    config_version: str
    active_theme: str
    themes: dict[str, ThemeColorConfig]

    @field_validator("active_theme")
    @classmethod
    def active_theme_must_exist(cls, value: str, info: Any) -> str:
        # Note: themes dict may not be populated yet during field validation;
        # cross-field validation happens in model_validator below.
        return value

    @model_validator(mode="after")
    def validate_active_theme_exists(self) -> "UIThemesConfig":
        if self.active_theme not in self.themes:
            raise ValueError(
                f"active_theme '{self.active_theme}' is not defined in themes dict. "
                f"Available themes: {list(self.themes.keys())}"
            )
        return self


# ── Analytics models ──────────────────────────────────────────────────────────


class RollingWindowsConfig(BaseModel):
    """Rolling trend window sizes in days."""

    short: int
    medium: int
    long: int
    default: int


class EfficiencyFrontierConfig(BaseModel):
    """Efficiency frontier plot axis configuration."""

    x_axis_metric: str
    y_axis_metric: str
    pareto_highlight: bool


class ConsistencyAnalyticsConfig(BaseModel):
    """Consistency score weighting configuration."""

    pace_variance_weight: float
    stroke_count_variance_weight: float
    rest_time_variance_weight: float
    iqr_multiplier: float
    max_cv_threshold: float

    @model_validator(mode="after")
    def weights_sum_to_one(self) -> "ConsistencyAnalyticsConfig":
        total = (
            self.pace_variance_weight
            + self.stroke_count_variance_weight
            + self.rest_time_variance_weight
        )
        if not abs(total - 1.0) < 0.01:
            raise ValueError(
                f"Consistency weights must sum to 1.0, got {total:.3f}. "
                f"Check config/analytics.yaml#consistency."
            )
        return self


class ChangePointConfig(BaseModel):
    """Change-point detection algorithm configuration."""

    algorithm: str                     # "cusum" or "bayesian"
    cusum_threshold: float
    min_segment_size: int

    @field_validator("algorithm")
    @classmethod
    def validate_algorithm(cls, value: str) -> str:
        allowed = {"cusum", "bayesian"}
        if value not in allowed:
            raise ValueError(f"change_point.algorithm must be one of {allowed}, got {value!r}")
        return value


class BayesianConfig(BaseModel):
    """Bayesian trend estimation settings."""

    prior_mean_scale: float
    prior_std_scale: float
    uncertainty_quantiles: list[float]


class ClusteringConfig(BaseModel):
    """Session style clustering configuration from config/analytics.yaml#clustering."""

    enabled: bool = True
    n_clusters: int = 3
    feature_weights: dict[str, float] = Field(default_factory=dict)
    min_sessions_to_cluster: int = 6
    cluster_labels: list[str] = Field(default_factory=list)
    cluster_colors: list[str] = Field(default_factory=list)


class AnalyticsConfig(BaseModel):
    """Full contents of config/analytics.yaml."""

    config_version: str
    rolling_windows: RollingWindowsConfig
    efficiency_frontier: EfficiencyFrontierConfig
    consistency: ConsistencyAnalyticsConfig
    change_point: ChangePointConfig
    bayesian: BayesianConfig
    clustering: ClusteringConfig | None = None


# ── Quality flag severity config ──────────────────────────────────────────────


class QualityFlagSeverityConfig(BaseModel):
    """
    Full contents of config/quality_flags.yaml.

    Maps known quality flag names to severity levels (high/medium/low).
    Unknown flags default to "medium" at query time.
    """

    config_version: str = "1.0"
    flag_severity: dict[str, str] = Field(default_factory=dict)


# ── Ingest config models ──────────────────────────────────────────────────────


class EmailIngestConfig(BaseModel):
    """Email/IMAP auto-ingest settings from config/ingest.yaml#email."""

    enabled: bool = False
    imap_host: str = ""
    imap_port: int = 993
    use_ssl: bool = True
    username: str = ""
    password: str = ""
    folder: str = "INBOX"
    subject_filter: str = "Garmin"
    poll_interval_seconds: int = 300
    mark_read_after_ingest: bool = True
    attachment_extensions: list[str] = Field(default_factory=lambda: [".fit", ".zip"])


class IngestConfig(BaseModel):
    """Full contents of config/ingest.yaml."""

    config_version: str = "1.0"
    email: EmailIngestConfig = Field(default_factory=EmailIngestConfig)


# ── Main config model ─────────────────────────────────────────────────────────


class MainConfig(BaseModel):
    """Full contents of config/main.yaml — global settings."""

    config_version: str
    enabled_activities: list[str]
    default_activity: str
    data_directory: str
    raw_vault_directory: str
    quarantine_directory: str
    migrations_directory: str
    log_level: str = "INFO"
    log_format: str = "console"
    watched_folder_path: str | None = None
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_cors_origins: list[str] = Field(default_factory=list)

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if value.upper() not in allowed:
            raise ValueError(f"log_level must be one of {allowed}, got {value!r}")
        return value.upper()

    @field_validator("log_format")
    @classmethod
    def validate_log_format(cls, value: str) -> str:
        allowed = {"console", "json"}
        if value.lower() not in allowed:
            raise ValueError(f"log_format must be one of {allowed}, got {value!r}")
        return value.lower()


# ── Defaults models ───────────────────────────────────────────────────────────


class DefaultsIngestConfig(BaseModel):
    default_activity_type: str
    timezone: str


class DefaultsQualityConfig(BaseModel):
    min_pace_seconds_per_100m: float
    max_pace_seconds_per_100m: float
    min_stroke_count: int
    max_stroke_count: int
    pool_confidence_threshold: float


class DefaultsMetricsConfig(BaseModel):
    default_window_days: int
    trend_windows: list[int]


class ScoreDisplayThresholdsConfig(BaseModel):
    """Score bar color thresholds served to the frontend via GET /config/defaults."""
    good: int = 80
    ok: int = 50


class DefaultsUIConfig(BaseModel):
    default_theme: str
    default_unit_system: str
    default_time_window_days: int
    score_display_thresholds: ScoreDisplayThresholdsConfig = Field(
        default_factory=ScoreDisplayThresholdsConfig
    )


class DefaultsConfig(BaseModel):
    """Full contents of config/defaults.yaml."""

    config_version: str
    ingest: DefaultsIngestConfig
    quality: DefaultsQualityConfig
    metrics: DefaultsMetricsConfig
    ui: DefaultsUIConfig


# ── Top-level container ───────────────────────────────────────────────────────


class ConfigModel(BaseModel):
    """
    Top-level config container — all config files merged into one typed object.

    Loaded at startup by garminlens.config.loader.load_config().
    Passed as a dependency to all engines, pipelines, and API routes.
    Never instantiated manually — always via load_config().

    See docs/CONFIGURATION.md for the complete schema.
    """

    main: MainConfig
    activities: ActivitiesConfig
    pool: PoolConfig
    units: UnitsConfig
    defaults: DefaultsConfig
    quality_checks: QualityChecksConfig
    quality_flags: QualityFlagSeverityConfig = Field(default_factory=QualityFlagSeverityConfig)
    set_reconstruction: SetReconstructionFileConfig
    coaching_levers: CoachingLeversConfig
    ui_tokens: UITokensConfig
    ui_labels: UILabelsConfig
    ui_themes: UIThemesConfig
    analytics: AnalyticsConfig
    ingest_config: IngestConfig = Field(default_factory=IngestConfig)
    # Merged metric definitions from all config/metrics/*.yaml files.
    # Key = metric_id (globally unique); value = MetricConfig.
    metrics: dict[str, MetricConfig]

    @model_validator(mode="after")
    def validate_enabled_activities_have_definitions(self) -> "ConfigModel":
        """Every activity in enabled_activities must be defined in activities.yaml."""
        for activity_type in self.main.enabled_activities:
            if activity_type not in self.activities.activities:
                raise ValueError(
                    f"enabled_activities includes '{activity_type}' but no matching "
                    f"definition exists in config/activities.yaml. "
                    f"Defined activities: {list(self.activities.activities.keys())}"
                )
        return self

    @model_validator(mode="after")
    def validate_default_activity_is_enabled(self) -> "ConfigModel":
        """The default_activity must be in enabled_activities."""
        if self.main.default_activity not in self.main.enabled_activities:
            raise ValueError(
                f"default_activity '{self.main.default_activity}' is not in "
                f"enabled_activities {self.main.enabled_activities}"
            )
        return self

    @model_validator(mode="after")
    def validate_metrics_have_source_fields(self) -> "ConfigModel":
        """Every metric must declare at least one source_field."""
        for metric_id, metric in self.metrics.items():
            if not metric.source_fields:
                raise ValueError(
                    f"Metric '{metric_id}' has an empty source_fields list. "
                    f"Every metric must declare at least one source field."
                )
        return self

    @model_validator(mode="after")
    def validate_efficiency_frontier_metrics_exist(self) -> "ConfigModel":
        """Frontier axis metrics must reference valid metric IDs."""
        frontier = self.analytics.efficiency_frontier
        for axis_name, metric_id in [
            ("x_axis_metric", frontier.x_axis_metric),
            ("y_axis_metric", frontier.y_axis_metric),
        ]:
            if metric_id not in self.metrics:
                raise ValueError(
                    f"analytics.efficiency_frontier.{axis_name} references metric "
                    f"'{metric_id}' which is not defined in any config/metrics/*.yaml file."
                )
        return self
