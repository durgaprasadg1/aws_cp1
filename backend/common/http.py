import json
import logging
import os

from backend.common.db import from_ddb

log = logging.getLogger()
log.setLevel(logging.INFO)


class ApiError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


def resp(status, body):
    return {"statusCode": status,
            "headers": {"Content-Type": "application/json",
                        "Access-Control-Allow-Origin": os.environ.get("CORS_ORIGIN", "*"),
                        "Access-Control-Allow-Headers": "Authorization,Content-Type",
                        "Access-Control-Allow-Methods": "GET,POST,PUT,DELETE,OPTIONS"},
            "body": json.dumps(from_ddb(body), default=str)}


def body_of(event):
    try:
        return json.loads(event.get("body") or "{}")
    except ValueError:
        raise ApiError(400, "Invalid JSON body")
