"""Provider factory for creating appropriate wave data providers."""

from wave_data_acquisition.models import Provider, RegionPolicy
from wave_data_acquisition.providers.base import WaveDataProvider
from wave_data_acquisition.providers.copernicus import CopernicusProvider
from wave_data_acquisition.providers.era5 import ERA5Provider


def get_provider(
    region_policy: RegionPolicy,
    provider_override: Provider | None = None,
) -> WaveDataProvider:
    """
    Get appropriate provider based on region policy.

    Args:
        region_policy: Region-specific policy
        provider_override: Optional provider override

    Returns:
        Configured wave data provider
    """
    if provider_override:
        return _create_provider(provider_override)

    # Apply region-specific defaults from spec
    if region_policy == RegionPolicy.BRAZIL_DEFAULT:
        return CopernicusProvider(product_type="global")
    elif region_policy == RegionPolicy.NORTHSEA_DEFAULT:
        # Prefer NWS shelf product for North Sea
        return CopernicusProvider(product_type="nws")
    else:
        raise ValueError(f"Unknown region policy: {region_policy}")


def _create_provider(provider: Provider) -> WaveDataProvider:
    """Create provider instance from enum."""
    if provider == Provider.COPERNICUS_GLOBAL:
        return CopernicusProvider(product_type="global")
    elif provider == Provider.COPERNICUS_NWS:
        return CopernicusProvider(product_type="nws")
    elif provider == Provider.ERA5:
        return ERA5Provider()
    else:
        raise ValueError(f"Unsupported provider: {provider}")
