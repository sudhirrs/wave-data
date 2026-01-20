"""Core data models for wave data acquisition system."""

import re
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


class RegionPolicy(str, Enum):
    """Supported region policies."""

    BRAZIL_DEFAULT = "BRAZIL_DEFAULT"
    NORTHSEA_DEFAULT = "NORTHSEA_DEFAULT"


class Provider(str, Enum):
    """Supported wave data providers."""

    COPERNICUS_GLOBAL = "copernicus_global"
    COPERNICUS_NWS = "copernicus_nws"
    ERA5 = "era5"
    NOAA_WW3 = "noaa_ww3"


class LocationType(str, Enum):
    """Types of asset locations."""

    STATIC_POINT = "STATIC_POINT"
    TIME_VARYING = "TIME_VARYING"


class ExtractionMethod(str, Enum):
    """Spatial extraction methods."""

    NEAREST = "nearest"
    BILINEAR = "bilinear"


class WaveVariables(BaseModel):
    """Wave parameter definitions."""

    hs: str = Field(description="Significant wave height variable name")
    direction: str = Field(description="Wave direction variable name")
    period: str = Field(description="Wave period variable name (Tp or Tm)")
    period_type: str = Field(description="Period type: 'peak' or 'mean'")
    wind_sea_hs: Optional[str] = None
    swell_hs: Optional[str] = None
    wind_sea_direction: Optional[str] = None
    swell_direction: Optional[str] = None


class AssetLocation(BaseModel):
    """Asset and riser location information."""

    asset_id: str = Field(
        description="FPSO/installation identifier",
        pattern=r"^[A-Z0-9][A-Z0-9_\-]*[A-Z0-9]$",
        min_length=3,
        max_length=64,
    )
    riser_id: str = Field(
        description="Flexible pipe/riser identifier",
        pattern=r"^[A-Z0-9][A-Z0-9_\-]*[A-Z0-9]$",
        min_length=3,
        max_length=64,
    )
    location_type: LocationType
    lat: float = Field(ge=-90, le=90, description="Latitude in WGS84")
    lon: float = Field(ge=-180, le=180, description="Longitude in WGS84")
    location_valid_from: datetime
    location_valid_to: Optional[datetime] = None
    uncertainty_radius_m: float = Field(
        default=100.0, description="Location uncertainty in meters"
    )
    source: str = Field(description="Source of location data")
    location_version: str = Field(description="Version identifier")
    approval_by: Optional[str] = None
    approval_date: Optional[datetime] = None

    @field_validator("asset_id", "riser_id")
    @classmethod
    def validate_identifier(cls, v: str, info: Any) -> str:
        """
        Validate identifiers are filesystem and S3 safe.

        Rules:
        - 3-64 characters
        - Start and end with alphanumeric
        - Only alphanumerics, hyphens, underscores
        - No consecutive special chars
        - No reserved names
        """
        field_name = info.field_name

        # Check for consecutive special chars
        if "--" in v or "__" in v or "-_" in v or "_-" in v:
            raise ValueError(
                f"{field_name} cannot have consecutive special characters: {v}"
            )

        # Check for reserved filesystem names (Windows)
        reserved = {"CON", "PRN", "AUX", "NUL", "COM1", "COM2", "COM3", "COM4",
                    "COM5", "COM6", "COM7", "COM8", "COM9", "LPT1", "LPT2",
                    "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"}
        if v.upper() in reserved:
            raise ValueError(f"{field_name} cannot use reserved name: {v}")

        return v


class WaveDataRequest(BaseModel):
    """Request parameters for wave data retrieval."""

    asset_id: str = Field(
        pattern=r"^[A-Z0-9][A-Z0-9_\-]*[A-Z0-9]$",
        min_length=3,
        max_length=64,
    )
    riser_id: str = Field(
        pattern=r"^[A-Z0-9][A-Z0-9_\-]*[A-Z0-9]$",
        min_length=3,
        max_length=64,
    )
    installation_date: datetime
    location_ref: str = Field(description="Reference to location dataset version")
    region_policy: RegionPolicy
    provider_override: Optional[Provider] = None
    time_end_override: Optional[datetime] = None
    extraction_method: ExtractionMethod = ExtractionMethod.NEAREST
    include_partitions: bool = Field(
        default=True, description="Include wind-sea/swell partitions if available"
    )

    @field_validator("asset_id", "riser_id")
    @classmethod
    def validate_identifier(cls, v: str, info: Any) -> str:
        """Validate identifiers are filesystem and S3 safe."""
        field_name = info.field_name

        # Check for consecutive special chars
        if "--" in v or "__" in v or "-_" in v or "_-" in v:
            raise ValueError(
                f"{field_name} cannot have consecutive special characters: {v}"
            )

        # Check for reserved filesystem names
        reserved = {"CON", "PRN", "AUX", "NUL", "COM1", "COM2", "COM3", "COM4",
                    "COM5", "COM6", "COM7", "COM8", "COM9", "LPT1", "LPT2",
                    "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"}
        if v.upper() in reserved:
            raise ValueError(f"{field_name} cannot use reserved name: {v}")

        return v

    @field_validator("time_end_override")
    @classmethod
    def validate_time_end(cls, v: Optional[datetime], info: Any) -> Optional[datetime]:
        """Ensure end time is after installation date."""
        if v and "installation_date" in info.data:
            if v < info.data["installation_date"]:
                raise ValueError("time_end_override must be after installation_date")
        return v


class SpatialCoverage(BaseModel):
    """Spatial coverage information."""

    lat: float
    lon: float
    extraction_method: ExtractionMethod
    grid_resolution: Optional[str] = None
    bounding_box: Optional[dict[str, Any]] = None  # Can contain nested dicts for spatial offset info


class TemporalCoverage(BaseModel):
    """Temporal coverage information."""

    start_time: datetime
    end_time: datetime
    timezone: str = "UTC"
    temporal_resolution: str = Field(description="e.g., '1H', '3H'")
    total_records: int
    missing_records: int = 0
    completeness_pct: float = Field(ge=0, le=100)


class QualityControl(BaseModel):
    """Quality control summary."""

    missing_fraction: float = Field(ge=0, le=1)
    time_gaps: list[tuple[datetime, datetime]] = Field(default_factory=list)
    suspicious_values: dict[str, int] = Field(default_factory=dict)
    range_checks: dict[str, dict[str, float]] = Field(default_factory=dict)


class DatasetManifest(BaseModel):
    """Dataset manifest for wave data package."""

    # Identifiers
    asset_id: str
    riser_id: str
    provider: Provider
    product_id: str
    product_version: str
    dataset_id: str = Field(description="Unique identifier for this dataset package")

    # Coverage
    temporal_coverage: TemporalCoverage
    spatial_coverage: SpatialCoverage

    # Variables
    variables: WaveVariables

    # Provenance
    request_parameters: dict[str, Any]
    retrieval_tool_version: str
    retrieval_timestamp: datetime
    location_version_used: str

    # Files
    files: list[dict[str, Any]] = Field(
        description="List of files with paths and checksums"
    )

    # Quality
    quality_control: Optional[QualityControl] = None

    # Attribution
    attribution: dict[str, Any] = Field(
        description="Provider attribution and licensing info"
    )


class LocationManifest(BaseModel):
    """Manifest for location dataset."""

    asset_id: str
    location_version: str
    created_at: datetime
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    total_records: int
    files: list[dict[str, Any]]
    checksums: dict[str, str]
