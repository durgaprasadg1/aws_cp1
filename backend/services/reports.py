import json
import os
from datetime import timedelta

import boto3
from boto3.dynamodb.conditions import Key

from backend.common import db
from backend.common.http import ApiError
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
    return public_view(get_item(rid), user["id"], user["role"] == "ADMIN")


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
