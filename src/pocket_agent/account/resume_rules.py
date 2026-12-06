"""Rule-based resume extraction. Needs no model, so every upload gets education, work history, and skills.

Values are copied from the resume as written; nothing is inferred. A local model, when one is running,
may add to these facts, but the upload never depends on it.
"""
from __future__ import annotations

import re
from pathlib import Path

_MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
_DATE = rf"(?:{_MONTH}\s+\d{{4}}|\d{{1,2}}/\d{{4}}|(?:19|20)\d{{2}})"
_RANGE = re.compile(rf"({_DATE})\s*(?:-|–|—|to)\s*({_DATE}|present|current|now)", re.I)
_ONE_DATE = re.compile(_DATE, re.I)
_BULLET = re.compile(r"^\s*(?:[•●▪◦‣∙·*–\-]|\d+\.)\s+")
_CITY_STATE = re.compile(r"\b([A-Z][A-Za-z .'-]+),\s*([A-Z]{2})\b")
_REMOTE = re.compile(r"^\s*(remote|hybrid|on-?site)\s*$", re.I)
_US_STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())
_SCHOOL = re.compile(r"\b(university|college|institute|school|academy|polytechnic|universidad|université)\b", re.I)
_DEGREE = re.compile(r"\b(b\.?\s?s\.?|b\.?\s?a\.?|b\.?\s?sc\.?|b\.?\s?eng\.?|m\.?\s?s\.?|m\.?\s?a\.?|m\.?\s?eng\.?|mba|ph\.?\s?d\.?|"
                     r"bachelor(?:'s)?|master(?:'s)?|associate(?:'s)?|doctor(?:ate)?|diploma)\b", re.I)
_ROLE = re.compile(r"\b(engineer(?:ing)?|intern(?:ship)?|developer|analyst|assistant|researcher|research|manager|lead|scientist|designer|"
                   r"consultant|associate|fellow|tutor|teaching|specialist|coordinator|president|officer|founder|co-founder|"
                   r"director|architect|administrator|technician|programmer|mentor|instructor|representative|volunteer|member)\b", re.I)
_GPA = re.compile(r"\bGPA[:\s]*([0-4]\.\d{1,2})(?:\s*/\s*4\.0+)?", re.I)
_HEADINGS = {
    "education": r"education|academic background|education and training",
    "experience": r"(?:work |professional |relevant |industry |research )?experience|employment(?: history)?|work history|internships?",
    "projects": r"(?:personal |academic |selected |technical )?projects",
    "skills": r"(?:technical |core |key )?skills(?: (?:&|and) (?:interests|tools|technologies))?|technologies|tech stack|core competencies|tools",
    "other": r"summary|profile|objective|awards?|honors?(?: (?:&|and) awards)?|leadership(?: (?:&|and) activities)?|activities|"
             r"certifications?|publications?|interests|coursework|relevant coursework|volunteer(?:ing)?(?: experience)?|languages|achievements",
}
_HEADING = {name: re.compile(rf"^\s*(?:{pattern})\s*:?\s*$", re.I) for name, pattern in _HEADINGS.items()}


def resume_layout_text(path: Path) -> str:
    """Text with each line's columns kept apart. pypdf's layout mode also avoids split words ("T echnology")."""
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text(extraction_mode="layout") or "")
        except Exception:  # noqa: BLE001 — some PDFs only support the plain mode
            pages.append(page.extract_text() or "")
    return "\n".join(pages)


def _cells(line: str) -> list[str]:
    """A line's columns: split at wide gaps, pipes, and " - " separators, never inside a date range."""
    ranges = []

    def keep(match):
        ranges.append(match.group(0))
        return f"\x00{len(ranges) - 1}\x00"

    protected = _RANGE.sub(keep, line.strip())
    parts = re.split(r"\s{3,}|\s\|\s|\t|\s[-–—]\s", protected)
    restore = lambda cell: re.sub(r"\x00(\d+)\x00", lambda found: ranges[int(found.group(1))], cell)
    return [restore(cell).strip(" |") for cell in parts if cell.strip(" |")]


def _sections(lines: list[str]) -> tuple[list[str], dict[str, list[list[str]]]]:
    header, sections, current = [], {}, None
    for line in lines:
        bare = line.strip()
        if not bare:
            continue
        heading = next((name for name, pattern in _HEADING.items() if len(bare) <= 45 and pattern.match(bare)), None)
        inline = re.match(r"^([A-Za-z &]{3,40}):\s+(\S.*)$", bare)
        if not heading and inline and current is not sections.get("skills", [None])[-1:][0]:
            # Only a skills line stands in for a heading; "Languages: Python" inside Skills stays a skills line.
            heading = "skills" if _HEADING["skills"].match(inline.group(1)) else None
            if heading:
                current = sections.setdefault(heading, [])
                current.append([inline.group(2)])  # "Skills: Python, SQL" is a heading and its content.
                continue
        if heading:
            current = sections.setdefault(heading, [])
            current.append([])  # A section can appear twice ("Experience" and "Research Experience").
            continue
        if current is None:
            header.append(line)
        else:
            current[-1].append(line)
    return header, sections


