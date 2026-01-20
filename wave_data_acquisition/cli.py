"""Command-line interface for wave data acquisition."""

from datetime import datetime
from pathlib import Path
from typing import Optional

import click
import structlog

from wave_data_acquisition.config import settings
from wave_data_acquisition.location import LocationManager
from wave_data_acquisition.models import (
    AssetLocation,
    LocationType,
    RegionPolicy,
    WaveDataRequest,
)
from wave_data_acquisition.retriever import WaveDataRetriever
from wave_data_acquisition.storage import S3StorageManager

# Configure structured logging
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.dev.ConsoleRenderer(),
    ],
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
)

logger = structlog.get_logger()


@click.group()
@click.version_option(version="0.1.0")
def main() -> None:
    """Wave Data Acquisition System for Flexible Pipe Riser Fatigue Analysis."""
    pass


@main.group()
def location() -> None:
    """Manage asset and riser locations."""
    pass


@location.command("register")
@click.option("--asset-id", required=True, help="Asset identifier (e.g., FPSO-BR-001)")
@click.option("--riser-id", required=True, help="Riser identifier (e.g., RISER-A)")
@click.option("--lat", required=True, type=float, help="Latitude (WGS84)")
@click.option("--lon", required=True, type=float, help="Longitude (WGS84)")
@click.option(
    "--installation-date",
    required=True,
    type=click.DateTime(formats=["%Y-%m-%d"]),
    help="Installation date (YYYY-MM-DD)",
)
@click.option("--source", default="manual", help="Source of location data")
@click.option(
    "--uncertainty-radius",
    default=100.0,
    type=float,
    help="Location uncertainty in meters",
)
@click.option("--approved-by", help="Approver name")
def register_location(
    asset_id: str,
    riser_id: str,
    lat: float,
    lon: float,
    installation_date: datetime,
    source: str,
    uncertainty_radius: float,
    approved_by: Optional[str],
) -> None:
    """Register a new asset/riser location."""
    manager = LocationManager(settings.data_dir)

    # Generate version
    version = f"v{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"

    location_data = AssetLocation(
        asset_id=asset_id,
        riser_id=riser_id,
        location_type=LocationType.STATIC_POINT,
        lat=lat,
        lon=lon,
        location_valid_from=installation_date,
        uncertainty_radius_m=uncertainty_radius,
        source=source,
        location_version=version,
        approval_by=approved_by,
        approval_date=datetime.utcnow() if approved_by else None,
    )

    path = manager.register_location(location_data)
    click.echo(f"✓ Location registered: {path}")
    click.echo(f"  Version: {version}")


@location.command("list")
@click.option("--asset-id", help="Filter by asset ID")
def list_locations(asset_id: Optional[str]) -> None:
    """List registered locations."""
    manager = LocationManager(settings.data_dir)
    locations = manager.list_locations(asset_id=asset_id)

    if not locations:
        click.echo("No locations found.")
        return

    click.echo(f"\nFound {len(locations)} location(s):\n")
    for loc in locations:
        click.echo(
            f"  {loc['asset_id']} / {loc['riser_id']} "
            f"[{loc['version']}] - {loc['created_at']}"
        )


