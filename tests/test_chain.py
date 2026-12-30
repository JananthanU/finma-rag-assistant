import pytest
from langchain_core.language_models import FakeListChatModel

from src.chain import NO_BASIS, Assistant, check_answer, find_citations, format_context
from src.models import Hit
from tests.helpers import FakeRetriever, make_chunk

HITS = [Hit(chunk=make_chunk(rz), score=1.0) for rz in ("32", "33", "18.1")]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Ja [2018/3 Rz 32].", [("2018/3", "32")]),
        ("Ja [2018/3, Rz 18.1].", [("2018/3", "18.1")]),
        ("Ja [2018/3 Rz 32, 33].", [("2018/3", "32"), ("2018/3", "33")]),
        ("Ja [2018/3 Rz 32 und Rz 33].", [("2018/3", "32"), ("2018/3", "33")]),
        ("Ja [2018/3 Rz 32; 2017/1 Rz 9].", [("2018/3", "32"), ("2017/1", "9")]),
        ("Ja [2017/1 Rz 100–104].", [("2017/1", "100-104")]),
        ("Ja [2018/3 RZ32].", [("2018/3", "32")]),
        ("Ja [2018/3 32].", [("2018/3", "32")]),
        ("Ja [2018/3 Randziffer 32].", [None]),
        ("Ja [Rz 32].", [None]),
        ("Ja, siehe Rz 32.", []),
    ],
)
def test_find_citations(text, expected):
    assert find_citations(text) == expected


def test_answer_with_found_source():
    answer = check_answer("Schriftlich [2018/3 Rz 32]. Wirklich [2018/3 Rz 32].", HITS)
    assert not answer.refused
    assert [(s.circular, s.rz) for s in answer.sources] == [("2018/3", "32")]


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (NO_BASIS, "no_basis"),
        ("", "no_basis"),
        ("Es braucht einen Vertrag.", "missing_citation"),
        ("Es braucht einen Vertrag [2018/3 Rz 99].", "invalid_citation"),
        ("Es braucht einen Vertrag [2017/1 Rz 32].", "invalid_citation"),
        ("Ja [2018/3 Rz 32], und zwar immer [2018/3 Rz 99].", "invalid_citation"),
        ("Ja [2018/3 Rz 32]. Zudem gilt Rz 99.", "invalid_citation"),
        ("Ja [2018/3 Rz 32]. Zudem (2017/1 Rz 77).", "invalid_citation"),
    ],
)
def test_unsupported_answers_are_refused(text, reason):
    answer = check_answer(text, HITS)
    assert answer.refused
    assert answer.reason == reason
    assert answer.sources == []
    assert "Vertrag" not in answer.text


def test_cross_reference_from_section_is_allowed():
    hits = [
        Hit(chunk=make_chunk("32", "Der Vertrag enthält folgenden Inhalt (Rz 33–34)."), score=1)
    ]
    answer = check_answer("Der Inhalt steht in Rz 33 [2018/3 Rz 32].", hits)
    assert not answer.refused


def test_assistant_passes_sections_and_question_to_model():
    prompts = []

    class RecordingModel(FakeListChatModel):
        def _call(self, messages, *args, **kwargs):
            prompts.append("\n".join(str(m.content) for m in messages))
            return super()._call(messages, *args, **kwargs)

    model = RecordingModel(responses=["Schriftlich [2018/3 Rz 32]."])
    answer = Assistant(FakeRetriever([make_chunk()]), model).ask("Welche Form {gilt}?")

    assert not answer.refused
    assert format_context(answer.hits) in prompts[0]
    assert "Welche Form {gilt}?" in prompts[0]
