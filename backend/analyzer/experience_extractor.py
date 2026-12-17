"""Conservative, deterministic extraction of explicit years of experience.

Only required/unqualified experience clauses contribute. Alternatives and conflicting
requirements stay unknown; titles and seniority are never converted into years.
"""
import html
import re

_NUMBER = r'(?:\d{1,2}|zero|one|two|three|four|five|six|seven|eight|nine|ten)'
_WORDS = dict(zip('zero one two three four five six seven eight nine ten'.split(), range(11)))
_PATTERN = re.compile(
    rf'(?<![\d.])\b({_NUMBER})(?:\s*(?:-|–|—|to)\s*({_NUMBER}))?\s*(?:\+|or more)?\s*'
    r'(?:years?|yrs?)[’\']?\s+(?:of\s+)?'
    r'(?:(?:[a-z][a-z/-]*)\s+){0,5}experience\b', re.I)
_OPTIONAL = re.compile(r'\b(?:preferred|preferably|desirable|desired|optional|nice.to.have|not (?:strictly )?(?:required|essential|mandatory|necessary)|a plus|advantageous|ideally|beneficial|bonus|an asset)\b', re.I)
_OPTIONAL_HEADING = re.compile(r'^(?:preferred|desired|desirable|optional|nice.to.have|bonus)(?:\s+(?:qualifications|requirements|skills|experience))?(?:\s+include)?\s*:?$', re.I)
_REQUIRED = re.compile(r'^(?:minimum|required|basic|essential)\s+(?:qualifications|requirements)|^(?:requirements|qualifications|required|minimum)\s*:', re.I)
_ALTERNATIVE = re.compile(r'\b(?:or(?! more\s+(?:years?|yrs?)\b)|equivalent|up to|at most|less than|approximately|around|about|waiv\w*|substitut\w*)\b', re.I)
_WAIVER = re.compile(
    r'\bexperience\b[^.!?;\n]{0,80}\b(?:waived|substituted|not required)\b|'
    r'\bequivalent (?:experience or education|education or experience)\b', re.I)


def _number(value):
    return int(value) if value.isdigit() else _WORDS[value.lower()]


def extract_experience(description):
    if not isinstance(description, str) or not description.strip():
        return None, None
    text = html.unescape(description)
    text = re.sub(r'<(script|style)\b[^>]*>.*?</\1>', '', text, flags=re.I | re.S)
    text = re.sub(r'<(?:br\b[^>]*|/?(?:p|li|div|h[1-6]|ul)\b[^>]*)>', '\n', text, flags=re.I)
    text = re.sub(r'<[^>]+>', ' ', text)
    required = set()
    optional_section = False
    # Split comma/conjunction clauses only when both sides mention experience.
    # This keeps "experience in Python, SQL or Java" together (conservative),
    # while separating an explicit requirement from a distinct preferred one.
    text = re.sub(r'\bexperience\b([^\n.;!?]*?)(?:,\s*(?:but\s+|and\s+)?|\s+but\s+)(?=[^\n.;!?]*\bexperience\b)',
                  r'experience\1; ', text, flags=re.I)
    for clause in re.split(r'[\n!?;]+|(?<!\d)\.|\.(?!\d)', text):
        clause = clause.strip(' \t•-*#_')
        clause = clause.replace('**', '').replace('__', '')
        if not clause:
            continue
        matches = list(_PATTERN.finditer(clause))
        if _REQUIRED.search(clause):
            optional_section = False
        if not matches and len(clause) < 90:
            if _OPTIONAL_HEADING.search(clause):
                optional_section = True
            elif _REQUIRED.search(clause) or clause.endswith(':'):
                optional_section = False
        if optional_section or _OPTIONAL.search(clause):
            continue
        if matches and re.search(r'\b(?:we have|our team|combined|company has|we bring|our company|our founder|our staff)\b', clause, re.I):
            continue
        if matches and _ALTERNATIVE.search(clause):
            return None, None
        for match in matches:
            low = _number(match[1])
            high = _number(match[2]) if match[2] else None
            if low > 40 or (high is not None and not low <= high <= 40):
                return None, None
            required.add((low, high))
        if re.search(r'\bno (?:prior |previous )?(?:work )?experience (?:is )?(?:required|necessary)\b', clause, re.I):
            required.add((0, None))
    if _WAIVER.search(text):
        return None, None
    return next(iter(required)) if len(required) == 1 else (None, None)


def apply_experience_to_job(job):
    job.experience_min, job.experience_max = extract_experience(job.description)


def skip_automatic_scoring(description, enabled=False, threshold=5):
    minimum, _ = extract_experience(description)
    return enabled and minimum is not None and minimum >= threshold
