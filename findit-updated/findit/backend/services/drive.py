"""Private per-user file and folder storage backed by S3 + DynamoDB metadata."""
import os
import re
import boto3
from boto3.dynamodb.conditions import Key
from backend.common import db
from backend.common.http import ApiError

_s3 = None
MAX_BYTES = 25 * 1024 * 1024
SAFE_NAME = re.compile(r"^[^/\\\x00-\x1f]{1,180}$")


def s3():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3")
    return _s3


def _pk(user):
    return f"USER#{user['id']}"


def _key(item_id):
    return f"DRIVE#{item_id}"


def _name(value):
    value = (value or "").strip()
    if not SAFE_NAME.fullmatch(value) or value in (".", ".."):
        raise ApiError(400, "Name must be 1-180 characters and cannot contain slashes")
    return value


def _items(user):
    result = db.table().query(KeyConditionExpression=Key("PK").eq(_pk(user)) & Key("SK").begins_with("DRIVE#"))
    items = result.get("Items", [])
    while result.get("LastEvaluatedKey"):
        result = db.table().query(KeyConditionExpression=Key("PK").eq(_pk(user)) & Key("SK").begins_with("DRIVE#"),
                                  ExclusiveStartKey=result["LastEvaluatedKey"])
        items.extend(result.get("Items", []))
    return items


def list_items(user, parent_id=None):
    if parent_id:
        _get(user, parent_id, "FOLDER")
    all_items = _items(user)
    items = [x for x in all_items if x.get("parentId") == parent_id]
    items.sort(key=lambda x: (0 if x.get("itemType") == "FOLDER" else 1, x.get("name", "").lower()))
    clean = lambda rows: [{k: v for k, v in x.items() if k not in ("PK", "SK", "s3Key")} for x in rows]
    return {"items": clean(items), "allItems": clean(all_items)}


def _get(user, item_id, expected=None):
    if not re.fullmatch(r"[0-9a-f]{32}", str(item_id or "")):
        raise ApiError(404, "Item not found")
    item = db.get(_pk(user), _key(item_id), consistent=True)
    if not item or (expected and item.get("itemType") != expected):
        raise ApiError(404, "Item not found")
    return item


def create_folder(user, body):
    name = _name(body.get("name"))
    parent_id = body.get("parentId") or None
    if parent_id:
        _get(user, parent_id, "FOLDER")
    for x in _items(user):
        if x.get("parentId") == parent_id and x.get("name", "").casefold() == name.casefold():
            raise ApiError(409, "An item with that name already exists in this folder")
    item_id = db.new_id()
    item = {"PK": _pk(user), "SK": _key(item_id), "entityType": "DRIVE_ITEM", "itemId": item_id,
            "itemType": "FOLDER", "name": name, "parentId": parent_id, "ownerId": user["id"],
            "createdAt": db.iso()}
    db.table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK) AND attribute_not_exists(SK)")
    return {k: v for k, v in item.items() if k not in ("PK", "SK", "entityType", "ownerId")}


def create_upload(user, body):
    name = _name(body.get("name"))
    parent_id = body.get("parentId") or None
    if parent_id:
        _get(user, parent_id, "FOLDER")
    try:
        size = int(body.get("size", 0))
    except (TypeError, ValueError):
        raise ApiError(400, "Invalid file size")
    if size < 1 or size > MAX_BYTES:
        raise ApiError(400, "Files must be between 1 byte and 25 MB")
    content_type = (body.get("contentType") or "application/octet-stream")[:120]
    for x in _items(user):
        if x.get("parentId") == parent_id and x.get("name", "").casefold() == name.casefold():
            raise ApiError(409, "An item with that name already exists in this folder")
    item_id = db.new_id()
    key = f"drive/{user['id']}/{item_id}"
    post = s3().generate_presigned_post(os.environ["BUCKET_NAME"], key,
        Fields={"Content-Type": content_type},
        Conditions=[{"Content-Type": content_type}, ["content-length-range", 1, MAX_BYTES]], ExpiresIn=300)
    item = {"PK": _pk(user), "SK": _key(item_id), "entityType": "DRIVE_ITEM", "itemId": item_id,
            "itemType": "FILE", "name": name, "parentId": parent_id, "ownerId": user["id"],
            "s3Key": key, "size": size, "contentType": content_type, "createdAt": db.iso()}
    db.table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK) AND attribute_not_exists(SK)")
    return {"itemId": item_id, "upload": post}


def download(user, item_id):
    item = _get(user, item_id, "FILE")
    url = s3().generate_presigned_url("get_object", Params={"Bucket": os.environ["BUCKET_NAME"],
        "Key": item["s3Key"], "ResponseContentDisposition": "attachment; filename*=UTF-8''" +
        __import__("urllib.parse", fromlist=["quote"]).quote(item["name"])}, ExpiresIn=300)
    return {"url": url, "name": item["name"]}


def rename(user, item_id, body):
    item = _get(user, item_id)
    name = _name(body.get("name"))
    for x in _items(user):
        if x.get("itemId") != item_id and x.get("parentId") == item.get("parentId") and x.get("name", "").casefold() == name.casefold():
            raise ApiError(409, "An item with that name already exists in this folder")
    db.table().update_item(Key={"PK": _pk(user), "SK": _key(item_id)},
        UpdateExpression="SET #n=:n, updatedAt=:t", ExpressionAttributeNames={"#n": "name"},
        ExpressionAttributeValues={":n": name, ":t": db.iso()})
    return {"itemId": item_id, "name": name}


def delete(user, item_id):
    root = _get(user, item_id)
    all_items = _items(user)
    doomed = {item_id}
    if root.get("itemType") == "FOLDER":
        changed = True
        while changed:
            changed = False
            for item in all_items:
                if item.get("parentId") in doomed and item.get("itemId") not in doomed:
                    doomed.add(item["itemId"]); changed = True
    targets = [x for x in all_items if x.get("itemId") in doomed]
    keys = [{"Key": x["s3Key"]} for x in targets if x.get("s3Key")]
    for start in range(0, len(keys), 1000):
        s3().delete_objects(Bucket=os.environ["BUCKET_NAME"], Delete={"Objects": keys[start:start + 1000], "Quiet": True})
    with db.table().batch_writer() as batch:
        for item in targets:
            batch.delete_item(Key={"PK": item["PK"], "SK": item["SK"]})
    return {"deleted": len(targets)}
