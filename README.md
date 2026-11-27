# Invoice Agent

An AI agent that reads Saudi e-invoices (digital or scanned), checks them the way an accountant would, and sends only the suspicious ones to a human.

**[Try the live demo](https://invoice-agent-s.streamlit.app/)** · fictional data only, please don't upload real invoices.

## What it does

- Reads PDF invoices, using OCR when the PDF is a scan
- Extracts supplier, dates, items and totals with an LLM (Gemini)
- Runs 7 checks in plain code, including a comparison with the invoice's ZATCA QR code
- Approves clean invoices and flags the rest, with the exact reason
- Lets a person approve or reject flagged invoices on a dashboard

## Try it in 2 minutes

1. Open the demo and look at the **Overview** tab: spending by supplier and by month.
2. In the sidebar, download **Clean invoice** and upload it. It comes back **Approved**.
3. Download **Wrong total** and upload it. It's **Flagged**.
4. Open the **Review queue**. The invoice image sits next to the extracted data and the failed check. Approve or reject it.
5. Click **Reset demo data** to start over.

## How it works

```mermaid
flowchart TD
    A[PDF invoice] --> B[Read: PDF text or OCR]
    B --> C[Extract fields with Gemini]
    C -->|AI unavailable| P[Save as pending]
    C -->|Answer rejected by schema| N[Save as needs review]
    C --> D[Read ZATCA QR code]
    D --> E[7 validation checks]
    E --> F{All passed?}
    F -->|Yes| G[Approved]
    F -->|No| H[Flagged for human review]
```

The LLM is used for one thing only: finding the fields in messy invoice text. Every check is plain code, because math and rules must be exact, and the AI shouldn't grade its own reading. A person makes the final call on anything suspicious.

| Check | Question |
|---|---|
| VAT number | 15 digits, starting and ending with 3? |
| VAT math | Is VAT 15% of the subtotal? |
| Total | Does subtotal + VAT equal the total? |
| Line items | Do quantity × price and the line sum add up? |
| Dates | Not in the future, and due date after issue date? |
| QR code | Do the QR values match the extracted ones? |
| Duplicate | Has this supplier and invoice number been seen before? |

## Tech stack

| Tool | Role |
|---|---|
| Python, Pydantic | Language and the invoice schema |
| PyMuPDF, Tesseract | Reading digital PDFs and scans (English and Arabic) |
| OpenCV | Finding and decoding the QR code |
| Gemini API | Extracting fields (structured output) |
| LangGraph | The agent flow as a graph |
| SQLite | Invoices, check results and review decisions |
| FastAPI | The API the dashboard talks to |
| Streamlit | The review dashboard |

## Results

Tested on 7 invoices: 1 clean, 1 scanned copy of it, and 5 with one planted problem each (duplicate, wrong VAT, wrong total, QR mismatch, invalid VAT number). Every problem was caught by the intended check, and the clean invoice was approved. This is a small functional test, not a benchmark.

## Run it yourself

```bash
git clone https://github.com/Sajedah25/invoice-agent.git
cd invoice-agent
pip install -r requirements.txt
sudo apt-get install tesseract-ocr tesseract-ocr-ara   # Ubuntu/Debian
cp .env.example .env                                   # then add your free Gemini key
streamlit run dashboard.py
```

Get a free key at [aistudio.google.com](https://aistudio.google.com). The dashboard starts the API itself.

## Limitations

- The demo database is shared by all visitors and resets on restart.
- The demo uses a free Gemini quota. When it runs out, invoices show as pending.
- The API has no login.
- Only PDFs are accepted, and OCR can misread blurry numbers.
- Built for the Saudi invoice format: 15% VAT, ZATCA QR with the five basic fields.

## Future work

- Email automation: pick up invoices from an inbox and notify finance
- Retry pending invoices automatically
- Clean Arabic digits and Hijri dates before extraction
- A weekly spending report
- PostgreSQL and authentication for real use

Built by [your name].
