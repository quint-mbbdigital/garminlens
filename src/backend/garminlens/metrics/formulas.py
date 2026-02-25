"""
Formula evaluator for GarminLens metric computation.

Converts metric formula strings from config/metrics/*.yaml into executable
Polars expressions. Uses eval() with a restricted namespace (only `pl`)
since formulas are local config files, not user-submitted web input.

Formula string types:
  "pl.col('time_seconds') + pl.col('stroke_count').cast(pl.Float64)"
      → Evaluated as a Polars Expr via eval() in a pl-only namespace.

  "custom:rest_creep_v1"
      → Caller must handle via MetricRegistry.get_udf(). FormulaEvaluator
        raises ValueError if you try to evaluate a custom formula directly.

See docs/METRICS.md §computation-engine.
See docs/TECHNICAL_STANDARDS.md §3 (explicit over implicit — no magic).
"""

from __future__ import annotations

import polars as pl
from loguru import logger

from garminlens.exceptions import MetricComputationError

# Restricted eval namespace: only the polars module is available.
# This prevents access to builtins, os, sys, etc.
_EVAL_NAMESPACE: dict[str, object] = {
    "__builtins__": {},
    "pl": pl,
}


class FormulaEvaluator:
    """
    Evaluates metric formula strings into Polars Expr objects.

    Instantiate once and reuse across all metric computations.

    Usage:
        evaluator = FormulaEvaluator()
        expr = evaluator.to_polars_expr("pl.col('time_seconds').sum()")
        result = df.select(expr.alias("my_metric"))
    """

    def to_polars_expr(self, formula_str: str) -> pl.Expr:
        """
        Parse a metric formula string into a Polars Expr.

        Args:
            formula_str: A Python expression string that evaluates to a pl.Expr.
                         Must not start with "custom:" (handle those via MetricRegistry).

        Returns:
            A Polars Expr ready to be used in .select() or .with_columns().

        Raises:
            ValueError: If the formula is a custom formula (caller must use registry).
            MetricComputationError: If the formula cannot be evaluated or doesn't
                                    produce a pl.Expr.
        """
        if formula_str.startswith("custom:"):
            raise ValueError(
                f"Formula {formula_str!r} is a custom UDF — "
                f"evaluate it via MetricRegistry.get_udf(), not FormulaEvaluator."
            )

        try:
            result = eval(formula_str, _EVAL_NAMESPACE)  # noqa: S307
        except Exception as eval_error:
            raise MetricComputationError(
                f"Failed to evaluate metric formula {formula_str!r}: {eval_error}. "
                f"Ensure the formula is a valid Polars expression (e.g. pl.col(...).sum())."
            ) from eval_error

        if not isinstance(result, pl.Expr):
            raise MetricComputationError(
                f"Formula {formula_str!r} evaluated to {type(result).__name__!r}, "
                f"but a pl.Expr was expected. "
                f"All formulas must return a Polars expression."
            )

        return result

    def apply_length_formula(
        self,
        formula_str: str,
        df: pl.DataFrame,
        metric_id: str,
    ) -> pl.DataFrame:
        """
        Apply a length-level formula to a DataFrame, adding the result as a new column.

        Length-level formulas compute a value PER ROW (e.g. pace for each length).

        Args:
            formula_str: Polars expression string (not "custom:").
            df: DataFrame containing the raw length columns.
            metric_id: Name for the new computed column.

        Returns:
            DataFrame with the new column appended.

        Raises:
            MetricComputationError: If evaluation or application fails.
        """
        expr = self.to_polars_expr(formula_str)
        try:
            return df.with_columns(expr.alias(metric_id))
        except Exception as apply_error:
            raise MetricComputationError(
                f"Failed to apply length formula for metric '{metric_id}': {apply_error}. "
                f"Formula: {formula_str!r}. "
                f"Available columns: {df.columns}."
            ) from apply_error

    def apply_session_formula(
        self,
        formula_str: str,
        df: pl.DataFrame,
        metric_id: str,
    ) -> float | None:
        """
        Apply a session-level formula to a DataFrame, returning a scalar value.

        Session-level formulas aggregate across all lengths (e.g. median SWOLF).

        Args:
            formula_str: Polars expression string that aggregates to a scalar.
            df: DataFrame containing all length rows for one activity.
            metric_id: Metric ID (for error messages only).

        Returns:
            Scalar float value, or None if the result is null/empty.

        Raises:
            MetricComputationError: If evaluation or aggregation fails.
        """
        expr = self.to_polars_expr(formula_str)
        try:
            result_df = df.select(expr.alias(metric_id))
            if result_df.is_empty():
                return None
            value = result_df[metric_id][0]
            return float(value) if value is not None else None
        except Exception as apply_error:
            raise MetricComputationError(
                f"Failed to apply session formula for metric '{metric_id}': {apply_error}. "
                f"Formula: {formula_str!r}."
            ) from apply_error
