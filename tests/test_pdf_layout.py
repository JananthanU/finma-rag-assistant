import pytest

from src.circulars import BY_NUMBER, CIRCULARS, Circular
from src.config import get_settings
from src.pdf_layout import IMAGE, number_markers, read_layout


def test_images_are_counted_and_inserted_numbers_kept():
    raw = [(3, 100, IMAGE), (3, 200, "1.1*"), (4, 50, IMAGE), (4, 50, "*")]
    assert [m.rz for m in number_markers(raw)] == ["1", "1.1", "2"]


def test_text_numbers_and_repealed_range():
    raw = [(1, 10, "99"), (1, 20, "100*-"), (1, 33, "104*"), (1, 50, "105")]
    markers = number_markers(raw)
    assert [m.rz for m in markers] == ["99", "100-104", "105"]
    assert markers[1].top == 20


def test_unexpected_margin_text_is_an_error():
    with pytest.raises(ValueError, match="Unerwarteter Text"):
        number_markers([(1, 10, "Entwurf")])


def test_superscript_letters_stay_and_footnote_numbers_go():
    path = get_settings().raw_dir / BY_NUMBER["2017/1"].filename
    if not path.exists():
        pytest.skip("PDF fehlt, zuerst `python -m src.download` ausführen")
    text = "\n".join(line.text for line in read_layout(path)[0])
    assert "Art. 4quinquies BankG" in text
    assert "des Leiters der internen Revision." in text  # im PDF mit Fussnote 1


@pytest.mark.parametrize("circular", CIRCULARS, ids=lambda c: c.number)
def test_no_rz_missing_in_pdf(circular: Circular):
    path = get_settings().raw_dir / circular.filename
    if not path.exists():
        pytest.skip("PDF fehlt, zuerst `python -m src.download` ausführen")
    _, markers = read_layout(path)
    assert tuple(m.rz for m in markers) == circular.expected_rz
