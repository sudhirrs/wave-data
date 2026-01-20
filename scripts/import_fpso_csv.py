#!/usr/bin/env python3
"""
Bulk import FPSO locations from CSV file.

Reads the consolidated FPSO table and registers all locations in the system.
"""

import csv
from datetime import datetime
from pathlib import Path

import click

from wave_data_acquisition.location import LocationManager
from wave_data_acquisition.models import AssetLocation, LocationType
from wave_data_acquisition.config import settings


def import_fpso_csv(csv_path: Path, dry_run: bool = False):
    """
    Import FPSO locations from CSV file.
    
    Expected CSV format:
    Country,FPSO_Name,Field,Basin,Latitude,Longitude,Start_Year,Operator,Notes
    """
    
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")
    
    location_manager = LocationManager(settings.data_dir)
    
    registered = []
    skipped = []
    errors = []
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        
        for i, row in enumerate(reader, start=2):  # Start at 2 (header is row 1)
            try:
                # Parse row data
                country = row['Country'].strip()
                fpso_name = row['FPSO_Name'].strip()
                field = row['Field'].strip()
                basin = row['Basin'].strip()
                lat = float(row['Latitude'])
                lon = float(row['Longitude'])
                start_year = int(row['Start_Year'])
                operator = row['Operator'].strip()
                notes = row.get('Notes', '').strip()
                
                # Generate asset_id
                country_code = 'BR' if country == 'Brazil' else 'NO'
                # Use first 4 letters of field name, uppercase
                field_abbr = field[:4].upper().replace(' ', '')
                # Use last word of FPSO name or sequence number
                fpso_abbr = fpso_name.split()[-1][:3].upper()
                asset_id = f"FPSO-{country_code}-{field_abbr}-{fpso_abbr}"
                
                # Create location
                location = AssetLocation(
                    asset_id=asset_id,
                    riser_id="RISER-PROD-01",  # Default, can be updated later
                    location_type=LocationType.STATIC_POINT,
                    lat=lat,
                    lon=lon,
                    location_valid_from=datetime(start_year, 1, 1),
                    location_valid_to=None,
                    uncertainty_radius_m=50.0,
                    source=f"Consolidated FPSO Table - {basin}",
                    location_version=f"v{datetime.now().strftime('%Y%m%d')}-001",
                    approval_by="CSV Import",
                    approval_date=datetime.now(),
                )
                
                if dry_run:
                    print(f"   [DRY RUN] Would register: {asset_id:30s} {fpso_name:30s} ({lat:.4f}, {lon:.4f})")
                    registered.append(asset_id)
                else:
                    try:
                        path = location_manager.register_location(location)
                        print(f"   ✓ {asset_id:30s} {fpso_name:30s} ({lat:.4f}, {lon:.4f})")
                        registered.append(asset_id)
                    except Exception as e:
                        print(f"   ✗ {asset_id:30s} {fpso_name:30s} - Error: {str(e)}")
                        errors.append((asset_id, str(e)))
                        
            except KeyError as e:
                print(f"   ⚠ Row {i}: Missing column {e}")
                skipped.append(i)
            except ValueError as e:
                print(f"   ⚠ Row {i}: Invalid data - {e}")
                skipped.append(i)
            except Exception as e:
                print(f"   ✗ Row {i}: Unexpected error - {e}")
                errors.append((i, str(e)))
    
    # Summary
    print(f"\n{'=' * 70}")
    print(f"Import Summary:")
    print(f"  Registered: {len(registered)}")
    print(f"  Skipped:    {len(skipped)}")
    print(f"  Errors:     {len(errors)}")
    print(f"{'=' * 70}")
    
    if errors:
        print(f"\nErrors:")
        for item, error in errors:
            print(f"  {item}: {error}")
    
    return registered, skipped, errors


@click.command()
@click.argument('csv_file', type=click.Path(exists=True))
@click.option('--dry-run', is_flag=True, help='Preview without actually registering')
def main(csv_file: str, dry_run: bool):
    """
    Import FPSO locations from CSV file.
    
    Example:
        python import_fpso_csv.py fpso_locations.csv
        python import_fpso_csv.py fpso_locations.csv --dry-run
    """
    
    csv_path = Path(csv_file)
    
    print(f"\n{'=' * 70}")
    print(f"FPSO Location CSV Import")
    print(f"{'=' * 70}")
    print(f"  Input file: {csv_path}")
    print(f"  Mode:       {'DRY RUN' if dry_run else 'LIVE'}")
    print(f"{'=' * 70}\n")
    
    registered, skipped, errors = import_fpso_csv(csv_path, dry_run=dry_run)
    
    if dry_run:
        print(f"\n✓ Dry run completed. No changes made.")
        print(f"  Run without --dry-run to actually register locations.")
    else:
        print(f"\n✓ Import completed.")
        if registered:
            print(f"\nTo fetch wave data for all imported FPSOs:")
            print(f"  for asset in {' '.join(registered[:3])}...; do")
            print(f"    wave-data fetch --asset-id $asset --riser-id RISER-PROD-01 \\")
            print(f"      --region {{brazil|northsea}} --start-date YYYY-MM-DD \\")
            print(f"      --upload-to-s3")
            print(f"  done")


if __name__ == "__main__":
    main()