def _blocks(lines: list[str]) -> list[dict]:
    """Group a section into entries: header lines followed by their bullet points."""
    entries: list[dict] = []
    for line in lines:
        bare = line.strip()
        if _BULLET.match(bare):
            if not entries:
                entries.append({"head": [], "bullets": []})
            entries[-1]["bullets"].append(_BULLET.sub("", bare).strip())
            continue
        if entries and not entries[-1]["bullets"] and (_is_sentence(bare) or _short_sentence(bare)) and any(_RANGE.search(item) or _ONE_DATE.search(item) for item in entries[-1]["head"]):
            entries[-1]["bullets"].append(bare)  # An accomplishment written without a bullet mark.
            continue
        if entries and entries[-1]["bullets"] and (bare[:1].islower() or len(line) - len(line.lstrip()) > 6 or (_is_sentence(bare) and not _RANGE.search(bare))):
            entries[-1]["bullets"][-1] += " " + bare  # A bullet wrapped onto the next line.
            continue
        if not entries or entries[-1]["bullets"] or _starts_new(entries[-1]["head"], bare):
            entries.append({"head": [], "bullets": []})
        entries[-1]["head"].append(bare)
    return [entry for entry in entries if entry["head"] or entry["bullets"]]


def _is_sentence(text: str) -> bool:
    if len(_cells(text)) > 1:
        return False  # Columns ("B.S. Computer Science   Los Angeles, CA") are an entry's header, not prose.
    text = " ".join(text.split())
    return len(text) >= 40 and len(text.split()) >= 6 and (text.endswith(".") or len(text) >= 90) and not _RANGE.search(text)


def _short_sentence(text: str) -> bool:
    return len(_cells(text)) == 1 and text.endswith(".") and len(text.split()) >= 3 and not _RANGE.search(text)


def _starts_new(head: list[str], line: str) -> bool:
    """A second dated line, or a third header line, starts a new entry."""
    if not head:
        return False
    dated = any(_RANGE.search(item) or _ONE_DATE.search(item) for item in head)
    return len(head) >= 3 or (dated and bool(_RANGE.search(line)) and len(head) >= 2)


def _strip_place_and_dates(cell: str) -> str:
    cell = _RANGE.sub("", cell)
    cell = re.sub(rf"(?:expected\s+)?(?:graduation\s*[-:]?\s*)?{_DATE}", "", cell, flags=re.I)
    cell = _CITY_STATE.sub("", cell)
    return re.sub(r"\s{2,}", " ", cell).strip(" ,|-–—:")


def _dates(text: str) -> tuple[str, str]:
    found = _RANGE.search(text)
    if found:
        return found.group(1).strip(), found.group(2).strip()
    single = _ONE_DATE.findall(text)
    return ("", single[-1].strip()) if single else ("", "")


def _education(lines: list[str]) -> list[dict]:
    schools = []
    for entry in _blocks(lines):
        cells = [cell for line in entry["head"] for cell in _cells(line)]
        text = " ".join(entry["head"] + entry["bullets"])
        school = next((cell for cell in cells if _SCHOOL.search(cell)), "")
        degree_cell = next((cell for cell in cells if _DEGREE.search(cell) and cell != school), "")
        if not degree_cell and school and "," in school and _DEGREE.search(school):
            # "Northwind University, B.S. Computer Science, May 2026, GPA 3.6" on one line.
            parts = [part.strip() for part in school.split(",")]
            school = next((part for part in parts if _SCHOOL.search(part)), school)
            degree_cell = next((part for part in parts if _DEGREE.search(part)), "")
        if not school and not degree_cell:
            continue
        item = {}
        if school:
            item["school"] = _strip_place_and_dates(re.sub(_GPA, "", school)).strip(" ,")
        degree = _strip_place_and_dates(re.sub(_GPA, "", degree_cell)).strip(" ,")
        if degree:
            match = re.match(r"(.*?\bin\b)\s+(.+)$", degree, re.I) or re.match(r"(.*?\bof\b)\s+(.+)$", degree, re.I)
            abbreviated = re.match(r"^((?:[A-Z]\.?\s?){2,4}\.?)\s+(.+)$", degree)
            if match and _DEGREE.search(match.group(1)):
                item["degree"], item["field"] = degree, match.group(2).strip()
            elif abbreviated:
                item["degree"], item["field"] = degree, abbreviated.group(2).strip()
            else:
                item["degree"] = degree
        start, end = _dates(" ".join(entry["head"]))
        if start:
            item["start"], item["end"] = start, end
        elif end:
            item["graduation"] = end
        gpa = _GPA.search(text)
        if gpa:
            item["gpa"] = gpa.group(1)
        schools.append({key: value for key, value in item.items() if value})
    return [school for school in schools if school.get("school") or school.get("degree")][:20]


