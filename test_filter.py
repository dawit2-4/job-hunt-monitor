"""Tests for filter.py — run with:  python -m pytest test_filter.py -v

No database needed: these tests only check the keyword rules
against example titles. If you change a rule in filter.py,
add a test case here first, then change the rule.
"""

import pytest

from filter import classify, is_match

# (title, expected match?, why)
CASES = [
    # --- the examples from the plan --------------------------------------
    ("Junior Software Engineer (Remote, EMEA)", True, "junior + remote/EMEA"),
    ("Senior Staff Engineer NYC", False, "senior wins over everything"),
    # --- junior signals ----------------------------------------------------
    ("New Grad Software Engineer, Remote", True, "new grad + remote"),
    ("Entry-Level Backend Engineer, Remote (EU)", True, "entry-level + remote"),
    ("Graduate Software Engineer - Visa Sponsorship, Berlin", True, "graduate + sponsorship"),
    ("Junior Frontend Developer (Remote, Worldwide)", True, "junior + worldwide"),
    ("Software Engineering Intern, Remote", True, "intern + remote"),
    # --- no junior signal ---------------------------------------------------
    ("Software Engineer", False, "no level mentioned at all"),
    ("Backend Engineer (Remote)", False, "remote but no junior signal"),
    # --- junior but not remote/EMEA -----------------------------------------
    ("Junior Data Analyst, London", False, "junior but office-only, no sponsorship"),
    ("Junior Software Engineer, New York", False, "junior but US-only"),
    # --- senior exclusion ----------------------------------------------------
    ("Lead Engineer mentoring juniors", False, "'lead' disqualifies it"),
    ("Head of Engineering", False, "head of = senior"),
    ("Software Engineer, 5+ years experience", False, "5+ years = senior"),
    ("Principal Software Engineer, Remote", False, "principal = senior"),
    ("Junior Developer wanted - Senior team in Berlin", False, "senior word anywhere disqualifies"),
    # --- sponsorship on its own counts ---------------------------------------
    ("Junior Go Developer - relocation support, Hamburg", True, "junior + relocation"),
]


@pytest.mark.parametrize("title,expected,_why", CASES)
def test_is_match(title, expected, _why):
    assert is_match(title) is expected


def test_reason_explains_the_decision():
    assert "senior" in classify("Senior Engineer, Remote")["reason"]
    assert "junior" in classify("Junior Engineer, Remote")["reason"]
    assert classify("Junior Engineer, Remote")["is_match"] is True


def test_extra_text_counts_too():
    # The HTML crawler passes the listing's location text as extra_text,
    # so a plain title can still match when the location says Remote.
    assert is_match("Junior Software Engineer", extra_text="Remote, EMEA") is True
    assert is_match("Junior Software Engineer", extra_text="New York, onsite") is False
