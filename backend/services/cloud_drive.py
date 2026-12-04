"""Private per-user Cloud Drive operations. Files live in a dedicated S3 bucket."""
import datetime as dt
import hashlib
import os
import re
import secrets
import urllib.parse
import math
from decimal import Decimal

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from boto3.dynamodb.conditions import Key

from backend.common import db
from backend.common.http import ApiError, log

_s3 = None
MAX_UPLOAD = 5 * 1024 * 1024 * 1024 * 1024  # S3 object maximum: 5 TiB.
SINGLE_PUT_MAX = 5_000_000_000  # S3 PutObject limit is 5 GB (decimal).
MULTIPART_PARTS_MAX = 10_000
MULTIPART_PART_SIZE = 64 * 1024 * 1024
SHARE_LIFETIME_SECONDS = 7 * 24 * 60 * 60
SHARE_URL_LIFETIME_SECONDS = 60


def _s3_client():
    global _s3
    if _s3 is None:
        region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
        _s3 = boto3.client("s3", region_name=region, config=Config(s3={"addressing_style": "virtual"}))
    return _s3


def _owner(uid): return f"DRIVE#{uid}"
def _key(uid, fid): return {"PK": _owner(uid), "SK": f"FILE#{fid}"}


def _body(value):
    if not isinstance(value, dict):
        raise ApiError(400, "Request body must be a JSON object")
    return value


def _get(owner, fid):
    row = db.get(_owner(owner), f"FILE#{fid}", consistent=True)
    if not row:
        raise ApiError(404, "File not found")
    return row


def _clean(row):
    return {k: row.get(k) for k in ("fileId", "name", "mimeType", "kind", "parentId", "ownerId", "ownerName",
        "ownerEmail", "size", "createdAt", "modifiedAt", "accessedAt", "activity", "starred", "trashed", "path")}


def _decorate(row, actor):
    value = _clean(row)
    value["location"] = _location(row["ownerId"], row.get("parentId", ""))
    value["permission"] = "owner"
    return value


def _location(owner, parent):
    names = []
    while parent:
        folder = db.get(_owner(owner), f"FILE#{parent}")
        if not folder: break
        names.append(folder.get("name", "Folder")); parent = folder.get("parentId", "")
    return "My Files" + (" / " + " / ".join(reversed(names)) if names else "")


def _breadcrumbs(owner, parent):
    folders = []
    while parent:
        folder = db.get(_owner(owner), f"FILE#{parent}", consistent=True)
        if not folder or folder.get("kind") != "folder" or folder.get("trashed"):
            raise ApiError(404, "Folder not found")
        folders.append({"fileId": folder["fileId"], "name": folder["name"]})
        parent = folder.get("parentId", "")
    return list(reversed(folders))


def _owner_rows(uid, trash=False):
    rows = db.query_all(KeyConditionExpression=Key("PK").eq(_owner(uid)) & Key("SK").begins_with("FILE#"))
    return [r for r in rows if bool(r.get("trashed")) == trash and r.get("uploadStatus") != "pending"]


def list_files(actor, query):
    mode = query.get("view", "my")
    if mode not in ("my", "starred", "trash"):
        raise ApiError(400, "Invalid Drive view")
    owned_rows = _owner_rows(actor["id"])
    if mode == "trash": rows = _owner_rows(actor["id"], True)
    else: rows = owned_rows
    if mode == "starred": rows = [r for r in rows if r.get("starred")]
    parent = query.get("parentId")
    if parent is not None: rows = [r for r in rows if (r.get("parentId") or "") == parent]
    q = (query.get("q") or "").strip().casefold()
    if q: rows = [r for r in rows if q in r.get("name", "").casefold()]
    if query.get("recent") == "1": rows.sort(key=lambda x: x.get("accessedAt", x.get("modifiedAt", "")), reverse=True)
    else: rows.sort(key=lambda x: (x.get("kind") != "folder", x.get("name", "").casefold()))
    recent_rows = [r for r in owned_rows if r.get("kind") == "file"]
    recent_rows.sort(key=lambda x: x.get("accessedAt", x.get("modifiedAt", "")), reverse=True)
    recent = [_decorate(r, actor) for r in recent_rows[:4]]
    breadcrumbs = _breadcrumbs(actor["id"], parent) if mode == "my" and not q else []
    return {"files": [_decorate(r, actor) for r in rows], "recentFiles": recent, "breadcrumbs": breadcrumbs}


