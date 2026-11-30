"""Saved answers match form options by meaning, not wording. Option sets are the real Greenhouse EEO lists."""

from __future__ import annotations

import pytest

from pocket_agent.forms.facts import canonicalize, pick_option
from pocket_agent.forms.meaning import choose, topic_for
from pocket_agent.forms.values import present_value, resolve_option

VETERAN = [
    "I am not a protected veteran",
    "I identify as one or more of the classifications of protected veteran",
    "I don't wish to answer",
]
DISABILITY = [
    "Yes, I have a disability, or have had one in the past",
    "No, I do not have a disability and have not had one in the past",
    "I do not want to answer",
]
GENDER = ["Male", "Female", "Decline To Self Identify"]
HISPANIC = ["Yes", "No", "Decline To Self Identify"]
RACE = [
    "American Indian or Alaska Native",
    "Asian",
    "Black or African American",
    "Hispanic or Latino",
    "White",
    "Native Hawaiian or Other Pacific Islander",
    "Two or More Races",
    "Decline To Self Identify",
]
PRONOUNS = ["He/Him", "She/Her", "They/Them", "I prefer not to say"]


def _all_ways(saved: str, options: list[str], key: str, question: str) -> set[str | None]:
    """Every path that writes a saved answer into a choice must agree."""
    return {
        resolve_option(saved, options, key=key),
        resolve_option(saved, options, key=key, question=question),
        resolve_option(saved, options, question=question),
        pick_option(key, saved, options, question),
        pick_option(key, canonicalize(key, saved) or saved, options, question),
    }


@pytest.mark.parametrize("saved", [
    "I am not a veteran", "Not a veteran", "not a veteran", "I'm not a veteran", "Im not a veteran",
    "No", "no", "N", "None", "not a protected veteran", "I am not a protected veteran", "I AM NOT A PROTECTED VETERAN",
    "I’m not a protected veteran", "Not protected veteran", "I have never served in the military", "No military service",
    "I do not identify as a protected veteran", "not_veteran",
])
def test_not_a_veteran_picks_the_greenhouse_negative(saved):
    assert _all_ways(saved, VETERAN, "veteran_status", "Veteran Status") == {"I am not a protected veteran"}


def test_the_reported_bug():
    # Before: resolve_option returned None and the filler asked again.
    assert resolve_option("I am not a veteran", VETERAN) == "I am not a protected veteran"


@pytest.mark.parametrize("saved", [
    "Yes", "I am a protected veteran", "Protected veteran", "protected_veteran",
    "I identify as one or more of the classifications of protected veteran",
])
def test_protected_veteran_picks_the_greenhouse_positive(saved):
    assert _all_ways(saved, VETERAN, "veteran_status", "Veteran Status") == {VETERAN[1]}


@pytest.mark.parametrize("saved", ["I don't wish to answer", "Decline", "Prefer not to say", "I do not want to answer", "decline"])
def test_veteran_decline(saved):
    assert _all_ways(saved, VETERAN, "veteran_status", "Veteran Status") == {"I don't wish to answer"}


@pytest.mark.parametrize("saved", ["I am a veteran but not a protected veteran", "Non-protected veteran", "veteran_not_protected"])
def test_veteran_not_protected_uses_the_standard_negative_when_it_is_the_only_fit(saved):
    assert _all_ways(saved, VETERAN, "veteran_status", "Veteran Status") == {"I am not a protected veteran"}
    finer = ["I am not a veteran", "I am a veteran, but not a protected veteran", "I am a protected veteran"]
    assert resolve_option(saved, finer, key="veteran_status") == "I am a veteran, but not a protected veteran"


@pytest.mark.parametrize("saved", ["I am not a veteran", "No", "not_veteran", "I am not a protected veteran"])
def test_negative_veteran_never_becomes_positive(saved):
    for options in (VETERAN, ["I am a protected veteran", "I am a veteran"], [VETERAN[1]]):
        for picked in _all_ways(saved, options, "veteran_status", "Veteran Status"):
            assert picked is None or "not" in picked.casefold()