@main.command("fetch")
@click.option("--asset-id", required=True, help="Asset identifier")
@click.option("--riser-id", required=True, help="Riser identifier")
@click.option(
    "--region",
    required=True,
    type=click.Choice(["brazil", "northsea"], case_sensitive=False),
    help="Region policy",
)
@click.option(
    "--start-date",
    required=True,
    type=click.DateTime(formats=["%Y-%m-%d"]),
    help="Start date (YYYY-MM-DD)",
)
@click.option(
    "--end-date",
    type=click.DateTime(formats=["%Y-%m-%d"]),
    help="End date (defaults to now)",
)
@click.option(
    "--location-version",
    default="latest",
    help="Location version to use (default: latest)",
)
@click.option(
    "--extraction-method",
    type=click.Choice(["nearest", "bilinear"]),
    default="nearest",
    help="Spatial extraction method",
)
@click.option(
    "--include-partitions/--no-partitions",
    default=True,
    help="Include wind-sea/swell partitions",
)
@click.option(
    "--upload-to-s3",
    is_flag=True,
    help="Upload dataset to S3 after extraction",
)
def fetch_wave_data(
    asset_id: str,
    riser_id: str,
    region: str,
    start_date: datetime,
    end_date: Optional[datetime],
    location_version: str,
    extraction_method: str,
    include_partitions: bool,
    upload_to_s3: bool,
) -> None:
    """Fetch wave data for an asset/riser."""
    click.echo(f"\n🌊 Fetching wave data for {asset_id}/{riser_id}...")

    # Map region to policy
    region_policy = (
        RegionPolicy.BRAZIL_DEFAULT
        if region.lower() == "brazil"
        else RegionPolicy.NORTHSEA_DEFAULT
    )

    # Create request
    request = WaveDataRequest(
        asset_id=asset_id,
        riser_id=riser_id,
        installation_date=start_date,
        location_ref=location_version,
        region_policy=region_policy,
        time_end_override=end_date,
        extraction_method=extraction_method,
        include_partitions=include_partitions,
    )

    # Execute retrieval
    try:
        retriever = WaveDataRetriever()
        manifest = retriever.fetch_wave_data(request)

        click.echo(f"\n✓ Data retrieval completed!")
        click.echo(f"  Dataset ID: {manifest.dataset_id}")
        click.echo(f"  Provider: {manifest.provider.value}")
        click.echo(
            f"  Records: {manifest.temporal_coverage.total_records} "
            f"({manifest.temporal_coverage.completeness_pct:.1f}% complete)"
        )
        click.echo(f"  Files: {len(manifest.files)}")

        # Show QC summary
        if manifest.quality_control:
            qc = manifest.quality_control
            click.echo(f"\n  Quality Control:")
            click.echo(f"    Missing fraction: {qc.missing_fraction:.2%}")
            if qc.range_checks.get("hs"):
                hs_range = qc.range_checks["hs"]
                click.echo(
                    f"    Hs range: {hs_range['min']:.2f} - {hs_range['max']:.2f} m "
                    f"(mean: {hs_range['mean']:.2f} m)"
                )

        # Upload to S3 if requested
        if upload_to_s3:
            click.echo(f"\n📤 Uploading to S3...")
            try:
                storage = S3StorageManager()
                # Determine the local directory from manifest
                local_dir = (
                    settings.data_dir
                    / "raw"
                    / "source=metocean"
                    / f"provider={manifest.provider.value}"
                    / f"asset_id={manifest.asset_id}"
                    / f"riser_id={manifest.riser_id}"
                    / f"coverage_start={manifest.temporal_coverage.start_time.strftime('%Y-%m-%d')}"
                    / f"coverage_end={manifest.temporal_coverage.end_time.strftime('%Y-%m-%d')}"
                )
                uploaded_files = storage.upload_dataset(local_dir, manifest)
                s3_url = storage.get_s3_url(manifest)
                click.echo(f"  ✓ Uploaded {len(uploaded_files)} files to S3")
                click.echo(f"  S3 Location: {s3_url}")
            except Exception as e:
                click.echo(f"  ✗ S3 upload failed: {str(e)}", err=True)
                logger.warning("S3 upload failed", error=str(e))

    except Exception as e:
        click.echo(f"\n✗ Error: {str(e)}", err=True)
        logger.exception("Fetch failed", error=str(e))
        raise click.Abort()


@main.group()
def datasets() -> None:
    """Manage wave datasets."""
    pass


@datasets.command("list")
@click.option("--asset-id", help="Filter by asset ID")
@click.option("--riser-id", help="Filter by riser ID")
def list_datasets(asset_id: Optional[str], riser_id: Optional[str]) -> None:
    """List available wave datasets."""
    data_dir = settings.data_dir / "raw" / "source=metocean"

    if not data_dir.exists():
        click.echo("No datasets found.")
        return

    # Search for manifests
    pattern = "**/**/manifest/dataset_manifest.json"
    manifests = list(data_dir.glob(pattern))

    if not manifests:
        click.echo("No datasets found.")
        return

    click.echo(f"\nFound {len(manifests)} dataset(s):\n")

    for manifest_file in manifests:
        import json

        with open(manifest_file) as f:
            manifest = json.load(f)

        # Filter
        if asset_id and manifest.get("asset_id") != asset_id:
            continue
        if riser_id and manifest.get("riser_id") != riser_id:
            continue

        click.echo(f"  {manifest['dataset_id']}")
        click.echo(f"    Asset: {manifest['asset_id']} / Riser: {manifest['riser_id']}")
        click.echo(f"    Provider: {manifest['provider']}")
        temporal = manifest.get("temporal_coverage", {})
        click.echo(f"    Coverage: {temporal.get('start_time')} → {temporal.get('end_time')}")
        click.echo(f"    Path: {manifest_file.parent.parent}\n")


@main.command("config")
def show_config() -> None:
    """Show current configuration."""
    click.echo("\n⚙️  Configuration:\n")
    click.echo(f"  Data directory: {settings.data_dir}")
    click.echo(f"  Cache directory: {settings.cache_dir}")
    click.echo(f"  Log level: {settings.log_level}")
    click.echo(f"  S3 bucket: {settings.s3_bucket}")
    click.echo(f"  AWS region: {settings.aws_region}")
    
    # LocalStack status
    if settings.use_localstack:
        click.echo(f"\n  🐳 LocalStack (Development Mode):")
        click.echo(f"    Enabled: ✓")
        click.echo(f"    Endpoint: {settings.localstack_endpoint}")
    else:
        click.echo(f"\n  ☁️  AWS Production Mode: Enabled")

    # Check credentials
    click.echo("\n  Credentials:")
    click.echo(f"    Copernicus: {'✓' if settings.copernicus_username else '✗'}")
    click.echo(f"    CDS (ERA5): {'✓' if settings.cds_api_key else '✗'}")
    if settings.use_localstack:
        click.echo(f"    AWS: ✓ (LocalStack - no credentials needed)")
    else:
        click.echo(f"    AWS: {'✓' if settings.aws_access_key_id else '✗'}")


if __name__ == "__main__":
    main()
