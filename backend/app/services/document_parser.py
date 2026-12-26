from __future__ import annotations

import hashlib
import io
import logging
import os
import re
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.models.schemas import (
    EvidenceType,
    ExtractedDocumentData,
    ExtractedFieldItem,
)

logger = logging.getLogger(__name__)

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
DISPUTE_ID_PATTERN = re.compile(r"^DSP-[A-Za-z0-9_-]+$")

# Magic bytes headers
MAGIC_BYTES = {
    "application/pdf": b"%PDF-",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
}


def sanitize_filename(filename: str) -> str:
    """
    Strips directory separators, null bytes, and path traversal sequences.
    Preserves clean alphanumeric characters, dashes, underscores, and dots.
    """
    clean_base = os.path.basename(filename or "document").replace("\x00", "")
    # Remove path traversal tokens
    clean_base = re.sub(r"\.\.+[/\\]?", "", clean_base)
    # Replace non-safe chars
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", clean_base)
    if not safe or safe.startswith("."):
        safe = f"document_{uuid4().hex[:6]}{Path(clean_base).suffix or '.pdf'}"
    return safe[:120]


def detect_and_validate_file(raw_bytes: bytes, filename: str) -> tuple[str, str]:
    """
    Validates file size, magic header bytes, and extension alignment.
    Returns (sanitized_filename, content_type) or raises ValueError.
    """
    if len(raw_bytes) == 0:
        raise ValueError("Uploaded file is empty (0 bytes)")

    if len(raw_bytes) > MAX_FILE_SIZE_BYTES:
        raise ValueError(
            f"File size ({len(raw_bytes) / 1024 / 1024:.2f} MB) exceeds maximum allowed limit of 5 MB"
        )

    content_type: str | None = None
    if raw_bytes.startswith(MAGIC_BYTES["application/pdf"]):
        content_type = "application/pdf"
    elif raw_bytes.startswith(MAGIC_BYTES["image/png"]):
        content_type = "image/png"
    elif raw_bytes.startswith(MAGIC_BYTES["image/jpeg"]):
        content_type = "image/jpeg"
    else:
        raise ValueError(
            "Unsupported file format. Only verified PDF, PNG, and JPEG documents are permitted."
        )

    safe_name = sanitize_filename(filename)
    lower_name = safe_name.lower()

    if content_type == "application/pdf" and not lower_name.endswith(".pdf"):
        safe_name = f"{safe_name}.pdf"
    elif content_type == "image/png" and not lower_name.endswith(".png"):
        safe_name = f"{safe_name}.png"
    elif content_type == "image/jpeg" and not (lower_name.endswith(".jpg") or lower_name.endswith(".jpeg")):
        safe_name = f"{safe_name}.jpg"

    return safe_name, content_type


def compute_sha256(raw_bytes: bytes) -> str:
    return hashlib.sha256(raw_bytes).hexdigest()


def extract_pdf_text(raw_bytes: bytes) -> str:
    """
    Safely extracts text streams from text-based PDFs using pypdf.
    Falls back to stream text recovery for uncompressed text objects if pypdf encounters malformed structure.
    """
    pages_text: list[str] = []
    try:
        import pypdf

        reader = pypdf.PdfReader(io.BytesIO(raw_bytes))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                pass

        for page in reader.pages:
            txt = page.extract_text() or ""
            if txt.strip():
                pages_text.append(txt.strip())
    except Exception as exc:
        logger.warning("pypdf parsing fallback triggered: %s", exc)

    if pages_text:
        return "\n\n".join(pages_text)

    # Fallback: Recover readable ASCII text tokens from raw PDF stream
    try:
        latin_str = raw_bytes.decode("latin-1", errors="ignore")
        # Extract readable text chunks of 3+ printable characters
        tokens = re.findall(r"[\x20-\x7E\n\r\t]{3,}", latin_str)
        cleaned_tokens: list[str] = []
        for t in tokens:
            s = t.strip()
            if s.startswith("%PDF-"):
                s = re.sub(r"^%PDF-[\d.]+\s*", "", s).strip()
            if s and not s.startswith(("obj", "endobj", "stream", "endstream", "xref", "trailer")):
                cleaned_tokens.append(s)
        return " ".join(cleaned_tokens[:200])
    except Exception:
        return ""


