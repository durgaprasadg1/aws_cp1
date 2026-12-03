import re

from backend.common.http import ApiError


def principal(event):
    """userId/email/role come ONLY from the verified Cognito authorizer claims."""
    try:
        c = event["requestContext"]["authorizer"]["claims"]
    except KeyError:
        raise ApiError(401, "Unauthorized")
    groups = set(re.findall(r"[A-Z]+", str(c.get("cognito:groups", ""))))
    role = "ADMIN" if "ADMIN" in groups else "FACULTY" if "FACULTY" in groups else "STUDENT"
    return {"id": c["sub"], "email": c.get("email", ""), "role": role}


def require_admin(user):
    if user["role"] != "ADMIN":
        raise ApiError(403, "Admin access required")
