from __future__ import annotations

from datetime import datetime

from app.models.schemas import PromoRuleCheck, PromoVerificationResult
from app.services.citations import make_citation
from app.services.data_collector import CaseBundle


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def verify_promo_conditions(bundle: CaseBundle) -> PromoVerificationResult:
    dispute = bundle.dispute
    receipt = bundle.receipt
    transaction = bundle.transaction
    merchant_log = bundle.merchant_log
    promo = bundle.promo_offer

    if not promo:
        return PromoVerificationResult(
            promo_code=dispute.claimed_promo_code,
            promo_found=False,
            is_eligible=False,
            expected_discount=0.0,
            applied_discount=transaction.captured_discount,
            claimed_discount=dispute.claimed_amount if dispute.dispute_type.value == "PROMO_MISMATCH" else 0.0,
            math_explanation="No promotional code applies to this dispute.",
            rule_checks=[
                PromoRuleCheck(
                    rule_id="PROMO_EXISTENCE",
                    label="Promotional code lookup",
                    status="NOT_APPLICABLE",
                    expected="Promo code on order or claim",
                    actual=dispute.claimed_promo_code or "None",
                    detail="Order did not rely on a promotional discount.",
                    citations=[
                        make_citation(
                            "DISPUTE",
                            dispute.dispute_id,
                            "claimed_promo_code",
                            f"claimed_promo_code={dispute.claimed_promo_code or 'null'}",
                            "HIGH",
                        ),
                        make_citation(
                            "RECEIPT",
                            receipt.receipt_id,
                            "promo_code_shown",
                            f"promo_code_shown={receipt.promo_code_shown or 'null'}",
                            "HIGH",
                        ),
                    ],
                )
            ],
        )

    order_dt = _parse_iso(receipt.issued_at)
    valid_from = _parse_iso(promo.valid_from)
    valid_until = _parse_iso(promo.valid_until)

    checks: list[PromoRuleCheck] = []

    # 1. Validity window
    in_window = valid_from <= order_dt <= valid_until
    checks.append(
        PromoRuleCheck(
            rule_id="VALIDITY_WINDOW",
            label="Offer validity dates",
            status="PASS" if in_window else "FAIL",
            expected=f"{promo.valid_from[:10]} to {promo.valid_until[:10]}",
            actual=receipt.issued_at[:10],
            detail=(
                "Order was placed within the active promo period."
                if in_window
                else f"Order date {receipt.issued_at[:10]} is after promo expiration ({promo.valid_until[:10]})."
            ),
            citations=[
                make_citation(
                    "PROMO_CATALOG",
                    promo.promo_code,
                    "valid_from..valid_until",
                    f"{promo.valid_from[:10]} to {promo.valid_until[:10]}",
                    "HIGH",
                ),
                make_citation(
                    "RECEIPT",
                    receipt.receipt_id,
                    "issued_at",
                    f"Order issued at {receipt.issued_at}",
                    "HIGH",
                ),
            ],
        )
    )

    # 2. Active offer flag
    checks.append(
        PromoRuleCheck(
            rule_id="OFFER_ACTIVE",
            label="Campaign active status",
            status="PASS" if promo.active else "FAIL",
            expected="Active campaign",
            actual="Active" if promo.active else "Inactive / Expired",
            detail=(
                f"{promo.promo_code} is active in the promotional catalog."
                if promo.active
                else f"{promo.promo_code} has been deactivated."
            ),
            citations=[
                make_citation(
                    "PROMO_CATALOG",
                    promo.promo_code,
                    "active",
                    f"active={promo.active}",
                    "HIGH",
                ),
            ],
        )
    )

    # 3. Merchant eligibility
    merchant_ok = not promo.eligible_merchants or receipt.merchant_id in promo.eligible_merchants
    checks.append(
        PromoRuleCheck(
            rule_id="MERCHANT_ELIGIBILITY",
            label="Participating merchant",
            status="PASS" if merchant_ok else "FAIL",
            expected=", ".join(promo.eligible_merchants) or "Any merchant",
            actual=f"{receipt.merchant_id} ({receipt.merchant_name})",
            detail="Merchant participates in this offer." if merchant_ok else "Merchant is not eligible.",
            citations=[
                make_citation(
                    "PROMO_CATALOG",
                    promo.promo_code,
                    "eligible_merchants",
                    f"eligible_merchants={promo.eligible_merchants}",
                    "HIGH",
                ),
                make_citation(
                    "RECEIPT",
                    receipt.receipt_id,
                    "merchant_id",
                    f"{receipt.merchant_id} ({receipt.merchant_name})",
                    "HIGH",
                ),
            ],
        )
    )

    # 4. Category eligibility
    eligible_items = [
        item
        for item in receipt.line_items
        if (not promo.eligible_categories or item.category in promo.eligible_categories)
        and item.category not in promo.excluded_categories
    ]
    category_ok = len(eligible_items) > 0
    eligible_subtotal = round(sum(i.unit_price * i.quantity for i in eligible_items), 2)
    item_categories = sorted({i.category for i in receipt.line_items})
    item_skus = ", ".join(i.sku for i in receipt.line_items)
    checks.append(
        PromoRuleCheck(
            rule_id="CATEGORY_ELIGIBILITY",
            label="Eligible item categories",
            status="PASS" if category_ok else "FAIL",
            expected=", ".join(promo.eligible_categories) or "All except excluded",
            actual=", ".join(item_categories),
            detail=(
                f"Eligible items subtotal: ${eligible_subtotal:,.2f}."
                if category_ok
                else "No cart items qualify for this promotion."
            ),
            citations=[
                make_citation(
                    "PROMO_CATALOG",
                    promo.promo_code,
                    "eligible_categories",
                    f"eligible={promo.eligible_categories}, excluded={promo.excluded_categories}",
                    "HIGH",
                ),
                make_citation(
                    "RECEIPT",
                    receipt.receipt_id,
                    "line_items[].category",
                    f"SKUs [{item_skus}] categories={item_categories}",
                    "HIGH",
                ),
            ],
        )
    )

    # 5. Minimum spend
    min_spend_ok = eligible_subtotal >= promo.min_spend
    checks.append(
        PromoRuleCheck(
            rule_id="MIN_SPEND",
            label="Minimum spend threshold",
            status="PASS" if min_spend_ok else "FAIL",
            expected=f"${promo.min_spend:,.2f}",
            actual=f"${eligible_subtotal:,.2f}",
            detail=(
                f"Original eligible subtotal (${eligible_subtotal:,.2f}) meets minimum spend."
                if min_spend_ok
                else f"Order falls short of ${promo.min_spend:,.2f} minimum spend."
            ),
            citations=[
                make_citation(
                    "PROMO_CATALOG",
                    promo.promo_code,
                    "min_spend",
                    f"min_spend=${promo.min_spend:,.2f}",
                    "HIGH",
                ),
                make_citation(
                    "RECEIPT",
                    receipt.receipt_id,
                    "subtotal",
                    f"Eligible subtotal=${eligible_subtotal:,.2f} (receipt subtotal=${receipt.subtotal:,.2f})",
                    "HIGH",
                ),
            ],
        )
    )

    # Calculate expected discount (pre-return)
    raw_discount = (
        round(eligible_subtotal * (promo.discount_value / 100.0), 2)
        if promo.discount_type == "PERCENT"
        else promo.discount_value
    )
    expected_discount = min(raw_discount, promo.max_discount) if promo.max_discount is not None else raw_discount

    # 6. Discount cap check (for PROMO_MISMATCH claims)
    claimed_discount = (
        dispute.claimed_amount
        if dispute.dispute_type.value == "PROMO_MISMATCH"
        else receipt.promo_discount_shown
    )
    if promo.max_discount is not None and dispute.dispute_type.value == "PROMO_MISMATCH":
        cap_ok = claimed_discount <= promo.max_discount
        checks.append(
            PromoRuleCheck(
                rule_id="DISCOUNT_CAP",
                label="Maximum discount cap",
                status="PASS" if cap_ok else "FAIL",
                expected=f"<= ${promo.max_discount:,.2f}",
                actual=f"${claimed_discount:,.2f} claimed",
                detail=(
                    f"Claimed discount (${claimed_discount:,.2f}) is within the ${promo.max_discount:,.2f} cap."
                    if cap_ok
                    else f"Claimed discount (${claimed_discount:,.2f}) exceeds the maximum cap of ${promo.max_discount:,.2f}."
                ),
                citations=[
                    make_citation(
                        "PROMO_CATALOG",
                        promo.promo_code,
                        "max_discount",
                        f"max_discount=${promo.max_discount:,.2f}",
                        "HIGH",
                    ),
                    make_citation(
                        "DISPUTE",
                        dispute.dispute_id,
                        "claimed_amount",
                        f"claimed_amount=${claimed_discount:,.2f}",
                        "MEDIUM",
                    ),
                ],
            )
        )

    # 7. Stacking check
    has_second_code = bool(
        dispute.claimed_secondary_promo_code
        and dispute.claimed_secondary_promo_code.upper() != promo.promo_code.upper()
    )
    if has_second_code:
        sec_promo = bundle.secondary_promo_offer
        stack_ok = promo.stackable and (sec_promo.stackable if sec_promo else False)
        stack_citations = [
            make_citation(
                "PROMO_CATALOG",
                promo.promo_code,
                "stackable",
                f"stackable={promo.stackable}",
                "HIGH",
            ),
            make_citation(
                "DISPUTE",
                dispute.dispute_id,
                "claimed_secondary_promo_code",
                f"Requested combining {promo.promo_code} + {dispute.claimed_secondary_promo_code}",
                "MEDIUM",
            ),
        ]
        if sec_promo:
            stack_citations.append(
                make_citation(
                    "PROMO_CATALOG",
                    sec_promo.promo_code,
                    "stackable",
                    f"stackable={sec_promo.stackable}",
                    "HIGH",
                )
            )
        checks.append(
            PromoRuleCheck(
                rule_id="STACKING_RULE",
                label="Promo stacking policy",
                status="PASS" if stack_ok else "FAIL",
                expected="Stackable offer required" if not stack_ok else "Stacking allowed",
                actual=f"{promo.promo_code} + {dispute.claimed_secondary_promo_code}",
                detail=(
                    "Both codes allow stacking."
                    if stack_ok
                    else f"{promo.promo_code} is non-stackable and cannot be combined with {dispute.claimed_secondary_promo_code}."
                ),
                citations=stack_citations,
            )
        )
    else:
        checks.append(
            PromoRuleCheck(
                rule_id="STACKING_RULE",
                label="Promo stacking policy",
                status="PASS",
                expected="Single promo code" if not promo.stackable else "Stacking permitted",
                actual=promo.promo_code,
                detail="Only one promotional code applied to this order.",
                citations=[
                    make_citation(
                        "PROMO_CATALOG",
                        promo.promo_code,
                        "stackable",
                        f"stackable={promo.stackable}",
                        "HIGH",
                    ),
                    make_citation(
                        "MERCHANT_LOG",
                        merchant_log.log_id,
                        "checkout_promo_validated",
                        f"checkout_promo_validated={merchant_log.checkout_promo_validated or 'None'}",
                        "HIGH",
                    ),
                ],
            )
        )

    # 8. Partial return clawback check
    returned_items = [i for i in receipt.line_items if i.returned]
    kept_items = [i for i in receipt.line_items if not i.returned]
    clawback_amount = 0.0
    recommended_refund_math: float | None = None
    math_explanation = (
        f"Expected discount: ${expected_discount:,.2f} | Applied at gateway: ${transaction.captured_discount:,.2f}"
    )

    if returned_items:
        returned_total = round(sum(i.unit_price * i.quantity for i in returned_items), 2)
        kept_total = round(sum(i.unit_price * i.quantity for i in kept_items), 2)
        returned_skus = ", ".join(i.sku for i in returned_items)
        kept_skus = ", ".join(i.sku for i in kept_items)
        breaks_min_spend = kept_total < promo.min_spend
        clawback_citations = [
            make_citation(
                "PROMO_CATALOG",
                promo.promo_code,
                "clawback_on_partial_return",
                f"clawback_on_partial_return={promo.clawback_on_partial_return}, min_spend=${promo.min_spend:,.2f}",
                "HIGH",
            ),
            make_citation(
                "RECEIPT",
                receipt.receipt_id,
                "line_items[returned]",
                f"Returned [{returned_skus}]=${returned_total:,.2f}; Kept [{kept_skus}]=${kept_total:,.2f}",
                "HIGH",
            ),
            make_citation(
                "PAYMENT_LEDGER",
                transaction.transaction_id,
                "settled_total",
                f"settled_total=${transaction.settled_total:,.2f}, captured_discount=${transaction.captured_discount:,.2f}",
                "HIGH",
            ),
            make_citation(
                "MERCHANT_LOG",
                merchant_log.log_id,
                "return_inspection_status",
                f"return_received={merchant_log.return_received}, status={merchant_log.return_inspection_status}",
                "HIGH",
            ),
        ]
        if promo.clawback_on_partial_return and breaks_min_spend:
            clawback_amount = transaction.captured_discount or expected_discount
            net_refund = max(0.0, round(transaction.settled_total - kept_total, 2))
            recommended_refund_math = net_refund
            math_explanation = (
                f"Paid ${transaction.settled_total:,.2f} (${receipt.subtotal:,.2f} − ${clawback_amount:,.2f} {promo.promo_code}). "
                f"Kept item (${kept_total:,.2f}) is below ${promo.min_spend:,.2f} minimum spend, forfeiting ${clawback_amount:,.2f}. "
                f"Exact refund = ${returned_total:,.2f} − ${clawback_amount:,.2f} = ${net_refund:,.2f}."
            )
            checks.append(
                PromoRuleCheck(
                    rule_id="PARTIAL_RETURN_CLAWBACK",
                    label="Post-return minimum spend",
                    status="WARNING",
                    expected=f">= ${promo.min_spend:,.2f} retained",
                    actual=f"${kept_total:,.2f} retained",
                    detail=math_explanation,
                    citations=clawback_citations,
                )
            )
        else:
            checks.append(
                PromoRuleCheck(
                    rule_id="PARTIAL_RETURN_CLAWBACK",
                    label="Post-return minimum spend",
                    status="PASS",
                    expected=f">= ${promo.min_spend:,.2f} retained",
                    actual=f"${kept_total:,.2f} retained",
                    detail="Retained order value still satisfies promo minimum spend.",
                    citations=clawback_citations,
                )
            )

    # Check if checkout verified vs dropped
    if (
        merchant_log.checkout_promo_validated == promo.promo_code
        and transaction.captured_discount < expected_discount
        and not returned_items
    ):
        missing = round(expected_discount - transaction.captured_discount, 2)
        recommended_refund_math = missing
        math_explanation = (
            f"Checkout validated {promo.promo_code} (-${expected_discount:,.2f}), "
            f"but gateway captured ${transaction.captured_discount:,.2f}. Discrepancy owed: ${missing:,.2f}."
        )

    is_eligible = all(c.status != "FAIL" for c in checks)

    return PromoVerificationResult(
        promo_code=promo.promo_code,
        promo_title=promo.title,
        promo_found=True,
        is_eligible=is_eligible,
        expected_discount=expected_discount,
        applied_discount=transaction.captured_discount,
        claimed_discount=claimed_discount,
        clawback_amount=clawback_amount,
        recommended_refund_math=recommended_refund_math,
        math_explanation=math_explanation,
        rule_checks=checks,
    )
