"""Utility functions."""

import hashlib
import re
from pathlib import Path
from typing import Optional


def compute_checksum(file_path: Path, algorithm: str = "sha256") -> str:
    """
    Compute checksum for a file.

    Args:
        file_path: Path to file
        algorithm: Hash algorithm (default: sha256)

    Returns:
        Hex digest of checksum
    """
    hash_obj = hashlib.new(algorithm)
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hash_obj.update(chunk)
    return hash_obj.hexdigest()


def validate_identifier(identifier: str, field_name: str = "identifier") -> None:
    """
    Validate that an identifier is safe for filesystem and S3 use.

    Args:
        identifier: The identifier to validate
        field_name: Name of the field (for error messages)

    Raises:
        ValueError: If identifier is invalid
    """
    # Check length
    if not 3 <= len(identifier) <= 64:
        raise ValueError(
            f"{field_name} must be 3-64 characters, got {len(identifier)}"
        )

    # Check pattern
    if not re.match(r"^[A-Z0-9][A-Z0-9_\-]*[A-Z0-9]$", identifier):
        raise ValueError(
            f"{field_name} must start/end with alphanumeric (A-Z, 0-9), "
            f"contain only A-Z, 0-9, hyphens, underscores: {identifier}"
        )

    # Check for consecutive special chars
    if "--" in identifier or "__" in identifier or "-_" in identifier or "_-" in identifier:
        raise ValueError(
            f"{field_name} cannot have consecutive special characters: {identifier}"
        )

    # Check for reserved names
    reserved = {"CON", "PRN", "AUX", "NUL", "COM1", "COM2", "COM3", "COM4",
                "COM5", "COM6", "COM7", "COM8", "COM9", "LPT1", "LPT2",
                "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"}
    if identifier.upper() in reserved:
        raise ValueError(f"{field_name} cannot use reserved name: {identifier}")


def build_safe_partition_path(
    base_dir: Path,
    partitions: dict[str, str],
    validate: bool = True,
) -> Path:
    """
    Build partition-style directory path safely.

    Args:
        base_dir: Base directory
        partitions: Dict of partition keys and values
        validate: Whether to validate partition values

    Returns:
        Safe Path object

    Raises:
        ValueError: If partition values contain unsafe characters

    Example:
        >>> build_safe_partition_path(
        ...     Path("data/raw"),
        ...     {"source": "metocean", "asset_id": "FPSO-BR-001"}
        ... )
        Path("data/raw/source=metocean/asset_id=FPSO-BR-001")
    """
    path = base_dir

    for key, value in partitions.items():
        if validate:
            # Validate partition value
            if not isinstance(value, str) or not value:
                raise ValueError(f"Partition {key} must be non-empty string")

            # Check for path separators
            if "/" in value or "\\" in value:
                raise ValueError(
                    f"Partition {key}='{value}' contains path separator"
                )

            # Check for parent directory references
            if ".." in value:
                raise ValueError(
                    f"Partition {key}='{value}' contains parent directory reference"
                )

            # Check for control characters
            if any(ord(c) < 32 for c in value):
                raise ValueError(
                    f"Partition {key}='{value}' contains control characters"
                )

        # Build path component
        path = path / f"{key}={value}"

    # Ensure result is within base_dir (prevent traversal)
    try:
        path.resolve().relative_to(base_dir.resolve())
    except ValueError:
        raise ValueError(
            f"Resulting path {path} escapes base directory {base_dir}"
        )

    return path


def format_s3_path(
    bucket: str,
    prefix: str,
    asset_id: str,
    riser_id: str,
    provider: str,
    dataset_id: str,
    coverage_start: str,
    coverage_end: str,
) -> str:
    """
    Format S3 path according to spec structure.

    Args:
        bucket: S3 bucket name
        prefix: Prefix (e.g., 'raw/source=metocean')
        asset_id: Asset identifier
        riser_id: Riser identifier
        provider: Provider name
        dataset_id: Dataset identifier
        coverage_start: Start date (YYYY-MM-DD)
        coverage_end: End date (YYYY-MM-DD)

    Returns:
        Full S3 path
    """
    return (
        f"s3://{bucket}/{prefix}/"
        f"provider={provider}/"
        f"dataset_id={dataset_id}/"
        f"asset_id={asset_id}/"
        f"riser_id={riser_id}/"
        f"coverage_start={coverage_start}/"
        f"coverage_end={coverage_end}/"
    )