def _name(value):
    if not isinstance(value, str):
        raise ApiError(400, "Name must be text")
    value = value.strip()
    if re.search(r"[\\/\x00-\x1f]", value): raise ApiError(400, "Name cannot contain path separators or control characters")
    if not value or len(value) > 255 or value in (".", ".."): raise ApiError(400, "Name must be 1-255 characters")
    return value


def _parent(uid, parent):
    if parent is None or parent == "":
        return
    if not isinstance(parent, str) or not re.fullmatch(r"[0-9a-f]{32}", parent):
        raise ApiError(400, "Invalid destination folder")
    row = _get(uid, parent)
    if row["kind"] != "folder" or row.get("trashed"): raise ApiError(400, "Invalid destination folder")


def create_folder(actor, body):
    return _create(actor, body, "folder")


def create_file(actor, body):
    return _create(actor, body, "file")


def _create(actor, body, kind):
    body = _body(body)
    name, parent = _name(body.get("name")), body.get("parentId", "")
    if parent is None: parent = ""
    _parent(actor["id"], parent)
    raw_size = body.get("size", 0)
    if kind == "file" and (isinstance(raw_size, bool) or not isinstance(raw_size, (int, str))):
        raise ApiError(400, "File size must be a non-negative integer")
    try: size = int(raw_size) if kind == "file" else 0
    except (TypeError, ValueError): raise ApiError(400, "File size must be a non-negative integer")
    if size < 0: raise ApiError(400, "File size must be a non-negative integer")
    if size > MAX_UPLOAD: raise ApiError(413, "File exceeds S3's 5 TiB object limit")
    mime = str(body.get("mimeType") or "application/octet-stream").strip()
    if len(mime) > 255 or "\r" in mime or "\n" in mime: raise ApiError(400, "Invalid MIME type")
    fid = db.new_id(); now = db.iso()
    row = {"PK": _owner(actor["id"]), "SK": f"FILE#{fid}", "entityType": "DRIVE_FILE", "fileId": fid,
        "ownerId": actor["id"], "ownerName": actor.get("displayName", actor.get("email", "Member")),
        "ownerEmail": actor.get("email", ""), "name": name, "kind": kind, "mimeType": mime,
        "parentId": parent, "size": 0, "createdAt": now, "modifiedAt": now, "activity": "Created",
        "starred": False, "trashed": False, "uploadStatus": "ready" if kind == "folder" else "pending"}
    upload_url = None
    upload_mode = "put"
    if kind == "file":
        row["size"] = size
        if size > SINGLE_PUT_MAX:
            part_size = max(MULTIPART_PART_SIZE, math.ceil(size / MULTIPART_PARTS_MAX))
            part_size = math.ceil(part_size / (1024 * 1024)) * 1024 * 1024
            created = _s3_client().create_multipart_upload(Bucket=os.environ["DRIVE_BUCKET_NAME"],
                Key=f"{actor['id']}/{fid}", ContentType=row["mimeType"])
            row["uploadId"] = created["UploadId"]
            row["multipartPartSize"] = part_size
            upload_mode = "multipart"
        else:
            upload_url = _s3_client().generate_presigned_url("put_object", Params={
                "Bucket": os.environ["DRIVE_BUCKET_NAME"], "Key": f"{actor['id']}/{fid}",
                "ContentType": row["mimeType"]}, ExpiresIn=900)
    try:
        db.table().put_item(Item=row, ConditionExpression="attribute_not_exists(PK)")
    except Exception:
        if row.get("uploadId"):
            try:
                _s3_client().abort_multipart_upload(Bucket=os.environ["DRIVE_BUCKET_NAME"],
                    Key=f"{actor['id']}/{fid}", UploadId=row["uploadId"])
            except Exception:
                log.exception("Could not clean up a multipart upload after metadata creation failed")
        raise
    if kind == "folder": return {"file": _clean(row)}
    result = {"file": _clean(row), "uploadMode": upload_mode}
    if upload_mode == "put": result.update({"uploadUrl": upload_url, "uploadHeaders": {"Content-Type": row["mimeType"]}})
    else: result.update({"partSizeBytes": row["multipartPartSize"], "partCount": math.ceil(size / row["multipartPartSize"])})
    return result


