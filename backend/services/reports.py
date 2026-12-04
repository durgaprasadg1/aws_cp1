import json
import os
from datetime import timedelta

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import BotoCoreError, ClientError

from backend.common import db
from backend.common.http import ApiError, log
from backend.common.validation import CATEGORIES, TYPES, ValidationError, validate_report
from backend.services import uploads, users

EXPIRY_DAYS = 30


def daily_limit():
    return int(os.environ.get("DAILY_LIMIT", "2"))


def create(user, profile, body):
    users.assert_can_submit(profile)
    try:
        data = validate_report(body, user["id"], db.local_day())
    except ValidationError as e:
        raise ApiError(400, str(e))
    rid, created = db.new_id(), db.now()
    item = {**data, "PK": f"REPORT#{rid}", "SK": "META", "entityType": "REPORT", "reportId": rid,
            "userId": user["id"], "status": "ACTIVE", "createdAt": db.iso(created),
            "expiresAt": db.iso(created + timedelta(days=EXPIRY_DAYS)),
            "GSI1PK": f"ACTIVE#{data['type']}#{data['category']}", "GSI1SK": db.iso(created),
            "GSI2PK": f"USER#{user['id']}", "GSI2SK": f"REPORT#{db.iso(created)}",
            "GSI3PK": "REPORTS", "GSI3SK": db.iso(created)}
    qkey = {"PK": f"USER#{user['id']}", "SK": f"QUOTA#{db.local_day()}#{data['type']}"}
    try:  # quota consumed ONLY if the report put succeeds, atomically, race-safe
        db.client().transact_write_items(TransactItems=[
            {"Update": {"TableName": db.T(), "Key": qkey,
                        "UpdateExpression": "SET #c = if_not_exists(#c, :z) + :one, #t = :ttl",
                        "ConditionExpression": "attribute_not_exists(#c) OR #c < :max",
                        "ExpressionAttributeNames": {"#c": "count", "#t": "ttl"},
                        "ExpressionAttributeValues": {":z": 0, ":one": 1, ":max": daily_limit(),
                                                      ":ttl": int(created.timestamp()) + 3 * 86400}}},
            {"Put": {"TableName": db.T(), "Item": db.to_ddb(item),
                     "ConditionExpression": "attribute_not_exists(PK)"}}])
    except db.client().exceptions.TransactionCanceledException as e:
        reasons = e.response.get("CancellationReasons", [])
        if reasons and reasons[0].get("Code") == "ConditionalCheckFailed":
            raise ApiError(429, f"Daily limit reached: max {daily_limit()} {data['type']} reports per day.")
        raise ApiError(500, "Could not save the report. Please retry.")
    try:
        boto3.client("sqs").send_message(QueueUrl=os.environ["MATCH_QUEUE_URL"],
                                         MessageBody=json.dumps({"reportId": rid}))
    except Exception as e:
        print("match enqueue failed", e)  # report is safe; admin/retry can re-enqueue
    return {"message": "Report successfully submitted", "reportId": rid}


def _owned_report(user, rid):
    item = get_item(rid)
    if item.get("userId") != user["id"]:
        raise ApiError(403, "You can only change your own reports")
    return item


def _cleanup_image(key):
    if not key:
        return False
    try:
        uploads.s3().delete_object(Bucket=os.environ["BUCKET_NAME"], Key=key)
    except (BotoCoreError, ClientError):
        log.exception("Could not remove a report image after its metadata was updated")
        return True
    return False


def update(user, rid, body):
    item = _owned_report(user, rid)
    if item.get("status") != "ACTIVE":
        raise ApiError(409, "Only active reports can be edited")
    try:
        data = validate_report(body, user["id"], db.local_day())
    except ValidationError as e:
        raise ApiError(400, str(e))
    if data["type"] != item.get("type"):
        raise ApiError(400, "A report type cannot be changed")
    remove_image = body.get("removeImage", False)
    if not isinstance(remove_image, bool):
        raise ApiError(400, "removeImage must be true or false")
    old_image = item.get("imageKey")
    new_image = data.get("imageKey", old_image)
    if remove_image and data.get("imageKey"):
        raise ApiError(400, "Choose either a new image or remove the current image")
    if remove_image:
        new_image = None
    elif data.get("imageKey") and data["imageKey"] != old_image:
        try:
            uploads.s3().head_object(Bucket=os.environ["BUCKET_NAME"], Key=data["imageKey"])
        except ClientError as e:
            if e.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                raise ApiError(400, "The selected image has not finished uploading")
            raise

    now = db.iso()
    values = {f":{key}": value for key, value in data.items() if key != "imageKey" and value is not None}
    values.update({
        ":modified": now,
        ":index": f"ACTIVE#{data['type']}#{data['category']}",
        ":uid": user["id"],
        ":active": "ACTIVE",
    })
    assignments = []
    removals = []
    names = {"#type": "type", "#status": "status", "#modified": "modifiedAt", "#gsi1pk": "GSI1PK"}
    for key, value in data.items():
        if key in ("type", "imageKey"):
            continue
        if value is None:
            removals.append(key)
        else:
            assignments.append(f"#{key}=:{key}")
            names.setdefault(f"#{key}", key)
    assignments.extend(["#type=:type", "#modified=:modified", "#gsi1pk=:index"])
    if data.get("imageKey") and not remove_image:
        values[":imageKey"] = data["imageKey"]
        assignments.append("#imageKey=:imageKey")
        names["#imageKey"] = "imageKey"
        new_image = data["imageKey"]
    expression = "SET " + ", ".join(assignments)
    if remove_image:
        removals.append("#imageKey")
        names["#imageKey"] = "imageKey"
    if removals:
        for key in removals:
            names.setdefault(key if key.startswith("#") else f"#{key}",
                             key[1:] if key.startswith("#") else key)
        expression += " REMOVE " + ", ".join(f"#{key}" if not key.startswith("#") else key for key in removals)
    try:
        db.table().update_item(
            Key={"PK": f"REPORT#{rid}", "SK": "META"},
            UpdateExpression=expression,
            ConditionExpression="userId=:uid AND #status=:active",
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=db.to_ddb(values),
        )
    except ClientError as e:
        if e.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            raise ApiError(409, "This report can no longer be edited")
        raise
    image_cleanup_pending = old_image != new_image and _cleanup_image(old_image)
    updated = {**item, **data, "modifiedAt": now}
    if remove_image:
        updated.pop("imageKey", None)
    elif new_image:
        updated["imageKey"] = new_image
    return {"report": public_view(updated, user["id"]), "imageCleanupPending": image_cleanup_pending}


