import hashlib
import json
import os

import boto3

from backend.common import db

_sqs = None
_ses = None


def sqs():
    global _sqs
    if _sqs is None:
        _sqs = boto3.client("sqs")
    return _sqs


def enqueue(user_id, ntype, title, body, idem_key, email=False, link=None):
    """Async notification (in-app always, email optional). Deterministic idempotency key."""
    msg = {"userId": user_id, "type": ntype, "title": title, "body": body, "idemKey": idem_key,
           "email": email, "link": link, "createdAt": db.iso()}
    try:
        sqs().send_message(QueueUrl=os.environ["NOTIFY_QUEUE_URL"], MessageBody=json.dumps(msg))
    except Exception as e:  # notification failure must never fail the business action
        print("notify enqueue failed", e)


def _ses_client():
    global _ses
    if _ses is None:
        _ses = boto3.client("ses")
    return _ses


def process(msg):
    uid, key = msg["userId"], msg["idemKey"]
    h = hashlib.sha1(key.encode()).hexdigest()[:10]
    item = {"PK": f"USER#{uid}", "SK": f"NOTIF#{msg['createdAt']}#{h}", "entityType": "NOTIFICATION",
            "type": msg["type"], "title": msg["title"], "body": msg["body"], "link": msg.get("link"),
            "read": False, "emailRequested": bool(msg.get("email")), "idemKey": key,
            "createdAt": msg["createdAt"], "ttl": int(db.now().timestamp()) + 90 * 86400}
    db.table().put_item(Item=db.to_ddb(item))  # same key => same item => idempotent
    if not msg.get("email"):
        return
    claim = {"PK": f"IDEM#{key}", "SK": "EMAIL", "ttl": int(db.now().timestamp()) + 7 * 86400}
    try:
        db.table().put_item(Item=claim, ConditionExpression="attribute_not_exists(PK)")
    except db.client().exceptions.ConditionalCheckFailedException:
        return  # duplicate delivery: email already sent/claimed
    try:
        prof = db.get(f"USER#{uid}", "PROFILE")
        if not prof or not prof.get("email"):
            return
        _ses_client().send_email(
            Source=os.environ["SES_SENDER"], Destination={"ToAddresses": [prof["email"]]},
            Message={"Subject": {"Data": f"[FindIt] {msg['title']}"},
                     "Body": {"Text": {"Data": msg["body"] + "\n\nOpen FindIt to view details."}}})
        db.table().update_item(Key={"PK": item["PK"], "SK": item["SK"]}, UpdateExpression="SET emailStatus=:s",
                               ExpressionAttributeValues={":s": "SENT"})
    except Exception:
        db.table().delete_item(Key={"PK": claim["PK"], "SK": "EMAIL"})  # release claim -> SQS retry
        raise


def list_for(user, limit=50):
    items = db.query_all(KeyConditionExpression="PK=:p AND begins_with(SK,:s)",
                         ExpressionAttributeValues={":p": f"USER#{user['id']}", ":s": "NOTIF#"},
                         ScanIndexForward=False, Limit=limit, limit=limit)
    return [{k: i.get(k) for k in ("title", "body", "type", "link", "read", "createdAt", "emailStatus")} for i in items]


def mark_all_read(user):
    for i in db.query_all(KeyConditionExpression="PK=:p AND begins_with(SK,:s)",
                          FilterExpression="#r=:f", ExpressionAttributeNames={"#r": "read"},
                          ExpressionAttributeValues={":p": f"USER#{user['id']}", ":s": "NOTIF#", ":f": False}):
        db.table().update_item(Key={"PK": i["PK"], "SK": i["SK"]}, UpdateExpression="SET #r=:t",
                               ExpressionAttributeNames={"#r": "read"}, ExpressionAttributeValues={":t": True})
    return {"ok": True}
