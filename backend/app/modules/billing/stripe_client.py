"""Stripe Python SDK adapter behind an injectable interface for safe testing."""

from abc import ABC, abstractmethod
from typing import Any

import stripe
from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.exceptions import ExternalServiceUnavailableError


class StripeProvider(ABC):
    """Abstract contract for official Stripe API calls."""

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def create_customer(
        self, *, email: str | None, name: str, metadata: dict[str, str]
    ) -> dict[str, Any]: ...

    @abstractmethod
    def create_checkout_session(
        self,
        *,
        customer_id: str,
        price_id: str,
        success_url: str,
        cancel_url: str,
        metadata: dict[str, str],
        idempotency_key: str | None = None,
    ) -> dict[str, Any]: ...

    @abstractmethod
    def create_portal_session(self, *, customer_id: str, return_url: str) -> dict[str, Any]: ...

    @abstractmethod
    def retrieve_subscription(self, *, subscription_id: str) -> dict[str, Any]: ...

    @abstractmethod
    def construct_webhook_event(
        self, *, payload: bytes, sig_header: str, webhook_secret: str
    ) -> dict[str, Any]: ...


class OfficialStripeAdapter(StripeProvider):
    """Production adapter powered by the official `stripe` Python SDK."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def is_configured(self) -> bool:
        return self._settings.is_billing_configured

    def _require_key(self) -> str:
        if not self.is_configured():
            raise ExternalServiceUnavailableError(
                "billing_stripe",
                "Stripe API credentials are not configured on this environment.",
            )
        return self._settings.stripe_secret_key.strip()

    def create_customer(
        self, *, email: str | None, name: str, metadata: dict[str, str]
    ) -> dict[str, Any]:
        api_key = self._require_key()
        client = stripe.StripeClient(api_key)
        params: dict[str, Any] = {"name": name, "metadata": metadata}
        if email:
            params["email"] = email
        obj = client.customers.create(params=params)  # type: ignore[arg-type]
        return dict(obj)

    def create_checkout_session(
        self,
        *,
        customer_id: str,
        price_id: str,
        success_url: str,
        cancel_url: str,
        metadata: dict[str, str],
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        api_key = self._require_key()
        client = stripe.StripeClient(api_key)
        params: dict[str, Any] = {
            "mode": "subscription",
            "customer": customer_id,
            "line_items": [{"price": price_id, "quantity": 1}],
            "success_url": success_url,
            "cancel_url": cancel_url,
            "metadata": metadata,
            "subscription_data": {"metadata": metadata},
            "allow_promotion_codes": True,
        }
        options = {"idempotency_key": idempotency_key} if idempotency_key else None
        obj = client.checkout.sessions.create(params=params, options=options)  # type: ignore[arg-type]
        return dict(obj)

    def create_portal_session(self, *, customer_id: str, return_url: str) -> dict[str, Any]:
        api_key = self._require_key()
        client = stripe.StripeClient(api_key)
        obj = client.billing_portal.sessions.create(
            params={"customer": customer_id, "return_url": return_url}
        )
        return dict(obj)

    def retrieve_subscription(self, *, subscription_id: str) -> dict[str, Any]:
        api_key = self._require_key()
        client = stripe.StripeClient(api_key)
        obj = client.subscriptions.retrieve(subscription_id)
        return dict(obj)

    def construct_webhook_event(
        self, *, payload: bytes, sig_header: str, webhook_secret: str
    ) -> dict[str, Any]:
        event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
        if hasattr(event, "to_dict_recursive"):
            return event.to_dict_recursive()
        return dict(event)


def get_stripe_provider(settings: Settings = Depends(get_settings)) -> StripeProvider:
    return OfficialStripeAdapter(settings)