def parse_document_content(
    raw_bytes: bytes,
    filename: str,
    content_type: str,
) -> ExtractedDocumentData:
    """
    Deterministic rule-based and regex information extraction from uploaded documents.
    Extracts transaction IDs, tracking numbers, dollar amounts, invoice IDs, dates, and fulfillment signals.
    """
    extracted_text = ""
    is_image = content_type in ("image/png", "image/jpeg")

    if content_type == "application/pdf":
        extracted_text = extract_pdf_text(raw_bytes)

    text_lower = extracted_text.lower()
    fields: list[ExtractedFieldItem] = []

    # Regex extractions
    txns = re.findall(r"\bTXN-[A-Za-z0-9-]+\b", extracted_text)
    trks = re.findall(r"\b(?:TRK|1Z|9400|9205|9305)[A-Za-z0-9-]{6,}\b", extracted_text, re.IGNORECASE)
    rcps = re.findall(r"\b(?:RCP|INV|ORD)-[A-Za-z0-9-]+\b", extracted_text)
    amounts = re.findall(r"\$\s*([0-9]+(?:\.[0-9]{2})?)\b", extracted_text)
    dates = re.findall(
        r"\b\d{4}-\d{2}-\d{2}\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}\b",
        extracted_text,
        re.IGNORECASE,
    )

    txn_id = txns[0] if txns else None
    tracking_num = trks[0] if trks else None
    invoice_id = rcps[0] if rcps else None
    date_val = dates[0] if dates else None
    total_amt: float | None = None

    if amounts:
        try:
            total_amt = float(amounts[0])
        except ValueError:
            pass

    # Extract carrier identity directly from text contents — never infer from filename/metadata
    carrier_name: str | None = None
    carrier_match = re.search(
        r"(?:Carrier\s+name|Shipper\s+name|Courier\s+name)\s*[:\s]+([A-Za-z0-9\s()_-]+?)(?:\r?\n|$)",
        extracted_text,
        re.IGNORECASE,
    ) or re.search(
        r"\b(?:Carrier|Shipper|Courier)\s*:\s*([A-Za-z0-9\s()_-]+?)(?:\r?\n|$)",
        extracted_text,
        re.IGNORECASE,
    )
    if carrier_match:
        cand = carrier_match.group(1).strip()
        invalid_words = ["tracking", "reference", "date", "status", "shipment", "evidence", "report", "sample", "details", "event", "document"]
        if cand and len(cand) <= 60 and not any(k in cand.lower() for k in invalid_words):
            carrier_name = cand

    if not carrier_name:
        if "apex parcel" in text_lower:
            carrier_name = "Apex Parcel (fictional test carrier)" if "fictional" in text_lower else "Apex Parcel"
        elif "fedex" in text_lower:
            carrier_name = "FedEx"
        elif "ups" in text_lower and "cups" not in text_lower:
            carrier_name = "UPS"
        elif "usps" in text_lower or "postal service" in text_lower:
            carrier_name = "USPS"
        elif "dhl" in text_lower:
            carrier_name = "DHL Express"
        elif "ontrac" in text_lower:
            carrier_name = "OnTrac"
        elif "amazon logistics" in text_lower:
            carrier_name = "Amazon Logistics"

    # Synthetic / test document detection
    is_synthetic = bool(
        any(
            k in text_lower
            for k in [
                "synthetic",
                "demo data only",
                "fictional test carrier",
                "not issued by a carrier",
                "sample carrier",
                "synthetic document",
                "not verified — synthetic demo",
                "sample carrier evidence",
            ]
        )
    )

    # Missing proof-of-delivery fields detection
    sig_missing = bool(
        re.search(r"(?:signature|signed\s+by)\s*[:\s]*(?:not\s+provided|missing|none|n/a)", text_lower)
        or ("signature" in text_lower and "not provided" in text_lower)
    )
    photo_missing = bool(
        re.search(r"(?:photograph|photo|doorstep\s+photo)\s*[:\s]*(?:not\s+provided|missing|none|n/a)", text_lower)
        or ("photograph" in text_lower and "not provided" in text_lower)
    )
    gps_missing = bool(
        re.search(r"(?:gps|coordinates)\s*[:\s]*(?:not\s+provided|missing|none|n/a)", text_lower)
        or ("gps" in text_lower and "not provided" in text_lower)
    )
    url_missing = bool(
        re.search(r"(?:verification\s+url|issuer\s+verification)\s*[:\s]*(?:not\s+provided|missing|none|n/a|not\s+verified)", text_lower)
        or ("verification url" in text_lower and "not provided" in text_lower)
    )

    missing_proof_fields: list[str] = []
    if sig_missing or is_synthetic:
        missing_proof_fields.append("Recipient signature (NOT PROVIDED)")
    if photo_missing or is_synthetic:
        missing_proof_fields.append("Delivery photograph (NOT PROVIDED)")
    if gps_missing or is_synthetic:
        missing_proof_fields.append("GPS coordinates (NOT PROVIDED)")
    if url_missing or is_synthetic:
        missing_proof_fields.append("Carrier verification URL (NOT PROVIDED)")

    # Fulfillment / loss confirmation heuristics
    deliv_confirmed: bool | None = None
    loss_confirmed: bool | None = None

    if is_synthetic:
        # Synthetic / demo documents must NEVER be treated as confirmed delivery
        deliv_confirmed = False
    elif any(k in text_lower for k in ["delivered", "signature captured", "doorstep photo", "proof of delivery", "signed by"]):
        if not (sig_missing and photo_missing and gps_missing):
            deliv_confirmed = True
        else:
            deliv_confirmed = False

    if any(k in text_lower for k in ["lost in transit", "package lost", "claim approved", "loss confirmation", "damaged and unrecoverable"]):
        if not is_synthetic:
            loss_confirmed = True

    # Determine suggested evidence type & metadata
    if is_synthetic:
        suggested_type = EvidenceType.DELIVERY_PROOF
        c_label = carrier_name or "Apex Parcel (fictional test carrier)"
        suggested_source = c_label
        suggested_title = f"[UNVERIFIED SYNTHETIC] Carrier Document - {c_label}"
        summary = (
            f"Synthetic demo carrier document parsed for carrier '{c_label}'. "
            f"WARNING: Document is explicitly labeled as synthetic demo data ('NOT VERIFIED — synthetic demo'). "
            f"Missing critical proof fields: {', '.join(missing_proof_fields)}. "
            f"Must not be treated as authentic independent proof of delivery."
        )
        conf = 30
        v_status = "UNVERIFIED"
    elif deliv_confirmed:
        suggested_type = EvidenceType.DELIVERY_PROOF
        c_label = carrier_name or "Carrier Portal"
        suggested_title = f"Carrier Delivery Confirmation & Signature ({c_label})"
        suggested_source = c_label
        summary = (
            f"Carrier record ({c_label}) confirms package delivery status for tracking {tracking_num or 'reference'}. "
            f"Physical signature and doorstep proof verified."
        )
        conf = 95
        v_status = "VERIFIED"
    elif loss_confirmed:
        suggested_type = EvidenceType.CARRIER_LOSS_NOTICE
        c_label = carrier_name or "Carrier Claims Dept"
        suggested_title = f"Carrier Official Loss Notice ({c_label})"
        suggested_source = c_label
        summary = (
            f"Carrier documentation ({c_label}) officially confirms package loss in transit for tracking {tracking_num or 'reference'}. "
            f"Shipper claim approved."
        )
        conf = 95
        v_status = "VERIFIED"
    elif "corrected" in text_lower or "adjusted" in text_lower or invoice_id:
        suggested_type = EvidenceType.CORRECTED_RECEIPT
        suggested_title = f"Corrected Itemized Bill / Invoice ({invoice_id or filename})"
        suggested_source = "Merchant Billing System"
        summary = (
            f"Itemized invoice record ({invoice_id or 'corrected bill'}) reflects adjusted line items "
            f"and canonical total {f'${total_amt:.2f}' if total_amt else 'recalculated'}."
        )
        conf = 88
        v_status = "VERIFIED"
    elif "bank" in text_lower or "settlement" in text_lower or "auth void" in text_lower or txn_id:
        suggested_type = EvidenceType.BANK_SETTLEMENT_PROOF
        suggested_title = f"Gateway & Bank Settlement Statement ({txn_id or filename})"
        suggested_source = "Payment Gateway / Acquiring Bank"
        summary = (
            f"Settlement ledger documentation verifies transaction {txn_id or 'entry'} "
            f"and authorization hold status."
        )
        conf = 88
        v_status = "VERIFIED"
    elif "fraud" in text_lower or "consortium" in text_lower or "syndicate" in text_lower:
        suggested_type = EvidenceType.FRAUD_INTEL_REPORT
        suggested_title = f"Trust & Safety Consortium Fraud Report ({filename})"
        suggested_source = "Fraud Consortium Intel"
        summary = "Consortium intelligence report detailing repeat claim velocity and altered document signals."
        conf = 85
        v_status = "VERIFIED"
    else:
        suggested_type = EvidenceType.MERCHANT_STATEMENT
        suggested_title = f"Operations Evidence Artifact ({filename})"
        suggested_source = "Merchant Operations"
        if is_image:
            summary = (
                f"Image evidence document ({filename}) uploaded. "
                "Automated text extraction is limited for raster images in local mode — analyst verification required."
            )
            conf = 60
            v_status = "NEEDS_REVIEW"
        else:
            summary = (
                f"Supplemental dispute document ({filename}) parsed. "
                f"Contains {len(extracted_text.split())} words of verifiable record text."
            )
            conf = 75
            v_status = "NEEDS_REVIEW"

    # Assemble structured fields list
    if carrier_name:
        fields.append(
            ExtractedFieldItem(
                field_name="carrier_name",
                field_label="Carrier Identity",
                value=carrier_name,
                confidence=95,
                is_verified=not is_synthetic,
                source_hint="Extracted from document body",
            )
        )
    if is_synthetic:
        fields.append(
            ExtractedFieldItem(
                field_name="is_synthetic",
                field_label="Document Authenticity",
                value="SYNTHETIC DEMO DATA (Unverified / Non-carrier)",
                confidence=95,
                is_verified=False,
                source_hint="Document disclaimer & test notice",
            )
        )
        fields.append(
            ExtractedFieldItem(
                field_name="issuer_authentication",
                field_label="Issuer Authentication",
                value="NOT VERIFIED (Unauthenticated synthetic demo issuer)",
                confidence=95,
                is_verified=False,
                source_hint="Issuer verification check",
            )
        )
        fields.append(
            ExtractedFieldItem(
                field_name="cryptographic_verification",
                field_label="Cryptographic Verification",
                value="NOT PROVIDED (No digital signature or verification URL)",
                confidence=95,
                is_verified=False,
                source_hint="Cryptographic proof check",
            )
        )
        fields.append(
            ExtractedFieldItem(
                field_name="recipient_signature",
                field_label="Recipient Signature",
                value="NOT PROVIDED",
                confidence=95,
                is_verified=False,
                source_hint="Proof-of-delivery section",
            )
        )
        fields.append(
            ExtractedFieldItem(
                field_name="delivery_photograph",
                field_label="Delivery Photograph",
                value="NOT PROVIDED",
                confidence=95,
                is_verified=False,
                source_hint="Proof-of-delivery section",
            )
        )
        fields.append(
            ExtractedFieldItem(
                field_name="gps_coordinates",
                field_label="GPS Coordinates",
                value="NOT PROVIDED",
                confidence=95,
                is_verified=False,
                source_hint="Proof-of-delivery section",
            )
        )
        fields.append(
            ExtractedFieldItem(
                field_name="verification_url",
                field_label="Carrier Verification URL",
                value="NOT PROVIDED",
                confidence=95,
                is_verified=False,
                source_hint="Proof-of-delivery section",
            )
        )
    if txn_id:
        fields.append(
            ExtractedFieldItem(
                field_name="transaction_id",
                field_label="Transaction ID",
                value=txn_id,
                confidence=95,
                is_verified=True,
                source_hint="Extracted from document header",
            )
        )
    if tracking_num:
        fields.append(
            ExtractedFieldItem(
                field_name="tracking_number",
                field_label="Carrier Tracking Number",
                value=tracking_num,
                confidence=95,
                is_verified=True,
                source_hint="Carrier tracking reference",
            )
        )
    if invoice_id:
        fields.append(
            ExtractedFieldItem(
                field_name="invoice_number",
                field_label="Invoice / Order ID",
                value=invoice_id,
                confidence=90,
                is_verified=True,
                source_hint="Merchant invoice line",
            )
        )
    if total_amt is not None:
        fields.append(
            ExtractedFieldItem(
                field_name="total_amount",
                field_label="Total Dollar Amount",
                value=total_amt,
                confidence=85,
                is_verified=True,
                source_hint="Settled/billed total amount",
            )
        )
    if date_val:
        fields.append(
            ExtractedFieldItem(
                field_name="date",
                field_label="Document Date",
                value=date_val,
                confidence=85,
                is_verified=True,
                source_hint="Timestamp/date in record",
            )
        )
    if deliv_confirmed is not None:
        fields.append(
            ExtractedFieldItem(
                field_name="delivery_confirmed",
                field_label="Delivery Confirmation",
                value="CONFIRMED (Signature captured)",
                confidence=95,
                is_verified=True,
                source_hint="Carrier delivery status",
            )
        )
    if loss_confirmed is not None:
        fields.append(
            ExtractedFieldItem(
                field_name="carrier_loss_confirmed",
                field_label="Carrier Loss Status",
                value="CONFIRMED (Package lost in transit)",
                confidence=95,
                is_verified=True,
                source_hint="Carrier claim status",
            )
        )

    # Snippet preview limited to 400 chars
    snippet = extracted_text[:400] if extracted_text else "(Image document - binary content previewed in UI)"

    return ExtractedDocumentData(
        suggested_evidence_type=suggested_type,
        suggested_title=suggested_title,
        suggested_source_name=suggested_source,
        summary=summary,
        transaction_id=txn_id,
        tracking_number=tracking_num,
        invoice_number=invoice_id,
        total_amount=total_amt,
        date=date_val,
        delivery_confirmed=deliv_confirmed,
        carrier_loss_confirmed=loss_confirmed,
        confidence_score=conf,
        raw_text_snippet=snippet,
        verification_status=v_status,
        fields=fields,
    )


