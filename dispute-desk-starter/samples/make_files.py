"""Writes the three small sample PDFs. They are made up."""
from pathlib import Path

PAGES = {"tracking": "SAMPLE. Carrier page: delivered November 14, 2026, 12 Example Street, Springfield, IL 62701",
         "signature": "SAMPLE. Signed on delivery, November 14, 2026: Jordan Sample",
         "messages": "SAMPLE. The messages between the customer and the shop that matter here"}


def pdf(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 50 760 Td ({text}) Tj ET".encode()
    parts = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
             b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
             b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, at = b"%PDF-1.4\n", []
    for i, p in enumerate(parts, 1):
        at.append(len(out)); out += b"%d 0 obj" % i + p + b"endobj\n"
    ref = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % a for a in at)
    return out + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % ref


if __name__ == "__main__":
    for name, text in PAGES.items():
        (Path(__file__).parent / f"{name}.pdf").write_bytes(pdf(text))
