from boto3.dynamodb.conditions import Key

from backend.common import db
from backend.common.http import ApiError
from backend.services import notifications, reports, users


def _meta(cid, user):
    m = db.get(f"CONTACT#{cid}", "META")
    if not m or user["id"] not in (m["lostUserId"], m["foundUserId"]):
        raise ApiError(404, "Conversation not found")
    return m


def _other(m, uid):
    return m["foundUserId"] if uid == m["lostUserId"] else m["lostUserId"]


def create(user, profile, body):
    users.assert_not_blocked(profile)
    lost = reports.get_item(str(body.get("lostReportId")))
    found = reports.get_item(str(body.get("foundReportId")))
    msg = (body.get("message") or "").strip()
    if lost["type"] != "LOST" or found["type"] != "FOUND":
        raise ApiError(400, "Need one LOST and one FOUND report")
    if lost["status"] != "ACTIVE" or found["status"] != "ACTIVE":
        raise ApiError(409, "Both reports must be ACTIVE")
    if user["id"] not in (lost["userId"], found["userId"]) or lost["userId"] == found["userId"]:
        raise ApiError(403, "You can only contact about your own report")
    if not 1 <= len(msg) <= 1000:
        raise ApiError(400, "message must be 1-1000 characters")
    cid = f"{lost['reportId']}_{found['reportId']}"
    ts = db.iso()
    meta = {"PK": f"CONTACT#{cid}", "SK": "META", "entityType": "CONTACT", "contactId": cid,
            "lostReportId": lost["reportId"], "foundReportId": found["reportId"], "lostUserId": lost["userId"],
            "foundUserId": found["userId"], "requesterId": user["id"], "status": "OPEN", "createdAt": ts,
            "GSI3PK": "CONTACTS", "GSI3SK": ts}
    try:
        db.table().put_item(Item=meta, ConditionExpression="attribute_not_exists(PK)")
        for uid in (lost["userId"], found["userId"]):
            db.table().put_item(Item={"PK": f"USER#{uid}", "SK": f"CONTACT#{ts}#{cid}", "contactId": cid})
        other = _other(meta, user["id"])
        notifications.enqueue(other, "CONTACT_REQUEST", "New contact request",
                              "Someone sent a private contact request about a lost/found item.",
                              f"contact:{cid}", email=True, link="/contacts")
    except db.client().exceptions.ConditionalCheckFailedException:
        pass  # existing conversation: just append the message
    post_message(user, cid, {"message": msg}, notify=False)
    return {"contactId": cid}


def list_for(user):
    rows = db.query_all(KeyConditionExpression=Key("PK").eq(f"USER#{user['id']}") & Key("SK").begins_with("CONTACT#"),
                        ScanIndexForward=False)
    out = []
    for r in rows:
        m = db.get(f"CONTACT#{r['contactId']}", "META")
        lost = db.get(f"REPORT#{m['lostReportId']}", "META")
        found = db.get(f"REPORT#{m['foundReportId']}", "META")
        out.append({"contactId": m["contactId"], "createdAt": m["createdAt"], "status": m["status"],
                    "otherParty": users.display_name(_other(m, user["id"])),
                    "iAmLostOwner": m["lostUserId"] == user["id"],
                    "lostReport": reports.public_view(lost, user["id"]),
                    "foundReport": reports.public_view(found, user["id"])})
    return out


def messages(user, cid):
    m = _meta(cid, user)
    items = db.query_all(KeyConditionExpression=Key("PK").eq(f"CONTACT#{cid}") & Key("SK").begins_with("MSG#"))
    return {"meta": {"lostReportId": m["lostReportId"], "foundReportId": m["foundReportId"],
                     "iAmLostOwner": m["lostUserId"] == user["id"]},
            "messages": [{"mine": i["senderId"] == user["id"], "text": i["text"], "createdAt": i["createdAt"]}
                         for i in items]}


def post_message(user, cid, body, notify=True):
    m = _meta(cid, user)
    text = (body.get("message") or "").strip()
    if not 1 <= len(text) <= 1000:
        raise ApiError(400, "message must be 1-1000 characters")
    ts = db.iso()
    db.table().put_item(Item={"PK": f"CONTACT#{cid}", "SK": f"MSG#{ts}#{db.new_id()[:6]}", "senderId": user["id"],
                              "text": text, "createdAt": ts})
    if notify:
        notifications.enqueue(_other(m, user["id"]), "MESSAGE", "New message", "You have a new private message.",
                              f"msg:{cid}:{ts}", email=False, link="/messages?c=" + cid)
    return {"ok": True}