def _experience(lines: list[str]) -> list[dict]:
    jobs = []
    for entry in _blocks(lines):
        if not entry["head"]:
            continue
        cells = [cell for line in entry["head"] for cell in _cells(line)]
        if len(cells) == 1 and "," in cells[0] and _RANGE.search(cells[0]):
            # "Software Engineering Intern, Contoso Robotics, May 2025 - Aug 2025" on one line.
            cells = [part.strip() for part in _RANGE.sub("", cells[0]).split(",") if part.strip()]
        names = []
        for cell in cells:
            bare = _strip_place_and_dates(cell)
            if bare and not _REMOTE.match(bare) and not _CITY_STATE.fullmatch(cell.strip()):
                names.append(bare)
        if not names:
            continue
        start, end = _dates(" ".join(entry["head"]))
        title = next((name for name in names if _ROLE.search(re.sub(r"\(.*?\)", "", name))), "")
        org = next((name for name in names if name != title), "")
        if not title and len(names) >= 2:
            org, title = names[0], names[1]
        job = {"title": title, "org": org, "start": start, "end": end,
               "highlights": [bullet for bullet in entry["bullets"] if len(bullet) >= 8][:30]}
        jobs.append({key: value for key, value in job.items() if value})
    return [job for job in jobs if job.get("title") or job.get("org")][:20]


def _skills(lines: list[str]) -> list[str]:
    found = []
    for line in lines:
        text = _BULLET.sub("", line.strip())
        text = re.sub(r"^[A-Za-z &/]{2,40}:\s*", "", text)  # "Languages: Python, Go"
        for part in re.split(r"[,;|•·]|\s{3,}", text):
            skill = part.strip(" .()")
            if (1 <= len(skill) <= 40 and not skill.casefold().startswith(("and ", "etc"))
                    and not re.search(r"//|@|www\.|\.(?:com|org|io|dev|net)\b", skill)):
                found.append(skill)
    return list(dict.fromkeys(found))[:150]


def _header(lines: list[str]) -> dict:
    found: dict = {}
    text = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", " ", "\n".join(lines[:6]))  # Emails are read elsewhere.
    place = _CITY_STATE.search(text)
    if place and place.group(2) in _US_STATES:
        found["location"] = {"city": place.group(1).strip(), "region": place.group(2), "country": "US"}
    phones = re.findall(r"(?<![\w@])\+?\d[\d\s().-]{8,}\d(?!\w)", text)
    phones = [phone.strip() for phone in phones if 10 <= len(re.sub(r"\D", "", phone)) <= 15]
    if len(set(phones)) == 1:
        found["phone"] = phones[0]
    urls = re.findall(r"(?:https?://)?(?:www\.)?[\w-]+(?:\.[\w-]+)+(?:/[\w./%#?=&-]*)?", text)
    for url in urls:
        if "@" in url or re.fullmatch(r"[\d.]+", url) or not re.search(r"\.[a-z]{2,}", url, re.I):
            continue
        full = url if url.startswith("http") else "https://" + url
        if "linkedin.com" in url:
            found.setdefault("links", {}).setdefault("linkedin", full)
        elif "github.com" in url:
            found.setdefault("links", {}).setdefault("github", full)
        elif not re.search(r"\b(gmail|yahoo|outlook|hotmail|icloud)\.", url) and "." in url.split("/")[0]:
            found.setdefault("links", {}).setdefault("portfolio", full)
    return found


def extract_rules(path: Path) -> tuple[dict, list[str]]:
    """Profile facts from the resume and the dotted paths that were filled."""
    lines = resume_layout_text(path).splitlines()
    header, sections = _sections(lines)
    profile: dict = _header(header)
    education = _education([line for block in sections.get("education", []) for line in block])
    experience = _experience([line for block in sections.get("experience", []) for line in block])
    skills = _skills([line for block in sections.get("skills", []) for line in block])
    if education:
        profile["education"] = education
    if experience:
        profile["experience"] = experience
    if skills:
        profile["skills"] = skills
    paths = []
    for key, value in profile.items():
        if isinstance(value, dict):
            paths += [f"{key}.{child}" for child in value]
        elif isinstance(value, list):
            for index, item in enumerate(value):
                paths += [f"{key}.{index}.{child}" for child in item] if isinstance(item, dict) else [f"{key}.{index}"]
        else:
            paths.append(key)
    return profile, paths
