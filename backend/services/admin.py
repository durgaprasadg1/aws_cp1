import os
from collections import Counter
from datetime import timedelta

from boto3.dynamodb.conditions import Key

from backend.common import db
from backend.common.http import ApiError
from backend.services import notifications, reports, users


def _all(pk, **kw):
    return db.query_all(IndexName="GSI3", KeyConditionExpression=Key("GSI3PK").eq(pk), ScanIndexForward=False, **kw)


def audit(admin, target, action, reason):
    """Immutable log in a dedicated table; the Lambda role only has PutItem/Query on it."""
    if not (reason or "").strip():
        raise ApiError(400, "A reason is required")
    ts = db.iso()
    db.audit_table().put_item(
        Item={"PK": f"AUDIT#{ts[:7]}", "SK": f"{ts}#{db.new_id()[:8]}", "adminId": admin["id"],
              "targetUserId": target, "action": action, "reason": reason.strip()[:500], "timestamp": ts},
        ConditionExpression="attribute_not_exists(PK)")


def audit_list(months=3):
    out, t = [], db.now()
    for i in range(months):
        m = (t - timedelta(days=31 * i)).strftime("%Y-%m")
        out += db.query_all(db.audit_table(), KeyConditionExpression=Key("PK").eq(f"AUDIT#{m}"), ScanIndexForward=False)
    seen = {(o["PK"], o["SK"]): o for o in out}
    return sorted(seen.values(), key=lambda o: o["timestamp"], reverse=True)[:200]


def overview():
    reps, usrs, rets = _all("REPORTS"), _all("USERS"), _all("RETURNS")
    by = lambda f: dict(Counter(f(r) for r in reps))
    return {"totals": {"users": len(usrs), "reports": len(reps), "returns": len(rets),
                       "active": sum(r["status"] == "ACTIVE" for r in reps)},
            "byType": by(lambda r: r["type"]), "byStatus": by(lambda r: r["status"]),
            "byCategory": by(lambda r: r["category"]), "byMonth": by(lambda r: r["createdAt"][:7]),
            "returnsByMonth": dict(Counter(r["returnedAt"][:7] for r in rets)),
            "topContributors": [{"userId": u, "name": users.display_name(u), "reports": c}
                                for u, c in Counter(r["userId"] for r in reps).most_common(10)]}


def list_users():
    reps = Counter(r["userId"] for r in _all("REPORTS"))
    rets = Counter(r["foundUserId"] for r in _all("RETURNS"))
    return [{k: u.get(k) for k in ("userId", "email", "displayName", "role", "status", "restrictedUntil", "createdAt",
                                   "lastWarnedAt")} | {"reports": reps.get(u["userId"], 0),
                                                       "verifiedReturns": rets.get(u["userId"], 0)}
            for u in _all("USERS")]


def _set(uid, expr, vals, names=None):
    kw = {"ExpressionAttributeNames": names} if names else {}
    db.table().update_item(Key={"PK": f"USER#{uid}", "SK": "PROFILE"}, UpdateExpression=expr,
                           ConditionExpression="attribute_exists(PK)", ExpressionAttributeValues=vals, **kw)


def user_action(admin, uid, action, body):
    reason = body.get("reason", "")
    if uid == admin["id"] and action in ("block", "restrict"):
        raise ApiError(400, "You cannot act on your own account")
    if not db.get(f"USER#{uid}", "PROFILE"):
        raise ApiError(404, "User not found")
    audit(admin, uid, action.upper(), reason)  # log first: no action without a trace
    if action == "warn":
        _set(uid, "SET lastWarnedAt=:t", {":t": db.iso()})
        notifications.enqueue(uid, "ADMIN_WARNING", "Warning from administrators", reason.strip(),
                              f"warn:{uid}:{db.iso()}", email=True)
    elif action == "restrict":
        hours = max(1, min(int(body.get("hours", 24)), 24 * 90))
        _set(uid, "SET restrictedUntil=:r", {":r": db.iso(db.now() + timedelta(hours=hours))})
    elif action == "unrestrict":
        db.table().update_item(Key={"PK": f"USER#{uid}", "SK": "PROFILE"}, UpdateExpression="REMOVE restrictedUntil")
    elif action in ("block", "unblock"):
        _set(uid, "SET #s=:s", {":s": "BLOCKED" if action == "block" else "ACTIVE"}, {"#s": "status"})
        try:
            if action == "block":
                users.cognito().admin_user_global_sign_out(UserPoolId=users.pool(), Username=uid)
                users.cognito().admin_disable_user(UserPoolId=users.pool(), Username=uid)
            else:
                users.cognito().admin_enable_user(UserPoolId=users.pool(), Username=uid)
        except Exception as e:
            print("cognito update failed", e)
        if action == "block":
            notifications.enqueue(uid, "ACCOUNT_BLOCKED", "Account blocked",
                                  "Your FindIt account was blocked by administrators.", f"block:{uid}:{db.iso()}",
                                  email=True)
    elif action == "role":
        role = body.get("role")
        if role not in ("STUDENT", "FACULTY", "ADMIN"):
            raise ApiError(400, "invalid role")
        c = users.cognito()
        for g in ("STUDENT", "FACULTY", "ADMIN"):
            try:
                c.admin_remove_user_from_group(UserPoolId=users.pool(), Username=uid, GroupName=g)
            except Exception:
                pass
        c.admin_add_user_to_group(UserPoolId=users.pool(), Username=uid, GroupName=role)
        _set(uid, "SET #r=:r", {":r": role}, {"#r": "role"})
    else:
        raise ApiError(404, "Unknown action")
    return {"ok": True}


