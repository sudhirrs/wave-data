"""Test S3 storage functionality."""

import pytest
from pathlib import Path
from datetime import datetime

from wave_data_acquisition.storage import S3StorageManager
from wave_data_acquisition.models import (
    DatasetManifest,
    Provider,
    TemporalCoverage,
    SpatialCoverage,
    WaveVariables,
    ExtractionMethod,
)


@pytest.fixture
def s3_storage():
    """Fixture for S3 storage with LocalStack."""
    storage = S3StorageManager(use_localstack=True)
    yield storage


@pytest.fixture
def sample_manifest():
    """Create a sample dataset manifest."""
    return DatasetManifest(
        asset_id="TEST-ASSET",
        riser_id="TEST-RISER",
        provider=Provider.COPERNICUS_GLOBAL,
        product_id="test-product",
        product_version="1.0",
        dataset_id="test-dataset-123",
        temporal_coverage=TemporalCoverage(
            start_time=datetime(2020, 1, 1),
            end_time=datetime(2020, 1, 31),
            timezone="UTC",
            temporal_resolution="1H",
            total_records=744,
            completeness_pct=100.0,
        ),
        spatial_coverage=SpatialCoverage(
            lat=-23.5,
            lon=-42.3,
            extraction_method=ExtractionMethod.NEAREST,
            grid_resolution="0.2deg",
        ),
        variables=WaveVariables(
            hs="VHM0",
            direction="VMDR",
            period="VTM10",
            period_type="mean",
        ),
        request_parameters={},
        retrieval_tool_version="0.1.0",
        retrieval_timestamp=datetime.now(),
        location_version_used="v1",
        files=[],
        attribution={"provider": "test"},
    )


def test_s3_storage_initialization(s3_storage):
    """Test S3 storage manager initialization."""
    assert s3_storage.use_localstack is True
    assert s3_storage.bucket == "wave-data-acquisition"
    assert s3_storage.s3_client is not None


def test_bucket_exists(s3_storage):
    """Test that bucket is created automatically."""
    try:
        s3_storage.s3_client.head_bucket(Bucket=s3_storage.bucket)
    except Exception as e:
        pytest.fail(f"Bucket does not exist: {e}")


def test_upload_download_file(s3_storage, tmp_path):
    """Test basic file upload and download."""
    # Create test file
    test_file = tmp_path / "test.txt"
    test_content = "test data"
    test_file.write_text(test_content)

    # Upload
    s3_key = "test/test-file.txt"
    s3_storage.s3_client.upload_file(
        str(test_file), s3_storage.bucket, s3_key
    )

    # Download
    downloaded = tmp_path / "downloaded.txt"
    s3_storage.s3_client.download_file(
        s3_storage.bucket, s3_key, str(downloaded)
    )

    # Verify
    assert downloaded.read_text() == test_content

    # Cleanup
    s3_storage.s3_client.delete_object(Bucket=s3_storage.bucket, Key=s3_key)


def test_s3_url_generation(s3_storage, sample_manifest):
    """Test S3 URL generation."""
    url = s3_storage.get_s3_url(sample_manifest)
    assert "wave-data-acquisition" in url
    assert "TEST-ASSET" in url
    assert "TEST-RISER" in url


def test_build_s3_prefix(s3_storage, sample_manifest):
    """Test S3 prefix building."""
    prefix = s3_storage._build_s3_prefix(sample_manifest)
    assert prefix.startswith("raw/source=metocean/")
    assert "provider=copernicus_global" in prefix
    assert "asset_id=TEST-ASSET" in prefix
    assert "riser_id=TEST-RISER" in prefix
