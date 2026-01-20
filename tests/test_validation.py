"""Tests for identifier validation and path safety."""

import pytest
from datetime import datetime
from pathlib import Path

from wave_data_acquisition.models import (
    AssetLocation,
    LocationType,
    WaveDataRequest,
    RegionPolicy,
)
from wave_data_acquisition.utils import (
    validate_identifier,
    build_safe_partition_path,
)


class TestIdentifierValidation:
    """Test identifier validation logic."""

    def test_valid_asset_ids(self):
        """Valid asset IDs should be accepted."""
        valid_ids = [
            "FPSO-BR-MERO-001",
            "RISER-PROD-01",
            "PLATFORM-NO-001",
            "SUBSEA_TEMPLATE_A",
            "WHP1234",
            "ABC",  # Minimum length
            "A" * 64,  # Maximum length (all A's for simplicity)
        ]
        for asset_id in valid_ids:
            # Should not raise
            validate_identifier(asset_id, "asset_id")
            
            # Should work in AssetLocation model
            loc = AssetLocation(
                asset_id=asset_id,
                riser_id="RISER-A",
                location_type=LocationType.STATIC_POINT,
                lat=-23.5,
                lon=-42.3,
                location_valid_from=datetime(2020, 1, 1),
                source="test",
                location_version="v20250101-001",
            )
            assert loc.asset_id == asset_id

    def test_invalid_asset_ids_with_spaces(self):
        """Asset IDs with spaces should be rejected."""
        with pytest.raises(ValueError, match="must start/end with alphanumeric"):
            validate_identifier("FPSO BR 001", "asset_id")

    def test_invalid_asset_ids_with_slashes(self):
        """Asset IDs with slashes should be rejected."""
        with pytest.raises(ValueError, match="must start/end with alphanumeric"):
            validate_identifier("RISER/PROD/01", "asset_id")

    def test_invalid_asset_ids_path_traversal(self):
        """Path traversal attempts should be rejected."""
        with pytest.raises(ValueError, match="(must start/end with alphanumeric|must be 3-64 characters)"):
            validate_identifier("../etc/passwd", "asset_id")
        
        with pytest.raises(ValueError, match="must be 3-64 characters"):
            validate_identifier("..", "asset_id")

    def test_invalid_asset_ids_consecutive_special(self):
        """Consecutive special characters should be rejected."""
        invalid_cases = [
            "FPSO--BR",
            "RISER__PROD",
            "PLATFORM-_NO",
            "ASSET_-001",
        ]
        for invalid_id in invalid_cases:
            with pytest.raises(ValueError, match="consecutive special characters"):
                validate_identifier(invalid_id, "asset_id")

    def test_invalid_asset_ids_starts_with_special(self):
        """IDs starting with special characters should be rejected."""
        invalid_cases = ["-RISER-001", "_ASSET_001"]
        for invalid_id in invalid_cases:
            with pytest.raises(ValueError, match="must start/end with alphanumeric"):
                validate_identifier(invalid_id, "asset_id")

    def test_invalid_asset_ids_too_short(self):
        """IDs shorter than 3 characters should be rejected."""
        with pytest.raises(ValueError, match="must be 3-64 characters"):
            validate_identifier("R1", "asset_id")

    def test_invalid_asset_ids_too_long(self):
        """IDs longer than 64 characters should be rejected."""
        long_id = "A" * 65
        with pytest.raises(ValueError, match="must be 3-64 characters"):
            validate_identifier(long_id, "asset_id")

    def test_invalid_asset_ids_reserved_names(self):
        """Windows reserved names should be rejected."""
        reserved = ["CON", "PRN", "AUX", "NUL", "COM1", "LPT1"]
        for reserved_name in reserved:
            with pytest.raises(ValueError, match="reserved name"):
                validate_identifier(reserved_name, "asset_id")

    def test_invalid_asset_ids_control_chars(self):
        """Control characters should be rejected."""
        with pytest.raises(ValueError, match="must start/end with alphanumeric"):
            validate_identifier("FPSO\nBR", "asset_id")
        
        with pytest.raises(ValueError, match="must start/end with alphanumeric"):
            validate_identifier("FPSO\rBR", "asset_id")

    def test_valid_in_wave_data_request(self):
        """Valid identifiers should work in WaveDataRequest."""
        request = WaveDataRequest(
            asset_id="FPSO-BR-001",
            riser_id="RISER-PROD-01",
            installation_date=datetime(2020, 1, 1),
            location_ref="latest",
            region_policy=RegionPolicy.BRAZIL_DEFAULT,
        )
        assert request.asset_id == "FPSO-BR-001"
        assert request.riser_id == "RISER-PROD-01"

    def test_invalid_in_wave_data_request(self):
        """Invalid identifiers should be rejected in WaveDataRequest."""
        with pytest.raises(ValueError):
            WaveDataRequest(
                asset_id="FPSO/BR/001",  # Contains slashes
                riser_id="RISER-A",
                installation_date=datetime(2020, 1, 1),
                location_ref="latest",
                region_policy=RegionPolicy.BRAZIL_DEFAULT,
            )


