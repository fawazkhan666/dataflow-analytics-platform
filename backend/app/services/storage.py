"""Object-storage service. MinIO by default; any S3-compatible endpoint works
(set STORAGE_BACKEND=s3 + AWS endpoint/credentials to swap in real S3)."""
import io
from urllib.parse import urlparse

from minio import Minio

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class StorageService:
    def __init__(self) -> None:
        settings = get_settings()
        endpoint = urlparse(settings.s3_endpoint_url).netloc or settings.s3_endpoint_url
        self.client = Minio(
            endpoint,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            region=settings.s3_region,
            secure=settings.s3_secure,
        )
        self.bucket_raw = settings.s3_bucket_raw
        self.bucket_staged = settings.s3_bucket_staged

    def ensure_buckets(self) -> None:
        for bucket in (self.bucket_raw, self.bucket_staged):
            if not self.client.bucket_exists(bucket):
                self.client.make_bucket(bucket)
                logger.info("bucket_created", bucket=bucket)

    def upload_raw(self, object_key: str, data: bytes, content_type: str) -> None:
        self.client.put_object(
            self.bucket_raw,
            object_key,
            io.BytesIO(data),
            length=len(data),
            content_type=content_type,
        )
        logger.info("raw_file_stored", bucket=self.bucket_raw, key=object_key)

    def get_raw(self, object_key: str) -> bytes:
        response = self.client.get_object(self.bucket_raw, object_key)
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    def delete_raw(self, object_key: str) -> None:
        self.client.remove_object(self.bucket_raw, object_key)

    def presigned_download_url(self, object_key: str) -> str:
        return self.client.presigned_get_object(self.bucket_raw, object_key)

    def total_raw_bytes(self) -> int:
        return sum(
            obj.size or 0
            for obj in self.client.list_objects(self.bucket_raw, recursive=True)
        )
