import json
import traceback

from backend.services import matching


def handler(event, context):
    failures = []
    for rec in event["Records"]:
        try:
            matching.run(json.loads(rec["body"])["reportId"])
        except Exception:
            print(traceback.format_exc())
            failures.append({"itemIdentifier": rec["messageId"]})
    return {"batchItemFailures": failures}  # failed messages retry, then land in the DLQ