class TestSafePathConstruction:
    """Test safe path construction utilities."""

    def test_build_safe_partition_path_basic(self, tmp_path):
        """Basic partition path construction should work."""
        result = build_safe_partition_path(
            tmp_path,
            {"source": "metocean", "provider": "copernicus_global"},
        )
        expected = tmp_path / "source=metocean" / "provider=copernicus_global"
        assert result == expected

    def test_build_safe_partition_path_complex(self, tmp_path):
        """Complex partition path with multiple levels should work."""
        result = build_safe_partition_path(
            tmp_path,
            {
                "source": "metocean",
                "provider": "copernicus_global",
                "asset_id": "FPSO-BR-001",
                "riser_id": "RISER-A",
            },
        )
        expected = (
            tmp_path
            / "source=metocean"
            / "provider=copernicus_global"
            / "asset_id=FPSO-BR-001"
            / "riser_id=RISER-A"
        )
        assert result == expected

    def test_build_safe_partition_path_rejects_slashes(self, tmp_path):
        """Partition values with slashes should be rejected."""
        with pytest.raises(ValueError, match="path separator"):
            build_safe_partition_path(
                tmp_path,
                {"asset_id": "FPSO/BR/001"},
            )

    def test_build_safe_partition_path_rejects_backslashes(self, tmp_path):
        """Partition values with backslashes should be rejected."""
        with pytest.raises(ValueError, match="path separator"):
            build_safe_partition_path(
                tmp_path,
                {"asset_id": "FPSO\\BR\\001"},
            )

    def test_build_safe_partition_path_rejects_parent_ref(self, tmp_path):
        """Partition values with .. should be rejected."""
        with pytest.raises(ValueError, match="(parent directory reference|escapes base|path separator)"):
            build_safe_partition_path(
                tmp_path,
                {"asset_id": "../etc/passwd"},
            )

    def test_build_safe_partition_path_rejects_control_chars(self, tmp_path):
        """Partition values with control characters should be rejected."""
        with pytest.raises(ValueError, match="control characters"):
            build_safe_partition_path(
                tmp_path,
                {"asset_id": "FPSO\nBR"},
            )

    def test_build_safe_partition_path_rejects_empty_value(self, tmp_path):
        """Empty partition values should be rejected."""
        with pytest.raises(ValueError, match="non-empty string"):
            build_safe_partition_path(
                tmp_path,
                {"asset_id": ""},
            )

    def test_build_safe_partition_path_prevents_traversal(self, tmp_path):
        """Path traversal should be prevented."""
        # Even with valid-looking names, ensure we stay in base_dir
        result = build_safe_partition_path(
            tmp_path,
            {"asset_id": "FPSO-BR-001"},
        )
        # Result should be relative to tmp_path
        assert result.is_relative_to(tmp_path)

    def test_build_safe_partition_path_no_validation(self, tmp_path):
        """Can skip validation if needed."""
        # This might contain "unsafe" chars but validation is off
        result = build_safe_partition_path(
            tmp_path,
            {"test": "value-with-dashes"},
            validate=False,
        )
        assert result == tmp_path / "test=value-with-dashes"