def delete(user, rid):
    item = _owned_report(user, rid)
    if item.get("status") == "DELETED":
        return {"reportId": rid, "status": "DELETED", "imageCleanupPending": False}
    image_key = item.get("imageKey")
    try:
        db.table().update_item(
            Key={"PK": f"REPORT#{rid}", "SK": "META"},
            UpdateExpression="SET #status=:deleted, deletedAt=:now REMOVE GSI1PK, GSI1SK, imageKey",
            ConditionExpression="userId=:uid AND #status=:current",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":deleted": "DELETED", ":now": db.iso(), ":uid": user["id"],
                                       ":current": item["status"]},
        )
    except ClientError as e:
        if e.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            raise ApiError(409, "This report has already changed")
        raise
    return {"reportId": rid, "status": "DELETED", "imageCleanupPending": _cleanup_image(image_key)}


PUBLIC = ("reportId", "type", "itemName", "category", "description", "lostFoundDate", "location", "colour",
          "brand", "model", "distinctiveMarks", "status", "createdAt", "expiresAt")


def public_view(item, viewer_id=None, admin=False):
    v = {k: item.get(k) for k in PUBLIC}
    v["imageUrl"] = uploads.image_url(item.get("imageKey"))
    v["isMine"] = item.get("userId") == viewer_id
    if admin:
        v["userId"] = item.get("userId")
    return v


def browse(user, q):
    types = [q["type"]] if q.get("type") in TYPES else TYPES
    cats = [q["category"]] if q.get("category") in CATEGORIES else CATEGORIES
    items = []
    for t in types:
        for c in cats:
            items += db.query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"ACTIVE#{t}#{c}"),
                                  ScanIndexForward=False, Limit=40, limit=40)
    text = (q.get("q") or "").lower().strip()
    if text:
        items = [i for i in items if text in " ".join(str(i.get(k, "")) for k in
                 ("itemName", "description", "location", "brand", "colour")).lower()]
    items.sort(key=lambda i: i["createdAt"], reverse=True)
    return [public_view(i, user["id"]) for i in items[:60]]


def get_item(rid):
    it = db.get(f"REPORT#{rid}", "META", consistent=True)
    if not it:
        raise ApiError(404, "Report not found")
    return it


def get(user, rid):
    item = get_item(rid)
    if item.get("status") == "DELETED" and item.get("userId") != user["id"] and user.get("role") != "ADMIN":
        raise ApiError(404, "Report not found")
    return public_view(item, user["id"], user["role"] == "ADMIN")


def mine(user, q):
    items = db.query_all(IndexName="GSI2", KeyConditionExpression=Key("GSI2PK").eq(f"USER#{user['id']}") &
                         Key("GSI2SK").begins_with("REPORT#"), ScanIndexForward=False)
    out = []
    for i in items:
        if q.get("type") and i["type"] != q["type"]:
            continue
        if q.get("status") and i["status"] != q["status"]:
            continue
        if q.get("from") and i["createdAt"][:10] < q["from"]:
            continue
        if q.get("to") and i["createdAt"][:10] > q["to"]:
            continue
        out.append(public_view(i, user["id"]))
    return out


def expire_old():
    cutoff, n = db.iso(db.now() - timedelta(days=EXPIRY_DAYS)), 0
    for t in TYPES:
        for c in CATEGORIES:
            for i in db.query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"ACTIVE#{t}#{c}") &
                                  Key("GSI1SK").lt(cutoff)):
                try:
                    db.table().update_item(
                        Key={"PK": i["PK"], "SK": "META"},
                        UpdateExpression="SET #s=:e, expiredAt=:n REMOVE GSI1PK, GSI1SK",
                        ConditionExpression="#s=:a", ExpressionAttributeNames={"#s": "status"},
                        ExpressionAttributeValues={":e": "EXPIRED", ":a": "ACTIVE", ":n": db.iso()})
                    n += 1
                except db.client().exceptions.ConditionalCheckFailedException:
                    pass
    return n
