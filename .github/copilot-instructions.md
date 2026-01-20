# Wave Data Acquisition System - AI Agent Instructions

## Project Overview
Production Python system for fetching metocean wave data from multiple providers (Copernicus Marine, ERA5) to support flexible pipe riser fatigue analysis. Implements provider abstraction with region-based selection, versioned datasets, S3 storage with LocalStack dev support, and full provenance tracking.

## Architecture & Data Flow

**Core Pattern**: Provider Strategy with Factory Selection
- `cli.py` → `retriever.py` → `factory.py` → provider (`copernicus.py`, `era5.py`) → validation → manifest generation → S3 upload
- Location registry (`location.py`) manages versioned FPSO/riser coordinates
- All data structures use **Pydantic models** (`models.py`) - never use dicts for domain objects

**Provider Selection Rules** (see [docs/provider_policy.md](../docs/provider_policy.md)):
- Brazil offshore: `COPERNICUS_GLOBAL` (default)
- Norwegian North Sea: `COPERNICUS_NWS` (high-res shelf model preferred) → fallback to `COPERNICUS_GLOBAL`
- Factory pattern in `providers/factory.py` implements this logic

## Critical Storage Structures

### S3 Partitioned Directories
```
s3://bucket/raw/source=metocean/
  provider=<copernicus|era5>/
    asset_id=<FPSO-BR-MERO-001>/
      riser_id=<RISER-PROD-01>/
        coverage_start=YYYY-MM-DD/coverage_end=YYYY-MM-DD/
          original/wave_data.nc
          manifest/dataset_manifest.json
          checksums/sha256sums.txt
```
**Critical**: Never break this partition hierarchy - downstream tooling depends on it.

### Location Registry
```
data/reference/assets/
  asset_id=<FPSO-ID>/risers/riser_id=<RISER-ID>/
    location_version=v<YYYYMMDD>-<seq>/
      manifest/location_manifest.json
```
Locations are **versioned** and **immutable** once approved. New coordinates = new version.

## Development Workflow

### LocalStack for S3 Development
**Always use LocalStack for local dev** - avoid AWS costs and credentials complexity:
```bash
# Start LocalStack (required for S3 operations)
docker-compose up -d

# Verify running
docker-compose ps
docker-compose logs -f localstack

# Stop when done
docker-compose down
```

Set `USE_LOCALSTACK=true` in `.env` - code auto-switches between LocalStack/AWS based on this flag.

### Environment Setup
```bash
# Use uv for package management (preferred)
uv venv
source .venv/bin/activate
uv pip install -e ".[dev]"

# Configure environment
cp .env.example .env
# Edit .env: set USE_LOCALSTACK=true, add copernicus credentials
```

### Running Tests
```bash
# All tests use LocalStack - no AWS credentials needed
pytest tests/

# Specific test file
pytest tests/test_storage.py -v

# With coverage
pytest --cov=wave_data_acquisition tests/
```

## Key CLI Commands

```bash
# Config validation
wave-data config

# Register location (creates versioned entry)
wave-data location register \
  --asset-id FPSO-BR-001 --riser-id RISER-A \
  --lat -23.5 --lon -42.3 --installation-date 2020-01-15

# Fetch wave data (auto-selects provider by region)
wave-data fetch \
  --asset-id FPSO-BR-001 --riser-id RISER-A \
  --region brazil --start-date 2022-01-01 --end-date 2022-03-31 \
  --upload-to-s3

# List datasets
wave-data datasets list --asset-id FPSO-BR-001
```

## Code Conventions

### Models & Validation
- **All domain objects are Pydantic models** - see `models.py` for canonical definitions
- Use `ExtractionMethod` enum (not strings) for `"nearest"` vs `"bilinear"`
- Use `Provider` enum for provider names: `Provider.COPERNICUS_GLOBAL`
- Timestamps: always UTC, use `datetime` objects, store as ISO8601 strings in manifests

### Manifest Generation
Every dataset **must** produce `dataset_manifest.json` with:
- Full provider attribution (licensing, product IDs)
- Temporal/spatial coverage
- Quality control results (completeness %, missing values, time gaps)
- SHA256 checksums

See `models.DatasetManifest` for schema. Example: [data/raw/.../manifest/dataset_manifest.json](../data/raw/source=metocean/provider=copernicus_global/asset_id=FPSO-BR-MERO-001/riser_id=RISER-PROD-01/coverage_start=2022-01-01/coverage_end=2022-03-31/manifest/dataset_manifest.json)

### Error Handling
- Use `structlog` for all logging: `logger = structlog.get_logger()`
- Bind context: `logger.bind(asset_id=asset_id, provider=provider.value)`
- Fail fast on credential errors (call `validate_credentials()` early)
- Quality control warnings go in manifest, errors raise exceptions

## Provider Implementation

When adding new providers, implement `WaveDataProvider` abstract base:
```python
class MyProvider(WaveDataProvider):
    def authenticate(self) -> bool: ...
    def get_wave_variables(self, product_id: str) -> WaveVariables: ...
    def extract_point_data(...) -> dict[str, Any]: ...
    def validate_credentials(self) -> bool: ...
```

Register in `factory.py` region policies. See [copernicus.py](../wave_data_acquisition/providers/copernicus.py) as reference.

## Common Pitfalls

1. **LocalStack not running**: Many tests fail with connection errors - always check `docker-compose ps`
2. **Missing Copernicus credentials**: Set `COPERNICUS_USERNAME` and `COPERNICUS_PASSWORD` in `.env` for real data fetches
3. **Hardcoding provider names**: Use `Provider` enum and factory selection, not strings
4. **Breaking partition paths**: S3 directory structure is part of the API contract
5. **Forgetting manifest**: Every dataset upload needs manifest + checksums

## Key Files Reference

- [docs/spec.md](../docs/spec.md) - Original specification (authoritative)
- [docs/arch.md](../docs/arch.md) - Architecture deep dive
- [docs/provider_policy.md](../docs/provider_policy.md) - Region → provider mapping rules
- [wave_data_acquisition/config.py](../wave_data_acquisition/config.py) - All settings (Pydantic Settings)
- [wave_data_acquisition/models.py](../wave_data_acquisition/models.py) - Data contracts
- [examples/example_workflow.py](../examples/example_workflow.py) - End-to-end example

## Testing Strategy

All tests use LocalStack for S3 operations (no real AWS). Fixtures in `tests/conftest.py` provide:
- `s3_storage`: Pre-configured `S3StorageManager` with LocalStack
- `sample_manifest`: Example `DatasetManifest` for testing

Mark LocalStack-dependent tests: `@pytest.mark.localstack`
