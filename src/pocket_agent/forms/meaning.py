"""What a saved answer or an option means, so a choice is matched by meaning, not wording.

"Not a veteran", "I am not a veteran", and "No" all mean the same thing as the option
"I am not a protected veteran". Each topic maps text to a small set of meanings.
An option is picked only when it is the single best fit. A tie, or no fit, is None,
and the caller asks the user. Negation is read before anything else, so a negative
answer can never land on the positive option and the reverse.
"""

from __future__ import annotations

import re

TOPICS = frozenset({
    "veteran_status", "disability_status", "gender", "hispanic", "race", "pronouns",
    "work_authorization", "requires_sponsorship", "how_did_you_hear", "willing_to_relocate", "remote_ok",
})
_POLAR = frozenset({"work_authorization", "requires_sponsorship", "willing_to_relocate", "remote_ok"})

_CONTRACTIONS = (
    (r"\bi'm\b", "i am"), (r"\bim\b", "i am"), (r"\bdon't\b|\bdont\b", "do not"), (r"\bdoesn't\b|\bdoesnt\b", "does not"),
    (r"\bdidn't\b|\bdidnt\b", "did not"), (r"\bwon't\b|\bwont\b", "will not"), (r"\bcan't\b|\bcant\b", "cannot"),
    (r"\bisn't\b", "is not"), (r"\baren't\b", "are not"), (r"\bhaven't\b|\bhavent\b", "have not"),
    (r"\bhasn't\b", "has not"), (r"\bwouldn't\b", "would not"), (r"\bi've\b", "i have"),
)
_EMPTY = {"", "select", "select one", "select an option", "choose", "choose one", "please select", "-", "—"}
_DECLINE = re.compile(
    r"\b(decline|declined|prefer not|rather not|choose not|chose not|not wish|do not want to (answer|disclose|say|identify|self identify)|"
    r"not to (answer|disclose|say)|wish not|not disclose|no answer|not specified|undisclosed)\b"
)
_NEGATION = re.compile(r"\b(not|no|never|non|none|nor|neither|cannot|unable|without)\b")
_YES_WORDS = {"yes", "y", "true"}
_NO_WORDS = {"no", "n", "false", "none"}


def norm(text: str) -> str:
    """Lowercase words with contractions spelled out. "Non-Protected" -> "non protected"."""
    folded = (text or "").casefold().replace("’", "'").replace("‘", "'")
    for pattern, replacement in _CONTRACTIONS:
        folded = re.sub(pattern, replacement, folded)
    return " ".join(re.sub(r"[^a-z0-9/']+", " ", folded).replace("'", "").split())


def _lead(flat: str) -> str | None:
    """A leading Yes or No: "No, I do not have a disability" is a no."""
    first = flat.split(" ", 1)[0] if flat else ""
    if first in _YES_WORDS:
        return "yes"
    if first in _NO_WORDS:
        return "no"
    return None


def is_decline(text: str) -> bool:
    return bool(_DECLINE.search(norm(text)))


def is_empty(option: str) -> bool:
    return norm(option) in _EMPTY or (option or "").strip() in _EMPTY


# --- topic ------------------------------------------------------------------

_OPTION_TOPICS = (
    ("veteran_status", re.compile(r"\bveterans?\b")),
    ("disability_status", re.compile(r"\bdisabilit|\bdisabled\b")),
    ("requires_sponsorship", re.compile(r"\bsponsor")),
    ("work_authorization", re.compile(r"\bauthori[sz]ed\b|\bauthori[sz]ation\b")),
    ("pronouns", re.compile(r"\b(he/him|she/her|they/them)\b")),
)
_RACE_WORD = re.compile(r"\b(asian|white|black|african|pacific|hawaiian|american indian|alaska|two or more|multiracial)\b")


def topic_for(key: str | None, question: str = "", options: list[str] | tuple[str, ...] = ()) -> str | None:
    """The topic of a question: its key when that is a topic, else the label, else what its options talk about."""
    if key in TOPICS:
        return key
    if key and key not in {"unknown"} and not key.startswith("q."):
        # A known non-topic key (city, school, ...) is never reinterpreted.
        return None
    if question:
        from pocket_agent.forms.policy import sensitive_key

        named = sensitive_key(question, list(options))
        if named in TOPICS:
            return named
        flat = norm(question)
        if re.search(r"\bsponsor", flat):
            return "requires_sponsorship"
        if re.search(r"\bauthori[sz]ed\b.*\bwork\b|\bwork authori[sz]ation\b|\beligible to work\b", flat):
            return "work_authorization"
        if re.search(r"\bhow did you (hear|find|learn)\b|\bhear about\b|\breferral source\b", flat):
            return "how_did_you_hear"
    texts = [norm(option) for option in options if not is_empty(option)]
    found = {topic for topic, pattern in _OPTION_TOPICS if any(pattern.search(text) for text in texts)}
    if len(found) == 1:
        return found.pop()
    if not found and sum(bool(_RACE_WORD.search(text)) for text in texts) >= 2:
        return "race"
    return None


