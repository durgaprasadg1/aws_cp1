import re
import traceback

from backend.common import auth
from backend.common.http import ApiError, body_of, log, resp
from backend.services import (admin, cloud_drive, contacts, matching, notifications, reports, returns, uploads, users)

ROUTES = []


def route(method, pattern, admin_only=False, public=False):
    def deco(fn):
        ROUTES.append((method, re.compile("^" + pattern + "$"), fn, admin_only, public))
        return fn
    return deco


# ctx = dict(user, profile, body, q, p)
@route("GET", "/me")
def _me(c): return users.me(c["profile"])
@route("PUT", "/me")
def _upd(c): return users.update_me(c["profile"], c["body"])
@route("POST", "/uploads")
def _up(c): users.assert_can_submit(c["profile"]); return uploads.presign_upload(c["user"], c["body"])
@route("POST", "/reports")
def _create(c): return 201, reports.create(c["user"], c["profile"], c["body"])
@route("GET", "/reports")
def _browse(c): return reports.browse(c["user"], c["q"])
@route("GET", "/me/reports")
def _mine(c): return reports.mine(c["user"], c["q"])
@route("GET", "/reports/([0-9a-f]{32})")
def _rget(c): return reports.get(c["user"], c["p"][0])
@route("PUT", "/reports/([0-9a-f]{32})")
def _rupdate(c): return reports.update(c["user"], c["p"][0], c["body"])
@route("DELETE", "/reports/([0-9a-f]{32})")
def _rdelete(c): return reports.delete(c["user"], c["p"][0])
@route("GET", "/matches")
def _matches(c): return matching.list_for_user(c["user"])
@route("POST", "/matches/([0-9a-f]{32})/([0-9a-f]{32})/dismiss")
def _dismiss(c): return matching.dismiss(c["user"], *c["p"])
@route("POST", "/contacts")
def _ccreate(c): return 201, contacts.create(c["user"], c["profile"], c["body"])
@route("GET", "/contacts")
def _clist(c): return contacts.list_for(c["user"])
@route("GET", "/contacts/([0-9a-f]{32}_[0-9a-f]{32})/messages")
def _cmsgs(c): return contacts.messages(c["user"], c["p"][0])
@route("POST", "/contacts/([0-9a-f]{32}_[0-9a-f]{32})/messages")
def _cpost(c): return contacts.post_message(c["user"], c["p"][0], c["body"])
@route("POST", "/returns")
def _ret(c): return returns.confirm(c["user"], c["profile"], c["body"])
@route("GET", "/me/returns")
def _rhist(c): return returns.history(c["user"])
@route("GET", "/leaderboard")
def _lb(c): return returns.leaderboard(c["user"], c["q"].get("period", "all"))
@route("GET", "/notifications")
def _notifs(c): return notifications.list_for(c["user"])
@route("POST", "/notifications/read")
def _nread(c): return notifications.mark_all_read(c["user"])

