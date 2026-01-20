"""Example of using S3 storage with LocalStack."""

from pathlib import Path
from datetime import datetime

from wave_data_acquisition.storage import S3StorageManager
from wave_data_acquisition.config import settings

print("=" * 60)
print("S3 Storage Example with LocalStack")
print("=" * 60)

# Check configuration
print(f"\n📋 Configuration:")
print(f"   LocalStack enabled: {settings.use_localstack}")
print(f"   S3 bucket: {settings.s3_bucket}")
if settings.use_localstack:
    print(f"   LocalStack endpoint: {settings.localstack_endpoint}")
    print(f"\n⚠️  Make sure LocalStack is running:")
    print(f"      docker-compose up -d")
else:
    print(f"   AWS region: {settings.aws_region}")

# Initialize storage manager
print(f"\n🔧 Initializing S3 storage manager...")
try:
    storage = S3StorageManager()
    print(f"   ✓ Storage manager initialized")
    print(f"   Using {'LocalStack' if storage.use_localstack else 'AWS S3'}")
except Exception as e:
    print(f"   ✗ Failed to initialize: {str(e)}")
    exit(1)

# Test bucket operations
print(f"\n📦 Testing bucket operations...")

# List buckets
try:
    response = storage.s3_client.list_buckets()
    buckets = [b['Name'] for b in response['Buckets']]
    print(f"   Available buckets: {', '.join(buckets) if buckets else 'none'}")
except Exception as e:
    print(f"   ✗ Failed to list buckets: {str(e)}")

# Create test file
test_dir = Path("test-upload")
test_dir.mkdir(exist_ok=True)
test_file = test_dir / "test-data.txt"
test_file.write_text(f"Test data uploaded at {datetime.now().isoformat()}")

# Upload test file
print(f"\n⬆️  Uploading test file...")
try:
    storage.s3_client.upload_file(
        str(test_file),
        storage.bucket,
        "test/test-data.txt",
        ExtraArgs={
            'Metadata': {
                'uploaded_at': datetime.now().isoformat(),
                'example': 'true'
            }
        }
    )
    print(f"   ✓ Uploaded: test/test-data.txt")
except Exception as e:
    print(f"   ✗ Upload failed: {str(e)}")

# List objects
print(f"\n📝 Listing objects in bucket...")
try:
    response = storage.s3_client.list_objects_v2(
        Bucket=storage.bucket,
        Prefix="test/"
    )
    if 'Contents' in response:
        for obj in response['Contents']:
            size = obj['Size']
            modified = obj['LastModified'].strftime('%Y-%m-%d %H:%M:%S')
            print(f"   - {obj['Key']} ({size} bytes, modified: {modified})")
    else:
        print(f"   No objects found")
except Exception as e:
    print(f"   ✗ Failed to list objects: {str(e)}")

# Download test file
print(f"\n⬇️  Downloading test file...")
download_path = test_dir / "downloaded-test-data.txt"
try:
    storage.s3_client.download_file(
        storage.bucket,
        "test/test-data.txt",
        str(download_path)
    )
    content = download_path.read_text()
    print(f"   ✓ Downloaded successfully")
    print(f"   Content: {content}")
except Exception as e:
    print(f"   ✗ Download failed: {str(e)}")

# Get object metadata
print(f"\n📊 Getting object metadata...")
try:
    response = storage.s3_client.head_object(
        Bucket=storage.bucket,
        Key="test/test-data.txt"
    )
    print(f"   Size: {response['ContentLength']} bytes")
    print(f"   Last Modified: {response['LastModified']}")
    print(f"   Content Type: {response.get('ContentType', 'unknown')}")
    if 'Metadata' in response:
        print(f"   Custom Metadata: {response['Metadata']}")
except Exception as e:
    print(f"   ✗ Failed to get metadata: {str(e)}")

# Cleanup
print(f"\n🧹 Cleaning up...")
try:
    storage.s3_client.delete_object(
        Bucket=storage.bucket,
        Key="test/test-data.txt"
    )
    print(f"   ✓ Deleted test object from S3")
except Exception as e:
    print(f"   ⚠️  Failed to delete: {str(e)}")

# Remove local test files
test_file.unlink(missing_ok=True)
download_path.unlink(missing_ok=True)
test_dir.rmdir()
print(f"   ✓ Removed local test files")

print(f"\n" + "=" * 60)
print("Example completed successfully! ✓")
print("=" * 60)
print(f"\nNext steps:")
print(f"  1. Use the storage module in your workflows")
print(f"  2. Test with real dataset uploads")
print(f"  3. When ready, switch to production AWS (USE_LOCALSTACK=false)")
print()