@pytest.mark.parametrize("saved", ["Yes", "I am a protected veteran", "protected_veteran"])
def test_positive_veteran_never_becomes_negative(saved):
    for options in (VETERAN, ["I am not a protected veteran", "I am not a veteran"]):
        for picked in _all_ways(saved, options, "veteran_status", "Veteran Status"):
            assert picked is None or "not" not in picked.casefold()


def test_a_veteran_who_does_not_say_protected_is_asked():
    # "I am a veteran" could be either Greenhouse choice. Ask, do not guess.
    assert _all_ways("I am a veteran", VETERAN, "veteran_status", "Veteran Status") == {None}
    assert resolve_option("I am a veteran", ["Yes", "No"], key="veteran_status", question="Are you a veteran?") == "Yes"


def test_yes_no_veteran_questions_follow_the_question():
    protected = "Are you a protected veteran?"
    assert resolve_option("I am not a veteran", ["Yes", "No"], key="veteran_status", question=protected) == "No"
    assert resolve_option("veteran_not_protected", ["Yes", "No"], key="veteran_status", question=protected) == "No"
    assert resolve_option("veteran_not_protected", ["Yes", "No"], key="veteran_status", question="Are you a veteran?") == "Yes"
    assert pick_option("veteran_status", "not_veteran", ["Yes", "No"], protected) == "No"


@pytest.mark.parametrize("saved", [
    "No", "No, I do not have a disability", "I do not have a disability", "I don't have a disability", "None",
    "No, I don't have a disability and have not had one in the past", "Not disabled", "I am not disabled", "no",
])
def test_no_disability(saved):
    assert _all_ways(saved, DISABILITY, "disability_status", "Disability Status") == {DISABILITY[1]}


@pytest.mark.parametrize("saved", ["Yes", "Yes, I have a disability", "I have a disability", "Yes, I have a disability (or previously had one)"])
def test_yes_disability(saved):
    assert _all_ways(saved, DISABILITY, "disability_status", "Disability Status") == {DISABILITY[0]}


@pytest.mark.parametrize("saved", ["I do not want to answer", "I don't wish to answer", "Prefer not to say", "Decline to self-identify"])
def test_disability_decline_is_not_a_no(saved):
    assert _all_ways(saved, DISABILITY, "disability_status", "Disability Status") == {"I do not want to answer"}


@pytest.mark.parametrize(("saved", "expected"), [
    ("Male", "Male"), ("male", "Male"), ("Man", "Male"), ("M", "Male"), ("I am a man", "Male"), ("Cisgender man", "Male"),
    ("Female", "Female"), ("Woman", "Female"), ("F", "Female"), ("I identify as a woman", "Female"),
    ("Decline to self-identify", "Decline To Self Identify"), ("Prefer not to say", "Decline To Self Identify"),
    ("I don't wish to answer", "Decline To Self Identify"),
])
def test_gender(saved, expected):
    assert _all_ways(saved, GENDER, "gender", "Gender") == {expected}


@pytest.mark.parametrize("saved", ["Non-binary", "Nonbinary", "Yes", "No", "Transgender"])
def test_gender_without_a_matching_option_is_asked(saved):
    assert _all_ways(saved, GENDER, "gender", "Gender") == {None}


@pytest.mark.parametrize(("saved", "expected"), [
    ("No", "No"), ("no", "No"), ("Not Hispanic or Latino", "No"), ("I am not Hispanic or Latino", "No"),
    ("Non-Hispanic", "No"), ("No, not Hispanic or Latino", "No"), ("Not Latino", "No"),
    ("Yes", "Yes"), ("Hispanic or Latino", "Yes"), ("I am Hispanic", "Yes"), ("Latina", "Yes"), ("Latinx", "Yes"),
    ("Decline to self-identify", "Decline To Self Identify"), ("Prefer not to answer", "Decline To Self Identify"),
])
def test_hispanic(saved, expected):
    assert _all_ways(saved, HISPANIC, "hispanic", "Are you Hispanic/Latino?") == {expected}


