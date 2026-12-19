from datetime import datetime, timezone

from apps.assessments.pdf import build_report_pdf
from tests.test_ai_service import make_snapshot


def test_pdf_is_valid_and_non_trivial():
    pdf = build_report_pdf(make_snapshot(), "Overview:\nAll good.\n- Keep going", datetime.now(timezone.utc))
    assert pdf.startswith(b"%PDF-")
    assert pdf.rstrip().endswith(b"%%EOF")
    assert len(pdf) > 1500


def test_pdf_handles_markup_characters_and_long_notes():
    snapshot = make_snapshot(client_name="A <b>&</b> B", notes="x < y & z " * 400)
    pdf = build_report_pdf(snapshot, "Summary with <tags> & ampersands\n- bullet <1>", datetime.now(timezone.utc))
    assert pdf.startswith(b"%PDF-")
