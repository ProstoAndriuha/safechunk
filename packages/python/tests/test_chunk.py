import json
from pathlib import Path
from typing import Any

import pytest

from safechunk import TARGET_LIMITS, chunk

FIXTURES_DIR = Path(__file__).resolve().parents[3] / "fixtures"


def _load_cases(filename: str) -> list[dict[str, Any]]:
    data = json.loads((FIXTURES_DIR / filename).read_text(encoding="utf-8"))
    return list(data["cases"])


ALL_CASES = _load_cases("basic.json") + _load_cases("edge_cases.json")
VALID_CASES = [c for c in ALL_CASES if not c.get("expected_error")]
ERROR_CASES = [c for c in ALL_CASES if c.get("expected_error")]


@pytest.mark.parametrize("case", VALID_CASES, ids=[c["id"] for c in VALID_CASES])
def test_shared_valid_fixtures(case: dict[str, Any]) -> None:
    inp = dict(case["input"])
    text = inp.pop("text")
    result = chunk(text, **inp)
    assert result == case["expected"]


@pytest.mark.parametrize("case", ERROR_CASES, ids=[c["id"] for c in ERROR_CASES])
def test_shared_error_fixtures(case: dict[str, Any]) -> None:
    inp = dict(case["input"])
    text = inp.pop("text")
    with pytest.raises(ValueError):
        chunk(text, **inp)


def test_target_limits_defaults() -> None:
    assert TARGET_LIMITS == {"telegram": 4096, "whatsapp": 4096, "discord": 2000, "llm": 4000}

    discord_text = "a" * 2005
    discord_chunks = chunk(discord_text, target="discord")
    assert [len(c) for c in discord_chunks] == [2000, 5]

    telegram_text = "b" * 4100
    telegram_chunks = chunk(telegram_text, target="telegram")
    assert [len(c) for c in telegram_chunks] == [4096, 4]

    llm_text = "c" * 4005
    llm_chunks = chunk(llm_text)
    assert [len(c) for c in llm_chunks] == [4000, 5]


@pytest.mark.parametrize("case", _load_cases("custom_length.json"), ids=lambda case: case["id"])
def test_custom_length(case: dict[str, Any]) -> None:
    measures = {
        "utf8": lambda text: len(text.encode("utf-8")),
        "pairs": lambda text: (len(text) + 1) // 2,
    }
    assert chunk(**case["input"], length_fn=measures[case["measure"]]) == case["expected"]


def test_length_fn_validation() -> None:
    with pytest.raises(ValueError):
        chunk("abc", length_fn=3)  # type: ignore[arg-type]
    for value in (True, -1, 0.5, float("inf"), float("nan"), "1"):
        with pytest.raises(ValueError):
            chunk("abc", length_fn=lambda _: value)  # type: ignore[arg-type,return-value]
    assert chunk("abc", max_size=1, length_fn=lambda _: 0) == ["abc"]


def test_whatsapp_boundaries() -> None:
    prefix = "a" * 4095
    assert chunk(prefix + "🚀", target="whatsapp") == [prefix + "🚀"]
    assert chunk(prefix + "👩🏽‍💻", target="whatsapp") == [prefix, "👩🏽‍💻"]
    assert chunk(prefix + "\r\nend", target="whatsapp") == [prefix, "end"]


def test_rejects_bool_arguments() -> None:
    with pytest.raises(ValueError):
        chunk("hello", max_size=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        chunk("hello", max_size=10, overlap=True)  # type: ignore[arg-type]


def test_oversized_single_grapheme_cluster() -> None:
    # Family emoji has 7 code points; max_size=2 must emit it intact without infinite loop
    assert chunk("👨‍👩‍👧‍👦", max_size=2) == ["👨‍👩‍👧‍👦"]


def test_html_pre_code_preserves_indent() -> None:
    html_text = "<pre><code>    a = 1\n    b = 2\n    c = 3</code></pre>"
    # "<pre><code>" (11) + "    a = 1" (9) + "</code></pre>" (13) == 33
    res = chunk(html_text, max_size=33, format="html")
    assert res == [
        "<pre><code>    a = 1</code></pre>",
        "<pre><code>    b = 2</code></pre>",
        "<pre><code>    c = 3</code></pre>",
    ]


def test_markdown_unclosed_fence_at_eof() -> None:
    md_text = "```py\nline1\nline2\nline3"
    res = chunk(md_text, max_size=18, format="markdown")
    assert res == ["```py\nline1\n```", "```py\nline2\nline3"]


def test_overlap_clamping_guarantees_forward_progress() -> None:
    res = chunk("abcdefghij klmnop", max_size=6, overlap=5)
    assert len(res) >= 2
    assert all(len(c) <= 6 for c in res)
