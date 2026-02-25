"""
File hashing utilities for GarminLens.

Used by the ingestion pipeline to compute SHA-256 digests of raw FIT files.
The digest is stored in activities.raw_fit_hash for deduplication.

See docs/INGESTION.md §deduplication.
See docs/DATA_MODEL.md §1 (raw_fit_hash column).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

# Read FIT files in 64 KB chunks — large enough for throughput, small enough
# for memory efficiency on a 200-length swim file (~1–5 MB).
_CHUNK_SIZE_BYTES = 65_536


def compute_file_hash_sha256(file_path: Path) -> str:
    """
    Compute the SHA-256 hex digest of a file's raw bytes.

    Reads the file in chunks so large FIT files (~100 MB export ZIPs) do not
    need to be loaded entirely into memory.

    Args:
        file_path: Absolute path to the file to hash.

    Returns:
        64-character lowercase hexadecimal SHA-256 digest string.

    Raises:
        FileNotFoundError: If the file does not exist.
        PermissionError: If the file cannot be read.
        OSError: For any other I/O error.
    """
    hasher = hashlib.sha256()

    with file_path.open("rb") as file_handle:
        while chunk := file_handle.read(_CHUNK_SIZE_BYTES):
            hasher.update(chunk)

    return hasher.hexdigest()


def compute_bytes_hash_sha256(data: bytes) -> str:
    """
    Compute the SHA-256 hex digest of an in-memory bytes object.

    Used when FIT file bytes are already loaded (e.g. from a multipart API upload).

    Args:
        data: Raw bytes to hash.

    Returns:
        64-character lowercase hexadecimal SHA-256 digest string.
    """
    return hashlib.sha256(data).hexdigest()
