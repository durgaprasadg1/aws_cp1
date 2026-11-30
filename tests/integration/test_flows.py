"""Integration tests against moto (mock AWS). Run: pip install -r backend/requirements-dev.txt && pytest tests/integration"""
import os

import pytest

moto = pytest.importorskip("moto")
import boto3  # noqa: E402

os.environ.update(AWS_DEFAULT_REGION="ap-south-1", AWS_ACCESS_KEY_ID="x", AWS_SECRET_ACCESS_KEY="x",
                  TABLE_NAME="t", AUDIT_TABLE_NAME="a", BUCKET_NAME="b", MATCH_QUEUE_URL="q", NOTIFY_QUEUE_URL="n",
                  ENABLE_LLM_EVAL="false", ENABLE_IMAGE_EMBEDDINGS="false")


@pytest.fixture
def env(monkeypatch):
    with moto.mock_aws():
        d = boto3.client("dynamodb")
        gsis = [{"IndexName": f"GSI{i}", "KeySchema": [{"AttributeName": f"GSI{i}PK", "KeyType": "HASH"},
                                                       {"AttributeName": f"GSI{i}SK", "KeyType": "RANGE"}],
                 "Projection": {"ProjectionType": "ALL"}} for i in (1, 2, 3)]
        attrs = [{"AttributeName": n, "AttributeType": "S"} for n in
                 ["PK", "SK"] + [f"GSI{i}{x}" for i in (1, 2, 3) for x in ("PK", "SK")]]
        d.create_table(TableName="t", BillingMode="PAY_PER_REQUEST", AttributeDefinitions=attrs,
                       KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
                       GlobalSecondaryIndexes=gsis)
        from backend.common import db
        from backend.services import matching, notifications, reports
        monkeypatch.setattr(reports.boto3, "client", lambda *a, **k: type("S", (), {"send_message": lambda *a, **k: {}})())
        monkeypatch.setattr(notifications, "enqueue", lambda *a, **k: None)
        monkeypatch.setattr(db, "audit_table", lambda: None)
        yield


def _user(i):
    return {"id": f"{i:036d}"[-36:], "email": f"u{i}@x.edu", "role": "STUDENT"}


def _body(t="LOST", n="Phone"):
    from backend.common import db
    return {"type": t, "category": "Electronics", "itemName": n, "description": "black phone cracked screen",
            "location": "Library", "lostFoundDate": db.local_day(), "colour": "black"}


def test_daily_limit_is_per_type(env):
    from backend.common.http import ApiError
    from backend.services import reports, users
    u = _user(1); p = users.ensure_profile(u)
    reports.create(u, p, _body("LOST")); reports.create(u, p, _body("LOST"))
    with pytest.raises(ApiError) as e:
        reports.create(u, p, _body("LOST"))
    assert e.value.status == 429
    reports.create(u, p, _body("FOUND"))  # independent limit


def test_match_and_return_flow(env):
    from backend.common.http import ApiError
    from backend.services import matching, reports, returns, users
    owner, finder = _user(1), _user(2)
    po, pf = users.ensure_profile(owner), users.ensure_profile(finder)
    lost = reports.create(owner, po, _body("LOST"))["reportId"]
    found = reports.create(finder, pf, _body("FOUND", "Black phone"))["reportId"]
    assert matching.run(lost)
    with pytest.raises(ApiError) as e:  # only the LOST reporter may confirm
        returns.confirm(finder, pf, {"lostReportId": lost, "foundReportId": found})
    assert e.value.status == 403
    returns.confirm(owner, po, {"lostReportId": lost, "foundReportId": found})
    assert reports.get_item(lost)["status"] == "RETURNED" and reports.get_item(found)["status"] == "RETURNED"
    lb = returns.leaderboard(finder, "all")
    assert lb["entries"][0]["verifiedReturns"] == 1 and lb["me"]["rank"] == 1
    assert "userId" not in lb["entries"][0]
    with pytest.raises(ApiError):  # cannot return twice
        returns.confirm(owner, po, {"lostReportId": lost, "foundReportId": found})
    assert matching.run(lost) == []  # excluded from future matching
