import pytest
from backend.analyzer.experience_extractor import extract_experience, skip_automatic_scoring


@pytest.mark.parametrize('text, expected', [
    ('2–5 years of experience required', (2, 5)),
    ('At least three years of professional experience', (3, None)),
    ('5+ yrs experience required', (5, None)),
    ('No previous experience required', (0, None)),
    ('<h2>Required qualifications</h2><li>2 years experience</li><h2>Preferred qualifications</h2><li>5 years experience</li>', (2, None)),
    ('2 years experience required. Python preferred.', (2, None)),
    ('Python preferred. 2 years experience required.', (2, None)),
    ('Preferred qualifications:\n5 years experience', (None, None)),
    ('5 years experience preferred', (None, None)),
    ('5 years experience or equivalent education', (None, None)),
    ('5 years experience. 2 years experience.', (None, None)),
    ('5 years experience. 5 years experience.', (5, None)),
    ('About 5 years experience', (None, None)),
    ('5 years experience not essential', (None, None)),
    ('Up to 5 years experience', (None, None)),
    ('10-2 years experience', (None, None)),
    ('41 years experience', (None, None)),
    ('1.5 years experience', (None, None)),
    ('Our team has 20 years experience.', (None, None)),
    ('2 years of software engineering experience required', (2, None)),
    ('Preferred:\n5 years experience\nRequired: 2 years experience', (2, None)),
    ('## Preferred qualifications\n- 5 years experience', (None, None)),
    ('**Preferred qualifications:**\n- 5 years experience\n**Requirements:**\n2 years experience', (2, None)),
    ('Desirable skills include:\n5 years experience', (None, None)),
    ('2 years experience required, 5 years experience preferred', (2, None)),
    ('5 years experience preferred, but 2 years experience required', (2, None)),
    ('2 years experience required, preferably 5 years experience', (2, None)),
    ('5 years experience not strictly required', (None, None)),
    ('5 years experience is an asset', (None, None)),
    ('5 or more years experience required', (5, None)),
    ('5 years experience or 2 years experience with a degree', (None, None)),
    ('5 years experience may be waived', (None, None)),
    ('5 years experience; equivalent experience or education accepted', (None, None)),
    ('5 years experience required. This experience requirement may be waived.', (None, None)),
    ('Our company brings 20 years experience', (None, None)),
    ('<script>5 years experience</script>2 years experience', (2, None)),
    ('Senior Engineer', (None, None)),
    ('Founded 10 years ago', (None, None)),
    ('', (None, None)), (None, (None, None)),
])
def test_extract(text, expected):
    assert extract_experience(text) == expected
    assert skip_automatic_scoring(text, enabled=True) is (expected[0] is not None and expected[0] >= 5)


@pytest.mark.parametrize('text, skipped', [
    ('2-7 years experience', False), ('3 years experience', False),
    ('4 years experience', False), ('5-8 years experience', True),
    ('8 years experience preferred', False), ('Unknown', False),
])
def test_gate(text, skipped):
    assert skip_automatic_scoring(text) is False
    assert skip_automatic_scoring(text, enabled=True) is skipped


@pytest.mark.parametrize("text, expected, skipped", [
    ("2-3 years experience required", (2, 3, "required"), False),
    ("3 years experience preferred", (3, None, "preferred"), False),
    ("2-3 years related experience, or the equivalent", (2, 3, "flexible"), False),
    ("8 years experience required", (8, None, "required"), True),
    ("8 years experience preferred", (8, None, "preferred"), False),
    ("8 years experience or equivalent education", (8, None, "flexible"), False),
    ("Senior Analyst", (None, None, "unknown"), False),
])
def test_classification(text, expected, skipped):
    from backend.analyzer.experience_extractor import classify_experience
    assert classify_experience(text) == expected
    assert skip_automatic_scoring(text, enabled=True) is skipped