class TestPathSafetyIntegration:
    """Integration tests for path safety in real scenarios."""

    def test_safe_location_registration(self, tmp_path):
        """Location registration should use safe paths."""
        from wave_data_acquisition.location import LocationManager

        manager = LocationManager(tmp_path)
        
        location = AssetLocation(
            asset_id="FPSO-BR-MERO-001",
            riser_id="RISER-PROD-01",
            location_type=LocationType.STATIC_POINT,
            lat=-24.5,
            lon=-42.3,
            location_valid_from=datetime(2020, 1, 1),
            source="test",
            location_version="v20250101-001",
        )
        
        result_path = manager.register_location(location)
        
        # Check path structure
        assert "asset_id=FPSO-BR-MERO-001" in str(result_path)
        assert "riser_id=RISER-PROD-01" in str(result_path)
        assert result_path.exists()

    def test_unsafe_location_registration_fails(self, tmp_path):
        """Unsafe identifiers should fail during location registration."""
        with pytest.raises(ValueError):
            AssetLocation(
                asset_id="FPSO/BR/001",  # Contains slashes
                riser_id="RISER-A",
                location_type=LocationType.STATIC_POINT,
                lat=-24.5,
                lon=-42.3,
                location_valid_from=datetime(2020, 1, 1),
                source="test",
                location_version="v20250101-001",
            )

    def test_output_directory_generation_safe(self, tmp_path):
        """Output directory generation should use safe paths."""
        from wave_data_acquisition.retriever import WaveDataRetriever
        
        retriever = WaveDataRetriever(data_dir=tmp_path)
        
        request = WaveDataRequest(
            asset_id="FPSO-BR-001",
            riser_id="RISER-A",
            installation_date=datetime(2020, 1, 1),
            location_ref="latest",
            region_policy=RegionPolicy.BRAZIL_DEFAULT,
        )
        
        output_dir = retriever._get_output_directory(
            request,
            "copernicus_global",
            datetime(2020, 1, 1),
            datetime(2020, 12, 31),
        )
        
        # Check structure
        assert "source=metocean" in str(output_dir)
        assert "provider=copernicus_global" in str(output_dir)
        assert "asset_id=FPSO-BR-001" in str(output_dir)
        assert "riser_id=RISER-A" in str(output_dir)


class TestS3KeyValidation:
    """Test S3 key validation."""

    def test_valid_s3_keys(self):
        """Valid S3 keys should pass validation."""
        from wave_data_acquisition.storage import S3StorageManager
        
        storage = S3StorageManager(use_localstack=True)
        
        valid_keys = [
            "raw/source=metocean/provider=copernicus_global/asset_id=FPSO-BR-001/file.nc",
            "data/test-file_123.txt",
            "folder/subfolder/file.parquet",
        ]
        
        for key in valid_keys:
            # Should not raise
            storage._validate_s3_key(key)

    def test_invalid_s3_keys_too_long(self):
        """S3 keys exceeding 1024 bytes should be rejected."""
        from wave_data_acquisition.storage import S3StorageManager
        
        storage = S3StorageManager(use_localstack=True)
        
        long_key = "a" * 1025
        with pytest.raises(ValueError, match="exceeds 1024 bytes"):
            storage._validate_s3_key(long_key)

    def test_invalid_s3_keys_consecutive_slashes(self):
        """S3 keys with consecutive slashes should be rejected."""
        from wave_data_acquisition.storage import S3StorageManager
        
        storage = S3StorageManager(use_localstack=True)
        
        with pytest.raises(ValueError, match="consecutive slashes"):
            storage._validate_s3_key("folder//subfolder/file.txt")

    def test_invalid_s3_keys_leading_slash(self):
        """S3 keys with leading slashes should be rejected."""
        from wave_data_acquisition.storage import S3StorageManager
        
        storage = S3StorageManager(use_localstack=True)
        
        with pytest.raises(ValueError, match="leading/trailing slash"):
            storage._validate_s3_key("/folder/file.txt")

    def test_invalid_s3_keys_trailing_slash(self):
        """S3 keys with trailing slashes should be rejected."""
        from wave_data_acquisition.storage import S3StorageManager
        
        storage = S3StorageManager(use_localstack=True)
        
        with pytest.raises(ValueError, match="leading/trailing slash"):
            storage._validate_s3_key("folder/file.txt/")
