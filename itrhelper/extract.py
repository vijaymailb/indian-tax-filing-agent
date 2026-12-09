"""Extract structured data from Indian tax documents (Form 16, AIS/TIS, 26AS, interest certificates,
capital gains statements, investment proofs) with the Claude API.

Privacy: files are sent to the Anthropic API. Output is redacted (PAN, Aadhaar, account numbers, IBAN)
before it is written, and only written under private/extracted/.
"""
import base64
import json
import os
import re
from pathlib import Path

MODEL = os.environ.get("ITRHELPER_MODEL", "claude-sonnet-5-5")
DOC_TYPES = ["form16", "ais_tis", "form26as", "interest_certificate", "capital_gains_statement",
             "investment_proof", "rent_receipt", "other"]
MEDIA = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
         ".webp": "image/webp", ".gif": "image/gif"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_PDF_BYTES = 30 * 1024 * 1024

PAN = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
AADHAAR = re.compile(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)")
LONG_DIGITS = re.compile(r"(?<!\d)\d{9,18}(?!\d)")  # bank account numbers
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}\s?[A-Z0-9]{1,4}\b")

AMOUNT_FIELDS = ("gross_salary", "exempt_allowances", "standard_deduction", "professional_tax", "tds",
                 "interest", "dividend", "stcg_111a", "ltcg_112a", "other_capital_gains", "amount",
                 "employer_nps", "savings_interest", "fd_interest", "tds_total", "rent_paid")

TOOL = {
    "name": "record_document",
    "description": "Record the structured contents of one Indian tax document.",
    "input_schema": {
        "type": "object",
        "properties": {
            "doc_type": {"type": "string", "enum": DOC_TYPES},
            "financial_year": {"type": ["string", "null"], "description": "e.g. 2025-26"},
            "fields": {"type": "object", "description": "Fields for this doc_type, see instructions. Use null when not visible."},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "notes": {"type": "string"},
        },
        "required": ["doc_type", "fields", "confidence"],
    },
}

PROMPT = """You extract data from one Indian income tax document for an individual's return (ITR).
Rules: copy numbers exactly as printed; never guess or compute missing values; use null when a field is not visible.
Amounts are INR as plain numbers (125000.50). Financial year as 2025-26.
Do NOT include PAN, Aadhaar, bank account numbers, IBAN, phone numbers or addresses in any field.

fields by doc_type:
- form16: employer, regime_opted (new/old/null), gross_salary, exempt_allowances (sec 10 total), standard_deduction, professional_tax, deductions_chapter_via (object: section -> amount), employer_nps, tds
- ais_tis: savings_interest, fd_interest, dividend, securities_sale_value, tds_total, other_items (short list of "description: amount")
- form26as: tds_total, deductors (list of {name, tds})
- interest_certificate: bank, account_type (savings | fd | nro | nre | fcnr), interest, tds
- capital_gains_statement: broker, stcg_111a, ltcg_112a, other_capital_gains
- investment_proof: section (80c | 80ccd1b | 80d_self | 80d_parents | home_loan_interest | other), description, amount
- rent_receipt: landlord_name, months, rent_paid
- other: description
Call record_document exactly once."""


