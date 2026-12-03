from boto3.dynamodb.conditions import Key

from backend.common import db
from backend.common.http import ApiError
from backend.services import notifications, reports, users


def confirm(user, profile, body):
    users.assert_not_blocked(profile)
    lost = reports.get_item(str(body.get("lostReportId")))
    found = reports.get_item(str(body.get("foundReportId")))
    if lost["type"] != "LOST" or found["type"] != "FOUND":
        raise ApiError(400, "Need one LOST and one FOUND report")
    if lost["userId"] != user["id"]:
        raise ApiError(403, "Only the original LOST reporter can confirm recovery")
    if lost["userId"] == found["userId"]:
        raise ApiError(400, "Reports must belong to different users")
    rid, ts, month = db.new_id(), db.iso(), db.local_month()
    fname = users.display_name(found["userId"])
    upd = ("SET #s=:r, returnedAt=:t, returnId=:i REMOVE GSI1PK, GSI1SK")
    names, base = {"#s": "status"}, {":r": "RETURNED", ":t": ts, ":i": rid, ":a": "ACTIVE"}
    tx = [
        {"Update": {"TableName": db.T(), "Key": {"PK": lost["PK"], "SK": "META"}, "UpdateExpression": upd,
                    "ConditionExpression": "#s=:a AND userId=:u", "ExpressionAttributeNames": names,
                    "ExpressionAttributeValues": {**base, ":u": user["id"]}}},
        {"Update": {"TableName": db.T(), "Key": {"PK": found["PK"], "SK": "META"}, "UpdateExpression": upd,
                    "ConditionExpression": "#s=:a", "ExpressionAttributeNames": names,
                    "ExpressionAttributeValues": base}},
        {"Put": {"TableName": db.T(), "Item": {
            "PK": f"RETURN#{rid}", "SK": "META", "entityType": "RETURN", "returnId": rid,
            "lostReportId": lost["reportId"], "foundReportId": found["reportId"], "lostUserId": lost["userId"],
            "foundUserId": found["userId"], "lostItemName": lost["itemName"], "returnedAt": ts,
            "GSI3PK": "RETURNS", "GSI3SK": ts}}},
        {"Put": {"TableName": db.T(), "Item": {"PK": f"USER#{lost['userId']}", "SK": f"RET#{ts}#{rid}",
                                               "returnId": rid, "role": "RECEIVED", "itemName": lost["itemName"],
                                               "returnedAt": ts}}},
        {"Put": {"TableName": db.T(), "Item": {"PK": f"USER#{found['userId']}", "SK": f"RET#{ts}#{rid}",
                                               "returnId": rid, "role": "RETURNED", "itemName": found["itemName"],
                                               "returnedAt": ts}}},
        # +1 verified-return point to the FOUND reporter (all-time + monthly)
        {"Update": {"TableName": db.T(), "Key": {"PK": f"USER#{found['userId']}", "SK": "STATS"},
                    "UpdateExpression": "ADD verifiedReturns :one SET displayName=:n, GSI1PK=:lb, GSI1SK=:sk",
                    "ExpressionAttributeValues": {":one": 1, ":n": fname, ":lb": "LB#ALL",
                                                  ":sk": f"USER#{found['userId']}"}}},
        {"Update": {"TableName": db.T(), "Key": {"PK": f"LBM#{month}", "SK": f"USER#{found['userId']}"},
                    "UpdateExpression": "ADD verifiedReturns :one SET displayName=:n, userId=:u",
                    "ExpressionAttributeValues": {":one": 1, ":n": fname, ":u": found["userId"]}}},
    ]
    try:
        db.client().transact_write_items(TransactItems=tx)
    except db.client().exceptions.TransactionCanceledException:
        raise ApiError(409, "Both reports must still be ACTIVE (already returned or expired?)")
    notifications.enqueue(found["userId"], "RETURN_CONFIRMED", "Return confirmed",
                          f"The owner confirmed recovery of \"{found['itemName']}\". You earned 1 verified-return point.",
                          f"return:{rid}:finder", email=True, link="/leaderboard")
    notifications.enqueue(lost["userId"], "RETURN_CONFIRMED", "Recovery recorded",
                          f"You confirmed recovery of \"{lost['itemName']}\".", f"return:{rid}:owner",
                          email=True, link="/history")
    return {"returnId": rid, "message": "Return confirmed"}


def history(user):
    rows = db.query_all(KeyConditionExpression=Key("PK").eq(f"USER#{user['id']}") & Key("SK").begins_with("RET#"),
                        ScanIndexForward=False)
    return [{k: r.get(k) for k in ("returnId", "role", "itemName", "returnedAt")} for r in rows]


def leaderboard(user, period):
    if period == "monthly":
        rows = db.query_all(KeyConditionExpression=Key("PK").eq(f"LBM#{db.local_month()}"))
        rows = [{"userId": r["userId"], **r} for r in rows]
    else:
        rows = db.query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq("LB#ALL"))
        rows = [{"userId": r["PK"].split("#", 1)[1], **r} for r in rows]
    rows.sort(key=lambda r: (-int(r["verifiedReturns"]), r.get("displayName", "")))
    board = [{"rank": i + 1, "displayName": r.get("displayName", "Member"),
              "verifiedReturns": int(r["verifiedReturns"]), "isMe": r["userId"] == user["id"]}
             for i, r in enumerate(rows)]
    return {"period": period, "entries": board[:50], "me": next((b for b in board if b["isMe"]), None)}
