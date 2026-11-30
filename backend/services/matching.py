import hashlib
import os
from datetime import timedelta

from boto3.dynamodb.conditions import Key

from ai.matching import bedrock_client, scoring
from backend.common import db
from backend.services import notifications, uploads


def weights():
    return {"image": float(os.environ.get("W_IMAGE", "0.35")),
            "description": float(os.environ.get("W_DESCRIPTION", "0.40")),
            "structured": float(os.environ.get("W_STRUCTURED", "0.25"))}


def _ensure_embeddings(r):
    upd, names, vals = [], {}, {}
    if not r.get("textEmbedding"):
        e = bedrock_client.embed_text(scoring.embedding_text(r))
        if e:
            r["textEmbedding"] = e
            upd.append("textEmbedding=:te"); vals[":te"] = e
    if r.get("imageKey") and not r.get("imageEmbedding"):
        try:
            obj = uploads.s3().get_object(Bucket=os.environ["BUCKET_NAME"], Key=r["imageKey"])["Body"].read()
            vals[":ih"] = hashlib.sha256(obj).hexdigest(); upd.append("imageHash=:ih")
            e = bedrock_client.embed_image(obj)
            if e:
                r["imageEmbedding"] = e
                upd.append("imageEmbedding=:ie"); vals[":ie"] = e
        except Exception as ex:
            print("image processing failed", ex)
    if upd:
        db.table().update_item(Key={"PK": r["PK"], "SK": "META"}, UpdateExpression="SET " + ",".join(upd),
                               ExpressionAttributeValues=db.to_ddb(vals))
    return r


def _eligible(src, cand_key):
    """Revalidate against DynamoDB (consistent read) - the GSI is only a candidate hint."""
    c = db.get(cand_key["PK"], "META", consistent=True)
    if not c or c["status"] != "ACTIVE" or c["type"] == src["type"] or c["category"] != src["category"]:
        return None
    if c["userId"] == src["userId"] or c["createdAt"] < db.iso(db.now() - timedelta(days=30)):
        return None
    return c


def run(report_id):
    src = db.get(f"REPORT#{report_id}", "META", consistent=True)
    if not src or src["status"] != "ACTIVE":
        return []
    src = _ensure_embeddings(src)
    opp = "FOUND" if src["type"] == "LOST" else "LOST"
    since = db.iso(db.now() - timedelta(days=30))
    keys = db.query_all(IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"ACTIVE#{opp}#{src['category']}") &
                        Key("GSI1SK").gte(since))
    cands = [c for c in (_eligible(src, k) for k in keys) if c]
    cands = [_ensure_embeddings(c) for c in cands[:200]]
    top = scoring.rank(src, cands, weights(), float(os.environ.get("MATCH_MIN_SCORE", "0.35")),
                       int(os.environ.get("MATCH_TOP_K", "5")))
    saved = []
    for total, cand, s in top:
        lost, found = (src, cand) if src["type"] == "LOST" else (cand, src)
        ev = bedrock_client.evaluate(lost, found, s) or scoring.rule_based_evaluation(lost, found, s)
        m = {"PK": f"REPORT#{lost['reportId']}", "SK": f"MATCH#{found['reportId']}", "entityType": "MATCH",
             "lostReportId": lost["reportId"], "foundReportId": found["reportId"], "lostUserId": lost["userId"],
             "foundUserId": found["userId"], "score": total, "components": s["components"],
             "contradictions": s["contradictions"], "evaluation": ev, "label": "Possible Match",
             "status": "SUGGESTED", "createdAt": db.iso(), "GSI2PK": f"USER#{lost['userId']}",
             "GSI2SK": f"MATCH#{db.iso()}#{found['reportId']}", "GSI3PK": "MATCHES", "GSI3SK": db.iso()}
        try:
            db.table().put_item(Item=db.to_ddb(m), ConditionExpression="attribute_not_exists(PK)")
            new = True
        except db.client().exceptions.ConditionalCheckFailedException:
            new = False
            db.table().update_item(Key={"PK": m["PK"], "SK": m["SK"]},
                                   UpdateExpression="SET score=:s, components=:c, evaluation=:e, updatedAt=:u",
                                   ExpressionAttributeValues=db.to_ddb({":s": total, ":c": s["components"],
                                                                         ":e": ev, ":u": db.iso()}))
        saved.append(m)
        if new:  # no email on LOST creation; email LOST owner only when a FOUND report triggers the match
            notifications.enqueue(
                lost["userId"], "POSSIBLE_MATCH", "Possible match found",
                f"A possible match was found for your lost item \"{lost['itemName']}\". "
                "This is an automated suggestion, not a confirmed match.",
                f"match:{lost['reportId']}:{found['reportId']}", email=(src["type"] == "FOUND"),
                link="/matches")
    return saved


def list_for_user(user, viewer_admin=False):
    from backend.services import reports
    ms = db.query_all(IndexName="GSI2", KeyConditionExpression=Key("GSI2PK").eq(f"USER#{user['id']}") &
                      Key("GSI2SK").begins_with("MATCH#"), ScanIndexForward=False)
    out = []
    for m in ms:
        if m["status"] == "DISMISSED":
            continue
        lost = db.get(m["PK"], "META")
        found = db.get(f"REPORT#{m['foundReportId']}", "META")
        if not found or not lost or found["status"] != "ACTIVE" or lost["status"] != "ACTIVE":
            continue
        out.append({"lostReport": reports.public_view(lost, user["id"]),
                    "foundReport": reports.public_view(found, user["id"]),
                    "score": m["score"], "components": m.get("components"), "label": m["label"],
                    "evaluation": m.get("evaluation"), "status": m["status"], "createdAt": m["createdAt"]})
    return out


def dismiss(user, lost_id, found_id):
    from backend.common.http import ApiError
    try:
        db.table().update_item(Key={"PK": f"REPORT#{lost_id}", "SK": f"MATCH#{found_id}"},
                               UpdateExpression="SET #s=:d, dismissedAt=:t", ConditionExpression="lostUserId=:u",
                               ExpressionAttributeNames={"#s": "status"},
                               ExpressionAttributeValues={":d": "DISMISSED", ":u": user["id"], ":t": db.iso()})
    except db.client().exceptions.ConditionalCheckFailedException:
        raise ApiError(404, "Match not found")
    return {"ok": True}
