"""POST /ingest — multipart file upload"""
from __future__ import annotations
import tempfile
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request, UploadFile, File
from garminlens.api.schemas import IngestResponse
from garminlens.ingest import IngestPipeline
from garminlens.metrics import MetricEngine
from garminlens.reconstruct import ReconstructionEngine

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("", response_model=list[IngestResponse])
async def ingest_file(request: Request, file: UploadFile = File(...)) -> list[IngestResponse]:
    """
    Ingest a .fit or .zip file uploaded via multipart form.

    Runs the full pipeline: parse -> dedupe -> quality -> normalize -> store ->
    MetricEngine -> ReconstructionEngine.
    """
    conn          = request.app.state.conn
    config        = request.app.state.config
    project_root  = request.app.state.project_root

    if file.filename is None or not file.filename.lower().endswith((".fit", ".zip")):
        raise HTTPException(
            status_code=422,
            detail="Only .fit and .zip files are accepted",
        )

    contents = await file.read()
    suffix   = Path(file.filename).suffix.lower()

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(contents)
        tmp_path = Path(tmp.name)

    try:
        pipeline      = IngestPipeline.create(conn, config, project_root)
        metric_engine = MetricEngine(conn, config)
        recon_engine  = ReconstructionEngine(conn, config)

        results = pipeline.ingest(tmp_path)
        for r in results:
            if r.status.value == "ingested" and r.activity_id:
                try:
                    metric_engine.compute_for_activity(r.activity_id)
                    recon_engine.reconstruct_for_activity(r.activity_id)
                except Exception:
                    pass  # Engines log their own errors; ingest result still valid

        return [
            IngestResponse(
                activity_id=r.activity_id,
                source_path=r.source_path,
                status=r.status.value,
                quality_flags=r.quality_flags,
                elapsed_seconds=r.elapsed_seconds,
                message=r.message,
                metadata=r.metadata,
            )
            for r in results
        ]
    finally:
        tmp_path.unlink(missing_ok=True)
