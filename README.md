# Wave Data Acquisition System

A standardized system for acquiring wave/metocean data from open datasets to support flexible pipe riser fatigue analysis.

## Features

- Multi-provider support (Copernicus Marine, ERA5, NOAA WAVEWATCH III)
- Region-specific provider selection (Brazil, Norwegian North Sea)
- Versioned dataset packages with manifests and checksums
- Location dataset management for flexible pipe installations
- **S3 storage with LocalStack support for local development**
- Reproducible data retrieval with full provenance tracking

## Installation

```bash
# Create virtual environment with uv
uv venv
source .venv/bin/activate

# Install dependencies
uv pip install -e .

# For development (includes LocalStack)
uv pip install -e ".[dev]"
```

## Quick Start

### 1. Get Credentials

See [Credentials Acquisition Guide](docs/credentials_guide.md) for detailed instructions:

- **Copernicus Marine** (Required): https://marine.copernicus.eu - Free, 5 min setup
- **AWS S3** (Optional): Use [LocalStack](docs/localstack_quickstart.md) for free local dev
- **CDS/ERA5** (Optional): https://cds.climate.copernicus.eu - Alternative data source

### 2. Local Development with LocalStack

```bash
# Start LocalStack
docker-compose up -d

# Configure environment
cp .env.example .env
# Edit .env: Set USE_LOCALSTACK=true

# Verify setup
wave-data config

# Test S3 storage
python examples/test_s3_storage.py
```

See [docs/localstack_quickstart.md](docs/localstack_quickstart.md) for detailed setup.

### 3. Production Use

```bash
# Configure credentials
cp .env.example .env
# Edit .env with your credentials (see docs/credentials_guide.md)

# Register a new asset location
wave-data location register \
  --asset-id FPSO-BR-001 \
  --riser-id RISER-A \
  --lat -23.5 \
  --lon -42.3 \
  --installation-date 2020-01-15

# Fetch wave data and upload to S3
wave-data fetch \
  --asset-id FPSO-BR-001 \
  --riser-id RISER-A \
  --region brazil \
  --start-date 2020-01-15 \
  --end-date 2024-12-31 \
  --upload-to-s3

# List available datasets
wave-data datasets list --asset-id FPSO-BR-001
```

## Architecture

See [docs/spec.md](docs/spec.md) for detailed specification.

## License

Proprietary
