import json
import unittest
from unittest.mock import patch

from backend.handlers import api


UID = "a" * 32
USER = {"id": "user-1", "email": "user@example.edu", "role": "STUDENT"}
PROFILE = {"userId": "user-1", "displayName": "Tester", "role": "STUDENT", "status": "ACTIVE"}


def event(method, path, body=None, query=None, stage=None):
    return {"httpMethod": method, "path": path, "body": json.dumps(body) if body is not None else None,
            "queryStringParameters": query or {}, "requestContext": {
                "stage": stage, "authorizer": {"claims": {"sub": "user-1"}}}}


class CloudDriveApiRouteTests(unittest.TestCase):
    def setUp(self):
        self.auth = patch.object(api.auth, "principal", return_value=USER)
        self.profile = patch.object(api.users, "ensure_profile", return_value=PROFILE)
        self.blocked = patch.object(api.users, "assert_not_blocked")
        self.auth.start(); self.profile.start(); self.blocked.start()
        self.addCleanup(self.auth.stop); self.addCleanup(self.profile.stop); self.addCleanup(self.blocked.stop)

    def test_get_root_passes_parent_query_to_drive_service(self):
        with patch.object(api.cloud_drive, "list_files", return_value={"files": [], "recentFiles": []}) as call:
            response = api.handler(event("GET", "/drive/files", query={"view": "my", "parentId": ""}), None)
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(call.call_args.args[1]["parentId"], "")

    def test_stage_prefixed_cloud_drive_path_matches_lambda_route(self):
        with patch.object(api.cloud_drive, "list_files", return_value={"files": [], "recentFiles": []}) as call:
            response = api.handler(event("GET", "/prod/drive/files", query={"view": "my", "parentId": ""}, stage="prod"), None)
        self.assertEqual(response["statusCode"], 200)
        call.assert_called_once()

    def test_create_folder_routes_post_to_folder_service(self):
        with patch.object(api.cloud_drive, "create_folder", return_value={"file": {"kind": "folder"}}) as call:
            response = api.handler(event("POST", "/drive/folders", {"name": "Docs"}), None)
        self.assertEqual(response["statusCode"], 201)
        self.assertEqual(call.call_args.args[1]["name"], "Docs")

    def test_file_upload_and_text_save_routes_match(self):
        with patch.object(api.cloud_drive, "create_file", return_value={"uploadUrl": "signed"}) as create:
            response = api.handler(event("POST", "/drive/files", {"name": "a.txt", "size": 0}), None)
        self.assertEqual(response["statusCode"], 201)
        self.assertEqual(create.call_count, 1)
        with patch.object(api.cloud_drive, "prepare_content_upload", return_value={"uploadUrl": "signed"}) as prepare:
            response = api.handler(event("POST", f"/drive/files/{UID}/content-upload", {}), None)
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(prepare.call_args.args[1], UID)

    def test_multipart_parts_route_matches_frontend_path(self):
        with patch.object(api.cloud_drive, "multipart_part_urls", return_value={"parts": []}) as call:
            response = api.handler(event("POST", f"/drive/files/{UID}/parts", {"partNumbers": [1]}), None)
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(call.call_args.args[1], UID)
        self.assertEqual(call.call_args.args[2], {"partNumbers": [1]})

    def test_download_and_delete_routes_match(self):
        with patch.object(api.cloud_drive, "download", return_value={"url": "signed"}) as download:
            response = api.handler(event("GET", f"/drive/files/{UID}/download"), None)
        self.assertEqual(response["statusCode"], 200)
        download.assert_called_once()
        with patch.object(api.cloud_drive, "permanently_delete", return_value={"deleted": True}) as delete:
            response = api.handler(event("DELETE", f"/drive/files/{UID}"), None)
        self.assertEqual(response["statusCode"], 200)
        delete.assert_called_once()

    def test_report_update_and_delete_route_to_owner_scoped_services(self):
        body = {"type": "LOST", "itemName": "Phone"}
        with patch.object(api.reports, "update", return_value={"report": {"itemName": "Phone"}}) as update:
            response = api.handler(event("PUT", f"/reports/{UID}", body), None)
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(update.call_args.args[1:], (UID, body))

        with patch.object(api.reports, "delete", return_value={"status": "DELETED"}) as delete:
            response = api.handler(event("DELETE", f"/reports/{UID}"), None)
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(delete.call_args.args[1], UID)

    def test_owner_share_routes_use_authenticated_drive_file(self):
        with patch.object(api.cloud_drive, "share_status", return_value={"access": "restricted"}) as status:
            response = api.handler(event("GET", f"/drive/files/{UID}/share"), None)
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(status.call_args.args[1], UID)

        with patch.object(api.cloud_drive, "create_share", return_value={"token": "token"}) as create:
            response = api.handler(event("POST", f"/drive/files/{UID}/share", {}), None)
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(create.call_args.args[1], UID)

        with patch.object(api.cloud_drive, "revoke_share", return_value={"access": "restricted"}) as revoke:
            response = api.handler(event("DELETE", f"/drive/files/{UID}/share"), None)
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(revoke.call_args.args[1], UID)

    def test_public_share_read_routes_bypass_cognito_and_disable_caching(self):
        token = "A" * 43
        routes = [
            (f"/prod/drive/shared/{token}", "public_share"),
            (f"/drive/shared/{token}/preview", "public_share_preview"),
            (f"/drive/shared/{token}/download", "public_share_download"),
        ]
        for path, service_method in routes:
            with self.subTest(path=path), patch.object(api.cloud_drive, service_method, return_value={"file": {}}) as call:
                response = api.handler(event("GET", path, stage="prod" if path.startswith("/prod/") else None), None)
                self.assertEqual(response["statusCode"], 200)
                self.assertEqual(response["headers"]["Cache-Control"], "no-store")
                call.assert_called_once_with(token)
        api.auth.principal.assert_not_called()
        api.users.ensure_profile.assert_not_called()

    def test_owner_share_routes_still_require_cognito(self):
        from backend.common.http import ApiError
        with patch.object(api.auth, "principal", side_effect=ApiError(401, "Unauthorized")), \
             patch.object(api.cloud_drive, "create_share") as create:
            response = api.handler(event("POST", f"/drive/files/{UID}/share", {}), None)
        self.assertEqual(response["statusCode"], 401)
        create.assert_not_called()

    def test_unknown_drive_endpoint_is_not_silently_accepted(self):
        response = api.handler(event("GET", "/drive/not-a-route"), None)
        self.assertEqual(response["statusCode"], 404)

    def test_drive_routes_require_a_cognito_principal(self):
        from backend.common.http import ApiError
        with patch.object(api.auth, "principal", side_effect=ApiError(401, "Unauthorized")):
            response = api.handler(event("GET", "/drive/files"), None)
        self.assertEqual(response["statusCode"], 401)


if __name__ == "__main__":
    unittest.main()