# --- meaning of one text, per topic -----------------------------------------

def _veteran(flat: str, question: str = "") -> str | None:
    if re.search(r"\bnon ?protected veteran|\bunprotected veteran|\bveteran\b.{0,40}\bbut\b.{0,30}\bnot\b.{0,20}\bprotected\b", flat):
        return "veteran_not_protected"
    lead = _lead(flat)
    if lead == "no" or (lead is None and _NEGATION.search(flat) and re.search(r"\b(veteran|served|military|armed|protected)\b", flat)):
        return "not_veteran"
    if lead == "yes":
        return "protected_veteran"
    if re.search(r"\bprotected veteran|\bclassifications? of protected\b|\bidentify as one or more\b", flat):
        return "protected_veteran"
    if re.search(r"\b(i am a veteran|veteran|i served|served in the (military|armed forces))\b", flat):
        # A veteran who does not say "protected" could be either; only "are you a veteran?" can take it.
        return "veteran"
    return None


def _disability(flat: str) -> str | None:
    lead = _lead(flat)
    if lead:
        return lead
    if not re.search(r"\bdisab", flat):
        return None
    return "no" if _NEGATION.search(flat) else "yes"


def _gender(flat: str) -> str | None:
    filler = {"i", "am", "a", "an", "identify", "as", "my", "gender", "is", "cisgender", "cis"}
    words = [word for word in flat.split() if word not in filler]
    if words in (["male"], ["man"], ["m"], ["men"]):
        return "male"
    if words in (["female"], ["woman"], ["f"], ["w"], ["women"]):
        return "female"
    joined = "".join(words)
    if joined in {"nonbinary", "enby", "genderqueer", "nonbinaryperson"} or re.fullmatch(r"non ?binary.*", " ".join(words)):
        return "nonbinary"
    return None


def _hispanic(flat: str) -> str | None:
    lead = _lead(flat)
    if lead:
        return lead
    if not re.search(r"\b(hispanic|latino|latina|latinx|latine|spanish origin)\b", flat):
        return None
    return "no" if _NEGATION.search(flat) else "yes"


def _race(flat: str) -> str | None:
    if _lead(flat):
        return None  # Yes and No are not races.
    # "White (Not Hispanic or Latino)" is White. The ethnicity note is not a second race.
    flat = re.sub(r"\b(not|non) (hispanic|latino)( or (latino|latina|latinx))?\b", " ", flat).strip()
    if re.search(r"\b(two or more|multiracial|multi racial|mixed race|two races|more than one race)\b", flat):
        return "two_or_more"
    if _NEGATION.search(flat):
        return None  # "I am not Asian" is not a race to select.
    found = []
    if re.search(r"\b(native hawaiian|pacific islander|pacific|hawaiian)\b", flat):
        found.append("pacific_islander")
    if re.search(r"\b(american indian|alaska native|alaskan native|native american|indigenous)\b", flat):
        found.append("native_american")
    if re.search(r"\b(black|african american|african)\b", flat):
        found.append("black")
    if re.search(r"\b(white|caucasian)\b", flat):
        found.append("white")
    if re.search(r"\basian\b", flat):
        specific = re.search(r"\b(east|south|southeast|south east|central|west)\s+asian\b", flat)
        found.append("asian:" + specific.group(1).replace(" ", "") if specific else "asian")
    if re.search(r"\b(hispanic|latino|latina|latinx|latine)\b", flat):
        found.append("hispanic")
    # "Asian and White" is two answers. A single choice for it is the user's call.
    return found[0] if len(found) == 1 else None


def _pronouns(flat: str) -> str | None:
    parts = [part for part in re.split(r"[\s/]+", flat) if part]
    for first, second, value in (("he", "him", "he/him"), ("she", "her", "she/her"), ("they", "them", "they/them")):
        if len(parts) >= 2 and parts[0] == first and parts[1] == second:
            return value
    return None


_HEAR = (
    ("linkedin", r"\blinked ?in\b"),
    ("indeed", r"\bindeed\b"),
    ("glassdoor", r"\bglassdoor\b"),
    ("handshake", r"\bhandshake\b"),
    ("referral", r"\b(referral|referred|refer|friend|employee referral|word of mouth)\b"),
    ("recruiter", r"\brecruiter\b"),
    ("company_website", r"\b(company website|company site|careers? (page|site|website)|your website|our website)\b"),
    ("campus", r"\b(campus|career fair|job fair|university|college)\b"),
    ("job_board", r"\b(job board|online job|internet|job site|online)\b"),
    ("social", r"\b(twitter|facebook|instagram|social media)\b"),
    ("other", r"^other\b"),
)


def _hear(flat: str) -> str | None:
    found = [value for value, pattern in _HEAR if re.search(pattern, flat)]
    if not found:
        return None
    # "Internet - LinkedIn" is LinkedIn: the first, more specific source wins over a general one.
    return found[0]


