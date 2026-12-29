from io import BytesIO
from pypdf import PdfReader


def extract_pdf_text(uploaded_file_or_bytes):
    """Extract selectable text from a PDF (path, bytes or an uploaded file). Scanned PDFs need OCR."""
    if isinstance(uploaded_file_or_bytes, (str, bytes)) and not isinstance(uploaded_file_or_bytes, bytes):
        source = uploaded_file_or_bytes                      # a file path
    elif hasattr(uploaded_file_or_bytes, "read"):
        data = uploaded_file_or_bytes.read()
        try:
            uploaded_file_or_bytes.seek(0)
        except Exception:
            pass
        source = BytesIO(data)
    else:
        source = BytesIO(uploaded_file_or_bytes)
    reader = PdfReader(source)
    return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
