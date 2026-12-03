"""Seed sample reports for a demo user directly into DynamoDB (bypasses quota; enqueues nothing).
Usage: TABLE_NAME=<table> python scripts/seed.py <userId>"""
import json, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from backend.common import db
from datetime import timedelta

uid = sys.argv[1]
for r in json.loads((pathlib.Path(__file__).parents[1] / "sample_data/sample_reports.json").read_text()):
    rid, t = db.new_id(), db.now()
    db.table().put_item(Item=db.to_ddb({**r, "PK": f"REPORT#{rid}", "SK": "META", "entityType": "REPORT", "reportId": rid,
        "userId": uid, "status": "ACTIVE", "createdAt": db.iso(t), "expiresAt": db.iso(t + timedelta(days=30)),
        "GSI1PK": f"ACTIVE#{r['type']}#{r['category']}", "GSI1SK": db.iso(t), "GSI2PK": f"USER#{uid}",
        "GSI2SK": f"REPORT#{db.iso(t)}", "GSI3PK": "REPORTS", "GSI3SK": db.iso(t)}))
print("seeded")
