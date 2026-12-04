import datetime as dt
import hashlib
import os
import unittest
from unittest.mock import MagicMock, patch

from botocore.exceptions import ClientError
from backend.common.http import ApiError
from backend.services import cloud_drive


OWNER = {"id": "owner-1", "email": "owner@example.edu", "displayName": "Owner"}
FILE_ID = "a" * 32
ROW = {"PK": "DRIVE#owner-1", "SK": "FILE#" + FILE_ID, "fileId": FILE_ID,
       "ownerId": "owner-1", "name": "notes.txt", "kind": "file", "mimeType": "text/plain",
       "parentId": "", "size": 8, "trashed": False, "starred": False, "uploadStatus": "ready"}


class CloudDriveTests(unittest.TestCase):
    def setUp(self):
        self.table = MagicMock()
        self.env = patch.dict(os.environ, {"DRIVE_BUCKET_NAME": "drive-test"})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_s3_client_uses_runtime_region_for_presigned_urls(self):
        with patch.dict(os.environ, {"AWS_REGION": "ap-south-1"}), \
             patch.object(cloud_drive, "_s3", None), \
             patch.object(cloud_drive.boto3, "client", return_value=MagicMock()) as client:
            cloud_drive._s3_client()
        _, options = client.call_args
        self.assertEqual(options["region_name"], "ap-south-1")
        self.assertEqual(options["config"].s3["addressing_style"], "virtual")

    def test_create_folder_persists_metadata(self):
        with patch.object(cloud_drive.db, "new_id", return_value=FILE_ID), \
             patch.object(cloud_drive.db, "iso", return_value="now"), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            result = cloud_drive.create_folder(OWNER, {"name": "Research"})
        self.assertEqual(result["file"]["kind"], "folder")
        stored = self.table.put_item.call_args.kwargs["Item"]
        self.assertEqual(stored["name"], "Research")
        self.assertEqual(stored["uploadStatus"], "ready")

    def test_create_file_returns_private_put_url_and_stages_metadata(self):
        s3 = MagicMock()
        s3.generate_presigned_url.return_value = "https://signed-put"
        with patch.object(cloud_drive.db, "new_id", return_value=FILE_ID), \
             patch.object(cloud_drive.db, "iso", return_value="now"), \
             patch.object(cloud_drive.db, "table", return_value=self.table), \
             patch.object(cloud_drive, "_s3_client", return_value=s3):
            result = cloud_drive.create_file(OWNER, {"name": "notes.txt", "mimeType": "text/plain", "size": 8})
        self.assertEqual(result["uploadUrl"], "https://signed-put")
        self.assertEqual(self.table.put_item.call_args.kwargs["Item"]["uploadStatus"], "pending")
        self.assertEqual(s3.generate_presigned_url.call_args.args[0], "put_object")
        self.assertEqual(s3.generate_presigned_url.call_args.kwargs["Params"]["Key"], "owner-1/" + FILE_ID)

    def test_large_file_uses_multipart_upload(self):
        s3 = MagicMock()
        s3.create_multipart_upload.return_value = {"UploadId": "upload-1"}
        with patch.object(cloud_drive.db, "new_id", return_value=FILE_ID), \
             patch.object(cloud_drive.db, "iso", return_value="now"), \
             patch.object(cloud_drive.db, "table", return_value=self.table), \
             patch.object(cloud_drive, "_s3_client", return_value=s3):
            result = cloud_drive.create_file(OWNER, {"name": "large.bin", "size": cloud_drive.SINGLE_PUT_MAX + 1})
        self.assertEqual(result["uploadMode"], "multipart")
        self.assertEqual(result["file"]["fileId"], FILE_ID)
        self.assertEqual(self.table.put_item.call_args.kwargs["Item"]["uploadId"], "upload-1")

    def test_multipart_parts_are_signed_and_completion_syncs_metadata(self):
        size = cloud_drive.MULTIPART_PART_SIZE * 2
        row = dict(ROW, size=size, uploadId="upload-1", multipartPartSize=cloud_drive.MULTIPART_PART_SIZE,
                   uploadStatus="pending")
        s3 = MagicMock()
        s3.generate_presigned_url.side_effect = ["part-1", "part-2"]
        s3.head_object.return_value = {"ContentLength": size}
        with patch.object(cloud_drive, "_get", return_value=row), \
             patch.object(cloud_drive, "_s3_client", return_value=s3), \
             patch.object(cloud_drive.db, "iso", return_value="now"), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            urls = cloud_drive.multipart_part_urls(OWNER, FILE_ID, {"partNumbers": [1, 2]})
            result = cloud_drive.complete_upload(OWNER, FILE_ID, {"parts": [
                {"PartNumber": 2, "ETag": '"two"'}, {"PartNumber": 1, "ETag": '"one"'}]})
        self.assertEqual([part["url"] for part in urls["parts"]], ["part-1", "part-2"])
        self.assertEqual(result["size"], size)
        completed = s3.complete_multipart_upload.call_args.kwargs["MultipartUpload"]["Parts"]
        self.assertEqual([part["PartNumber"] for part in completed], [1, 2])

    def test_abort_pending_multipart_cleans_s3_and_metadata(self):
        s3 = MagicMock()
        pending = dict(ROW, uploadStatus="pending", uploadId="upload-1")
        with patch.object(cloud_drive.db, "get", return_value=pending), \
             patch.object(cloud_drive, "_s3_client", return_value=s3), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            cloud_drive.abort_upload(OWNER, FILE_ID)
        s3.abort_multipart_upload.assert_called_once_with(Bucket="drive-test", Key="owner-1/" + FILE_ID, UploadId="upload-1")
        self.table.delete_item.assert_called_once()

    def test_complete_upload_syncs_s3_size_to_metadata(self):
        s3 = MagicMock()
        s3.head_object.return_value = {"ContentLength": 13}
        with patch.object(cloud_drive, "_get", return_value=ROW), \
             patch.object(cloud_drive, "_s3_client", return_value=s3), \
             patch.object(cloud_drive.db, "iso", return_value="now"), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            result = cloud_drive.complete_upload(OWNER, FILE_ID, {})
        self.assertEqual(result["size"], 13)
        self.assertEqual(self.table.update_item.call_args.kwargs["ExpressionAttributeValues"][":s"], 13)

    def test_rename_move_trash_restore(self):
        row = dict(ROW)
        with patch.object(cloud_drive, "_get", return_value=row), \
             patch.object(cloud_drive, "_children", return_value=[]), \
             patch.object(cloud_drive.db, "iso", return_value="now"), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            cloud_drive.rename(OWNER, FILE_ID, {"name": "renamed.txt"})
            cloud_drive.move(OWNER, FILE_ID, {"parentId": ""})
            cloud_drive.trash(OWNER, FILE_ID)
            row["trashed"] = True
            cloud_drive.restore(OWNER, FILE_ID)
        self.assertEqual(self.table.update_item.call_count, 4)

    def test_download_generates_expiring_signed_get(self):
        s3 = MagicMock()
        s3.generate_presigned_url.return_value = "https://signed-get"
        with patch.object(cloud_drive, "_get", return_value=ROW), \
             patch.object(cloud_drive, "_decorate", return_value={"fileId": FILE_ID}), \
             patch.object(cloud_drive, "_s3_client", return_value=s3), \
             patch.object(cloud_drive.db, "iso", return_value="now"), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            result = cloud_drive.download(OWNER, FILE_ID)
        self.assertEqual(result["url"], "https://signed-get")
        self.assertEqual(result["expiresIn"], 600)

    def test_search_and_recent_order_use_completed_metadata(self):
        rows = [
            dict(ROW, fileId="a" * 32, name="older.txt", size=8, accessedAt="2026-12-01T10:00:00Z"),
            dict(ROW, fileId="b" * 32, name="report.txt", size=21, accessedAt="2026-12-02T10:00:00Z"),
            dict(ROW, fileId="c" * 32, name="Docs", kind="folder", size=0, accessedAt="2026-12-03T10:00:00Z"),
        ]
        with patch.object(cloud_drive, "_owner_rows", return_value=rows), \
             patch.object(cloud_drive, "_decorate", side_effect=lambda row, actor: {"fileId": row["fileId"], "name": row["name"]}):
            recent = cloud_drive.list_files(OWNER, {"recent": "1"})
            searched = cloud_drive.list_files(OWNER, {"q": "report", "parentId": ""})
        self.assertEqual([f["name"] for f in recent["files"]], ["Docs", "report.txt", "older.txt"])
        self.assertNotIn("storageBytes", recent)
        self.assertEqual([f["name"] for f in searched["files"]], ["report.txt"])

    def test_nested_breadcrumbs_are_owner_scoped_and_root_first(self):
        parent_id = "b" * 32
        grandparent_id = "c" * 32
        def lookup(pk, sk, **kwargs):
            if sk == "FILE#" + parent_id:
                return {"fileId": parent_id, "name": "Child", "kind": "folder", "parentId": grandparent_id}
            if sk == "FILE#" + grandparent_id:
                return {"fileId": grandparent_id, "name": "Root", "kind": "folder", "parentId": ""}
            return None
        with patch.object(cloud_drive.db, "get", side_effect=lookup):
            result = cloud_drive._breadcrumbs(OWNER["id"], parent_id)
        self.assertEqual(result, [{"fileId": grandparent_id, "name": "Root"},
                                  {"fileId": parent_id, "name": "Child"}])

    def test_s3_delete_failure_preserves_dynamodb_metadata(self):
        s3 = MagicMock()
        s3.delete_object.side_effect = RuntimeError("S3 unavailable")
        trashed = dict(ROW, trashed=True)
        with patch.object(cloud_drive, "_get", return_value=trashed), \
             patch.object(cloud_drive, "_children", return_value=[]), \
             patch.object(cloud_drive, "_s3_client", return_value=s3), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            with self.assertRaises(RuntimeError):
                cloud_drive.permanently_delete(OWNER, FILE_ID)
        self.table.delete_item.assert_not_called()

    def test_permanent_delete_removes_s3_then_metadata(self):
        s3 = MagicMock()
        trashed = dict(ROW, trashed=True, sharedWith=[])
        with patch.object(cloud_drive, "_get", return_value=trashed), \
             patch.object(cloud_drive, "_children", return_value=[]), \
             patch.object(cloud_drive, "_s3_client", return_value=s3), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            cloud_drive.permanently_delete(OWNER, FILE_ID)
        s3.delete_object.assert_called_once_with(Bucket="drive-test", Key="owner-1/" + FILE_ID)
        self.table.delete_item.assert_called_once()

    def test_abort_upload_cleans_staged_metadata_and_s3(self):
        s3 = MagicMock()
        pending = dict(ROW, uploadStatus="pending")
        with patch.object(cloud_drive.db, "get", return_value=pending), \
             patch.object(cloud_drive, "_s3_client", return_value=s3), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            cloud_drive.abort_upload(OWNER, FILE_ID)
        s3.delete_object.assert_called_once_with(Bucket="drive-test", Key="owner-1/" + FILE_ID)
        self.table.delete_item.assert_called_once()

    def test_failed_or_missing_upload_is_not_marked_complete(self):
        s3 = MagicMock()
        s3.head_object.side_effect = ClientError({"Error": {"Code": "NoSuchKey"}}, "HeadObject")
        with patch.object(cloud_drive, "_get", return_value=ROW), \
             patch.object(cloud_drive, "_s3_client", return_value=s3), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            with self.assertRaises(ApiError) as error:
                cloud_drive.complete_upload(OWNER, FILE_ID, {})
        self.assertEqual(error.exception.status, 409)
        self.table.update_item.assert_not_called()

    def test_empty_drive_returns_empty_files_and_recent_files(self):
        with patch.object(cloud_drive, "_owner_rows", return_value=[]):
            result = cloud_drive.list_files(OWNER, {"view": "my", "parentId": ""})
        self.assertEqual(result["files"], [])
        self.assertEqual(result["recentFiles"], [])
        self.assertEqual(result["breadcrumbs"], [])

    def test_file_lookup_is_scoped_to_the_authenticated_owner(self):
        other = {"id": "other-user"}
        with patch.object(cloud_drive.db, "get", return_value=None) as get:
            with self.assertRaises(ApiError) as error:
                cloud_drive.download(other, FILE_ID)
        self.assertEqual(error.exception.status, 404)
        get.assert_called_once_with("DRIVE#other-user", "FILE#" + FILE_ID, consistent=True)

    def test_parent_ids_and_file_sizes_are_validated(self):
        with self.assertRaises(ApiError):
            cloud_drive._parent(OWNER["id"], "..")
        with self.assertRaises(ApiError):
            cloud_drive.create_file(OWNER, {"name": "invalid.txt", "size": True})

    def test_unknown_drive_views_are_rejected(self):
        with self.assertRaises(ApiError) as error:
            cloud_drive.list_files(OWNER, {"view": "shared"})
        self.assertEqual(error.exception.status, 400)

    def test_create_share_stores_only_a_hash_and_rotates_old_link(self):
        token = "A" * 43
        old_hash = "b" * 64
        row = dict(ROW, shareTokenHash=old_hash, shareExpiresAt=1)
        now = dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc)
        with patch.object(cloud_drive, "_get", return_value=row), \
             patch.object(cloud_drive.secrets, "token_urlsafe", return_value=token), \
             patch.object(cloud_drive.db, "now", return_value=now), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            result = cloud_drive.create_share(OWNER, FILE_ID)
        stored = self.table.put_item.call_args.kwargs["Item"]
        updated = self.table.update_item.call_args.kwargs
        expected_hash = hashlib.sha256(token.encode()).hexdigest()
        self.assertEqual(result["token"], token)
        self.assertEqual(result["expiresAt"], int(now.timestamp()) + cloud_drive.SHARE_LIFETIME_SECONDS)
        self.assertEqual(stored["PK"], "DRIVE_LINK#" + expected_hash)
        self.assertEqual(stored["ttl"], result["expiresAt"])
        self.assertEqual(updated["ExpressionAttributeValues"][":h"], expected_hash)
        self.assertEqual(self.table.delete_item.call_args.kwargs["Key"]["PK"], "DRIVE_LINK#" + old_hash)
        self.assertNotIn(token, repr(stored))

    def test_revoke_share_removes_owner_link_and_token_index(self):
        token_hash = "c" * 64
        with patch.object(cloud_drive, "_get", return_value=dict(ROW, shareTokenHash=token_hash)), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            result = cloud_drive.revoke_share(OWNER, FILE_ID)
        self.assertEqual(result, {"access": "restricted"})
        self.assertIn("REMOVE shareTokenHash, shareExpiresAt", self.table.update_item.call_args.kwargs["UpdateExpression"])
        self.assertEqual(self.table.delete_item.call_args.kwargs["Key"]["PK"], "DRIVE_LINK#" + token_hash)

    def test_failed_share_creation_removes_staged_token_record(self):
        token = "G" * 43
        self.table.update_item.side_effect = ClientError({"Error": {"Code": "InternalServerError"}}, "UpdateItem")
        with patch.object(cloud_drive, "_get", return_value=ROW), \
             patch.object(cloud_drive.secrets, "token_urlsafe", return_value=token), \
             patch.object(cloud_drive.db, "now", return_value=dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc)), \
             patch.object(cloud_drive.db, "table", return_value=self.table):
            with self.assertRaises(ClientError):
                cloud_drive.create_share(OWNER, FILE_ID)
        self.assertEqual(self.table.delete_item.call_args.kwargs["Key"]["PK"], "DRIVE_LINK#" + hashlib.sha256(token.encode()).hexdigest())

    def test_public_share_requires_live_token_and_returns_only_safe_metadata(self):
        token = "D" * 43
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        expires_at = 1_800_000_000
        share = {"ownerId": OWNER["id"], "fileId": FILE_ID, "expiresAt": expires_at}
        file_row = dict(ROW, shareTokenHash=token_hash, shareExpiresAt=expires_at)
        now = dt.datetime.fromtimestamp(expires_at - 10, tz=dt.timezone.utc)
        with patch.object(cloud_drive.db, "get", side_effect=[share, file_row]) as get, \
             patch.object(cloud_drive.db, "now", return_value=now):
            result = cloud_drive.public_share(token)
        self.assertEqual(get.call_args_list[1].args, ("DRIVE#owner-1", "FILE#" + FILE_ID))
        self.assertEqual(result["permission"], "viewer")
        self.assertEqual(result["file"]["name"], ROW["name"])
        self.assertNotIn("ownerId", result["file"])
        self.assertNotIn("shareTokenHash", result["file"])

    def test_expired_or_revoked_public_share_is_not_found(self):
        token = "E" * 43
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        share = {"ownerId": OWNER["id"], "fileId": FILE_ID, "expiresAt": 99}
        with patch.object(cloud_drive.db, "get", return_value=share), \
             patch.object(cloud_drive.db, "now", return_value=dt.datetime.fromtimestamp(100, tz=dt.timezone.utc)):
            with self.assertRaises(ApiError) as expired:
                cloud_drive.public_share(token)
        self.assertEqual(expired.exception.status, 404)

        share["expiresAt"] = 200
        revoked_file = dict(ROW, shareTokenHash="wrong-hash", shareExpiresAt=200)
        with patch.object(cloud_drive.db, "get", side_effect=[share, revoked_file]), \
             patch.object(cloud_drive.db, "now", return_value=dt.datetime.fromtimestamp(100, tz=dt.timezone.utc)):
            with self.assertRaises(ApiError) as revoked:
                cloud_drive.public_share(token)
        self.assertEqual(revoked.exception.status, 404)

    def test_public_download_rechecks_link_and_uses_short_lived_presigned_url(self):
        token = "F" * 43
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        expires_at = 1_800_000_000
        share = {"ownerId": OWNER["id"], "fileId": FILE_ID, "expiresAt": expires_at}
        row = dict(ROW, shareTokenHash=token_hash, shareExpiresAt=expires_at)
        s3 = MagicMock()
        s3.generate_presigned_url.return_value = "https://short-lived"
        with patch.object(cloud_drive.db, "get", side_effect=[share, row]), \
             patch.object(cloud_drive.db, "now", return_value=dt.datetime.fromtimestamp(expires_at - 1, tz=dt.timezone.utc)), \
             patch.object(cloud_drive, "_s3_client", return_value=s3):
            result = cloud_drive.public_share_download(token)
        self.assertEqual(result["url"], "https://short-lived")
        self.assertEqual(result["expiresIn"], 60)
        self.assertEqual(s3.generate_presigned_url.call_args.kwargs["Params"]["Key"], "owner-1/" + FILE_ID)
        self.assertEqual(s3.generate_presigned_url.call_args.kwargs["ExpiresIn"], 60)


if __name__ == "__main__":
    unittest.main()
