"""Wave data retrieval orchestration."""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
import structlog
import xarray as xr

from wave_data_acquisition.config import settings
from wave_data_acquisition.location import LocationManager
from wave_data_acquisition.utils import build_safe_partition_path
from wave_data_acquisition.models import (
    DatasetManifest,
    QualityControl,
    RegionPolicy,
    SpatialCoverage,
    TemporalCoverage,
    WaveDataRequest,
)
from wave_data_acquisition.providers import get_provider
from wave_data_acquisition.utils import compute_checksum

logger = structlog.get_logger()


class WaveDataRetriever:
    """Orchestrates wave data retrieval from providers."""

    def __init__(self, data_dir: Optional[Path] = None) -> None:
        """Initialize retriever."""
        self.data_dir = data_dir or settings.data_dir
        self.location_manager = LocationManager(self.data_dir)
        self.logger = logger.bind(component="retriever")

    def fetch_wave_data(
        self,
        request: WaveDataRequest,
    ) -> DatasetManifest:
        """
        Fetch wave data according to request specification.

        Args:
            request: Wave data request parameters

        Returns:
            Dataset manifest
        """
        self.logger.info(
            "Starting wave data fetch",
            asset_id=request.asset_id,
            riser_id=request.riser_id,
            region=request.region_policy.value,
        )

        # Get location
        location = self.location_manager.get_location(
            asset_id=request.asset_id,
            riser_id=request.riser_id,
            version=request.location_ref if request.location_ref != "latest" else None,
        )

        # Get provider
        provider = get_provider(
            region_policy=request.region_policy,
            provider_override=request.provider_override,
        )

        # Validate credentials
        if not provider.validate_credentials():
            raise ValueError(f"Invalid credentials for provider {provider.provider}")

        # Determine time range
        start_time = request.installation_date
        end_time = request.time_end_override or datetime.utcnow()

        # Get variable definitions
        wave_vars = provider.get_wave_variables(provider.product_id)

        # Build variable list
        variables = [wave_vars.hs, wave_vars.direction, wave_vars.period]
        if request.include_partitions:
            if wave_vars.wind_sea_hs:
                variables.append(wave_vars.wind_sea_hs)
            if wave_vars.swell_hs:
                variables.append(wave_vars.swell_hs)

        # Create output directory
        output_dir = self._get_output_directory(
            request=request,
            provider=provider.provider.value,
            start_time=start_time,
            end_time=end_time,
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        original_dir = output_dir / "original"
        original_dir.mkdir(exist_ok=True)

        # Extract data
        output_file = original_dir / "wave_data.nc"
        extraction_meta = provider.extract_point_data(
            product_id=provider.product_id,
            lat=location.lat,
            lon=location.lon,
            start_time=start_time,
            end_time=end_time,
            variables=variables,
            output_path=output_file,
            extraction_method=request.extraction_method,
        )

        # Perform QC
        qc = self._perform_quality_control(output_file, wave_vars)

        # Create temporal coverage
        temporal_cov = TemporalCoverage(
            start_time=start_time,
            end_time=end_time,
            timezone="UTC",
            temporal_resolution=settings.default_temporal_resolution,
            total_records=extraction_meta["records_retrieved"],
            missing_records=int(
                extraction_meta["records_retrieved"] * qc.missing_fraction
            ),
            completeness_pct=(1 - qc.missing_fraction) * 100,
        )

        # Create spatial coverage
        spatial_cov = SpatialCoverage(
            lat=location.lat,
            lon=location.lon,
            extraction_method=request.extraction_method,
            grid_resolution=extraction_meta.get("grid_resolution"),
            bounding_box=extraction_meta.get("actual_coordinates"),  # Actual grid point
        )
        
        # Add spatial offset info to manifest if available
        if "spatial_offset_km" in extraction_meta:
            spatial_cov.bounding_box = {
                "requested": extraction_meta.get("requested_coordinates"),
                "actual": extraction_meta.get("actual_coordinates"),
                "offset_km": extraction_meta.get("spatial_offset_km"),
            }

        # Create dataset manifest
        dataset_id = self._generate_dataset_id(
            request=request,
            provider=provider.provider.value,
            start_time=start_time,
            end_time=end_time,
        )

        files = [
            {
                "path": "original/wave_data.nc",
                "size_bytes": output_file.stat().st_size,
                "checksum": compute_checksum(output_file),
            }
        ]

        manifest = DatasetManifest(
            asset_id=request.asset_id,
            riser_id=request.riser_id,
            provider=provider.provider,
            product_id=provider.product_id,
            product_version="latest",  # TODO: Track actual product versions
            dataset_id=dataset_id,
            temporal_coverage=temporal_cov,
            spatial_coverage=spatial_cov,
            variables=wave_vars,
            request_parameters=request.model_dump(mode="json"),
            retrieval_tool_version="0.1.0",
            retrieval_timestamp=datetime.utcnow(),
            location_version_used=location.location_version,
            files=files,
            quality_control=qc,
            attribution=self._get_attribution(provider.provider.value),
        )

        # Save manifest
        manifest_dir = output_dir / "manifest"
        manifest_dir.mkdir(exist_ok=True)
        manifest_file = manifest_dir / "dataset_manifest.json"
        with open(manifest_file, "w") as f:
            json.dump(manifest.model_dump(mode="json"), f, indent=2, default=str)

        # Save checksums
        checksums_dir = output_dir / "checksums"
        checksums_dir.mkdir(exist_ok=True)
        checksums_file = checksums_dir / "sha256sums.txt"
        with open(checksums_file, "w") as f:
            for file_info in files:
                f.write(f"{file_info['checksum']}  {file_info['path']}\n")

        self.logger.info(
            "Wave data fetch completed",
            dataset_id=dataset_id,
            output_dir=str(output_dir),
        )

        return manifest

    def _get_output_directory(
        self,
        request: WaveDataRequest,
        provider: str,
        start_time: datetime,
        end_time: datetime,
    ) -> Path:
        """Generate output directory path using safe partition builder."""
        return build_safe_partition_path(
            self.data_dir / "raw",
            {
                "source": "metocean",
                "provider": provider,
                "asset_id": request.asset_id,
                "riser_id": request.riser_id,
                "coverage_start": start_time.strftime("%Y-%m-%d"),
                "coverage_end": end_time.strftime("%Y-%m-%d"),
            },
        )

    def _generate_dataset_id(
        self,
        request: WaveDataRequest,
        provider: str,
        start_time: datetime,
        end_time: datetime,
    ) -> str:
        """Generate unique dataset identifier."""
        return (
            f"{request.asset_id}_{request.riser_id}_{provider}_"
            f"{start_time.strftime('%Y%m%d')}_{end_time.strftime('%Y%m%d')}_"
            f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        )

    def _perform_quality_control(
        self,
        data_file: Path,
        wave_vars: object,
    ) -> QualityControl:
        """Perform quality control checks on extracted data."""
        try:
            ds = xr.open_dataset(data_file)

            # Calculate missing fraction
            total_points = len(ds.time)
            missing_points = ds[wave_vars.hs].isnull().sum().item()
            missing_fraction = missing_points / total_points if total_points > 0 else 0

            # Range checks
            range_checks = {}
            hs_values = ds[wave_vars.hs].values
            valid_hs = hs_values[~pd.isna(hs_values)]
            if len(valid_hs) > 0:
                range_checks["hs"] = {
                    "min": float(valid_hs.min()),
                    "max": float(valid_hs.max()),
                    "mean": float(valid_hs.mean()),
                }

            ds.close()

            return QualityControl(
                missing_fraction=missing_fraction,
                time_gaps=[],  # TODO: Implement gap detection
                suspicious_values={},
                range_checks=range_checks,
            )

        except Exception as e:
            self.logger.warning("QC failed", error=str(e))
            return QualityControl(
                missing_fraction=0.0,
                time_gaps=[],
                suspicious_values={},
                range_checks={},
            )

    def _get_attribution(self, provider: str) -> dict:
        """Get attribution metadata for provider."""
        attributions = {
            "copernicus_global": {
                "provider": "Copernicus Marine Service",
                "product": "Global Ocean Waves Reanalysis",
                "license": "Copernicus data license",
                "citation": "E.U. Copernicus Marine Service Information (CMEMS)",
                "url": "https://marine.copernicus.eu",
            },
            "copernicus_nws": {
                "provider": "Copernicus Marine Service",
                "product": "Atlantic - European North West Shelf Wave Reanalysis",
                "license": "Copernicus data license",
                "citation": "E.U. Copernicus Marine Service Information (CMEMS)",
                "url": "https://marine.copernicus.eu",
            },
            "era5": {
                "provider": "ECMWF",
                "product": "ERA5 Reanalysis",
                "license": "Copernicus Climate Data Store license",
                "citation": "Copernicus Climate Change Service (C3S)",
                "url": "https://cds.climate.copernicus.eu",
            },
        }
        return attributions.get(provider, {"provider": provider})
