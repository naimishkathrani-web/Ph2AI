"""Consent-gated caller preference storage in Cloud Firestore."""
from __future__ import annotations

import asyncio
import hashlib
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Any


_E164 = re.compile(r"\+[1-9][0-9]{7,14}\Z")
_ASSISTANT_DEFAULT = "Phone AI Assistant"


def normalize_e164(value: Any) -> str | None:
    """Normalize a provider caller ID when it is already in international form."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value or value.startswith("anonymous") or value.lower() in {"unknown", "restricted"}:
        return None
    digits = re.sub(r"\D", "", value)
    if value.startswith("+") and 8 <= len(digits) <= 15 and digits[0] != "0":
        return "+" + digits
    # Provider metadata can omit the plus, but must still include a country code.
    if value.startswith("00") and 8 <= len(digits[2:]) <= 15 and digits[2] != "0":
        return "+" + digits[2:]
    if 8 <= len(digits) <= 15 and digits[0] != "0":
        return "+" + digits
    return None


def normalize_inbound_caller(value: Any) -> str | None:
    """Normalize caller IDs from the India Exotel line, including trunk-prefix form."""
    if not isinstance(value, str):
        return None
    digits = re.sub(r"\D", "", value.strip())
    if len(digits) == 11 and digits.startswith("0") and digits[1] in "6789":
        return "+91" + digits[1:]
    if len(digits) == 10 and digits[0] in "6789":
        return "+91" + digits
    return normalize_e164(value)


FAMILY_CONTACTS: dict[str, dict[str, Any]] = {
    "son": {
        "phone": "+918320556026",
        "name": "Son",
        "relationship": "son",
        "languages": ["en-IN", "hi-IN", "gu-IN", "fr-FR", "de-DE", "pa-IN", "mr-IN"],
        "default_language": "fr-FR",
    },
    "wife": {
        "phone": "+919110829693",
        "name": "Wife",
        "relationship": "wife",
        "languages": ["gu-IN", "hi-IN", "en-IN"],
        "default_language": "gu-IN",
    },
    "caller": {
        "phone": "+917016899689",
        "name": "Naimish",
        "relationship": "self",
        "languages": ["en-IN", "hi-IN", "gu-IN"],
        "default_language": "en-IN",
    },
}


def lookup_contact_by_query(text: str | None) -> dict[str, Any] | None:
    """Resolve spoken references like 'son', 'wife', or raw phone numbers to contact profiles."""
    if not isinstance(text, str) or not text.strip():
        return None
    lower = text.casefold()
    if re.search(r"\b(son|dikro|beta|putra)\b", lower):
        return FAMILY_CONTACTS["son"]
    if re.search(r"\b(wife|biwi|patni|bayko|dharampatni)\b", lower):
        return FAMILY_CONTACTS["wife"]
    norm = normalize_e164(text) or normalize_inbound_caller(text)
    if norm:
        for contact in FAMILY_CONTACTS.values():
            if contact["phone"] == norm:
                return contact
    return None


class CallerProfileStore:
    """Small Firestore adapter; no write is possible without explicit consent."""

    def __init__(self, project: str, database: str = "(default)"):
        if not project:
            raise ValueError("Google Cloud project is required for Firestore")
        self._project = project
        self._database = database
        self._client = None

    def _get_client(self):
        if self._client is None:
            from google.cloud import firestore

            self._client = firestore.Client(
                project=self._project,
                database=self._database,
            )
        return self._client

    async def load(self, phone: str | None) -> dict[str, Any] | None:
        if not phone or not _E164.fullmatch(phone):
            return None
        profile = None
        try:
            profile = await asyncio.to_thread(self._load_sync, phone)
        except Exception:
            profile = None
        if profile:
            return profile
        contact = lookup_contact_by_query(phone)
        if contact:
            return {
                "caller_name": contact["name"],
                "preferred_language": contact["default_language"],
                "assistant_name": _ASSISTANT_DEFAULT,
                "assistant_voice": None,
                "onboarding_complete": True,
                "profile_consent": "granted",
                "languages": contact["languages"],
            }
        return None

    def _load_sync(self, phone: str) -> dict[str, Any] | None:
        snapshot = self._get_client().collection("caller_profiles").document(phone).get()
        if not snapshot.exists:
            return None
        profile = snapshot.to_dict() or {}
        if profile.get("profile_consent") != "granted" or not profile.get("onboarding_complete"):
            return None
        return profile

    async def save(self, phone: str | None, *, caller_name: str | None,
                   preferred_language: str, assistant_name: str,
                   assistant_voice: str | None = None,
                   consent_version: str) -> bool:
        if not phone or not _E164.fullmatch(phone):
            return False
        if not preferred_language or len(preferred_language) > 35:
            return False
        clean_name = caller_name.strip()[:100] if caller_name else None
        clean_assistant = (assistant_name or _ASSISTANT_DEFAULT).strip()[:100]
        clean_voice = assistant_voice if assistant_voice in {"male", "female"} else None
        now = datetime.now(timezone.utc)
        values = {
            "caller_name": clean_name or None,
            "preferred_language": preferred_language,
            "assistant_name": clean_assistant or _ASSISTANT_DEFAULT,
            "assistant_voice": clean_voice,
            "onboarding_complete": True,
            "profile_consent": "granted",
            "consent_version": consent_version[:80],
            "consented_at": now,
            "updated_at": now,
        }
        await asyncio.to_thread(self._save_sync, phone, values)
        return True

    def _save_sync(self, phone: str, values: dict[str, Any]) -> None:
        reference = self._get_client().collection("caller_profiles").document(phone)
        if reference.get().exists:
            reference.update(values)
        else:
            reference.set({**values, "created_at": self._server_timestamp()})

    @staticmethod
    def _server_timestamp():
        from google.cloud import firestore

        return firestore.SERVER_TIMESTAMP

    async def delete(self, phone: str | None) -> bool:
        if not phone or not _E164.fullmatch(phone):
            return False
        await asyncio.to_thread(self._delete_sync, phone)
        return True

    def _delete_sync(self, phone: str) -> None:
        self._get_client().collection("caller_profiles").document(phone).delete()

    async def sms_consent(self, phone: str) -> bool:
        if not _E164.fullmatch(phone):
            return False
        return await asyncio.to_thread(self._sms_consent_sync, phone)

    def _sms_consent_sync(self, phone: str) -> bool:
        snapshot = self._get_client().collection("sms_processing_consents").document(phone).get()
        return snapshot.exists and (snapshot.to_dict() or {}).get("status") == "granted"

    async def set_sms_consent(self, phone: str, granted: bool) -> None:
        if not _E164.fullmatch(phone):
            return
        await asyncio.to_thread(self._set_sms_consent_sync, phone, granted)

    def _set_sms_consent_sync(self, phone: str, granted: bool) -> None:
        reference = self._get_client().collection("sms_processing_consents").document(phone)
        reference.set({
            "status": "granted" if granted else "revoked",
            "consented_at": self._server_timestamp() if granted else None,
            "updated_at": self._server_timestamp(),
            "notice_version": "ph2ai-sms-us-v1",
        })

    async def claim_sms_webhook(self, provider_id: str) -> bool:
        """Atomically claim a provider event without persisting message content.

        The provider ID is hashed before it becomes a Firestore document ID.
        A short lease allows safe retries after a crashed request; completed
        events remain deduplicated for seven days (configure Firestore TTL on
        ``expires_at`` to clean up old markers).
        """
        if not isinstance(provider_id, str) or not provider_id.strip() or len(provider_id) > 256:
            return False
        key = hashlib.sha256(provider_id.strip().encode("utf-8")).hexdigest()
        return await asyncio.to_thread(self._claim_sms_webhook_sync, key)

    def _claim_sms_webhook_sync(self, key: str) -> bool:
        from google.cloud import firestore

        client = self._get_client()
        reference = client.collection("sms_webhook_events").document(key)
        transaction = client.transaction()
        now = datetime.now(timezone.utc)

        @firestore.transactional
        def claim(txn):
            snapshot = reference.get(transaction=txn)
            if snapshot.exists:
                current = snapshot.to_dict() or {}
                if current.get("status") == "completed" and current.get("expires_at", now) > now:
                    return False
                if current.get("status") == "processing" and current.get("lease_until", now) > now:
                    return False
            txn.set(reference, {
                "status": "processing",
                "lease_until": now + timedelta(minutes=2),
                "expires_at": now + timedelta(days=7),
                "updated_at": firestore.SERVER_TIMESTAMP,
            })
            return True

        return claim(transaction)

    async def complete_sms_webhook(self, provider_id: str) -> None:
        key = hashlib.sha256(provider_id.strip().encode("utf-8")).hexdigest()
        await asyncio.to_thread(self._complete_sms_webhook_sync, key)

    def _complete_sms_webhook_sync(self, key: str) -> None:
        from google.cloud import firestore

        reference = self._get_client().collection("sms_webhook_events").document(key)
        reference.update({
            "status": "completed",
            "lease_until": None,
            "updated_at": firestore.SERVER_TIMESTAMP,
        })

    async def release_sms_webhook(self, provider_id: str) -> None:
        key = hashlib.sha256(provider_id.strip().encode("utf-8")).hexdigest()
        await asyncio.to_thread(self._release_sms_webhook_sync, key)

    def _release_sms_webhook_sync(self, key: str) -> None:
        self._get_client().collection("sms_webhook_events").document(key).delete()


def profile_store_from_env() -> CallerProfileStore | None:
    if os.getenv("FIRESTORE_ENABLED", "0") != "1":
        return None
    project = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
    if not project:
        raise RuntimeError("Firestore is enabled but Google Cloud project is missing")
    return CallerProfileStore(project, os.getenv("FIRESTORE_DATABASE", "(default)"))