@pytest.mark.parametrize("saved", ["No", "no", "Not Hispanic or Latino", "I am not Hispanic or Latino", "Non-Hispanic"])
def test_no_never_becomes_hispanic_or_latino(saved):
    assert resolve_option(saved, RACE, key="hispanic") != "Hispanic or Latino"
    assert resolve_option(saved, RACE, key="race") != "Hispanic or Latino"
    assert pick_option("hispanic", saved, RACE, "Hispanic or Latino") != "Hispanic or Latino"
    assert resolve_option(saved, ["Hispanic or Latino", "Not Hispanic or Latino"], key="hispanic") == "Not Hispanic or Latino"


@pytest.mark.parametrize(("saved", "expected"), [
    ("Asian", "Asian"), ("asian", "Asian"), ("I am Asian", "Asian"),
    ("Black", "Black or African American"), ("African American", "Black or African American"),
    ("White", "White"), ("Caucasian", "White"), ("White (Not Hispanic or Latino)", "White"),
    ("Hispanic or Latino", "Hispanic or Latino"), ("Latino", "Hispanic or Latino"),
    ("Two or more races", "Two or More Races"), ("Multiracial", "Two or More Races"),
    ("Native Hawaiian", "Native Hawaiian or Other Pacific Islander"), ("Pacific Islander", "Native Hawaiian or Other Pacific Islander"),
    ("American Indian", "American Indian or Alaska Native"), ("Native American", "American Indian or Alaska Native"),
    ("Decline to self-identify", "Decline To Self Identify"), ("Prefer not to say", "Decline To Self Identify"),
])
def test_race(saved, expected):
    assert _all_ways(saved, RACE, "race", "Race") == {expected}


@pytest.mark.parametrize("saved", ["Asian, White", "Asian and White", "No", "Yes", "I am not Asian", "Other"])
def test_race_that_is_not_one_option_is_asked(saved):
    assert _all_ways(saved, RACE, "race", "Race") == {None}


def test_race_with_ethnicity_notes_on_every_option():
    eeo1 = ["White (Not Hispanic or Latino)", "Asian (Not Hispanic or Latino)", "Hispanic or Latino", "Decline To Self Identify"]
    assert resolve_option("White", eeo1, key="race") == "White (Not Hispanic or Latino)"
    assert resolve_option("Asian", eeo1, key="race") == "Asian (Not Hispanic or Latino)"
    assert resolve_option("Hispanic", eeo1, key="race") == "Hispanic or Latino"


def test_specific_asian_options_are_not_guessed():
    assert resolve_option("Asian", ["East Asian", "South Asian"], key="race") is None
    assert resolve_option("East Asian", ["East Asian", "South Asian", "Asian"], key="race") == "East Asian"
    # An answer stored by an earlier version.
    assert pick_option("race", "asian:east asian", ["East Asian", "South Asian"], "Race") == "East Asian"


@pytest.mark.parametrize(("saved", "expected"), [
    ("he/him", "He/Him"), ("He / Him / His", "He/Him"), ("he him", "He/Him"),
    ("she/her/hers", "She/Her"), ("They/Them", "They/Them"), ("Prefer not to say", "I prefer not to say"),
])
def test_pronouns(saved, expected):
    assert _all_ways(saved, PRONOUNS, "pronouns", "Pronouns") == {expected}


AUTH = ["Yes, I am authorized to work in the United States", "No, I am not authorized to work in the United States"]
SPONSOR = ["Yes, I will require sponsorship", "No, I will not require sponsorship"]


