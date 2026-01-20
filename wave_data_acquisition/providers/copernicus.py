"""Copernicus Marine Service provider implementation."""

import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

import xarray as xr

from wave_data_acquisition.config import settings
from wave_data_acquisition.models import (
    ExtractionMethod,
    Provider,
    WaveVariables,
)
from wave_data_acquisition.providers.base import WaveDataProvider


class CopernicusProvider(WaveDataProvider):
    """Provider for Copernicus Marine Service data."""

    def __init__(self, product_type: str = "global") -> None:
        """
        Initialize Copernicus provider.

        Args:
            product_type: 'global' or 'nws' (North West Shelf)
        """
        if product_type == "global":
            super().__init__(Provider.COPERNICUS_GLOBAL)
            self.product_id = settings.copernicus_global_product
        elif product_type == "nws":
            super().__init__(Provider.COPERNICUS_NWS)
            self.product_id = settings.copernicus_nws_product
        else:
            raise ValueError(f"Unknown product type: {product_type}")

        self.username = settings.copernicus_username
        self.password = settings.copernicus_password

    def authenticate(self) -> bool:
        """Authenticate with Copernicus Marine Service."""
        if not self.username or not self.password:
            self.logger.error("Copernicus credentials not configured")
            return False

        # The copernicusmarine CLI handles authentication via credentials
        # stored in configuration or environment
        return True

    def validate_credentials(self) -> bool:
        """Validate credentials are configured."""
        return bool(self.username and self.password)

    def get_wave_variables(self, product_id: str) -> WaveVariables:
        """
        Get wave variable definitions.

        Note: Variable names may differ between products.
        This provides defaults for Copernicus products.
        """
        # Common Copernicus Marine variable names
        return WaveVariables(
            hs="VHM0",  # Spectral significant wave height
            direction="VMDR",  # Mean wave direction
            period="VTM10",  # Mean wave period (T_m1,0)
            period_type="mean",
            wind_sea_hs="VHM0_WW",  # Wind sea significant wave height
            swell_hs="VHM0_SW1",  # Primary swell significant wave height
            wind_sea_direction="VMDR_WW",
            swell_direction="VMDR_SW1",
        )

    def extract_point_data(
        self,
        product_id: str,
        lat: float,
        lon: float,
        start_time: datetime,
        end_time: datetime,
        variables: list[str],
        output_path: Path,
        extraction_method: ExtractionMethod = ExtractionMethod.NEAREST,
    ) -> dict[str, Any]:
        """
        Extract wave data using Copernicus Marine Toolbox.

        Uses the copernicusmarine CLI for data extraction.
        """
        self.logger.info(
            "Extracting Copernicus data",
            product_id=product_id,
            lat=lat,
            lon=lon,
            start=start_time.isoformat(),
            end=end_time.isoformat(),
        )

        # Prepare output path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        nc_file = output_path.with_suffix(".nc")

        # Download to a temporary file first
        temp_file = nc_file.parent / "wave_data_temp.nc"
        
        # Build copernicusmarine subset command
        # Each variable needs its own --variable flag
        cmd = [
            "copernicusmarine",
            "subset",
            "--dataset-id",
            product_id,
        ]
        
        # Add each variable with its own --variable flag
        for var in variables:
            cmd.extend(["--variable", var])
        
        # Add spatial and temporal bounds
        cmd.extend([
            "--minimum-longitude",
            str(lon - 0.1),
            "--maximum-longitude",
            str(lon + 0.1),
            "--minimum-latitude",
            str(lat - 0.1),
            "--maximum-latitude",
            str(lat + 0.1),
            "--start-datetime",
            start_time.strftime("%Y-%m-%d"),
            "--end-datetime",
            end_time.strftime("%Y-%m-%d"),
            "--output-filename",
            str(temp_file),
        ])

        if self.username and self.password:
            cmd.extend(["--username", self.username, "--password", self.password])

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True,
            )
            self.logger.info("Extraction completed", output=str(temp_file))

            # Load and extract nearest point
            ds = xr.open_dataset(temp_file)

            # Select nearest point with method
            if extraction_method == ExtractionMethod.NEAREST:
                ds_point = ds.sel(
                    latitude=lat,
                    longitude=lon,
                    method="nearest",
                )
            else:  # bilinear
                ds_point = ds.interp(
                    latitude=lat,
                    longitude=lon,
                    method="linear",
                )

            # Get actual grid coordinates that were selected
            actual_lat = float(ds_point.latitude.values)
            actual_lon = float(ds_point.longitude.values)
            
            # Preserve spatial coordinates as 1D dimensions for CF-compliance
            # This keeps traceability and makes spatial verification easier
            ds_point = ds_point.expand_dims({'latitude': [actual_lat], 'longitude': [actual_lon]})
            
            # Add attributes for spatial verification
            ds_point.attrs['requested_latitude'] = lat
            ds_point.attrs['requested_longitude'] = lon
            ds_point.attrs['actual_latitude'] = actual_lat
            ds_point.attrs['actual_longitude'] = actual_lon
            ds_point.attrs['extraction_method'] = extraction_method.value
            
            # Compute spatial offset
            import numpy as np
            lat_diff = abs(lat - actual_lat)
            lon_diff = abs(lon - actual_lon)
            # Approximate distance in km (using simple formula, good enough for small distances)
            distance_km = np.sqrt((lat_diff * 111)**2 + (lon_diff * 111 * np.cos(np.radians(lat)))**2)
            ds_point.attrs['spatial_offset_km'] = float(distance_km)

            # Save point data to final location
            ds_point.to_netcdf(output_path)
            ds.close()

            # Clean up temporary file
            temp_file.unlink()

            # Return metadata including spatial info
            return {
                "records_retrieved": len(ds_point.time),
                "grid_resolution": "0.2deg",  # Copernicus Global resolution
                "actual_start": ds_point.time.values[0],
                "actual_end": ds_point.time.values[-1],
                "spatial_offset_km": float(distance_km),
                "actual_coordinates": {"lat": actual_lat, "lon": actual_lon},
                "requested_coordinates": {"lat": lat, "lon": lon},
            }

        except subprocess.CalledProcessError as e:
            self.logger.error(
                "Copernicus extraction failed",
                error=str(e),
                stderr=e.stderr,
            )
            raise RuntimeError(f"Copernicus extraction failed: {e.stderr}")
        except Exception as e:
            self.logger.error("Extraction error", error=str(e))
            raise
