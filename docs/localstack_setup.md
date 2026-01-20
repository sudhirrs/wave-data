# LocalStack Setup for Local S3 Development

This guide explains how to use LocalStack for local S3 development and testing without needing real AWS credentials.

## What is LocalStack?

LocalStack is a fully functional local AWS cloud stack that allows you to develop and test cloud applications offline. It provides a mock S3 service that behaves like the real AWS S3.

## Quick Start

### 1. Start LocalStack

Using Docker Compose (recommended):

```bash
# Start LocalStack in the background
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f localstack
```

Or using Docker directly:

```bash
docker run -d \
  --name wave-data-localstack \
  -p 4566:4566 \
  -e SERVICES=s3 \
  -e DEBUG=1 \
  localstack/localstack:latest
```

### 2. Configure Environment

Add to your `.env` file:

```bash
# Enable LocalStack for development
USE_LOCALSTACK=true
LOCALSTACK_ENDPOINT=http://localhost:4566
S3_BUCKET=wave-data-acquisition

# AWS credentials (use dummy values for LocalStack)
AWS_ACCESS_KEY_ID=test
AWS_SECRET_ACCESS_KEY=test
AWS_REGION=us-east-1
```

### 3. Test Connection

```python
from wave_data_acquisition.storage import S3StorageManager

# Create storage manager (will use LocalStack if USE_LOCALSTACK=true)
storage = S3StorageManager()

# Bucket is automatically created in LocalStack
print(f"Using bucket: {storage.bucket}")
print(f"LocalStack mode: {storage.use_localstack}")
```

## Using the S3 Storage Module

### Upload a Dataset

```python
from pathlib import Path
from wave_data_acquisition.storage import S3StorageManager

# Initialize storage
storage = S3StorageManager()

# Upload dataset (assuming you have a manifest)
local_dir = Path("data/raw/source=metocean/.../")
uploaded = storage.upload_dataset(local_dir, manifest)

print(f"Uploaded {len(uploaded)} files")
```

### Download a Dataset

```python
# Download dataset from S3
s3_prefix = "raw/source=metocean/provider=copernicus_global/..."
local_dir = Path("downloads/dataset-001")

files = storage.download_dataset(s3_prefix, local_dir)
print(f"Downloaded {len(files)} files")
```

### List Datasets

```python
# List all datasets
datasets = storage.list_datasets()

# Filter by asset
datasets = storage.list_datasets(asset_id="FPSO-BR-001")

# Filter by multiple criteria
datasets = storage.list_datasets(
    asset_id="FPSO-BR-001",
    riser_id="RISER-A",
    provider="copernicus_global"
)

for ds in datasets:
    print(f"{ds['dataset_id']}: {ds['s3_key']}")
```

## CLI Integration

Add S3 upload option to the fetch command:

```bash
# Fetch data and upload to S3 (LocalStack in dev)
wave-data fetch \
  --asset-id FPSO-BR-001 \
  --riser-id RISER-A \
  --region brazil \
  --start-date 2020-01-15 \
  --end-date 2020-01-31 \
  --upload-to-s3
```

## AWS CLI with LocalStack

Use `awslocal` (wrapper around AWS CLI):

```bash
# Install awscli-local
pip install awscli-local

# List buckets
awslocal s3 ls

# List objects in bucket
awslocal s3 ls s3://wave-data-acquisition/

# Copy file
awslocal s3 cp local-file.txt s3://wave-data-acquisition/test/

# Download file
awslocal s3 cp s3://wave-data-acquisition/test/file.txt ./

# Sync directory
awslocal s3 sync data/ s3://wave-data-acquisition/backup/
```

## Testing with pytest

```python
# tests/test_storage.py
import pytest
from wave_data_acquisition.storage import S3StorageManager

@pytest.fixture
def s3_storage():
    """Fixture for S3 storage with LocalStack."""
    storage = S3StorageManager(use_localstack=True)
    yield storage
    # Cleanup if needed

def test_upload_download(s3_storage, tmp_path):
    """Test upload and download cycle."""
    # Create test file
    test_file = tmp_path / "test.txt"
    test_file.write_text("test data")
    
    # Upload
    s3_storage.s3_client.upload_file(
        str(test_file),
        s3_storage.bucket,
        "test/test.txt"
    )
    
    # Download
    downloaded = tmp_path / "downloaded.txt"
    s3_storage.s3_client.download_file(
        s3_storage.bucket,
        "test/test.txt",
        str(downloaded)
    )
    
    assert downloaded.read_text() == "test data"
```

## Troubleshooting

### LocalStack not starting

```bash
# Check Docker status
docker ps -a

# View logs
docker-compose logs localstack

# Restart
docker-compose restart localstack
```

### Connection refused

Make sure LocalStack is running and the endpoint is correct:

```bash
# Test connectivity
curl http://localhost:4566/_localstack/health

# Should return JSON with service status
```

### Bucket not found

The bucket is automatically created when using LocalStack. If you get bucket errors:

```python
# Manually create bucket
from wave_data_acquisition.storage import S3StorageManager

storage = S3StorageManager(use_localstack=True)
storage._ensure_bucket_exists()
```

## Switching to Production AWS

When ready to use real AWS S3:

1. Update `.env`:
   ```bash
   USE_LOCALSTACK=false
   AWS_ACCESS_KEY_ID=your_real_key
   AWS_SECRET_ACCESS_KEY=your_real_secret
   S3_BUCKET=your-production-bucket
   ```

2. Ensure the S3 bucket exists in AWS:
   ```bash
   aws s3 mb s3://your-production-bucket
   ```

3. The code works the same - no changes needed!

## Data Persistence

LocalStack data is stored in `./localstack-data/` directory by default (mounted volume). To reset:

```bash
# Stop and remove containers
docker-compose down

# Remove persisted data
rm -rf localstack-data/

# Start fresh
docker-compose up -d
```

## Advanced Configuration

### Custom S3 Endpoint

For advanced LocalStack configurations:

```bash
# .env
USE_LOCALSTACK=true
LOCALSTACK_ENDPOINT=http://localhost:4566
LOCALSTACK_S3_ENDPOINT=http://localhost:4566  # Override S3 specifically
```

### Multiple Buckets

```python
# Create additional buckets
storage = S3StorageManager(bucket="wave-data-backup", use_localstack=True)
```

## Resources

- **LocalStack Docs**: https://docs.localstack.cloud/
- **AWS CLI with LocalStack**: https://docs.localstack.cloud/user-guide/integrations/aws-cli/
- **Python boto3 with LocalStack**: https://docs.localstack.cloud/user-guide/integrations/sdks/python/
