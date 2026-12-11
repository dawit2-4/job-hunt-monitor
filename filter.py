"""Job Hunt Monitor — Step 2: junior / EMEA filtering.

Keyword filtering is APPROXIMATE. Step 1 only stores the job *title*
(and its URL), not the full job description, so the filter can only
judge the title. A title like "Software Engineer (Remote, EMEA)"
matches; a title like "Senior Staff Engineer, NYC" does not.

A job is a "match" only when ALL of these are true:
  1. it looks junior (junior / entry-level / new grad / graduate ...),
  2. it looks remote / EMEA-friendly (remote / EMEA / Europe / worldwide ...),
     OR it states visa sponsorship / relocation,
  3. it does NOT look senior (senior / staff / principal / lead ...).

If a title says nothing about level at all ("Software Engineer"),
it is NOT a match — we would rather miss a maybe-junior role than
flood the list with senior ones. Step 3's HTML source gives us
company/location text too, so its titles get filtered the same way.

Usage:
    from filter import is_match, match_reason
    is_match("Junior Software Engineer (Remote, EMEA)")  # True
    match_reason("Senior Staff Engineer, NYC")           # why not
"""

import re

# --- Junior signals -------------------------------------------------------
# Word-boundary matching (\b) so "junior" does not match inside another
# word, and "lead" does not match "leader" / "leading" by accident.
JUNIOR_PATTERNS = [
    r"\bjunior\b",
    r"\bentry[- ]level\b",
    r"\bnew[- ]grad\b",
    r"\bgraduate\b",
    r"\bearly[- ]career\b",
    r"\bintern\b",
    r"\b0[-–]2\s*years?\b",
    r"\b0[-–]3\s*years?\b",
    r"\b1[-–]2\s*years?\b",
]

# --- Senior exclusion signals ---------------------------------------------
# Any one of these disqualifies a job, even if it also says "junior"
# somewhere (e.g. "Senior Engineer to mentor juniors").
SENIOR_PATTERNS = [
    r"\bsenior\b",
    r"\bstaff\b",
    r"\bprincipal\b",
    r"\blead\b",
    r"\bmanager\b",
    r"\bhead of\b",
    r"\bdirector\b",
    r"\bvp\b",
    r"\bchief\b",
    r"\b5\+\s*years?\b",
    r"\b7\+\s*years?\b",
    r"\b10\+\s*years?\b",
    r"\b5[-–]10\s*years?\b",
]

# --- Remote / EMEA signals -------------------------------------------------
REMOTE_EMEA_PATTERNS = [
    r"\bremote\b",
    r"\bemea\b",
    r"\beurope\b",
    r"\beuropean\b",
    r"\bworldwide\b",
    r"\bglobal\b",
    r"\bdistributed\b",
    r"\banywhere\b",
    r"\bwork from home\b",
    r"\bremote[- ]first\b",
]

# --- Sponsorship signals ---------------------------------------------------
# Sponsorship on its own also counts as EMEA-friendly: a company that
# sponsors visas is at least open to hiring from abroad.
SPONSORSHIP_PATTERNS = [
    r"visa sponsorship",
    r"\bsponsorship\b",
    r"\brelocation\b",
    r"\bvisa\b",
]


def _matches_any(text, patterns):
    """True if any regex in `patterns` matches `text` (case-insensitive)."""
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def _first_match(text, patterns):
    """Return the first pattern that matches, or None (for the reason)."""
    for pattern in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return pattern
    return None


def classify(title, extra_text=""):
    """Classify one job title (plus optional extra text, e.g. location).

    Returns a dict:
        {"is_match": bool, "reason": str}
    `reason` always explains the decision in plain words, so the user
    can see *why* a job was kept or dropped.
    """
    text = f"{title} {extra_text}".strip()

    if _matches_any(text, SENIOR_PATTERNS):
        senior = _first_match(text, SENIOR_PATTERNS)
        # Strip the \b word-boundary markers so the reason reads cleanly.
        label = senior.replace("\\b", "").strip()
        return {
            "is_match": False,
            "reason": f"looks senior (matched '{label}')",
        }

    if not _matches_any(text, JUNIOR_PATTERNS):
        return {
            "is_match": False,
            "reason": "no junior signal in the title",
        }

    remote = _matches_any(text, REMOTE_EMEA_PATTERNS)
    sponsored = _matches_any(text, SPONSORSHIP_PATTERNS)

    if remote and sponsored:
        return {"is_match": True, "reason": "junior + remote/EMEA + sponsorship"}
    if remote:
        return {"is_match": True, "reason": "junior + remote/EMEA"}
    if sponsored:
        return {"is_match": True, "reason": "junior + sponsorship stated"}

    return {
        "is_match": False,
        "reason": "junior, but no remote/EMEA or sponsorship signal",
    }


def is_match(title, extra_text=""):
    """True if this job looks like a junior remote/EMEA role."""
    return classify(title, extra_text)["is_match"]


def match_reason(title, extra_text=""):
    """Plain-words reason for the match / no-match decision."""
    return classify(title, extra_text)["reason"]
