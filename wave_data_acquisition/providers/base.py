"""Base provider interface for wave data sources."""

from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any

import structlog

from wave_data_acquisition.models import (
    ExtractionMethod,
    Provider,
    SpatialCoverage,
    WaveVariables,
)

logger = structlog.get_logger()


class WaveDataProvider(ABC):
    """Abstract base class for wave data providers."""

    def __init__(self, provider: Provider) -> None:
        """Initialize provider."""
        self.provider = provider
        self.logger = logger.bind(provider=provider.value)

    @abstractmethod
    def authenticate(self) -> bool:
        """Authenticate with the provider."""
        pass

    @abstractmethod
    def get_wave_variables(self, product_id: str) -> WaveVariables:
        """Get wave variable definitions for a product."""
        pass

    @abstractmethod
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
        Extract wave data for a point location.

        Returns metadata about the extraction including:
        - actual_coverage: temporal coverage achieved
        - grid_resolution: spatial resolution of source grid
        - records_retrieved: number of timesteps
        """
        pass

    @abstractmethod
    def validate_credentials(self) -> bool:
        """Validate that credentials are properly configured."""
        pass

    def get_spatial_coverage(
        self,
        lat: float,
        lon: float,
        extraction_method: ExtractionMethod,
        grid_resolution: str | None = None,
    ) -> SpatialCoverage:
        """Create spatial coverage metadata."""
        return SpatialCoverage(
            lat=lat,
            lon=lon,
            extraction_method=extraction_method,
            grid_resolution=grid_resolution,
        )
