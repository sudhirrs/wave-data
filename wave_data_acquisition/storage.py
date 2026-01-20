"""S3 storage module with LocalStack support for development."""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

import boto3
import structlog
from botocore.exceptions import ClientError

from wave_data_acquisition.config import settings
from wave_data_acquisition.models import DatasetManifest

logger = structlog.get_logger()


class S3StorageManager:
    """Manages S3 storage with LocalStack support for development."""

    def __init__(
        self,
        bucket: Optional[str] = None,
        use_localstack: Optional[bool] = None,
    ) -> None:
        """
        Initialize S3 storage manager.

        Args:
            bucket: S3 bucket name (defaults to settings)
            use_localstack: Use LocalStack for local dev (defaults to settings)
        """
        self.bucket = bucket or settings.s3_bucket
        self.use_localstack = (
            use_localstack if use_localstack is not None else settings.use_localstack
        )
        self.logger = logger.bind(
            component="s3_storage",
            bucket=self.bucket,
            localstack=self.use_localstack,
        )

        # Initialize S3 client
        self.s3_client = self._create_s3_client()

        # Ensure bucket exists
        if self.use_localstack:
            self._ensure_bucket_exists()

    def _create_s3_client(self) -> boto3.client:
        """Create S3 client with LocalStack support."""
        client_kwargs = {
            "service_name": "s3",
            "region_name": settings.aws_region,
        }

        if self.use_localstack:
            # LocalStack configuration
            endpoint_url = settings.localstack_s3_endpoint or settings.localstack_endpoint
            client_kwargs.update(
                {
                    "endpoint_url": endpoint_url,
                    "aws_access_key_id": "test",
                    "aws_secret_access_key": "test",
                    "verify": False,
                }
            )
            self.logger.info("Using LocalStack", endpoint=endpoint_url)
        else:
            # Production AWS configuration
            if settings.aws_access_key_id and settings.aws_secret_access_key:
                client_kwargs.update(
                    {
                        "aws_access_key_id": settings.aws_access_key_id,
                        "aws_secret_access_key": settings.aws_secret_access_key,
                    }
                )
            self.logger.info("Using AWS S3", region=settings.aws_region)

        return boto3.client(**client_kwargs)

    def _ensure_bucket_exists(self) -> None:
        """Ensure S3 bucket exists (for LocalStack)."""
        try:
            self.s3_client.head_bucket(Bucket=self.bucket)
            self.logger.debug("Bucket exists", bucket=self.bucket)
        except ClientError:
            # Bucket doesn't exist, create it
            try:
                self.s3_client.create_bucket(Bucket=self.bucket)
                self.logger.info("Created bucket", bucket=self.bucket)
            except ClientError as e:
                self.logger.error("Failed to create bucket", error=str(e))
                raise

    def _validate_s3_key(self, key: str) -> None:
        """
        Validate S3 object key.

        S3 Safe Character Set:
        - Alphanumerics: a-z, A-Z, 0-9
        - Special chars: ! - _ . * ' ( ) /
        - Avoid: & $ @ = ; : + , ? (can cause issues)

        Args:
            key: S3 object key to validate

        Raises:
            ValueError: If key is invalid
        """
        # Check total length (S3 limit: 1024 bytes UTF-8)
        if len(key.encode("utf-8")) > 1024:
            raise ValueError(f"S3 key exceeds 1024 bytes: {key}")

        # Check for consecutive slashes
        if "//" in key:
            raise ValueError(f"S3 key contains consecutive slashes: {key}")

        # Check for leading/trailing slashes
        if key.startswith("/") or key.endswith("/"):
            raise ValueError(f"S3 key has leading/trailing slash: {key}")

        # Note: We allow = for partition-style paths like asset_id=FPSO-BR-001
        # This is standard Hive partitioning and widely supported

    def upload_dataset(
        self,
        local_dir: Path,
        manifest: DatasetManifest,
    ) -> dict[str, str]:
        """
        Upload a complete dataset package to S3.

        Args:
            local_dir: Local directory containing dataset files
            manifest: Dataset manifest

        Returns:
            Dictionary mapping local paths to S3 keys
        """
        self.logger.info(
            "Uploading dataset",
            dataset_id=manifest.dataset_id,
            local_dir=str(local_dir),
        )

        # Build S3 prefix
        s3_prefix = self._build_s3_prefix(manifest)

        uploaded_files = {}

        # Upload all files in the dataset
        for root, dirs, files in local_dir.walk():
            for file in files:
                local_path = root / file
                relative_path = local_path.relative_to(local_dir)
                s3_key = f"{s3_prefix}/{relative_path}"

                # Validate S3 key before upload
                self._validate_s3_key(s3_key)

                try:
                    self.s3_client.upload_file(
                        str(local_path),
                        self.bucket,
                        s3_key,
                        ExtraArgs={"Metadata": self._get_metadata(manifest)},
                    )
                    uploaded_files[str(relative_path)] = s3_key
                    self.logger.debug("Uploaded file", file=str(relative_path), s3_key=s3_key)
                except ClientError as e:
                    self.logger.error(
                        "Upload failed",
                        file=str(relative_path),
                        error=str(e),
                    )
                    raise

        self.logger.info(
            "Dataset uploaded",
            dataset_id=manifest.dataset_id,
            files_count=len(uploaded_files),
            s3_prefix=s3_prefix,
        )

        return uploaded_files

    def download_dataset(
        self,
        s3_prefix: str,
        local_dir: Path,
    ) -> list[Path]:
        """
        Download a dataset package from S3.

        Args:
            s3_prefix: S3 prefix for the dataset
            local_dir: Local directory to download to

        Returns:
            List of downloaded file paths
        """
        self.logger.info(
            "Downloading dataset",
            s3_prefix=s3_prefix,
            local_dir=str(local_dir),
        )

        local_dir.mkdir(parents=True, exist_ok=True)
        downloaded_files = []

        # List all objects with prefix
        try:
            paginator = self.s3_client.get_paginator("list_objects_v2")
            pages = paginator.paginate(Bucket=self.bucket, Prefix=s3_prefix)

            for page in pages:
                if "Contents" not in page:
                    continue

                for obj in page["Contents"]:
                    s3_key = obj["Key"]
                    relative_path = s3_key[len(s3_prefix) :].lstrip("/")
                    local_path = local_dir / relative_path

                    # Create parent directories
                    local_path.parent.mkdir(parents=True, exist_ok=True)

                    # Download file
                    self.s3_client.download_file(
                        self.bucket,
                        s3_key,
                        str(local_path),
                    )
                    downloaded_files.append(local_path)
                    self.logger.debug("Downloaded file", s3_key=s3_key, local_path=str(local_path))

        except ClientError as e:
            self.logger.error("Download failed", error=str(e))
            raise

        self.logger.info(
            "Dataset downloaded",
            files_count=len(downloaded_files),
        )

        return downloaded_files

    def list_datasets(
        self,
        asset_id: Optional[str] = None,
        riser_id: Optional[str] = None,
        provider: Optional[str] = None,
    ) -> list[dict]:
        """
        List datasets in S3.

        Args:
            asset_id: Filter by asset ID
            riser_id: Filter by riser ID
            provider: Filter by provider

        Returns:
            List of dataset metadata
        """
        prefix = "raw/source=metocean/"
        if provider:
            prefix += f"provider={provider}/"
        if asset_id:
            prefix += f"asset_id={asset_id}/"
        if riser_id:
            prefix += f"riser_id={riser_id}/"

        datasets = []

        try:
            paginator = self.s3_client.get_paginator("list_objects_v2")
            pages = paginator.paginate(
                Bucket=self.bucket,
                Prefix=prefix,
                Delimiter="/",
            )

            for page in pages:
                if "Contents" not in page:
                    continue

                for obj in page["Contents"]:
                    if obj["Key"].endswith("dataset_manifest.json"):
                        # Download and parse manifest
                        manifest_key = obj["Key"]
                        response = self.s3_client.get_object(
                            Bucket=self.bucket,
                            Key=manifest_key,
                        )
                        manifest_data = json.loads(response["Body"].read())
                        datasets.append(
                            {
                                "dataset_id": manifest_data.get("dataset_id"),
                                "asset_id": manifest_data.get("asset_id"),
                                "riser_id": manifest_data.get("riser_id"),
                                "provider": manifest_data.get("provider"),
                                "s3_key": manifest_key,
                            }
                        )

        except ClientError as e:
            self.logger.error("Failed to list datasets", error=str(e))
            raise

        return datasets

    def _build_s3_prefix(self, manifest: DatasetManifest) -> str:
        """Build S3 prefix from manifest."""
        start_date = manifest.temporal_coverage.start_time.strftime("%Y-%m-%d")
        end_date = manifest.temporal_coverage.end_time.strftime("%Y-%m-%d")

        return (
            f"raw/source=metocean/"
            f"provider={manifest.provider.value}/"
            f"dataset_id={manifest.product_id}/"
            f"asset_id={manifest.asset_id}/"
            f"riser_id={manifest.riser_id}/"
            f"coverage_start={start_date}/"
            f"coverage_end={end_date}"
        )

    def _get_metadata(self, manifest: DatasetManifest) -> dict[str, str]:
        """Get S3 object metadata from manifest."""
        return {
            "dataset_id": manifest.dataset_id,
            "asset_id": manifest.asset_id,
            "riser_id": manifest.riser_id,
            "provider": manifest.provider.value,
            "retrieval_timestamp": manifest.retrieval_timestamp.isoformat(),
        }

    def get_s3_url(self, manifest: DatasetManifest) -> str:
        """Get S3 URL for a dataset."""
        prefix = self._build_s3_prefix(manifest)
        if self.use_localstack:
            endpoint = settings.localstack_s3_endpoint or settings.localstack_endpoint
            return f"{endpoint}/{self.bucket}/{prefix}"
        return f"s3://{self.bucket}/{prefix}"