@pytest.mark.parametrize(("saved", "expected"), [
    ("Yes", AUTH[0]), ("yes", AUTH[0]), ("Y", AUTH[0]), ("I am authorized to work in the US", AUTH[0]),
    ("I am legally authorized to work without sponsorship", AUTH[0]),
    ("No", AUTH[1]), ("I am not authorized to work in the US", AUTH[1]),
])
def test_work_authorization(saved, expected):
    assert resolve_option(saved, AUTH, key="work_authorization") == expected
    assert resolve_option(saved, AUTH, question="Are you legally authorized to work in the United States?") == expected


@pytest.mark.parametrize(("saved", "expected"), [
    ("Yes", SPONSOR[0]), ("I will require sponsorship", SPONSOR[0]), ("I need visa sponsorship", SPONSOR[0]),
    ("No", SPONSOR[1]), ("I do not require sponsorship", SPONSOR[1]), ("I won't need sponsorship", SPONSOR[1]),
    ("No sponsorship needed", SPONSOR[1]), ("Not required", None),
])
def test_sponsorship(saved, expected):
    assert resolve_option(saved, SPONSOR, key="requires_sponsorship") == expected


def test_sponsorship_statements_without_yes_or_no():
    options = ["I will require sponsorship now or in the future", "I will not require sponsorship now or in the future"]
    assert resolve_option("Yes", options, key="requires_sponsorship") == options[0]
    assert resolve_option("No", options, key="requires_sponsorship") == options[1]
    assert resolve_option("No", ["Yes", "No"], key="requires_sponsorship") == "No"


@pytest.mark.parametrize(("saved", "options", "expected"), [
    ("LinkedIn", ["Internet - LinkedIn", "Referral", "Other"], "Internet - LinkedIn"),
    ("linkedin", ["LinkedIn", "Indeed", "Other"], "LinkedIn"),
    ("Referral", ["Employee Referral", "LinkedIn", "Other"], "Employee Referral"),
    ("A friend referred me", ["Employee Referral", "LinkedIn", "Other"], "Employee Referral"),
    ("referral", ["Online job board", "Referral", "Campus event", "Other"], "Referral"),
    ("job_board", ["Online job board", "Referral", "Campus event", "Other"], "Online job board"),
    ("Career fair", ["Campus event", "LinkedIn", "Other"], "Campus event"),
    ("LinkedIn", ["LinkedIn", "Internet - LinkedIn"], "LinkedIn"),
    ("LinkedIn", ["LinkedIn Jobs", "Internet - LinkedIn"], None),
    ("Indeed", ["LinkedIn", "Referral", "Other"], None),
])
def test_how_did_you_hear(saved, options, expected):
    assert resolve_option(saved, options, key="how_did_you_hear") == expected


def test_a_specific_source_never_becomes_other():
    assert resolve_option("Glassdoor", ["LinkedIn", "Referral", "Other"], key="how_did_you_hear") is None


@pytest.mark.parametrize(("saved", "options", "key", "expected"), [
    ("Yes", ["Yes", "No"], "willing_to_relocate", "Yes"),
    ("Yes, I am willing to relocate", ["Yes", "No"], "willing_to_relocate", "Yes"),
    ("No", ["Yes, I can relocate", "No, I cannot relocate"], "willing_to_relocate", "No, I cannot relocate"),
    ("Yes", ["Yes - Austin only", "Yes - any office", "No"], "willing_to_relocate", None),
])
def test_yes_no_preferences(saved, options, key, expected):
    assert resolve_option(saved, options, key=key) == expected


def test_ties_are_asked():
    assert resolve_option("Prefer not to say", ["I don't wish to answer.", "I do not want to answer", "Yes", "No"], key="veteran_status") is None
    # The saved words themselves settle it.
    assert resolve_option("I don't wish to answer", ["I don't wish to answer.", "I do not want to answer"], key="veteran_status") == "I don't wish to answer."
    assert resolve_option("Decline", ["I don't wish to answer", "I do not want to answer"], key="disability_status") is None
    assert resolve_option("No", ["No", "No, not at this time"], key="requires_sponsorship") == "No"


