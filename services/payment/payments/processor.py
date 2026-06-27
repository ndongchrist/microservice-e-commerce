"""
Mock payment processor with a Stripe-shaped interface.

Why this shape: real Stripe is a two-step flow — create a PaymentIntent, then
confirm it with a payment method. By mirroring `create_payment_intent` and
`confirm` here, swapping in the real Stripe SDK later is a matter of
reimplementing these two methods; nothing upstream changes.

Deterministic test mode (so the failure path is demoable without real cards):
  * payment method token "tok_decline"  -> always declines
  * any amount whose cents part is .13   -> always declines ("unlucky" amount)
  * everything else                      -> succeeds
"""
import uuid
from decimal import Decimal


class MockPaymentProcessor:
    DECLINE_TOKEN = "tok_decline"

    def create_payment_intent(self, amount, currency, metadata=None):
        return {
            "id": f"pi_{uuid.uuid4().hex[:24]}",
            "status": "requires_confirmation",
            "amount": str(amount),
            "currency": currency,
            "client_secret": f"secret_{uuid.uuid4().hex}",
        }

    def confirm(self, intent_id, payment_method, amount):
        if self._should_decline(payment_method, amount):
            return {
                "id": intent_id,
                "status": "failed",
                "error": "Your card was declined.",
            }
        return {"id": intent_id, "status": "succeeded", "error": ""}

    @staticmethod
    def _should_decline(payment_method, amount):
        if payment_method == MockPaymentProcessor.DECLINE_TOKEN:
            return True
        cents = (Decimal(amount) * 100) % 100
        return cents == 13  # magic "unlucky" amount, e.g. 12.13


processor = MockPaymentProcessor()
