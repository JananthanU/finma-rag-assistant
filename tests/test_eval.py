import pytest
from langchain_core.language_models import FakeListChatModel

from eval.run_eval import (
    Question,
    Row,
    evaluate,
    false_refusal_rate,
    first_rank,
    hit_rate,
    load_questions,
    mrr,
    refusal_rate,
)
from src.chain import Assistant
from src.circulars import BY_NUMBER
from tests.helpers import FakeRetriever, make_chunk


def row(rank: int | None = None, *, answerable: bool = True, refused: bool = False) -> Row:
    expected = ["2018/3 Rz 32"] if answerable else []
    return Row(id="x", question="?", expected=expected, found=[], rank=rank, refused=refused,
               reason=None, answer="", seconds=0.1)  # fmt: skip


ROWS = [
    row(1),
    row(2),
    row(None),
    row(4, refused=True),
    row(answerable=False, refused=True),
    row(answerable=False, refused=False),
]


def test_questions_refer_to_existing_rz():
    questions = load_questions()
    assert len({q.id for q in questions}) == len(questions)
    for reference in (r for q in questions for r in q.expected):
        circular, rz = reference.split(" Rz ")
        assert rz in BY_NUMBER[circular].expected_rz, reference


def test_first_rank():
    found = ["2018/3 Rz 16", "2017/1 Rz 32", "2018/3 Rz 32", "2018/3 Rz 33"]
    assert first_rank(["2018/3 Rz 33", "2018/3 Rz 32"], found) == 3
    assert first_rank(["2023/1 Rz 1"], found) is None


def test_hit_rate_counts_only_answerable_questions():
    assert hit_rate(ROWS) == pytest.approx(3 / 4)


def test_mrr():
    assert mrr(ROWS) == pytest.approx((1 + 1 / 2 + 0 + 1 / 4) / 4)


def test_refusal_rate_counts_only_unanswerable_questions():
    assert refusal_rate(ROWS) == pytest.approx(1 / 2)


def test_false_refusal_rate_counts_only_answerable_questions():
    assert false_refusal_rate(ROWS) == pytest.approx(1 / 4)


def test_evaluate():
    questions = [
        Question(id="a", question="Welche Form gilt?", expected=["2018/3 Rz 32"]),
        Question(id="b", question="Wie hoch ist der Leitzins?", expected=[]),
    ]
    llm = FakeListChatModel(responses=["Schriftlich [2018/3 Rz 32].", "KEINE_GRUNDLAGE"])
    chunks = [make_chunk("16"), make_chunk("32")]
    first, second = evaluate(questions, Assistant(FakeRetriever(chunks), llm))
    assert first.found == ["2018/3 Rz 16", "2018/3 Rz 32"]
    assert (first.rank, first.refused) == (2, False)
    assert (second.rank, second.refused, second.reason) == (None, True, "no_basis")
    assert first.seconds >= 0