def test_present_value_does_not_borrow_another_fact():
    # A Hispanic "No" never lands on a race option, even through the fallback that tries every fact.
    assert present_value("No", kind="select", options=RACE, key="hispanic", question="Are you Hispanic/Latino?") == ""
    assert present_value("I am not a veteran", kind="radio", options=VETERAN, key="veteran_status", question="Veteran Status") == VETERAN[0]


def test_topic_inference():
    assert topic_for(None, "Veteran Status") == "veteran_status"
    assert topic_for(None, "", VETERAN) == "veteran_status"
    assert topic_for(None, "", DISABILITY) == "disability_status"
    assert topic_for(None, "", RACE) == "race"
    assert topic_for("city", "Veteran Status") is None  # A known non-topic key is never reinterpreted.
    assert topic_for("q.abc123", "Will you now or in the future require sponsorship?") == "requires_sponsorship"


def test_stored_canonical_values_still_work():
    assert canonicalize("veteran_status", "I'm not a veteran") == "not_veteran"
    assert canonicalize("veteran_status", "I am not a protected veteran") == "not_veteran"
    assert canonicalize("disability_status", "No, I do not have a disability") == "no"
    assert canonicalize("hispanic", "Not Hispanic or Latino") == "no"
    assert canonicalize("gender", "Woman") == "female"
    assert canonicalize("race", "Asian, White") == "race:asian,white"
    assert canonicalize("how_did_you_hear", "Referral") == "referral"
    for stored, options, expected in (
        ("no", DISABILITY, DISABILITY[1]), ("female", GENDER, "Female"), ("no", HISPANIC, "No"),
        ("decline", VETERAN, VETERAN[2]), ("asian", RACE, "Asian"), ("they/them", PRONOUNS, "They/Them"),
    ):
        assert choose({DISABILITY[0]: "disability_status", "Male": "gender", "Yes": "hispanic", VETERAN[0]: "veteran_status",
                       RACE[0]: "race", "He/Him": "pronouns"}[options[0]], stored, options) == expected


def test_greenhouse_eeo_page_fills_differently_worded_saved_answers(tmp_path):
    """The bug end to end: react-select menus that only exist once opened, saved answers in the user's own words."""
    from playwright.sync_api import sync_playwright

    from pocket_agent.forms.catalog import FieldSpec, FormSpec, StepSpec
    from pocket_agent.forms.engine import fill_form
    from pocket_agent.forms.memory import Memory
    from pocket_agent.forms.server import FormServer

    form = FormSpec("gh-eeo-wording", "Fictional Wording Co", "greenhouse", "dev", (
        StepSpec("Voluntary Self-Identification", (
            FieldSpec("gender", "Gender", kind="select", options=tuple(GENDER), widget="react_select"),
            FieldSpec("hispanic", "Are you Hispanic/Latino?", kind="select", options=tuple(HISPANIC), widget="react_select"),
            FieldSpec("veteran_status", "Veteran Status", kind="select", options=tuple(VETERAN), widget="react_select"),
            FieldSpec("disability_status", "Disability Status", kind="select", options=tuple(DISABILITY)),
        )),
    ))
    memory = Memory(tmp_path / "memory.sqlite")
    for key, value in (("gender", "Man"), ("hispanic", "Not Hispanic or Latino"), ("veteran_status", "I am not a veteran"),
                       ("disability_status", "No, I don't have a disability")):
        memory.put(key, value, source="profile", sensitive=True, always_use=True)
    asked = []
    server = FormServer((form,))
    server.start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            run = fill_form(page, server.url(form.id), memory, None, lambda item: asked.append(item.label))
            shown = page.locator(".select__single-value").all_inner_texts()
            disability = page.locator("select").evaluate("el => el.selectedOptions[0].text")
            submits = page.evaluate("() => window.__pocketSubmits || 0")
            browser.close()
    finally:
        server.stop()
    assert asked == []
    assert sorted(shown) == sorted(["Male", "No", "I am not a protected veteran"])
    assert disability == DISABILITY[1]
    assert submits == 0 and run.submits == 0
