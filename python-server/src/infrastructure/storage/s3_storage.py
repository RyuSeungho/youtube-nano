"""
AWS S3 storage client for media file management.
"""
import boto3
import requests
import base64
import io
from botocore.exceptions import ClientError, NoCredentialsError
from typing import Optional, Dict, Any
from urllib.parse import urlparse
import uuid
import mimetypes
from src.infrastructure.config.settings import get_settings
from src.utils.exceptions import StorageError
from src.utils.logger import get_logger


class S3Storage:
    """Client for AWS S3 storage operations."""
    
    def __init__(self):
        self.settings = get_settings()
        self.logger = get_logger(__name__)
        
        if not all([self.settings.S3_ACCESS_KEY_ID, self.settings.S3_SECRET_ACCESS_KEY]):
            self.logger.warning("S3 credentials not fully configured")
            self.s3_client = None
        else:
            try:
                self.s3_client = boto3.client(
                    's3',
                    region_name=self.settings.S3_REGION,
                    aws_access_key_id=self.settings.S3_ACCESS_KEY_ID,
                    aws_secret_access_key=self.settings.S3_SECRET_ACCESS_KEY
                )
                # Test connection
                self.s3_client.head_bucket(Bucket=self.settings.S3_BUCKET_NAME)
                self.logger.info("S3 client initialized successfully")
            except Exception as e:
                self.logger.error(f"Failed to initialize S3 client: {str(e)}")
                self.s3_client = None
        
        self.bucket_name = self.settings.S3_BUCKET_NAME
        self.cloudfront_domain = self.settings.CLOUDFRONT_DOMAIN
    
    def upload_from_url(self, url: str, key: str, timeout: int = 60) -> str:
        """Upload a file from URL to S3 and return CloudFront URL."""
        if not self.s3_client:
            raise StorageError("S3 client not configured")
        
        try:
            self.logger.info(f"Uploading file from URL to S3", extra={
                "source_url": url[:100],  # Truncate for logging
                "s3_key": key,
                "bucket": self.bucket_name
            })
            
            # Download file from URL
            response = requests.get(url, stream=True, timeout=timeout)
            response.raise_for_status()
            
            # Get content type
            content_type = self._get_content_type(key, response.headers.get('content-type'))
            
            # Get content length for logging
            content_length = response.headers.get('content-length')
            
            # Upload to S3
            extra_args = {
                'ContentType': content_type,
                'CacheControl': 'max-age=31536000',  # 1 year cache
                'ACL': 'public-read'  # Make publicly accessible
            }
            
            self.s3_client.upload_fileobj(
                response.raw,
                self.bucket_name,
                key,
                ExtraArgs=extra_args
            )
            
            # Generate CloudFront URL
            final_url = f"{self.cloudfront_domain}/{key}"
            
            self.logger.info("Successfully uploaded file to S3", extra={
                "s3_key": key,
                "final_url": final_url,
                "content_type": content_type,
                "content_length": content_length
            })
            
            return final_url
        
        except requests.RequestException as e:
            error_msg = f"Failed to download file from URL: {str(e)}"
            self.logger.error(error_msg, extra={"source_url": url})
            raise StorageError(error_msg)
        
        except ClientError as e:
            error_code = e.response['Error']['Code']
            error_msg = f"S3 upload failed ({error_code}): {e.response['Error']['Message']}"
            self.logger.error(error_msg, extra={
                "s3_key": key,
                "error_code": error_code
            })
            raise StorageError(error_msg)
        
        except Exception as e:
            error_msg = f"Unexpected error during S3 upload: {str(e)}"
            self.logger.error(error_msg, extra={"s3_key": key}, exc_info=True)
            raise StorageError(error_msg)
    
    def upload_file(self, file_path: str, key: str) -> str:
        """Upload a local file to S3."""
        if not self.s3_client:
            raise StorageError("S3 client not configured")
        
        try:
            content_type = self._get_content_type(key)
            
            extra_args = {
                'ContentType': content_type,
                'CacheControl': 'max-age=31536000',
                'ACL': 'public-read'
            }
            
            self.s3_client.upload_file(
                file_path,
                self.bucket_name,
                key,
                ExtraArgs=extra_args
            )
            
            final_url = f"{self.cloudfront_domain}/{key}"
            
            self.logger.info("Successfully uploaded local file to S3", extra={
                "file_path": file_path,
                "s3_key": key,
                "final_url": final_url
            })
            
            return final_url
        
        except ClientError as e:
            error_msg = f"S3 upload failed: {e.response['Error']['Message']}"
            self.logger.error(error_msg, extra={"file_path": file_path, "s3_key": key})
            raise StorageError(error_msg)
    
    def upload_base64_audio(self, base64_data: str, key: str) -> str:
        """Upload a base64 encoded audio file to S3."""
        if not self.s3_client:
            raise StorageError("S3 client not configured")
        
        try:
            self.logger.info(f"Uploading base64 audio to S3", extra={
                "s3_key": key,
                "bucket": self.bucket_name,
                "data_size": len(base64_data)
            })
            
            # Decode base64 data
            try:
                audio_data = base64.b64decode(base64_data)
            except Exception as e:
                raise StorageError(f"Invalid base64 data: {str(e)}")
            
            # Create file-like object from decoded data
            audio_file = io.BytesIO(audio_data)
            
            # Get content type
            content_type = self._get_content_type(key)
            
            # Upload to S3
            extra_args = {
                'ContentType': content_type,
                'CacheControl': 'max-age=31536000',  # 1 year cache
                'ACL': 'public-read'  # Make publicly accessible
            }
            
            self.s3_client.upload_fileobj(
                audio_file,
                self.bucket_name,
                key,
                ExtraArgs=extra_args
            )
            
            # Generate CloudFront URL
            final_url = f"{self.cloudfront_domain}/{key}"
            
            self.logger.info("Successfully uploaded base64 audio to S3", extra={
                "s3_key": key,
                "final_url": final_url,
                "content_type": content_type,
                "audio_size": len(audio_data)
            })
            
            return final_url
        
        except ClientError as e:
            error_code = e.response['Error']['Code']
            error_msg = f"S3 base64 audio upload failed ({error_code}): {e.response['Error']['Message']}"
            self.logger.error(error_msg, extra={
                "s3_key": key,
                "error_code": error_code
            })
            raise StorageError(error_msg)
        
        except Exception as e:
            error_msg = f"Unexpected error during S3 base64 audio upload: {str(e)}"
            self.logger.error(error_msg, extra={"s3_key": key}, exc_info=True)
            raise StorageError(error_msg)
    
    def upload_base64_image(self, base64_data: str, key: str) -> str:
        """Upload a base64 encoded image to S3."""
        if not self.s3_client:
            raise StorageError("S3 client not configured")
        
        try:
            self.logger.info(f"Uploading base64 image to S3", extra={
                "s3_key": key,
                "bucket": self.bucket_name,
                "data_size": len(base64_data)
            })
            
            # Decode base64 data
            try:
                image_data = base64.b64decode(base64_data)
            except Exception as e:
                raise StorageError(f"Invalid base64 data: {str(e)}")
            
            # Create file-like object from decoded data
            image_file = io.BytesIO(image_data)
            
            # Get content type
            content_type = self._get_content_type(key)
            
            # Upload to S3
            extra_args = {
                'ContentType': content_type,
                'CacheControl': 'max-age=31536000',  # 1 year cache
                'ACL': 'public-read'  # Make publicly accessible
            }
            
            self.s3_client.upload_fileobj(
                image_file,
                self.bucket_name,
                key,
                ExtraArgs=extra_args
            )
            
            # Generate CloudFront URL
            final_url = f"{self.cloudfront_domain}/{key}"
            
            self.logger.info("Successfully uploaded base64 image to S3", extra={
                "s3_key": key,
                "final_url": final_url,
                "content_type": content_type,
                "image_size": len(image_data)
            })
            
            return final_url
        
        except ClientError as e:
            error_code = e.response['Error']['Code']
            error_msg = f"S3 base64 upload failed ({error_code}): {e.response['Error']['Message']}"
            self.logger.error(error_msg, extra={
                "s3_key": key,
                "error_code": error_code
            })
            raise StorageError(error_msg)
        
        except Exception as e:
            error_msg = f"Unexpected error during S3 base64 upload: {str(e)}"
            self.logger.error(error_msg, extra={"s3_key": key}, exc_info=True)
            raise StorageError(error_msg)
    
    def delete_file(self, key: str) -> bool:
        """Delete a file from S3."""
        if not self.s3_client:
            raise StorageError("S3 client not configured")
        
        try:
            self.s3_client.delete_object(Bucket=self.bucket_name, Key=key)
            self.logger.info("Successfully deleted file from S3", extra={"s3_key": key})
            return True
        
        except ClientError as e:
            error_msg = f"S3 delete failed: {e.response['Error']['Message']}"
            self.logger.error(error_msg, extra={"s3_key": key})
            raise StorageError(error_msg)
    
    def file_exists(self, key: str) -> bool:
        """Check if a file exists in S3."""
        if not self.s3_client:
            return False
        
        try:
            self.s3_client.head_object(Bucket=self.bucket_name, Key=key)
            return True
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                return False
            else:
                raise StorageError(f"Error checking file existence: {e.response['Error']['Message']}")
    
    def get_file_info(self, key: str) -> Dict[str, Any]:
        """Get information about a file in S3."""
        if not self.s3_client:
            raise StorageError("S3 client not configured")
        
        try:
            response = self.s3_client.head_object(Bucket=self.bucket_name, Key=key)
            
            return {
                "key": key,
                "size": response['ContentLength'],
                "content_type": response.get('ContentType'),
                "last_modified": response['LastModified'],
                "etag": response['ETag'].strip('"'),
                "url": f"{self.cloudfront_domain}/{key}"
            }
        
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                raise StorageError(f"File not found: {key}")
            else:
                raise StorageError(f"Error getting file info: {e.response['Error']['Message']}")
    
    def generate_presigned_url(self, key: str, expiration: int = 3600) -> str:
        """Generate a presigned URL for temporary access to a private file."""
        if not self.s3_client:
            raise StorageError("S3 client not configured")
        
        try:
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket_name, 'Key': key},
                ExpiresIn=expiration
            )
            return url
        
        except ClientError as e:
            raise StorageError(f"Error generating presigned URL: {e.response['Error']['Message']}")
    
    def _get_content_type(self, key: str, http_content_type: Optional[str] = None) -> str:
        """Determine content type from file extension or HTTP header."""
        if http_content_type and http_content_type != 'application/octet-stream':
            return http_content_type
        
        # Determine from file extension
        content_type, _ = mimetypes.guess_type(key)
        
        if content_type:
            return content_type
        
        # Default based on file extension
        if key.lower().endswith('.webp'):
            return 'image/webp'
        elif key.lower().endswith('.jpg') or key.lower().endswith('.jpeg'):
            return 'image/jpeg'
        elif key.lower().endswith('.png'):
            return 'image/png'
        elif key.lower().endswith('.mp4'):
            return 'video/mp4'
        elif key.lower().endswith('.mp3'):
            return 'audio/mpeg'
        else:
            return 'application/octet-stream'
    
    def generate_unique_key(self, prefix: str, extension: str) -> str:
        """Generate a unique S3 key with prefix and extension."""
        unique_id = str(uuid.uuid4())
        return f"{prefix}/{unique_id}.{extension.lstrip('.')}"
    
    def get_cloudfront_url(self, key: str) -> str:
        """Get CloudFront URL for a given S3 key."""
        return f"{self.cloudfront_domain}/{key}"
    
    def list_files(self, prefix: str = "", max_keys: int = 1000) -> list:
        """List files in S3 bucket with optional prefix."""
        if not self.s3_client:
            raise StorageError("S3 client not configured")
        
        try:
            response = self.s3_client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=prefix,
                MaxKeys=max_keys
            )
            
            files = []
            for obj in response.get('Contents', []):
                files.append({
                    'key': obj['Key'],
                    'size': obj['Size'],
                    'last_modified': obj['LastModified'],
                    'url': f"{self.cloudfront_domain}/{obj['Key']}"
                })
            
            return files
        
        except ClientError as e:
            raise StorageError(f"Error listing files: {e.response['Error']['Message']}")