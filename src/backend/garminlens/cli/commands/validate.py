"""garminlens validate — dry-run quality checks on a file"""
from __future__ import annotations
from pathlib import Path
import typer
from rich.console import Console

console = Console()


def validate_command(
    path: Path = typer.Argument(..., help=".fit or .zip file to validate"),
) -> None:
    """Run quality checks on a file without writing to the database."""
    from garminlens.config import load_config
    from garminlens.ingest.extractor import ZIPExtractor
    from garminlens.ingest.parser import FITParser
    from garminlens.ingest.normalizer import Normalizer
    from garminlens.utils.hashing import compute_file_hash_sha256
    from garminlens.utils.quality import QualityChecker
    from garminlens.exceptions import ParseError, QualityGateError
    import tempfile

    config  = load_config()
    parser  = FITParser()
    checker = QualityChecker(config.quality_checks)
    norm    = Normalizer(config)

    if not path.exists():
        console.print(f"[red]File not found:[/red] {path}")
        raise typer.Exit(1)

    def _validate_one(fit_path: Path) -> None:
        console.print(f"\nValidating [bold]{fit_path.name}[/bold]")
        try:
            raw_hash = compute_file_hash_sha256(fit_path)
            parsed   = parser.parse_fit_file(fit_path, raw_hash)
            checker.run_hard_checks(parsed.lengths)
            flags = checker.run_soft_checks(parsed.lengths)
            pool_m, pool_conf = norm._detect_pool_length(parsed.session_fields)
            flags += checker.check_pool_confidence(pool_conf)
            if not flags:
                console.print("  [green]All quality checks passed[/green]")
            else:
                for f in flags:
                    console.print(f"  [yellow]Warning: {f}[/yellow]")
            console.print(f"  Pool: {pool_m}m (confidence {pool_conf:.0%})")
            console.print(f"  Lengths: {len(parsed.lengths)} | HR samples: {len(parsed.hr_samples)}")
        except QualityGateError as e:
            console.print(f"  [red]Hard failure: {e}[/red]")
        except ParseError as e:
            console.print(f"  [red]Parse error: {e}[/red]")

    suffix = path.suffix.lower()
    if suffix == ".zip":
        with tempfile.TemporaryDirectory() as tmp:
            fits = ZIPExtractor().extract_fit_files(path, Path(tmp))
            if not fits:
                console.print("[red]No valid .fit files found in ZIP[/red]")
                raise typer.Exit(1)
            for f in fits:
                _validate_one(f)
    else:
        _validate_one(path)
