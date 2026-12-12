"""Extract contact details and section text from PDF resumes."""

import re
from pathlib import Path
from typing import TypedDict

from pypdf import PdfReader
from pypdf.errors import PyPdfError


class ResumeParseError(ValueError):
    """The supplied file could not be parsed as a resume PDF."""


class ParsedResume(TypedDict):
    name: str | None
    address: list[str | None]
    emails: list[str]
    phones: list[str]
    links: list[str]
    sections: dict[str, str]
    text: str


_EMAIL = re.compile(r"[\w.!#$%&'*+/=?^_~-]+@(?:[\w-]+\.)+[\w-]+")
_PHONE = re.compile(r"(?<![\w/])(?:\+\d{1,3}[ .-]?)?(?:\(\d{2,4}\)|\d{2,5})(?:[ .-]?\d){6,12}(?![\w/])")
_LINK = re.compile(
    r"""(?:https?://|www\.|(?<![@\w.])(?:linkedin\.com/in/|github\.com/))[^\s<>"|]+""",
    re.IGNORECASE,
)
_HEADINGS = {
    "summary": ("summary", "professional summary", "profile", "objective", "about me"),
    "experience": ("experience", "work experience", "professional experience", "employment history"),
    "education": ("education", "academic background", "qualifications"),
    "skills": ("skills", "skills and languages", "technical skills", "core competencies"),
    "activities": ("activities", "leadership and activities"),
    "projects": ("projects", "personal projects", "selected projects"),
    "certifications": ("certifications", "certification", "licenses and certifications", "licences and certifications"),
    "awards": ("awards", "honors and awards"),
    "volunteering": ("volunteering", "volunteer experience"),
    "publications": ("publications",),
    "interests": ("interests",),
    "languages": ("languages",),
    "references": ("references",),
}
_SECTION_NAMES = {
    heading: section for section, headings in _HEADINGS.items() for heading in headings
}


_ADDRESS_SEPARATOR = re.compile(r"\s*[|\u2022\u00b7]\s*")
_STREET = re.compile(r"(?:\d+\w*(?:\s*[/\u2013-]\s*\d+\w*)?\s|(?:unit|apt\.?|suite|p\.?\s*o\.?\s+box)\s+\d)", re.IGNORECASE)
_LOCALITY = re.compile(
    r"(?P<city>[^\W\d_]+(?:[ .\u2019'-]+[^\W\d_]+)*)[ ,]+"
    r"(?P<state>ACT|NSW|NT|QLD|SA|TAS|VIC|WA|Australian Capital Territory|"
    r"New South Wales|Northern Territory|Queensland|South Australia|Tasmania|"
    r"Victoria|Western Australia)[ ,]+(?P<postcode>[0-9]{4})(?:[ ,]+Australia)?",
    re.IGNORECASE,
)


def _find_address(header: list[str]) -> list[str | None]:
    previous_line = ""
    for line in header:
        fields = _ADDRESS_SEPARATOR.split(line)
        for field in fields:
            parts = [part.strip() for part in field.split(",")]
            street = None
            if len(parts) > 1 and _STREET.match(parts[0]):
                street = parts.pop(0)
                while len(parts) > 1 and _STREET.match(parts[0]):
                    street += ", " + parts.pop(0)
            match = _LOCALITY.fullmatch(", ".join(parts))
            if match:
                if street is None and field == fields[0] and _STREET.match(previous_line):
                    street = previous_line
                return [street, *match.group("city", "state", "postcode")]
        previous_line = line if len(fields) == 1 and "," not in line else ""
    return [None, None, None, None]

def _read_pdf(path: Path) -> str:
    if path.suffix.lower() != ".pdf":
        raise ResumeParseError("Expected a file with a .pdf extension.")

    try:
        with path.open("rb") as stream:
            if stream.read(5) != b"%PDF-":
                raise ResumeParseError("The file does not have a PDF header.")
            stream.seek(0)
            reader = PdfReader(stream)
            if reader.is_encrypted:
                raise ResumeParseError("Encrypted PDFs are unsupported.")
            return "\n\n".join(page.extract_text().strip() for page in reader.pages).strip()
    except OSError as exc:
        raise ResumeParseError(f"Could not open or read the PDF: {exc}") from exc
    except ResumeParseError:
        raise
    except (PyPdfError, ValueError, KeyError, TypeError) as exc:
        raise ResumeParseError("The PDF is damaged or unreadable.") from exc


def _find_name(header: list[str]) -> str | None:
    for line in header[:5]:
        candidate = re.split(r"\s+[|•·]\s+|\s{2,}", line, maxsplit=1)[0]
        words = candidate.split()
        if 2 <= len(words) <= 5 and all(
            word.strip(".'’-").replace("-", "").replace("'", "").replace("’", "").isalpha()
            for word in words
        ):
            return candidate
    return None


def parse_resume(path: str | Path) -> ParsedResume:
    """Parse a text-based resume PDF and return JSON-compatible fields."""
    text = _read_pdf(Path(path))
    if not text:
        raise ResumeParseError("The PDF contains no extractable text. Scans require OCR.")

    header = []
    sections: dict[str, list[str]] = {}
    section = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        label, separator, content = line.partition(":")
        normalized_label = " ".join(label.casefold().replace("&", " and ").split())
        heading = _SECTION_NAMES.get(normalized_label)
        if heading is not None:
            section = heading
            sections.setdefault(section, [])
            line = content.strip() if separator else ""
        if line:
            if section is None:
                header.append(line)
            else:
                sections[section].append(line)

    contact_text = "\n".join(header)
    return {
        "name": _find_name(header),
        "address": _find_address(header),
        "emails": list(dict.fromkeys(_EMAIL.findall(contact_text))),
        "phones": list(dict.fromkeys(
            match for match in _PHONE.findall(contact_text)
            if 8 <= sum(char.isdigit() for char in match) <= 15
            and not re.fullmatch(r"\d{4}\s*-\s*\d{4}", match)
        )),
        "links": list(dict.fromkeys(link.rstrip(".,);]") for link in _LINK.findall(text))),
        "sections": {key: "\n".join(lines) for key, lines in sections.items() if lines},
        "text": text,
    }
