import re
from datetime import date

CATEGORIES = ["Electronics", "Study materials", "Personal accessories", "Clothing",
              "Kitchen/household items", "Other"]
TYPES = ["LOST", "FOUND"]
LIMITS = {"itemName": 80, "description": 1000, "location": 120, "colour": 40, "brand": 60,
          "model": 60, "distinctiveMarks": 300}


class ValidationError(ValueError):
    pass


def _s(body, key, required=False):
    v = body.get(key)
    v = v.strip() if isinstance(v, str) else v
    if v in (None, ""):
        if required:
            raise ValidationError(f"{key} is required")
        return None
    if not isinstance(v, str):
        raise ValidationError(f"{key} must be text")
    if len(v) > LIMITS[key]:
        raise ValidationError(f"{key} must be at most {LIMITS[key]} characters")
    return v


def validate_report(body, user_id, today):
    if not isinstance(body, dict):
        raise ValidationError("Report details must be an object")
    if body.get("type") not in TYPES:
        raise ValidationError("type must be LOST or FOUND")
    if body.get("category") not in CATEGORIES:
        raise ValidationError("invalid category")
    out = {"type": body["type"], "category": body["category"]}
    for k in ("itemName", "description", "location"):
        out[k] = _s(body, k, True)
    for k in ("colour", "brand", "model", "distinctiveMarks"):
        out[k] = _s(body, k)
    try:
        d = date.fromisoformat(str(body.get("lostFoundDate")))
    except ValueError:
        raise ValidationError("lostFoundDate must be YYYY-MM-DD")
    if d > date.fromisoformat(today):
        raise ValidationError("date cannot be in the future")
    if (date.fromisoformat(today) - d).days > 30:
        raise ValidationError("date cannot be older than 30 days")
    out["lostFoundDate"] = d.isoformat()
    key = body.get("imageKey")
    if key:
        if not re.fullmatch(r"uploads/%s/[0-9a-f]{32}\.(jpg|png|webp)" % re.escape(user_id), str(key)):
            raise ValidationError("invalid imageKey")
        out["imageKey"] = key
    return out
