# LocalStack Integration Summary

## Overview

LocalStack has been successfully integrated into the wave data acquisition system to provide local S3 development capabilities without requiring real AWS credentials or incurring AWS costs.

## What Was Added

### 1. Dependencies (`pyproject.toml`)
- `localstack>=3.0.0` - LocalStack runtime
- `awscli-local>=0.21.0` - AWS CLI wrapper for LocalStack
- `docker>=7.0.0` - Docker SDK for Python

### 2. Docker Configuration (`docker-compose.yml`)
- LocalStack service configuration
- Exposes port 4566 (LocalStack gateway)
- Mounts volume for data persistence
- Pre-configured for S3 service

### 3. Storage Module (`wave_data_acquisition/storage.py`)
New `S3StorageManager` class with:
- **LocalStack detection** - Automatically uses LocalStack when configured
- **Bucket management** - Auto-creates buckets in LocalStack
- **Upload/Download** - Full dataset package upload/download
- **List operations** - Query datasets in S3
- **Metadata handling** - S3 object metadata and tags

Key methods:
```python
storage = S3StorageManager()
storage.upload_dataset(local_dir, manifest)
storage.download_dataset(s3_prefix, local_dir)
storage.list_datasets(asset_id="FPSO-001")
storage.get_s3_url(manifest)
```

### 4. Configuration Updates (`wave_data_acquisition/config.py`)
New settings:
- `use_localstack: bool` - Enable LocalStack mode
- `localstack_endpoint: str` - LocalStack endpoint URL
- `localstack_s3_endpoint: Optional[str]` - S3-specific endpoint override

### 5. CLI Enhancements (`wave_data_acquisition/cli.py`)
- `--upload-to-s3` flag added to `fetch` command
- `config` command shows LocalStack status
- Automatic S3 upload after data retrieval

### 6. Setup Script (`scripts/setup_localstack.sh`)
Automated setup script that:
- Starts LocalStack via Docker Compose
- Waits for LocalStack to be ready
- Creates the S3 bucket
- Verifies the setup

### 7. Documentation
- **[docs/localstack_setup.md](localstack_setup.md)** - Comprehensive guide
- **[docs/localstack_quickstart.md](localstack_quickstart.md)** - Quick start
- **README.md** - Updated with LocalStack instructions

### 8. Examples
- **[examples/test_s3_storage.py](../examples/test_s3_storage.py)** - Complete S3 workflow
- **[tests/test_storage.py](../tests/test_storage.py)** - Unit tests

### 9. Configuration Files
- `.env.example` - Updated with LocalStack settings
- `.gitignore` - Added `localstack-data/` directory

## Usage

### Start LocalStack
```bash
docker-compose up -d
# or
./scripts/setup_localstack.sh
```

### Configure Environment
```bash
# .env
USE_LOCALSTACK=true
LOCALSTACK_ENDPOINT=http://localhost:4566
AWS_ACCESS_KEY_ID=test
AWS_SECRET_ACCESS_KEY=test
```

### Use in Code
```python
from wave_data_acquisition.storage import S3StorageManager

# Automatically uses LocalStack if configured
storage = S3StorageManager()

# Upload dataset
storage.upload_dataset(local_dir, manifest)
```

### Use in CLI
```bash
# Fetch and upload to S3 (LocalStack in dev)
wave-data fetch \
  --asset-id FPSO-BR-001 \
  --riser-id RISER-A \
  --region brazil \
  --start-date 2020-01-15 \
  --end-date 2020-01-31 \
  --upload-to-s3
```

### Use with AWS CLI
```bash
# Install awscli-local
pip install awscli-local

# List buckets
awslocal s3 ls

# List objects
awslocal s3 ls s3://wave-data-acquisition/
```

## Benefits

✅ **No AWS Costs** - Develop and test locally without AWS charges  
✅ **Fast Iteration** - No network latency to real AWS  
✅ **Isolated Testing** - Safe sandbox environment  
✅ **CI/CD Ready** - Easy integration with automated testing  
✅ **Transparent Switch** - Same code works with real AWS  
✅ **Full S3 API** - Nearly complete S3 API compatibility  

