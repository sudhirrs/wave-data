#!/usr/bin/env python3
"""Example script demonstrating wave data acquisition workflow."""

from datetime import datetime

from wave_data_acquisition.config import settings
from wave_data_acquisition.location import LocationManager
from wave_data_acquisition.models import (
    AssetLocation,
    LocationType,
    RegionPolicy,
    WaveDataRequest,
)
from wave_data_acquisition.retriever import WaveDataRetriever

# Example: Brazil offshore FPSO
def example_brazil_workflow():
    """Example workflow for Brazil offshore installation."""
    print("=" * 60)
    print("Example: Brazil Offshore Wave Data Acquisition")
    print("=" * 60)

    # Step 1: Register location
    print("\n1. Registering asset location...")
    location_manager = LocationManager(settings.data_dir)

    location = AssetLocation(
        asset_id="FPSO-BR-001",
        riser_id="RISER-A",
        location_type=LocationType.STATIC_POINT,
        lat=-23.5,
        lon=-42.3,
        location_valid_from=datetime(2020, 1, 15),
        uncertainty_radius_m=100.0,
        source="engineering_drawing",
        location_version="v20231201-001",
        approval_by="John Smith",
        approval_date=datetime(2023, 12, 1),
    )

    location_path = location_manager.register_location(location)
    print(f"   ✓ Location registered: {location_path}")

    # Step 2: Create wave data request
    print("\n2. Creating wave data request...")
    request = WaveDataRequest(
        asset_id="FPSO-BR-001",
        riser_id="RISER-A",
        installation_date=datetime(2020, 1, 15),
        location_ref="v20231201-001",
        region_policy=RegionPolicy.BRAZIL_DEFAULT,
        time_end_override=datetime(2020, 2, 15),  # Short period for demo
        include_partitions=True,
    )
    print(f"   ✓ Request created for {request.asset_id}/{request.riser_id}")
    print(f"     Region: {request.region_policy.value}")
    print(f"     Period: {request.installation_date} → {request.time_end_override}")

    # Step 3: Fetch wave data (commented out - requires credentials)
    print("\n3. Fetching wave data...")
    print("   ⚠ Skipping actual data fetch (requires Copernicus credentials)")
    print("   To run: Configure credentials in .env file")
    print("   Then uncomment the following code:")
    print()
    print("   retriever = WaveDataRetriever()")
    print("   manifest = retriever.fetch_wave_data(request)")
    print("   print(f'   ✓ Dataset created: {manifest.dataset_id}')")


# Example: Norwegian North Sea installation
def example_northsea_workflow():
    """Example workflow for Norwegian North Sea installation."""
    print("\n" + "=" * 60)
    print("Example: Norwegian North Sea Wave Data Acquisition")
    print("=" * 60)

    print("\n1. Registering asset location...")
    location_manager = LocationManager(settings.data_dir)

    location = AssetLocation(
        asset_id="PLATFORM-NO-001",
        riser_id="RISER-B",
        location_type=LocationType.STATIC_POINT,
        lat=59.5,
        lon=2.5,
        location_valid_from=datetime(2018, 6, 1),
        uncertainty_radius_m=50.0,
        source="survey_data",
        location_version="v20231115-001",
        approval_by="Jane Doe",
        approval_date=datetime(2023, 11, 15),
    )

    location_path = location_manager.register_location(location)
    print(f"   ✓ Location registered: {location_path}")

    print("\n2. Region policy: NORTHSEA_DEFAULT")
    print("   → Will use Copernicus NWS shelf product (higher resolution)")

    print("\n3. To fetch data, run:")
    print("   wave-data fetch \\")
    print("     --asset-id PLATFORM-NO-001 \\")
    print("     --riser-id RISER-B \\")
    print("     --region northsea \\")
    print("     --start-date 2018-06-01 \\")
    print("     --end-date 2018-12-31")


if __name__ == "__main__":
    # Show configuration
    print("\nCurrent configuration:")
    print(f"  Data directory: {settings.data_dir}")
    print(f"  Copernicus configured: {bool(settings.copernicus_username)}")

    # Run examples
    example_brazil_workflow()
    example_northsea_workflow()

    print("\n" + "=" * 60)
    print("Next Steps:")
    print("=" * 60)
    print("1. Copy .env.example to .env and configure credentials")
    print("2. Register locations: wave-data location register --help")
    print("3. Fetch wave data: wave-data fetch --help")
    print("4. List datasets: wave-data datasets list")
    print()
