import os
import boto3
from botocore.config import Config
from backend.common import db
from backend.common.http import ApiError
 
_s3 = None
EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MAX_BYTES = 5 * 1024 * 1024
 
 
def s3():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3", region_name=os.environ.get("AWS_REGION", "ap-south-1"),
                           config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))
    return _s3
 
 
def presign_upload(user, body):
    ct = body.get("contentType")
    if ct not in EXT:
        raise ApiError(400, "Only JPEG, PNG or WebP images are allowed")
    key = f"uploads/{user['id']}/{db.new_id()}.{EXT[ct]}"
    post = s3().generate_presigned_post(
        os.environ["BUCKET_NAME"], key, Fields={"Content-Type": ct},
        Conditions=[{"Content-Type": ct}, ["content-length-range", 1, MAX_BYTES]], ExpiresIn=300)
    return {"imageKey": key, "upload": post}
 
 
def image_url(key):
    if not key:
        return None
    return s3().generate_presigned_url("get_object", Params={"Bucket": os.environ["BUCKET_NAME"], "Key": key},
                                       ExpiresIn=900)
 