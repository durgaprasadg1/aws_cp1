import os

import boto3

from backend.common import db
from backend.common.http import ApiError


def _profile_item(uid, email, role, name=None):
    return {"PK": f"USER#{uid}", "SK": "PROFILE", "entityType": "USER", "userId": uid,
            "email": email, "role": role, "displayName": name or (email.split("@")[0] or "user")[:40],
            "status": "ACTIVE", "createdAt": db.iso(), "GSI3PK": "USERS", "GSI3SK": db.iso()}


def create_profile(uid, email, role, name=None):
    try:
        db.table().put_item(Item=_profile_item(uid, email, role, name),
                            ConditionExpression="attribute_not_exists(PK)")
    except db.client().exceptions.ConditionalCheckFailedException:
        pass


def ensure_profile(user):
    p = db.get(f"USER#{user['id']}", "PROFILE", consistent=True)
    if not p:
        create_profile(user["id"], user["email"], user["role"])
        p = db.get(f"USER#{user['id']}", "PROFILE", consistent=True)
    if p.get("role") != user["role"]:  # keep profile in sync with Cognito group
        db.table().update_item(Key={"PK": p["PK"], "SK": "PROFILE"}, UpdateExpression="SET #r=:r",
                               ExpressionAttributeNames={"#r": "role"}, ExpressionAttributeValues={":r": user["role"]})
        p["role"] = user["role"]
    return p


def assert_not_blocked(p):
    if p.get("status") == "BLOCKED":
        raise ApiError(403, "Your account is blocked. Contact the administrators.")


def assert_can_submit(p):
    assert_not_blocked(p)
    ru = p.get("restrictedUntil")
    if ru and ru > db.iso():
        raise ApiError(403, "Your submissions are temporarily restricted.")


def display_name(uid):
    p = db.get(f"USER#{uid}", "PROFILE")
    return (p or {}).get("displayName", "Member")


def me(p):
    return {k: p.get(k) for k in ("userId", "email", "role", "displayName", "status", "restrictedUntil", "createdAt")}


def update_me(p, body):
    name = (body.get("displayName") or "").strip()
    if not 2 <= len(name) <= 40:
        raise ApiError(400, "displayName must be 2-40 characters")
    db.table().update_item(Key={"PK": p["PK"], "SK": "PROFILE"}, UpdateExpression="SET displayName=:n",
                           ExpressionAttributeValues={":n": name})
    p["displayName"] = name
    return me(p)


def cognito():
    return boto3.client("cognito-idp")


def pool():
    return os.environ["USER_POOL_ID"]
