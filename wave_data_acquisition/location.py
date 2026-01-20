"""Location dataset management."""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
import structlog

from wave_data_acquisition.models import AssetLocation, LocationManifest
from wave_data_acquisition.utils import compute_checksum, build_safe_partition_path

logger = structlog.get_logger()


class LocationManager:
    """Manages location datasets for assets and risers."""

    def __init__(self, data_dir: Path) -> None:
        """Initialize location manager."""
        self.data_dir = data_dir
        self.locations_dir = data_dir / "reference" / "assets"
        self.locations_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logger.bind(component="location_manager")

    def register_location(
        self,
        location: AssetLocation,
    ) -> Path:
        """
        Register a new asset location.

        Args:
            location: Asset location information

        Returns:
            Path to the saved location dataset
        """
        self.logger.info(
            "Registering location",
            asset_id=location.asset_id,
            riser_id=location.riser_id,
            version=location.location_version,
        )

        # Create directory structure using safe path builder
        asset_dir = build_safe_partition_path(
            self.locations_dir,
            {"asset_id": location.asset_id},
        )
        riser_dir = build_safe_partition_path(
            asset_dir / "risers",
            {"riser_id": location.riser_id},
        )
        version_dir = build_safe_partition_path(
            riser_dir,
            {"location_version": location.location_version},
        )
        version_dir.mkdir(parents=True, exist_ok=True)

        # Save location data as Parquet
        location_file = version_dir / "location.parquet"
        df = pd.DataFrame([location.model_dump()])
        df.to_parquet(location_file, index=False)

        # Create manifest
        manifest = LocationManifest(
            asset_id=location.asset_id,
            location_version=location.location_version,
            created_at=datetime.utcnow(),
            approved_by=location.approval_by,
            approved_at=location.approval_date,
            total_records=1,
            files=[
                {
                    "path": "location.parquet",
                    "size_bytes": location_file.stat().st_size,
                }
            ],
            checksums={
                "location.parquet": compute_checksum(location_file),
            },
        )

        # Save manifest
        manifest_file = version_dir / "manifest" / "location_manifest.json"
        manifest_file.parent.mkdir(exist_ok=True)
        with open(manifest_file, "w") as f:
            json.dump(manifest.model_dump(mode="json"), f, indent=2, default=str)

        # Save checksums
        checksums_file = version_dir / "checksums" / "sha256sums.txt"
        checksums_file.parent.mkdir(exist_ok=True)
        with open(checksums_file, "w") as f:
            for file, checksum in manifest.checksums.items():
                f.write(f"{checksum}  {file}\n")

        self.logger.info("Location registered", path=str(version_dir))
        return version_dir

    def get_location(
        self,
        asset_id: str,
        riser_id: str,
        version: Optional[str] = None,
        valid_at: Optional[datetime] = None,
    ) -> AssetLocation:
        """
        Retrieve location information.

        Args:
            asset_id: Asset identifier
            riser_id: Riser identifier
            version: Specific version (if None, gets latest)
            valid_at: Time to check validity (if None, uses current time)

        Returns:
            Asset location
        """
        riser_dir = (
            self.locations_dir
            / f"asset_id={asset_id}"
            / "risers"
            / f"riser_id={riser_id}"
        )

        if not riser_dir.exists():
            raise FileNotFoundError(
                f"No location data found for {asset_id}/{riser_id}"
            )

        # Find version
        if version:
            version_dir = riser_dir / f"location_version={version}"
            if not version_dir.exists():
                raise FileNotFoundError(f"Version {version} not found")
        else:
            # Get latest version
            version_dirs = sorted(riser_dir.glob("location_version=*"))
            if not version_dirs:
                raise FileNotFoundError(f"No versions found for {asset_id}/{riser_id}")
            version_dir = version_dirs[-1]

        # Load location data
        location_file = version_dir / "location.parquet"
        df = pd.read_parquet(location_file)

        # Filter by validity if requested
        if valid_at:
            df = df[
                (df["location_valid_from"] <= valid_at)
                & ((df["location_valid_to"].isna()) | (df["location_valid_to"] >= valid_at))
            ]

        if df.empty:
            raise ValueError(f"No valid location at {valid_at}")

        return AssetLocation(**df.iloc[0].to_dict())

    def list_locations(self, asset_id: Optional[str] = None) -> list[dict]:
        """
        List all registered locations.

        Args:
            asset_id: Filter by asset ID

        Returns:
            List of location metadata
        """
        locations = []

        if asset_id:
            asset_dirs = [self.locations_dir / f"asset_id={asset_id}"]
        else:
            asset_dirs = self.locations_dir.glob("asset_id=*")

        for asset_dir in asset_dirs:
            if not asset_dir.is_dir():
                continue

            asset_id_val = asset_dir.name.split("=")[1]
            risers_dir = asset_dir / "risers"

            if not risers_dir.exists():
                continue

            for riser_dir in risers_dir.glob("riser_id=*"):
                riser_id = riser_dir.name.split("=")[1]

                for version_dir in riser_dir.glob("location_version=*"):
                    version = version_dir.name.split("=")[1]

                    manifest_file = version_dir / "manifest" / "location_manifest.json"
                    if manifest_file.exists():
                        with open(manifest_file) as f:
                            manifest = json.load(f)
                            locations.append(
                                {
                                    "asset_id": asset_id_val,
                                    "riser_id": riser_id,
                                    "version": version,
                                    "created_at": manifest.get("created_at"),
                                    "path": str(version_dir),
                                }
                            )

        return locations
