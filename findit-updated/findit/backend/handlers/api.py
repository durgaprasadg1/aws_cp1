import re
import traceback

from backend.common import auth
from backend.common.http import ApiError, body_of, log, resp
from backend.services import (admin, contacts, drive, matching, notifications, reports, returns, uploads, users)

ROUTES = []


def route(method, pattern, admin_only=False):
    def deco(fn):
        ROUTES.append((method, re.compile("^" + pattern + "$"), fn, admin_only))
        return fn
    return deco


# ctx = dict(user, profile, body, q, p)
@route("GET", "/me")
def _me(c): return users.me(c["profile"])
@route("PUT", "/me")
def _upd(c): return users.update_me(c["profile"], c["body"])
# ---- personal drive (private S3 objects + per-user DynamoDB metadata) ----
@route("GET", "/drive/items")
def _drive_list(c): return drive.list_items(c["user"], c["q"].get("parentId") or None)
@route("POST", "/drive/folders")
def _drive_folder(c): return 201, drive.create_folder(c["user"], c["body"])
@route("POST", "/drive/uploads")
def _drive_upload(c): return drive.create_upload(c["user"], c["body"])
@route("GET", "/drive/files/([0-9a-f]{32})/download")
def _drive_download(c): return drive.download(c["user"], c["p"][0])
@route("PUT", "/drive/items/([0-9a-f]{32})")
def _drive_rename(c): return drive.rename(c["user"], c["p"][0], c["body"])
@route("DELETE", "/drive/items/([0-9a-f]{32})")
def _drive_delete(c): return drive.delete(c["user"], c["p"][0])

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
        user = auth.principal(event)
        path = event["path"].rstrip("/") or "/"
        for method, rx, fn, admin_only in ROUTES:
            m = rx.match(path)
            if m and method == event["httpMethod"]:
                if admin_only:
                    auth.require_admin(user)
                profile = users.ensure_profile(user)
                users.assert_not_blocked(profile)
                r = fn({"user": user, "profile": profile, "body": body_of(event) if method in ("POST", "PUT") else {},
                        "q": event.get("queryStringParameters") or {}, "p": m.groups()})
                return resp(*r) if isinstance(r, tuple) else resp(200, r)
        raise ApiError(404, "Not found")
    except ApiError as e:
        return resp(e.status, {"error": e.message})
    except Exception:
        log.error(traceback.format_exc())  # details stay in CloudWatch; safe error to client
        return resp(500, {"error": "Something went wrong. Please try again."})