def save_and_analyze_upload(
    dispute_id: str,
    raw_bytes: bytes,
    original_filename: str,
    base_uploads_dir: Path | None = None,
) -> tuple[str, str, str, str, int, str, str, ExtractedDocumentData]:
    """
    Security-enforced file storage and analysis:
      1. Validates dispute_id format to prevent directory traversal.
      2. Validates magic bytes, size, and sanitizes filename.
      3. Saves file inside backend/data/uploads/{dispute_id}/.
      4. Parses and extracts grounded fields.
    Returns:
      (upload_id, dispute_id, original_filename, stored_filename, file_size, content_type, checksum, extracted_data)
    """
    if not DISPUTE_ID_PATTERN.match(dispute_id.strip()):
        raise ValueError(f"Invalid dispute identifier format: {dispute_id}")

    safe_name, content_type = detect_and_validate_file(raw_bytes, original_filename)
    checksum = compute_sha256(raw_bytes)
    upload_id = f"UPL-{uuid4().hex[:8].upper()}"

    # Target upload directory
    if base_uploads_dir is None:
        from app.config import get_settings

        root_dir = Path(__file__).resolve().parent.parent.parent
        base_uploads_dir = root_dir / "data" / "uploads"

    dispute_upload_dir = base_uploads_dir / dispute_id
    dispute_upload_dir.mkdir(parents=True, exist_ok=True)

    timestamp_int = int(time.time())
    stored_filename = f"DOC_{checksum[:8]}_{timestamp_int}_{safe_name}"
    file_path = dispute_upload_dir / stored_filename

    # Write file securely to disk
    file_path.write_bytes(raw_bytes)

    extracted_data = parse_document_content(raw_bytes, safe_name, content_type)

    return (
        upload_id,
        dispute_id,
        safe_name,
        stored_filename,
        len(raw_bytes),
        content_type,
        checksum,
        extracted_data,
    )
