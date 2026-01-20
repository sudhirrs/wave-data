#!/bin/bash
# LocalStack setup script for wave data acquisition

set -e

echo "🚀 Setting up LocalStack for Wave Data Acquisition..."

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Error: Docker is not running. Please start Docker first."
    exit 1
fi

# Start LocalStack
echo ""
echo "📦 Starting LocalStack..."
docker-compose up -d

# Wait for LocalStack to be ready
echo "⏳ Waiting for LocalStack to be ready..."
max_attempts=30
attempt=0

while [ $attempt -lt $max_attempts ]; do
    if curl -s http://localhost:4566/_localstack/health > /dev/null 2>&1; then
        echo "✅ LocalStack is ready!"
        break
    fi
    attempt=$((attempt + 1))
    echo "   Attempt $attempt/$max_attempts..."
    sleep 2
done

if [ $attempt -eq $max_attempts ]; then
    echo "❌ LocalStack failed to start within the timeout period"
    docker-compose logs localstack
    exit 1
fi

# Create S3 bucket
echo ""
echo "🪣 Creating S3 bucket..."
AWS_ACCESS_KEY_ID=test \
AWS_SECRET_ACCESS_KEY=test \
AWS_DEFAULT_REGION=us-east-1 \
aws --endpoint-url=http://localhost:4566 s3 mb s3://wave-data-acquisition || echo "Bucket may already exist"

# List buckets
echo ""
echo "📋 Available S3 buckets:"
AWS_ACCESS_KEY_ID=test \
AWS_SECRET_ACCESS_KEY=test \
AWS_DEFAULT_REGION=us-east-1 \
aws --endpoint-url=http://localhost:4566 s3 ls

echo ""
echo "✅ LocalStack setup complete!"
echo ""
echo "📝 Next steps:"
echo "   1. Set USE_LOCALSTACK=true in your .env file"
echo "   2. Run: wave-data config (to verify configuration)"
echo "   3. Test S3 storage: python -c 'from wave_data_acquisition.storage import S3StorageManager; s = S3StorageManager(); print(s.use_localstack)'"
echo ""
echo "🛠️  Useful commands:"
echo "   - View logs: docker-compose logs -f localstack"
echo "   - Stop: docker-compose down"
echo "   - Restart: docker-compose restart localstack"
echo ""
