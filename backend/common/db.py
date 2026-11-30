import datetime as dt
import os
import uuid
from decimal import Decimal
from zoneinfo import ZoneInfo

import boto3

_res = None


def resource():
    global _res
    if _res is None:
        _res = boto3.resource("dynamodb")
    return _res


def table():
    return resource().Table(os.environ["TABLE_NAME"])


def audit_table():
    return resource().Table(os.environ["AUDIT_TABLE_NAME"])


def client():
    return resource().meta.client  # resource-level client accepts native python types


def T():
    return os.environ["TABLE_NAME"]


def now():
    return dt.datetime.now(dt.timezone.utc)


def iso(t=None):
    return (t or now()).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def new_id():
    return uuid.uuid4().hex


def tz():
    return ZoneInfo(os.environ.get("COLLEGE_TZ", "Asia/Kolkata"))


def local_day(t=None):
    return (t or now()).astimezone(tz()).strftime("%Y-%m-%d")


def local_month(t=None):
    return (t or now()).astimezone(tz()).strftime("%Y-%m")


def to_ddb(o):
    if isinstance(o, float):
        return Decimal(str(o))
    if isinstance(o, dict):
        return {k: to_ddb(v) for k, v in o.items() if v is not None and v != ""}
    if isinstance(o, list):
        return [to_ddb(v) for v in o]
    return o


def from_ddb(o):
    if isinstance(o, Decimal):
        return int(o) if o == o.to_integral_value() else float(o)
    if isinstance(o, dict):
        return {k: from_ddb(v) for k, v in o.items()}
    if isinstance(o, list):
        return [from_ddb(v) for v in o]
    return o


def query_all(tbl=None, limit=None, **kw):
    tbl = tbl or table()
    items = []
    while True:
        r = tbl.query(**kw)
        items += r["Items"]
        if limit and len(items) >= limit:
            return items[:limit]
        if "LastEvaluatedKey" not in r:
            return items
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]


def get(pk, sk, consistent=False):
    return table().get_item(Key={"PK": pk, "SK": sk}, ConsistentRead=consistent).get("Item")
