"""
CLI package for GarminLens.

Entry point: garminlens (via pyproject.toml [project.scripts])

Commands:
    garminlens ingest <path>           Ingest a .fit or .zip file
    garminlens validate <path>         Dry-run quality checks
    garminlens summarize <activity_id> Print coaching critique
    garminlens diff <id1> <id2>        Compare two activities
    garminlens export <id>             Export to CSV/Markdown
    garminlens recompute [--all]       Re-run metrics + reconstruction
    garminlens serve                   Start FastAPI server

See docs/EXTENDING_INTEGRATIONS.md §rich-cli.
"""
from garminlens.cli.main import app

__all__ = ["app"]