_POLAR_SUBJECT = {
    "work_authorization": re.compile(r"\b(authori[sz]ed|authori[sz]ation|eligible|legally|permitted|allowed to work|citizen|permanent resident|green card)\b"),
    "requires_sponsorship": re.compile(r"\b(sponsor|sponsorship|visa|h ?1 ?b)\b"),
    "willing_to_relocate": re.compile(r"\b(relocat|move|moving)"),
    "remote_ok": re.compile(r"\bremote"),
}


def _polar(topic: str, flat: str) -> str | None:
    lead = _lead(flat)
    if lead:
        return lead
    if not _POLAR_SUBJECT[topic].search(flat):
        return None
    negation = _NEGATION
    if topic == "work_authorization":
        # "Authorized to work without sponsorship" is still authorized.
        flat = re.sub(r"\bwithout (any |the need for |needing )?(visa )?sponsorship\b", " ", flat)
        negation = re.compile(r"\b(not|no|never|cannot|unable)\b")
    if topic == "requires_sponsorship" and re.search(r"\b(not required|no longer|without)\b", flat):
        return "no"
    return "no" if negation.search(flat) else "yes"


def meaning(topic: str, text: str, question: str = "") -> str | None:
    """The canonical meaning of a saved answer or an option, or None when it does not speak to the topic."""
    flat = norm(text)
    if not flat or is_empty(text):
        return None
    if _DECLINE.search(flat):
        return "decline"
    if topic == "veteran_status":
        return _veteran(flat, question)
    if topic == "disability_status":
        return _disability(flat)
    if topic == "gender":
        return _gender(flat)
    if topic == "hispanic":
        return _hispanic(flat)
    if topic == "race":
        return _race(flat)
    if topic == "pronouns":
        return _pronouns(flat)
    if topic == "how_did_you_hear":
        return _hear(flat)
    if topic in _POLAR:
        return _polar(topic, flat)
    return None


# Canonical values stored by earlier versions, and what they mean here.
_STORED = {
    "not_veteran": "not_veteran", "protected_veteran": "protected_veteran",
    "veteran_not_protected": "veteran_not_protected", "decline": "decline",
    "he/him": "he/him", "she/her": "she/her", "they/them": "they/them",
    "job_board": "job_board", "two_or_more": "two_or_more", "native_american": "native_american",
    "pacific_islander": "pacific_islander",
}


def answer_meaning(topic: str, value: str) -> str | None:
    stored = (value or "").strip()
    if stored in _STORED:
        return _STORED[stored]
    if topic == "race" and stored.startswith("race:"):
        return None  # Several races; only a multi-select takes them.
    if topic == "race" and stored.startswith("asian:"):
        # Earlier versions stored "asian:east asian"; now "asian:east".
        return meaning(topic, stored.split(":", 1)[1].split()[0] + " asian")
    return meaning(topic, stored)


def option_fits(topic: str, option: str, question: str) -> tuple[str | None, set[str]]:
    """(the option's own meaning, other saved meanings it still answers correctly)."""
    flat = norm(option)
    asked = norm(question)
    if topic == "veteran_status" and flat in _YES_WORDS | _NO_WORDS:
        # Yes/No depends on the question. "Are you a protected veteran?" No also covers a veteran who is not protected.
        if "protected" in asked:
            return ("protected_veteran", set()) if flat in _YES_WORDS else ("not_veteran", {"veteran_not_protected"})
        return ("protected_veteran", {"veteran_not_protected", "veteran"}) if flat in _YES_WORDS else ("not_veteran", set())
    own = meaning(topic, option, question)
    if topic == "veteran_status" and own == "not_veteran" and re.search(r"\bnot a protected veteran\b", flat):
        # The standard OFCCP negative is also the choice for a veteran who is not protected.
        return own, {"veteran_not_protected"}
    if topic == "race" and own and own.startswith("asian:"):
        return own, set()
    return own, set()


def choose(topic: str, value: str, options: list[str] | tuple[str, ...], *, question: str = "") -> str | None:
    """The single option that means the saved value. None on no fit or a tie."""
    wanted = answer_meaning(topic, value)
    if not wanted:
        return None
    exact: list[str] = []
    loose: list[str] = []
    for option in options:
        if not option or is_empty(option):
            continue
        own, also = option_fits(topic, option, question)
        if own is None:
            continue
        if own == wanted:
            exact.append(option)
        elif wanted in also:
            loose.append(option)
        elif topic == "race" and wanted.startswith("asian:") and own == "asian":
            loose.append(option)
    hits = exact or loose
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        # The saved words themselves break a tie ("LinkedIn" over "Internet - LinkedIn"). Anything else is asked.
        worded = [option for option in hits if norm(option) == norm(value)]
        if len(worded) == 1:
            return worded[0]
    return None