## Architecture

```
┌─────────────────────────────────────────┐
│  Wave Data Acquisition Application      │
│  ┌─────────────────────────────────┐   │
│  │   S3StorageManager              │   │
│  │   - upload_dataset()            │   │
│  │   - download_dataset()          │   │
│  │   - list_datasets()             │   │
│  └─────────────┬───────────────────┘   │
│                │                         │
└────────────────┼─────────────────────────┘
                 │
                 │ boto3 client
                 │
         ┌───────▼────────┐
         │  USE_LOCALSTACK?│
         └───────┬────────┘
                 │
        ┌────────┴────────┐
        │                 │
        ▼                 ▼
┌──────────────┐   ┌──────────────┐
│  LocalStack  │   │   AWS S3     │
│  (Dev/Test)  │   │ (Production) │
│              │   │              │
│ Port: 4566   │   │ Real service │
│ Local Docker │   │ Cloud-based  │
└──────────────┘   └──────────────┘
```

## Configuration Matrix

| Environment | USE_LOCALSTACK | AWS Credentials | Endpoint |
|-------------|----------------|-----------------|----------|
| Local Dev   | `true`         | test/test       | http://localhost:4566 |
| CI/CD       | `true`         | test/test       | http://localstack:4566 |
| Staging     | `false`        | Real            | AWS default |
| Production  | `false`        | Real            | AWS default |

## Testing

### Unit Tests
```bash
# Run storage tests (requires LocalStack)
pytest tests/test_storage.py

# Run all tests
pytest
```

### Manual Testing
```bash
# 1. Start LocalStack
docker-compose up -d

# 2. Run example
python examples/test_s3_storage.py

# Expected output:
# ✓ Storage manager initialized
# ✓ Uploaded test file
# ✓ Downloaded successfully
# ✓ Example completed
```

## Migration Path

### From Local to Production

1. **Update `.env`**:
   ```bash
   USE_LOCALSTACK=false
   AWS_ACCESS_KEY_ID=<real-key>
   AWS_SECRET_ACCESS_KEY=<real-secret>
   S3_BUCKET=<production-bucket>
   ```

2. **Create S3 bucket in AWS**:
   ```bash
   aws s3 mb s3://production-bucket
   ```

3. **No code changes needed** - The same code works transparently!

## Troubleshooting

### LocalStack not starting
```bash
docker-compose logs localstack
docker-compose restart localstack
```

### Connection refused
```bash
# Check LocalStack health
curl http://localhost:4566/_localstack/health
```

### Bucket not found
```bash
# Manually create bucket
awslocal s3 mb s3://wave-data-acquisition
```

### Reset everything
```bash
docker-compose down
rm -rf localstack-data/
docker-compose up -d
./scripts/setup_localstack.sh
```

## Performance Considerations

- **LocalStack**: ~10-50ms latency (local network)
- **AWS S3**: ~100-500ms latency (internet + AWS processing)
- **Throughput**: LocalStack typically faster for small files
- **Parallel uploads**: Works well with both

## Security Notes

- LocalStack uses dummy credentials (`test`/`test`)
- No real AWS access from LocalStack
- LocalStack data stored in `./localstack-data/` (gitignored)
- Production credentials never touch LocalStack

## Future Enhancements

- [ ] Add pytest fixtures for LocalStack lifecycle
- [ ] Implement automatic dataset sync (local → S3)
- [ ] Add S3 event notifications for dataset updates
- [ ] Create data catalog integration
- [ ] Add support for S3 versioning
- [ ] Implement lifecycle policies

## Resources

- **LocalStack Docs**: https://docs.localstack.cloud/
- **S3 API Coverage**: https://docs.localstack.cloud/user-guide/aws/s3/
- **boto3 + LocalStack**: https://docs.localstack.cloud/user-guide/integrations/sdks/python/
