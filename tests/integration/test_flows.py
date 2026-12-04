"""Integration tests against moto (mock AWS). Run: pip install -r backend/requirements-dev.txt && pytest tests/integration"""
import os

import pytest

moto = pytest.importorskip("moto")
import boto3  # noqa: E402

os.environ.update(AWS_DEFAULT_REGION="ap-south-1", AWS_ACCESS_KEY_ID="x", AWS_SECRET_ACCESS_KEY="x",
                  TABLE_NAME="t", AUDIT_TABLE_NAME="a", BUCKET_NAME="findit-test-bucket", MATCH_QUEUE_URL="q", NOTIFY_QUEUE_URL="n",
                  DRIVE_BUCKET_NAME="drive-test", ENABLE_LLM_EVAL="false", ENABLE_IMAGE_EMBEDDINGS="false")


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
        s3 = boto3.client("s3")
        s3.create_bucket(Bucket="drive-test", CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        from backend.common import db
        from backend.services import cloud_drive, matching, notifications, reports, uploads
        monkeypatch.setattr(cloud_drive, "_s3", s3)
        s3.create_bucket(Bucket="findit-test-bucket", CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        monkeypatch.setattr(uploads, "_s3", s3)
        real_boto3_client = boto3.client
        monkeypatch.setattr(reports.boto3, "client", lambda service, *a, **k:
                            type("S", (), {"send_message": lambda *a, **k: {}})()
                            if service == "sqs" else real_boto3_client(service, *a, **k))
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


def test_report_edit_and_delete_are_owner_scoped_and_remove_active_listing(env):
    from backend.common.http import ApiError
    from backend.services import reports, users
    owner, other = _user(41), _user(42)
    profile = users.ensure_profile(owner)
    report_id = reports.create(owner, profile, _body())["reportId"]
    edited = {**_body(), "itemName": "Updated phone", "colour": ""}
    result = reports.update(owner, report_id, edited)
    assert result["report"]["itemName"] == "Updated phone"
    row = reports.get_item(report_id)
    assert "colour" not in row
    assert row["GSI1PK"] == "ACTIVE#LOST#Electronics"

    with pytest.raises(ApiError) as error:
        reports.update(other, report_id, edited)
    assert error.value.status == 403
    with pytest.raises(ApiError) as error:
        reports.delete(other, report_id)
    assert error.value.status == 403

    deleted = reports.delete(owner, report_id)
    assert deleted["status"] == "DELETED"
    assert "GSI1PK" not in reports.get_item(report_id)
    assert all(item["reportId"] != report_id for item in reports.browse(owner, {}))
    with pytest.raises(ApiError) as error:
        reports.get(other, report_id)
    assert error.value.status == 404
    assert reports.get(owner, report_id)["status"] == "DELETED"


def test_report_image_is_removed_when_owner_removes_or_deletes_it(env):
    from backend.services import reports, users
    owner = _user(43)
    profile = users.ensure_profile(owner)
    image_key = f"uploads/{owner['id']}/" + "a" * 32 + ".png"
    boto3.client("s3").put_object(Bucket="findit-test-bucket", Key=image_key, Body=b"image")
    report_id = reports.create(owner, profile, {**_body(), "imageKey": image_key})["reportId"]
    updated = reports.update(owner, report_id, {**_body(), "removeImage": True})
    assert updated["imageCleanupPending"] is False
    assert "imageKey" not in reports.get_item(report_id)
    assert boto3.client("s3").list_objects_v2(Bucket="findit-test-bucket").get("Contents", []) == []

    boto3.client("s3").put_object(Bucket="findit-test-bucket", Key=image_key, Body=b"image")
    reports.update(owner, report_id, {**_body(), "imageKey": image_key})
    deleted = reports.delete(owner, report_id)
    assert deleted["imageCleanupPending"] is False
    assert "imageKey" not in reports.get_item(report_id)
    assert boto3.client("s3").list_objects_v2(Bucket="findit-test-bucket").get("Contents", []) == []


def test_cloud_drive_persists_nested_metadata_and_s3_content_with_owner_isolation(env, monkeypatch):
    from backend.common.http import ApiError
    from backend.services import cloud_drive

    owner, other = _user(31), _user(32)
    parent = cloud_drive.create_folder(owner, {"name": "Research"})["file"]
    nested = cloud_drive.create_folder(owner, {"name": "Notes", "parentId": parent["fileId"]})["file"]
    content = b"Drive data survives refresh"
    started = cloud_drive.create_file(owner, {
        "name": "summary.txt", "parentId": nested["fileId"], "mimeType": "text/plain", "size": len(content)
    })
    file_id = started["file"]["fileId"]
    cloud_drive._s3.put_object(
        Bucket="drive-test", Key=f"{owner['id']}/{file_id}", Body=content, ContentType="text/plain")
    cloud_drive.complete_upload(owner, file_id, {})

    listing = cloud_drive.list_files(owner, {"view": "my", "parentId": nested["fileId"]})
    assert [file["fileId"] for file in listing["files"]] == [file_id]
    assert listing["breadcrumbs"] == [
        {"fileId": parent["fileId"], "name": "Research"},
        {"fileId": nested["fileId"], "name": "Notes"},
    ]
    assert cloud_drive._s3.get_object(
        Bucket="drive-test", Key=f"{owner['id']}/{file_id}")["Body"].read() == content
    assert cloud_drive.list_files(other, {"view": "my", "parentId": ""})["files"] == []
    with pytest.raises(ApiError) as error:
        cloud_drive.download(other, file_id)
    assert error.value.status == 404

    cloud_drive.star(owner, file_id, {"starred": True})
    assert cloud_drive.list_files(owner, {"view": "starred"})["files"][0]["fileId"] == file_id
    cloud_drive.trash(owner, parent["fileId"])
    assert {file["fileId"] for file in cloud_drive.list_files(owner, {"view": "trash"})["files"]} == {
        parent["fileId"], nested["fileId"], file_id}
    cloud_drive.restore(owner, parent["fileId"])
    assert cloud_drive.list_files(owner, {"view": "my", "parentId": nested["fileId"]})["files"][0]["fileId"] == file_id
    cloud_drive.trash(owner, parent["fileId"])
    cloud_drive.permanently_delete(owner, parent["fileId"])
    assert cloud_drive.list_files(owner, {"view": "trash"})["files"] == []
    with pytest.raises(ApiError):
        cloud_drive.download(owner, file_id)
