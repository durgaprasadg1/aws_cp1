"""Pure, dependency-free matching logic (unit-testable without AWS)."""
import math
import re
from datetime import date

STOP = {"the", "a", "an", "of", "and", "in", "on", "at", "near", "with", "my", "is", "to", "for"}


def tokens(text):
    return {t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if t not in STOP}


def norm(s):
    return " ".join(sorted(tokens(s)))


def jaccard(a, b):
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return None
    return len(ta & tb) / len(ta | tb)


def cosine(u, v):
    if not u or not v or len(u) != len(v):
        return None
    dot = sum(float(x) * float(y) for x, y in zip(u, v))
    nu = math.sqrt(sum(float(x) ** 2 for x in u))
    nv = math.sqrt(sum(float(y) ** 2 for y in v))
    if nu == 0 or nv == 0:
        return None
    return dot / (nu * nv)


def embedding_text(r):
    parts = [r.get("itemName"), r.get("description"), r.get("colour"), r.get("brand"),
             r.get("model"), r.get("distinctiveMarks"), "location: " + (r.get("location") or "")]
    return ". ".join(p for p in parts if p)


def _exact(a, b):
    """1.0 equal, 0.0 contradiction, None if either missing (never penalise missing)."""
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return None
    if na == nb:
        return 1.0
    return 0.5 if (tokens(a) & tokens(b)) else 0.0


def _date_score(a, b):
    try:
        da, db = date.fromisoformat(a), date.fromisoformat(b)
    except Exception:
        return None
    gap = abs((da - db).days)
    return max(0.0, 1.0 - gap / 30.0)


def structured_score(a, b):
    """Returns (score|None, details, contradictions). Weighted over attributes that are present."""
    spec = [("colour", 0.20, _exact(a.get("colour"), b.get("colour"))),
            ("brand", 0.20, _exact(a.get("brand"), b.get("brand"))),
            ("model", 0.15, _exact(a.get("model"), b.get("model"))),
            ("distinctiveMarks", 0.15, jaccard(a.get("distinctiveMarks"), b.get("distinctiveMarks"))),
            ("location", 0.15, jaccard(a.get("location"), b.get("location"))),
            ("date", 0.15, _date_score(a.get("lostFoundDate"), b.get("lostFoundDate")))]
    num = den = 0.0
    details, contradictions = {}, []
    for name, w, s in spec:
        details[name] = None if s is None else round(s, 3)
        if s is None:
            continue
        num += w * s
        den += w
        if s == 0.0 and name in ("colour", "brand", "model"):
            contradictions.append(name)
    if den == 0:
        return None, details, contradictions
    score = num / den
    score = max(0.0, score - 0.15 * len(contradictions))  # penalise contradictions
    return score, details, contradictions


def description_score(a, b):
    c = cosine(a.get("textEmbedding"), b.get("textEmbedding"))
    if c is not None:
        return max(0.0, min(1.0, (c + 1) / 2 if c < 0 else c)), "embedding"
    j = jaccard(embedding_text(a), embedding_text(b))
    return j, "token-overlap-fallback"


def image_score(a, b):
    c = cosine(a.get("imageEmbedding"), b.get("imageEmbedding"))
    if c is None:
        return None
    return max(0.0, min(1.0, c))


def score_pair(a, b, weights):
    """weights: {'image':..,'description':..,'structured':..}. Missing components are skipped
    and the remaining weights renormalised (no faked visual similarity)."""
    img = image_score(a, b)
    desc, desc_mode = description_score(a, b)
    st, details, contra = structured_score(a, b)
    comps = {"image": img, "description": desc, "structured": st}
    num = den = 0.0
    for k, v in comps.items():
        if v is None:
            continue
        num += weights[k] * v
        den += weights[k]
    total = (num / den) if den else 0.0
    return {"total": round(total, 4),
            "components": {k: (None if v is None else round(v, 4)) for k, v in comps.items()},
            "descriptionMode": desc_mode, "imageUsed": img is not None,
            "attributeScores": details, "contradictions": contra}


def rank(source, candidates, weights, min_score=0.0, top_k=5):
    scored = []
    for c in candidates:
        s = score_pair(source, c, weights)
        if s["total"] >= min_score:
            scored.append((s["total"], c, s))
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[:top_k]


def rule_based_evaluation(a, b, s):
    """Deterministic fallback when the LLM is disabled/unavailable. Never invents traits."""
    matching = [k for k, v in s["attributeScores"].items() if v is not None and v >= 0.8]
    missing = [k for k, v in s["attributeScores"].items() if v is None]
    return {"summary": "Possible match based on automated comparison. Ownership is not verified.",
            "possible_match_reasons": [f"{k} is similar" for k in matching],
            "matching_attributes": matching,
            "contradictory_attributes": s["contradictions"],
            "missing_information": missing + ([] if s["imageUsed"] else ["image comparison"]),
            "evaluator": "rules"}
