from html.parser import HTMLParser

import pytest
from streamlit.testing.v1 import AppTest

from app.ui.ask import _format_citations


FIRST = "8a106a03-6774-4f7a-a261-640911742dae"
SECOND = "bcd20f41-77a4-4cb0-a310-1b24e1f09b16"
UNKNOWN = "f022e96b-240b-4307-b5ee-9423ca92cd11"


def _source(chunk_id, title):
    return dict(chunk_id=chunk_id, meeting_id="meeting", meeting_title=title,
                excerpt=f"Excerpt from {title}", similarity=0.8765)


class Markup(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.anchors = []
        self.words = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a":
            self.links.append(attrs["href"])
        if "id" in attrs:
            self.anchors.append("#" + attrs["id"])

    def handle_data(self, data):
        self.words.append(data)


def _render(result):
    from app.ui.ask import _render_answer
    _render_answer(result)


def test_provider_citations_link_to_authorized_excerpts_in_appearance_order(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "llm_api_key", "fixture")
    result = {
        "answer": f"First 【{SECOND.upper()}】. Again [{SECOND}]. Next {FIRST}.",
        "citations": [_source(FIRST, "Planning"), _source(SECOND, "Review <Q4>")],
        "found": True,
    }
    app = AppTest.from_function(_render, args=(result,)).run()
    assert not app.exception
    markup = Markup("".join(item.proto.body for item in app.get("html")))
    assert "".join(markup.words) == "First [1]. Again [1]. Next [2].[1] Review <Q4>[2] Planning"
    assert markup.links == [markup.anchors[0], markup.anchors[0], markup.anchors[1]]
    assert len(set(markup.anchors)) == 2
    assert [item.value for item in app.text] == ["Excerpt from Review <Q4>", "Excerpt from Planning"]
    assert any("0.876" in item.value or "0.877" in item.value for item in app.caption)


@pytest.mark.parametrize("answer", [
    f"Unknown 【{UNKNOWN}】", "Malformed 【not-a-uuid】", f"Unclosed 【{FIRST}",
    f"Extra digits [{FIRST}00]", "No inline citation", "Unverified [1]",
    '<a href="#meeting-source-1">[1]</a>',
])
def test_invalid_or_missing_references_never_get_links(answer):
    html, sources = _format_citations(answer, [_source(FIRST, "Planning")])
    assert Markup(html).links == []
    assert sources == []


def test_abstention_omits_even_supplied_sources():
    result = {"answer": "No relevant information found in the meeting records",
              "found": False, "citations": [_source(FIRST, "Planning")]}
    app = AppTest.from_function(_render, args=(result,)).run()
    assert not app.exception
    assert app.info[0].value == result["answer"]
    assert not app.get("html")
    assert not app.markdown


def test_local_excerpt_keeps_bracketed_text_and_links_its_source(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "llm_api_key", "")
    source = _source(FIRST, "")
    source["excerpt"] = "See requirements [1] and [2]."
    result = {"answer": source["excerpt"], "found": True, "citations": [source]}
    app = AppTest.from_function(_render, args=(result,)).run()
    assert not app.exception
    markup = Markup("".join(item.proto.body for item in app.get("html")))
    assert markup.links == markup.anchors == ["#meeting-source-1"]
    assert "".join(markup.words) == "See requirements [1] and [2]. [1][1] Meeting transcript"
