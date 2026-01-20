#!/usr/bin/env python3
"""
Process FPSO location from the consolidated table and register in the system.

This example uses FPSO Guanabara from the Mero field (Brazil, Santos Basin).
"""

from datetime import datetime
from pathlib import Path

from wave_data_acquisition.config import settings
from wave_data_acquisition.location import LocationManager
from wave_data_acquisition.models import (
    AssetLocation,
    LocationType,
    RegionPolicy,
    WaveDataRequest,
)
from wave_data_acquisition.retriever import WaveDataRetriever


def process_fpso_guanabara():
    """
    Process FPSO Guanabara location data.
    
    Source: Consolidated FPSO Table - Brazil & Norway
    FPSO: Guanabara
    Field: Mero (Pre-salt)
    Basin: Santos Basin
    Coordinates: -24.58366°S, -42.25627°W
    Start of Operation: 2022
    Operator: Petrobras
    """
    
    print("=" * 70)
    print("FPSO Location Processing Example: FPSO Guanabara")
    print("=" * 70)
    
    # Step 1: Extract location data from table
    fpso_data = {
        "country": "Brazil",
        "fpso_name": "FPSO Guanabara",
        "field": "Mero",
        "basin": "Santos Basin",
        "latitude": -24.58366,
        "longitude": -42.25627,
        "start_of_operation": 2022,
        "operator": "Petrobras",
        "notes": "Pre-salt",
    }
    
    print(f"\n📋 FPSO Information:")
    print(f"   Name: {fpso_data['fpso_name']}")
    print(f"   Field: {fpso_data['field']}")
    print(f"   Basin: {fpso_data['basin']}")
    print(f"   Location: {fpso_data['latitude']:.5f}°, {fpso_data['longitude']:.5f}°")
    print(f"   Started: {fpso_data['start_of_operation']}")
    print(f"   Operator: {fpso_data['operator']}")
    print(f"   Type: {fpso_data['notes']}")
    
    # Step 2: Create AssetLocation model
    # Assuming installation date is January 1 of start year
    installation_date = datetime(fpso_data["start_of_operation"], 1, 1)
    
    # Generate asset_id and riser_id
    # Format: FPSO-{COUNTRY_CODE}-{FIELD}-{SEQ}
    asset_id = f"FPSO-BR-{fpso_data['field'].upper()}-001"
    
    # For demonstration, we'll create a sample riser
    # In production, you'd have actual riser identifiers
    riser_id = "RISER-PROD-01"
    
    print(f"\n🔧 Generated Identifiers:")
    print(f"   Asset ID: {asset_id}")
    print(f"   Riser ID: {riser_id}")
    
    # Step 3: Create location record
    location = AssetLocation(
        asset_id=asset_id,
        riser_id=riser_id,
        location_type=LocationType.STATIC_POINT,
        lat=fpso_data["latitude"],
        lon=fpso_data["longitude"],
        location_valid_from=installation_date,
        location_valid_to=None,  # Still active
        uncertainty_radius_m=50.0,  # Typical GPS accuracy for offshore
        source=f"Consolidated FPSO Table - {fpso_data['basin']}",
        location_version=f"v{datetime.now().strftime('%Y%m%d')}-001",
        approval_by="Data Manager",
        approval_date=datetime.now(),
    )
    
    print(f"\n📍 Location Record Created:")
    print(f"   Valid from: {location.location_valid_from}")
    print(f"   Uncertainty: ±{location.uncertainty_radius_m}m")
    print(f"   Version: {location.location_version}")
    
    # Step 4: Register location in the system
    print(f"\n💾 Registering location in system...")
    location_manager = LocationManager(settings.data_dir)
    
    try:
        location_path = location_manager.register_location(location)
        print(f"   ✓ Location registered: {location_path}")
    except Exception as e:
        print(f"   ✗ Registration failed: {str(e)}")
        return None
    
    # Step 5: Determine region policy
    # Brazil → BRAZIL_DEFAULT (Copernicus Global)
    region_policy = RegionPolicy.BRAZIL_DEFAULT
    print(f"\n🌍 Region Policy: {region_policy.value}")
    print(f"   → Will use Copernicus Global Wave Reanalysis")
    print(f"   → Optimized for Santos Basin (South Atlantic)")
    
    # Step 6: Show wave data request setup
    print(f"\n📊 Wave Data Request Configuration:")
    
    # Calculate data period (from installation to present)
    # For demo, we'll use a shorter period
    demo_end_date = datetime(2023, 12, 31)
    
    request = WaveDataRequest(
        asset_id=asset_id,
        riser_id=riser_id,
        installation_date=installation_date,
        location_ref=location.location_version,
        region_policy=region_policy,
        time_end_override=demo_end_date,
        include_partitions=True,
    )
    
    print(f"   Time range: {installation_date.date()} → {demo_end_date.date()}")
    print(f"   Duration: ~{(demo_end_date - installation_date).days} days")
    print(f"   Provider: Copernicus Marine (Global)")
    print(f"   Variables: Hs, Direction, Period + wind/swell partitions")
    
    # Step 7: Generate CLI command
    print(f"\n🖥️  CLI Command to Fetch Data:")
    print(f"\n   wave-data fetch \\")
    print(f"     --asset-id {asset_id} \\")
    print(f"     --riser-id {riser_id} \\")
    print(f"     --region brazil \\")
    print(f"     --start-date {installation_date.strftime('%Y-%m-%d')} \\")
    print(f"     --end-date {demo_end_date.strftime('%Y-%m-%d')} \\")
    print(f"     --upload-to-s3")
    
    # Step 8: Show Python API usage
    print(f"\n🐍 Python API Usage:")
    print(f"""
    from wave_data_acquisition.retriever import WaveDataRetriever
    
    retriever = WaveDataRetriever()
    manifest = retriever.fetch_wave_data(request)
    
    print(f"Dataset ID: {{manifest.dataset_id}}")
    print(f"Records: {{manifest.temporal_coverage.total_records}}")
    print(f"Completeness: {{manifest.temporal_coverage.completeness_pct:.1f}}%")
    """)
    
    # Step 9: Show expected data structure
    print(f"\n📁 Expected Data Structure:")
    print(f"""
    data/
    ├── reference/assets/
    │   └── asset_id={asset_id}/
    │       └── risers/
    │           └── riser_id={riser_id}/
    │               └── location_version={location.location_version}/
    │                   ├── location.parquet
    │                   ├── manifest/location_manifest.json
    │                   └── checksums/sha256sums.txt
    └── raw/source=metocean/
        └── provider=copernicus_global/
            └── asset_id={asset_id}/
                └── riser_id={riser_id}/
                    └── coverage_start=2022-01-01/
                        └── coverage_end=2023-12-31/
                            ├── original/wave_data.nc
                            ├── manifest/dataset_manifest.json
                            └── checksums/sha256sums.txt
    """)
    
    # Step 10: Usage notes
    print(f"\n📝 Important Notes:")
    print(f"""
    1. Pre-salt Operations:
       - Santos Basin pre-salt fields are ~300km offshore
       - Water depth: 2,000-2,200m typical
       - Wave conditions critical for riser fatigue
    
    2. Data Characteristics:
       - South Atlantic wave climate
       - Seasonal variation (austral summer/winter)
       - Swell-dominated environment
       - Consider tropical storm seasons
    
    3. Flexible Pipe Considerations:
       - Multiple risers per FPSO typical
       - Each riser needs separate wave data extraction
       - Use same FPSO location for all risers
       - Track riser-specific metadata
    
    4. Next Steps:
       - Verify Copernicus credentials configured
       - Run wave data fetch (will take ~5-15 min)
       - Review quality control metrics in manifest
       - Use data for OrcaFlex fatigue analysis
    """)
    
    print("=" * 70)
    print("Processing complete! ✓")
    print("=" * 70)
    
    return {
        "fpso_data": fpso_data,
        "location": location,
        "request": request,
        "asset_id": asset_id,
        "riser_id": riser_id,
    }


