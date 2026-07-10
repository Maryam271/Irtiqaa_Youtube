import os
import boto3
from botocore.exceptions import ClientError
from app.config import settings

class StorageService:
    def __init__(self):
        self.use_s3 = bool(getattr(settings, "AWS_ACCESS_KEY_ID", None) and getattr(settings, "AWS_BUCKET_NAME", None))
        
        if self.use_s3:
            self.s3_client = boto3.client(
                's3',
                aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                region_name=getattr(settings, "AWS_REGION", "us-east-1")
            )
            self.bucket_name = settings.AWS_BUCKET_NAME
        else:
            # Local fallback for development
            self.local_dir = os.path.join("static", "downloads")
            os.makedirs(self.local_dir, exist_ok=True)

    def upload_file(self, file_path: str, object_name: str = None) -> str:
        """Upload a file to an S3 bucket or local storage, returns the URL/path"""
        if object_name is None:
            object_name = os.path.basename(file_path)

        if self.use_s3:
            try:
                self.s3_client.upload_file(file_path, self.bucket_name, object_name)
                region = getattr(settings, "AWS_REGION", "us-east-1")
                url = f"https://{self.bucket_name}.s3.{region}.amazonaws.com/{object_name}"
                return url
            except ClientError as e:
                print(f"Failed to upload {file_path} to S3: {e}")
                # Fallback to local if S3 fails
                return self._local_save(file_path, object_name)
        else:
            return self._local_save(file_path, object_name)

    def _local_save(self, file_path: str, object_name: str) -> str:
        import shutil
        dest = os.path.join(self.local_dir, object_name)
        if file_path != dest:
            shutil.copy2(file_path, dest)
        # Using forward slashes for URLs
        return dest.replace("\\", "/")

storage_service = StorageService()
