"""Configuration management for wave data acquisition."""

from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # AWS Configuration
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    aws_region: str = Field(default="us-east-1")
    s3_bucket: str = Field(default="wave-data-acquisition")
    
    # LocalStack Configuration (for local development)
    use_localstack: bool = Field(default=False)
    localstack_endpoint: str = Field(default="http://localhost:4566")
    localstack_s3_endpoint: Optional[str] = None  # Falls back to localstack_endpoint

    # Copernicus Marine Configuration
    copernicus_username: Optional[str] = None
    copernicus_password: Optional[str] = None

    # CDS (ERA5) Configuration
    cds_api_key: Optional[str] = None
    cds_url: str = Field(default="https://cds.climate.copernicus.eu/api/v2")

    # Application Settings
    data_dir: Path = Field(default=Path("data"))
    cache_dir: Path = Field(default=Path(".cache"))
    log_level: str = Field(default="INFO")

    # Provider Product IDs
    copernicus_global_product: str = Field(
        default="cmems_mod_glo_wav_my_0.2deg_PT3H-i"
    )
    copernicus_nws_product: str = Field(
        default="cmems_mod_nws_wav_rean_my_hourly"
    )

    # Processing defaults
    default_temporal_resolution: str = Field(default="1H")
    max_missing_fraction: float = Field(default=0.01, ge=0, le=1)
    default_extraction_method: str = Field(default="nearest")

    def __init__(self, **kwargs: dict) -> None:
        """Initialize settings."""
        super().__init__(**kwargs)
        # Ensure directories exist
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)


# Global settings instance
settings = Settings()
