import pytest

from response_parser import parse_answer


def test_parse_answer_returns_trimmed_text():
    result = parse_answer('{"answer": " Paris "}')
    assert result == "Paris"


@pytest.mark.parametrize(
    ("raw_text", "expected_error"),
    [
        ("Paris", ValueError),
        ('["Paris"]', TypeError),
        ('{"answer": 123}', TypeError),
        ('{"answer": "   "}', ValueError),
        ('{"message": "Paris"}', TypeError),
    ],
)
def test_parse_answer_rejects_invalid_output(raw_text, expected_error):
    with pytest.raises(expected_error):
        parse_answer(raw_text)