def multipart_part_urls(actor, fid, body):
    body = _body(body)
    row = _get(actor["id"], fid)
    if row.get("uploadStatus") != "pending" or not row.get("uploadId"):
        raise ApiError(409, "File is not awaiting a multipart upload")
    numbers = body.get("partNumbers")
    if not isinstance(numbers, list) or not numbers or len(numbers) > 100:
        raise ApiError(400, "Request between 1 and 100 part numbers at a time")
    try:
        if any(isinstance(n, bool) for n in numbers): raise ValueError
        numbers = [int(n) for n in numbers]
    except (TypeError, ValueError): raise ApiError(400, "Part numbers must be integers")
    count = math.ceil(row["size"] / row["multipartPartSize"])
    if len(set(numbers)) != len(numbers) or any(n < 1 or n > count for n in numbers):
        raise ApiError(400, "Part number is outside this upload")
    s3 = _s3_client(); bucket = os.environ["DRIVE_BUCKET_NAME"]; key = f"{actor['id']}/{fid}"
    parts = [{"partNumber": n, "url": s3.generate_presigned_url("upload_part", Params={
        "Bucket": bucket, "Key": key, "UploadId": row["uploadId"], "PartNumber": n}, ExpiresIn=900)} for n in numbers]
    return {"parts": parts}


def complete_upload(actor, fid, body):
    body = _body(body)
    row = _get(actor["id"], fid)
    if row.get("trashed"): raise ApiError(404, "File not found")
    if row["kind"] != "file": raise ApiError(400, "Not a file")
    s3 = _s3_client(); bucket = os.environ["DRIVE_BUCKET_NAME"]; key = f"{row['ownerId']}/{fid}"
    if row.get("uploadId"):
        supplied = body.get("parts")
        if not isinstance(supplied, list) or not supplied or len(supplied) > MULTIPART_PARTS_MAX:
            raise ApiError(400, "Multipart upload parts are required")
        try:
            parts = sorted(({"PartNumber": int(p["PartNumber"]), "ETag": str(p["ETag"])} for p in supplied), key=lambda p: p["PartNumber"])
        except (KeyError, TypeError, ValueError): raise ApiError(400, "Invalid multipart upload parts")
        expected = math.ceil(row["size"] / row["multipartPartSize"])
        if len(parts) != expected or [p["PartNumber"] for p in parts] != list(range(1, expected + 1)):
            raise ApiError(400, "Multipart upload is missing one or more parts")
        try:
            s3.complete_multipart_upload(Bucket=bucket, Key=key, UploadId=row["uploadId"], MultipartUpload={"Parts": parts})
        except ClientError as error:
            log.exception("S3 could not complete a Cloud Drive multipart upload")
            status = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 400)
            raise ApiError(400 if status < 500 else 502, "S3 could not complete this multipart upload") from error
    try:
        obj = s3.head_object(Bucket=bucket, Key=key)
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code")
        if code in ("404", "NoSuchKey", "NotFound"):
            raise ApiError(409, "Upload has not completed") from error
        log.exception("Could not verify a Cloud Drive upload in S3")
        raise ApiError(502, "Could not verify the upload in S3") from error
    except BotoCoreError as error:
        log.exception("Could not verify a Cloud Drive upload in S3")
        raise ApiError(502, "Could not verify the upload in S3") from error
    now = db.iso()
    db.table().update_item(Key=_key(row["ownerId"], fid), UpdateExpression="SET #s=:s, modifiedAt=:m, activity=:a, uploadStatus=:u REMOVE uploadId, multipartPartSize",
        ExpressionAttributeNames={"#s": "size"}, ExpressionAttributeValues={":s": obj["ContentLength"], ":m": now, ":a": "Uploaded", ":u": "ready"})
    return {"fileId": fid, "size": obj["ContentLength"]}