def redact(obj):
    """Recursively mask PAN, Aadhaar, IBAN and long account numbers in strings."""
    if isinstance(obj, str):
        s = PAN.sub("[REDACTED-PAN]", obj)
        s = IBAN.sub("[REDACTED-IBAN]", s)
        s = AADHAAR.sub("[REDACTED-ID]", s)
        return LONG_DIGITS.sub("[REDACTED-NUMBER]", s)
    if isinstance(obj, list):
        return [redact(x) for x in obj]
    if isinstance(obj, dict):
        return {k: redact(v) for k, v in obj.items()}
    return obj


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate(rec):
    """Return plausibility warnings. Never raises on bad model output."""
    w = []
    if rec.get("doc_type") not in DOC_TYPES:
        w.append("Unknown doc_type.")
    f = rec.get("fields") or {}
    if rec.get("confidence", 0) < 0.7:
        w.append("Low confidence: check this document manually.")
    for k, v in f.items():
        if k in AMOUNT_FIELDS and v is not None and (not _is_num(v) or v < 0):
            w.append(f"Field '{k}' is not a non-negative number: {v!r}")
    t = rec.get("doc_type")
    if t == "form16":
        if f.get("gross_salary") is None or f.get("tds") is None:
            w.append("Form 16 missing gross_salary or tds.")
        elif _is_num(f.get("gross_salary")) and _is_num(f.get("tds")) and f["tds"] > f["gross_salary"]:
            w.append("TDS larger than gross salary; likely misread.")
    if t == "interest_certificate":
        if f.get("account_type") in ("nre", "fcnr"):
            w.append("NRE/FCNR interest is exempt for NRIs; check residency before treating it as taxable.")
        if _is_num(f.get("interest")) and _is_num(f.get("tds")) and f["tds"] > f["interest"]:
            w.append("TDS larger than interest; likely misread.")
    return w


def _block(path):
    ext = path.suffix.lower()
    if ext not in MEDIA:
        raise ValueError(f"Unsupported file type: {path.name} (use PDF, JPG, PNG, WEBP or GIF)")
    size = path.stat().st_size
    limit = MAX_PDF_BYTES if ext == ".pdf" else MAX_IMAGE_BYTES
    if size > limit:
        raise ValueError(f"{path.name} is {size // 1024 // 1024} MB; limit is about {limit // 1024 // 1024} MB.")
    data = base64.standard_b64encode(path.read_bytes()).decode()
    kind = "document" if ext == ".pdf" else "image"
    return {"type": kind, "source": {"type": "base64", "media_type": MEDIA[ext], "data": data}}


def extract_file(path, client=None, model=MODEL):
    path = Path(path)
    block = _block(path)  # validate before creating a client
    if client is None:
        import anthropic  # lazy: tests and calculators do not need the SDK
        client = anthropic.Anthropic()
    resp = client.messages.create(
        model=model, max_tokens=3000, tools=[TOOL],
        tool_choice={"type": "tool", "name": "record_document"},
        messages=[{"role": "user", "content": [block, {"type": "text", "text": PROMPT}]}],
    )
    rec = next((b.input for b in resp.content if getattr(b, "type", "") == "tool_use"), None)
    if rec is None:
        rec = {"doc_type": "other", "fields": {"description": "extraction failed"}, "confidence": 0.0}
    rec = redact(dict(rec))
    rec["source_file"] = path.name
    rec["warnings"] = validate(rec)
    return rec


def extract_inbox(inbox, outdir, client=None, model=MODEL, force=False):
    """Extract every supported file. Never stops on one bad file; skips already-done files unless force."""
    inbox, outdir = Path(inbox), Path(outdir)
    if not inbox.is_dir():
        raise ValueError(f"Inbox folder not found: {inbox}. Create it and put your documents there.")
    outdir.mkdir(parents=True, exist_ok=True)
    report = {"extracted": [], "already_done": [], "unsupported": [], "failed": []}
    for p in sorted(inbox.iterdir()):
        if p.is_dir() or p.name.startswith("."):
            continue
        if p.suffix.lower() not in MEDIA:
            report["unsupported"].append(p.name)
            continue
        out = outdir / f"{p.stem}.json"
        if out.exists() and not force:
            report["already_done"].append(p.name)
            continue
        try:
            rec = extract_file(p, client=client, model=model)
        except Exception as err:
            report["failed"].append({"file": p.name, "error": str(err)[:300]})
            continue
        out.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
        report["extracted"].append(rec)
    return report


def format_report(report):
    lines = [f"Extracted: {len(report['extracted'])}, already done (skipped): {len(report['already_done'])}"]
    if report["unsupported"]:
        lines.append("Unsupported (not sent): " + ", ".join(report["unsupported"]))
    for f in report["failed"]:
        lines.append(f"FAILED {f['file']}: {f['error']}")
    return "\n".join(lines)