def batch_process_santos_basin_fpsos():
    """
    Example of batch processing multiple FPSOs from Santos Basin.
    """
    print("\n" + "=" * 70)
    print("Batch Processing: Santos Basin FPSOs")
    print("=" * 70)
    
    santos_fpsos = [
        {
            "name": "FPSO Guanabara",
            "field": "Mero",
            "lat": -24.58366,
            "lon": -42.25627,
            "start": 2022,
        },
        {
            "name": "FPSO Sepetiba",
            "field": "Mero",
            "lat": -24.63081,
            "lon": -42.26446,
            "start": 2023,
        },
        {
            "name": "FPSO Marechal Duque de Caxias",
            "field": "Mero",
            "lat": -24.68622,
            "lon": -42.29323,
            "start": 2024,
        },
        {
            "name": "FPSO Alexandre de Gusmão",
            "field": "Mero",
            "lat": -24.55965,
            "lon": -42.18826,
            "start": 2023,
        },
        {
            "name": "FPSO Carioca",
            "field": "Sépia",
            "lat": -25.22704,
            "lon": -42.57025,
            "start": 2023,
        },
    ]
    
    print(f"\n📊 Processing {len(santos_fpsos)} Santos Basin FPSOs:\n")
    
    location_manager = LocationManager(settings.data_dir)
    registered = []
    
    for fpso in santos_fpsos:
        asset_id = f"FPSO-BR-{fpso['field'].upper()}-{fpso['name'].split()[-1][:3].upper()}"
        
        location = AssetLocation(
            asset_id=asset_id,
            riser_id="RISER-PROD-01",
            location_type=LocationType.STATIC_POINT,
            lat=fpso["lat"],
            lon=fpso["lon"],
            location_valid_from=datetime(fpso["start"], 1, 1),
            uncertainty_radius_m=50.0,
            source="Consolidated FPSO Table - Santos Basin",
            location_version=f"v{datetime.now().strftime('%Y%m%d')}-001",
        )
        
        try:
            path = location_manager.register_location(location)
            registered.append(asset_id)
            print(f"   ✓ {fpso['name']:40s} → {asset_id}")
        except Exception as e:
            print(f"   ✗ {fpso['name']:40s} → Failed: {str(e)}")
    
    print(f"\n✓ Successfully registered {len(registered)} locations")
    print(f"\nTo fetch wave data for all FPSOs:")
    print(f"   for asset in {' '.join(registered[:2])}...; do")
    print(f"     wave-data fetch --asset-id $asset --riser-id RISER-PROD-01 \\")
    print(f"       --region brazil --start-date 2022-01-01 --upload-to-s3")
    print(f"   done")


if __name__ == "__main__":
    # Process single FPSO
    result = process_fpso_guanabara()
    
    # Optionally, batch process Santos Basin
    # Uncomment to run:
    # batch_process_santos_basin_fpsos()