def abort_upload(actor, fid):
    row = db.get(_owner(actor["id"]), f"FILE#{fid}", consistent=True)
    if not row: raise ApiError(404, "File not found")
    if row.get("uploadStatus") != "pending": raise ApiError(409, "Completed files cannot be aborted")
    key = f"{actor['id']}/{fid}"
    try:
        if row.get("uploadId"):
            _s3_client().abort_multipart_upload(Bucket=os.environ["DRIVE_BUCKET_NAME"], Key=key, UploadId=row["uploadId"])
        else:
            _s3_client().delete_object(Bucket=os.environ["DRIVE_BUCKET_NAME"], Key=key)
    except Exception:
        log.exception("Could not clean up an incomplete Cloud Drive upload")
        raise ApiError(502, "Could not clean up the incomplete upload; retry the deletion")
    db.table().delete_item(Key=_key(actor["id"], fid))
    return {"fileId": fid, "aborted": True}


def rename(actor, fid, body):
    body = _body(body)
    row = _get(actor["id"], fid)
    if row.get("trashed"): raise ApiError(404, "File not found")
    name = _name(body.get("name")); now = db.iso()
    db.table().update_item(Key=_key(row["ownerId"], fid), UpdateExpression="SET #n=:n, modifiedAt=:m, activity=:a",
        ExpressionAttributeNames={"#n": "name"}, ExpressionAttributeValues={":n": name, ":m": now, ":a": "Renamed"})
    return {"fileId": fid, "name": name, "modifiedAt": now}


def move(actor, fid, body):
    body = _body(body)
    row = _get(actor["id"], fid)
    if row.get("trashed"): raise ApiError(404, "File not found")
    parent = body.get("parentId", "")
    if parent is None: parent = ""
    _parent(actor["id"], parent)
    if row["kind"] == "folder":
        cursor = parent
        seen = set()
        while cursor:
            if cursor == fid: raise ApiError(400, "A folder cannot be moved into itself")
            if cursor in seen: raise ApiError(400, "Destination folder hierarchy is invalid")
            seen.add(cursor)
            cursor = _get(actor["id"], cursor).get("parentId", "")
    now = db.iso()
    db.table().update_item(Key=_key(actor["id"], fid), UpdateExpression="SET parentId=:p, modifiedAt=:m, activity=:a", ExpressionAttributeValues={":p": parent, ":m": now, ":a": "Moved"})
    return {"fileId": fid, "parentId": parent}


def star(actor, fid, body):
    body = _body(body)
    row = _get(actor["id"], fid)
    if row.get("trashed"): raise ApiError(404, "File not found")
    value = body.get("starred")
    if not isinstance(value, bool): raise ApiError(400, "Starred must be true or false")
    db.table().update_item(Key=_key(actor["id"], fid), UpdateExpression="SET starred=:s, modifiedAt=:m", ExpressionAttributeValues={":s": value, ":m": db.iso()})
    return {"fileId": fid, "starred": value}


def _children(uid, fid): return [r for r in _owner_rows(uid, True) + _owner_rows(uid) if r.get("parentId") == fid]


def trash(actor, fid):
    row = _get(actor["id"], fid)
    if row.get("trashed"): raise ApiError(404, "File not found")
    stack = [fid]
    while stack:
        current = stack.pop(); item = _get(actor["id"], current)
        if item["kind"] == "folder": stack.extend(c["fileId"] for c in _children(actor["id"], current))
        db.table().update_item(Key=_key(actor["id"], current), UpdateExpression="SET trashed=:t, modifiedAt=:m, activity=:a", ExpressionAttributeValues={":t": True, ":m": db.iso(), ":a": "Moved to trash"})
    return {"fileId": fid, "trashed": True}


def restore(actor, fid):
    row = _get(actor["id"], fid)
    if not row.get("trashed"): raise ApiError(404, "File not found")
    if row.get("parentId"):
        parent = db.get(_owner(actor["id"]), f"FILE#{row['parentId']}")
        if not parent or parent.get("trashed"): row["parentId"] = ""
    db.table().update_item(Key=_key(actor["id"], fid), UpdateExpression="SET trashed=:t, parentId=:p, modifiedAt=:m, activity=:a", ExpressionAttributeValues={":t": False, ":p": row.get("parentId", ""), ":m": db.iso(), ":a": "Restored"})
    if row["kind"] == "folder":
        for child in _children(actor["id"], fid):
            if not child.get("trashed"): continue
            restore(actor, child["fileId"])
    return {"fileId": fid, "trashed": False}