def list_reports(q):
    out = []
    for r in _all("REPORTS"):
        if any(q.get(k) and r.get(k) != q[k] for k in ("type", "status", "category")):
            continue
        out.append(reports.public_view(r, None, admin=True))
    return out[:300]


def return_analysis():
    rets = _all("RETURNS")
    pairs = Counter((r["foundUserId"], r["lostUserId"]) for r in rets)
    name = users.display_name
    return {"total": len(rets),
            "byReturner": [{"name": name(u), "userId": u, "returns": c}
                           for u, c in Counter(r["foundUserId"] for r in rets).most_common(20)],
            "pairs": [{"returner": name(a), "returnerId": a, "owner": name(b), "ownerId": b, "count": c}
                      for (a, b), c in pairs.most_common(30)],
            "repeatedPairs": sum(1 for c in pairs.values() if c >= 2)}


def fraud_scan():
    """Creates FraudFlags for admin REVIEW only - never auto-accuses or auto-bans."""
    thr = int(os.environ.get("FRAUD_FOUND_THRESHOLD", "5"))
    since = db.iso(db.now() - timedelta(days=30))
    reps, rets, ms = _all("REPORTS"), _all("RETURNS"), _all("MATCHES")
    flags = []
    found = Counter(r["userId"] for r in reps if r["type"] == "FOUND" and r["createdAt"] >= since)
    flags += [("HIGH_FOUND_VOLUME", u, f"{c} FOUND reports in 30 days") for u, c in found.items() if c >= thr]
    flags += [("REPEATED_RETURN_PAIR", f"{a}__{b}", f"{c} returns between the same two users")
              for (a, b), c in Counter((r["foundUserId"], r["lostUserId"]) for r in rets).items() if c >= 2]
    hashes = {}
    for r in reps:
        if r.get("imageHash"):
            hashes.setdefault(r["imageHash"], []).append(r)
    flags += [("REUSED_PHOTO", h[:16], f"same photo used in {len(v)} reports by {len({x['userId'] for x in v})} user(s)")
              for h, v in hashes.items() if len(v) >= 2]
    rej = Counter(m["foundUserId"] for m in ms if m.get("status") == "DISMISSED")
    flags += [("HIGH_REJECTED_MATCHES", u, f"{c} matches dismissed by owners") for u, c in rej.items() if c >= 3]
    created = 0
    for rule, subject, detail in flags:
        try:
            db.table().put_item(Item={"PK": f"FLAG#{rule}.{subject}", "SK": "META", "entityType": "FLAG", "rule": rule,
                                      "subject": subject, "detail": detail, "status": "OPEN", "createdAt": db.iso(),
                                      "GSI3PK": "FLAGS", "GSI3SK": db.iso()},
                                ConditionExpression="attribute_not_exists(PK)")
            created += 1
        except db.client().exceptions.ConditionalCheckFailedException:
            pass
    return {"newFlags": created}


def list_flags():
    return [{k: f.get(k) for k in ("rule", "subject", "detail", "status", "createdAt", "reviewNote")} | {"flagId": f["PK"][5:]}
            for f in _all("FLAGS")]


def review_flag(admin, flag_id, body):
    status = body.get("status")
    if status not in ("REVIEWED", "DISMISSED", "ESCALATED"):
        raise ApiError(400, "invalid status")
    audit(admin, flag_id, f"FLAG_{status}", body.get("reason", ""))
    db.table().update_item(Key={"PK": f"FLAG#{flag_id}", "SK": "META"}, UpdateExpression="SET #s=:s, reviewNote=:n",
                           ConditionExpression="attribute_exists(PK)", ExpressionAttributeNames={"#s": "status"},
                           ExpressionAttributeValues={":s": status, ":n": body["reason"].strip()[:300]})
    return {"ok": True}
