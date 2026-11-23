"""Romanian diacritics helper for reportlab-generated PDFs.

WinAnsi (standard PDF base fonts like Helvetica) can't encode ș/ț (comma
below), so they render as "■". Noto Sans (OFL, bundled in
`backend/assets_chat_pdf/`) has full coverage — register it once and use the
returned family names on ParagraphStyles.
"""
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def ensure_registered(pdfmetrics=None):
    """Idempotently register NotoSans (+bold family) for reportlab.

    Accepts an optional `pdfmetrics` module to register into (tests may pass a
    stub); defaults to the real `reportlab.pdfbase.pdfmetrics`.
    """
    if pdfmetrics is None:
        from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont as RLTTFont

    already = getattr(pdfmetrics, 'getRegisteredFontNames', None)
    if already is not None:
        try:
            if 'NotoSans' in already():
                return 'NotoSans'
        except Exception:  # noqa: BLE001 — fallback to try/except path
            pass
    try:
        d = Path(__file__).parent.parent / 'assets_chat_pdf'
        pdfmetrics.registerFont(RLTTFont('NotoSans', str(d / 'NotoSans-Regular.ttf')))
        pdfmetrics.registerFont(RLTTFont('NotoSans-Bold', str(d / 'NotoSans-Bold.ttf')))
        pdfmetrics.registerFontFamily('NotoSans', normal='NotoSans',
                                      bold='NotoSans-Bold', italic='NotoSans',
                                      boldItalic='NotoSans-Bold')
    except Exception as exc:  # noqa: BLE001 — PDF must build even without fonts
        logger.warning("[pdf_fonts] NotoSans registration failed — fallback Helvetica: %s", exc)
        return 'Helvetica'
    return 'NotoSans'