def permanently_delete(actor, fid):
    row = _get(actor["id"], fid)
    if not row.get("trashed"): raise ApiError(404, "File not found")
    for child in _children(actor["id"], fid): permanently_delete(actor, child["fileId"])
    if row["kind"] == "file":
        # Delete the S3 object first; preserve metadata if S3 fails so the
        # failed deletion remains visible and can be retried.
        _s3_client().delete_object(Bucket=os.environ["DRIVE_BUCKET_NAME"], Key=f"{actor['id']}/{fid}")
    db.table().delete_item(Key=_key(actor["id"], fid))
    return {"fileId": fid, "deleted": True}


def download(actor, fid):
    row = _get(actor["id"], fid)
    if row.get("trashed"): raise ApiError(404, "File not found")
    if row["kind"] != "file": raise ApiError(400, "Folders cannot be downloaded")
    key = f"{row['ownerId']}/{fid}"
    url = _s3_client().generate_presigned_url("get_object", Params={"Bucket": os.environ["DRIVE_BUCKET_NAME"], "Key": key, "ResponseContentDisposition": f"attachment; filename*=UTF-8''{urllib.parse.quote(row['name'])}"}, ExpiresIn=600)
    db.table().update_item(Key=_key(row["ownerId"], fid), UpdateExpression="SET accessedAt=:a", ExpressionAttributeValues={":a": db.iso()})
    return {"url": url, "expiresIn": 600, "file": _decorate(row, actor)}


def preview(actor, fid):
    data = download(actor, fid); row = data["file"]
    url = _s3_client().generate_presigned_url("get_object", Params={"Bucket": os.environ["DRIVE_BUCKET_NAME"], "Key": f"{row['ownerId']}/{fid}", "ResponseContentType": row["mimeType"], "ResponseContentDisposition": "inline"}, ExpiresIn=600)
    return {**data, "url": url}


def _share_key(token_hash):
    return {"PK": f"DRIVE_LINK#{token_hash}", "SK": "LINK"}


def _share_file(owner, fid):
    row = _get(owner, fid)
    if row.get("kind") != "file" or row.get("trashed") or row.get("uploadStatus") != "ready":
        raise ApiError(404, "File not found")
    return row


def _share_token_hash(token):
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        raise ApiError(404, "Share link is invalid or expired")
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def _share_expiry(value):
    if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
        return None
    return int(value)


def _active_share(row):
    token_hash = row.get("shareTokenHash")
    expires_at = _share_expiry(row.get("shareExpiresAt"))
    if not token_hash or expires_at is None or expires_at <= int(db.now().timestamp()):
        return None
    share = db.get(f"DRIVE_LINK#{token_hash}", "LINK", consistent=True)
    if (not share or share.get("ownerId") != row.get("ownerId") or
            share.get("fileId") != row.get("fileId") or _share_expiry(share.get("expiresAt")) != expires_at):
        return None
    return {"access": "anyone", "permission": "viewer", "expiresAt": expires_at}


def share_status(actor, fid):
    row = _share_file(actor["id"], fid)
    return _active_share(row) or {"access": "restricted"}


def create_share(actor, fid):
    row = _share_file(actor["id"], fid)
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
    now = int(db.now().timestamp())
    expires_at = now + SHARE_LIFETIME_SECONDS
    previous_hash = row.get("shareTokenHash")
    share_item = {
        **_share_key(token_hash),
        "ownerId": actor["id"],
        "fileId": fid,
        "permission": "viewer",
        "expiresAt": expires_at,
        "ttl": expires_at,
    }
    table = db.table()
    table.put_item(Item=share_item, ConditionExpression="attribute_not_exists(PK)")
    try:
        table.update_item(
            Key=_key(actor["id"], fid),
            UpdateExpression="SET shareTokenHash=:h, shareExpiresAt=:e",
            ConditionExpression="attribute_exists(PK) AND (attribute_not_exists(trashed) OR trashed=:false)",
            ExpressionAttributeValues={":h": token_hash, ":e": expires_at, ":false": False},
        )
    except (BotoCoreError, ClientError):
        try:
            table.delete_item(Key=_share_key(token_hash))
        except (BotoCoreError, ClientError):
            log.exception("Could not remove a staged share record after owner metadata update failed")
        raise
    if previous_hash and previous_hash != token_hash:
        try:
            table.delete_item(Key=_share_key(previous_hash))
        except (BotoCoreError, ClientError):
            log.exception("A rotated share link is invalid, but its expired token record could not be removed")
    return {"token": token, "permission": "viewer", "expiresAt": expires_at}