# ---- private Cloud Drive ----
@route("GET", "/drive/files")
def _drive_list(c): return cloud_drive.list_files(c["user"], c["q"])
@route("POST", "/drive/folders")
def _drive_folder(c): return 201, cloud_drive.create_folder(c["user"], c["body"])
@route("POST", "/drive/files")
def _drive_file(c): return 201, cloud_drive.create_file(c["user"], c["body"])
@route("POST", "/drive/files/([0-9a-f]{32})/parts")
def _drive_parts(c): return cloud_drive.multipart_part_urls(c["user"], c["p"][0], c["body"])
@route("POST", "/drive/files/([0-9a-f]{32})/complete")
def _drive_complete(c): return cloud_drive.complete_upload(c["user"], c["p"][0], c["body"])
@route("DELETE", "/drive/files/([0-9a-f]{32})/upload")
def _drive_abort_upload(c): return cloud_drive.abort_upload(c["user"], c["p"][0])
@route("POST", "/drive/files/([0-9a-f]{32})/content-upload")
def _drive_content_upload(c): return cloud_drive.prepare_content_upload(c["user"], c["p"][0])
@route("POST", "/drive/files/([0-9a-f]{32})/rename")
def _drive_rename(c): return cloud_drive.rename(c["user"], c["p"][0], c["body"])
@route("POST", "/drive/files/([0-9a-f]{32})/move")
def _drive_move(c): return cloud_drive.move(c["user"], c["p"][0], c["body"])
@route("POST", "/drive/files/([0-9a-f]{32})/star")
def _drive_star(c): return cloud_drive.star(c["user"], c["p"][0], c["body"])
@route("POST", "/drive/files/([0-9a-f]{32})/trash")
def _drive_trash(c): return cloud_drive.trash(c["user"], c["p"][0])
@route("POST", "/drive/files/([0-9a-f]{32})/restore")
def _drive_restore(c): return cloud_drive.restore(c["user"], c["p"][0])
@route("DELETE", "/drive/files/([0-9a-f]{32})")
def _drive_delete(c): return cloud_drive.permanently_delete(c["user"], c["p"][0])
@route("GET", "/drive/files/([0-9a-f]{32})/download")
def _drive_download(c): return cloud_drive.download(c["user"], c["p"][0])
@route("GET", "/drive/files/([0-9a-f]{32})/preview")
def _drive_preview(c): return cloud_drive.preview(c["user"], c["p"][0])
@route("GET", "/drive/files/([0-9a-f]{32})/share")
def _drive_share_status(c): return cloud_drive.share_status(c["user"], c["p"][0])
@route("POST", "/drive/files/([0-9a-f]{32})/share")
def _drive_share_create(c): return cloud_drive.create_share(c["user"], c["p"][0])
@route("DELETE", "/drive/files/([0-9a-f]{32})/share")
def _drive_share_revoke(c): return cloud_drive.revoke_share(c["user"], c["p"][0])
@route("GET", "/drive/shared/([A-Za-z0-9_-]+)", public=True)
def _drive_shared_info(c): return cloud_drive.public_share(c["p"][0])
@route("GET", "/drive/shared/([A-Za-z0-9_-]+)/preview", public=True)
def _drive_shared_preview(c): return cloud_drive.public_share_preview(c["p"][0])
@route("GET", "/drive/shared/([A-Za-z0-9_-]+)/download", public=True)
def _drive_shared_download(c): return cloud_drive.public_share_download(c["p"][0])

# ---- admin (RBAC enforced server-side) ----
@route("GET", "/admin/overview", True)
def _ao(c): return admin.overview()
@route("GET", "/admin/users", True)
def _au(c): return admin.list_users()
@route("POST", "/admin/users/([0-9a-f-]{36})/(warn|restrict|unrestrict|block|unblock|role)", True)
def _aua(c): return admin.user_action(c["user"], c["p"][0], c["p"][1], c["body"])
@route("GET", "/admin/reports", True)
def _ar(c): return admin.list_reports(c["q"])
@route("GET", "/admin/returns", True)
def _aret(c): return admin.return_analysis()
@route("GET", "/admin/fraud", True)
def _af(c): return admin.list_flags()
@route("POST", "/admin/fraud/run", True)
def _afr(c): return admin.fraud_scan()
@route("POST", "/admin/fraud/([A-Z_]+\\.[A-Za-z0-9_.-]+)/review", True)
def _afrev(c): return admin.review_flag(c["user"], c["p"][0], c["body"])
@route("GET", "/admin/audit", True)
def _aa(c): return admin.audit_list()


def handler(event, context):
    try:
        if event["httpMethod"] == "OPTIONS":
            return resp(200, {})
        path = event.get("path") or event.get("requestContext", {}).get("path", "/")
        path = path.rstrip("/") or "/"
        # REST API proxy events normally expose the resource path without the
        # stage. Some API configurations include it in `path`; normalize that
        # form so /prod/drive/files reaches the same Cloud Drive route.
        stage = event.get("requestContext", {}).get("stage")
        stage_prefix = f"/{stage}" if stage else ""
        if stage_prefix and path.startswith(stage_prefix + "/drive/"):
            path = path[len(stage_prefix):]
        for method, rx, fn, admin_only, public in ROUTES:
            m = rx.match(path)
            if m and method == event["httpMethod"]:
                if public:
                    result = fn({"p": m.groups()})
                    response = resp(*result) if isinstance(result, tuple) else resp(200, result)
                    response["headers"]["Cache-Control"] = "no-store"
                    return response
                user = auth.principal(event)
                if admin_only:
                    auth.require_admin(user)
                profile = users.ensure_profile(user)
                users.assert_not_blocked(profile)
                user_ctx = {**user, "displayName": profile.get("displayName", "Member")}
                r = fn({"user": user_ctx, "profile": profile, "body": body_of(event) if method in ("POST", "PUT") else {},
                        "q": event.get("queryStringParameters") or {}, "p": m.groups()})
                return resp(*r) if isinstance(r, tuple) else resp(200, r)
        raise ApiError(404, "Not found")
    except ApiError as e:
        return resp(e.status, {"error": e.message})
    except Exception:
        log.error(traceback.format_exc())  # details stay in CloudWatch; safe error to client
        return resp(500, {"error": "Something went wrong. Please try again."})
