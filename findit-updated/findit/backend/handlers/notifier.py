import json
import traceback

from backend.services import notifications


def handler(event, context):
    failures = []
    for rec in event["Records"]:
        try:
            notifications.process(json.loads(rec["body"]))
        except Exception:
            print(traceback.format_exc())
            failures.append({"itemIdentifier": rec["messageId"]})
    return {"batchItemFailures": failures}