def revoke_share(actor, fid):
    row = _share_file(actor["id"], fid)
    token_hash = row.get("shareTokenHash")
    if not token_hash:
        return {"access": "restricted"}
    table = db.table()
    table.update_item(
        Key=_key(actor["id"], fid),
        UpdateExpression="REMOVE shareTokenHash, shareExpiresAt",
        ConditionExpression="attribute_exists(PK) AND shareTokenHash=:h",
        ExpressionAttributeValues={":h": token_hash},
    )
    try:
        table.delete_item(Key=_share_key(token_hash))
    except BotoCoreError:
        log.exception("Share access is revoked, but its token record could not be removed")
    return {"access": "restricted"}


def _resolve_share(token):
    token_hash = _share_token_hash(token)
    share = db.get(f"DRIVE_LINK#{token_hash}", "LINK", consistent=True)
    now = int(db.now().timestamp())
    expires_at = _share_expiry(share.get("expiresAt")) if share else None
    if not share or expires_at is None or expires_at <= now:
        raise ApiError(404, "Share link is invalid or expired")
    row = db.get(_owner(share["ownerId"]), f"FILE#{share['fileId']}", consistent=True)
    if (not row or row.get("kind") != "file" or row.get("trashed") or
            row.get("uploadStatus") != "ready" or row.get("shareTokenHash") != token_hash or
            _share_expiry(row.get("shareExpiresAt")) != expires_at):
        raise ApiError(404, "Share link is invalid or expired")
    return row


def _shared_file_info(row):
    return {key: row.get(key) for key in ("fileId", "name", "mimeType", "size", "modifiedAt")}


def public_share(token):
    row = _resolve_share(token)
    return {"file": _shared_file_info(row), "permission": "viewer"}


def public_share_preview(token):
    row = _resolve_share(token)
    mime_type = row.get("mimeType", "")
    safe_types = {
        "application/pdf", "image/jpeg", "image/png", "image/gif", "image/webp",
        "image/bmp", "text/plain", "text/markdown",
    }
    if mime_type not in safe_types:
        raise ApiError(415, "Preview is not supported for this file")
    url = _s3_client().generate_presigned_url("get_object", Params={
        "Bucket": os.environ["DRIVE_BUCKET_NAME"],
        "Key": f"{row['ownerId']}/{row['fileId']}",
        "ResponseContentType": mime_type,
        "ResponseContentDisposition": "inline",
    }, ExpiresIn=SHARE_URL_LIFETIME_SECONDS)
    return {"url": url, "expiresIn": SHARE_URL_LIFETIME_SECONDS}


def public_share_download(token):
    row = _resolve_share(token)
    url = _s3_client().generate_presigned_url("get_object", Params={
        "Bucket": os.environ["DRIVE_BUCKET_NAME"],
        "Key": f"{row['ownerId']}/{row['fileId']}",
        "ResponseContentDisposition": f"attachment; filename*=UTF-8''{urllib.parse.quote(row['name'])}",
    }, ExpiresIn=SHARE_URL_LIFETIME_SECONDS)
    return {"url": url, "expiresIn": SHARE_URL_LIFETIME_SECONDS, "file": _shared_file_info(row)}


def prepare_content_upload(actor, fid):
    row = _get(actor["id"], fid)
    if row.get("trashed"): raise ApiError(404, "File not found")
    if row["kind"] != "file" or not row.get("mimeType", "").startswith("text/"):
        raise ApiError(400, "Only text files can be edited in Cloud Drive")
    url = _s3_client().generate_presigned_url("put_object", Params={
        "Bucket": os.environ["DRIVE_BUCKET_NAME"], "Key": f"{row['ownerId']}/{fid}",
        "ContentType": row["mimeType"]}, ExpiresIn=900)
    return {"uploadUrl": url, "uploadHeaders": {"Content-Type": row["mimeType"]}}
