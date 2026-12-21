"""Optional S3 / Cloudflare R2 avatar storage using pure-stdlib AWS SigV4 + httpx."""

from __future__ import annotations

import hashlib
import hmac
import logging
from datetime import UTC, datetime
from urllib.parse import quote, urlparse

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


def _hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _sigv4_headers(
    *,
    method: str,
    url: str,
    body: bytes,
    content_type: str,
    access_key: str,
    secret_key: str,
    region: str,
    service: str = "s3",
) -> dict[str, str]:
    now = datetime.now(UTC)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    parsed = urlparse(url)
    host = parsed.netloc
    canonical_uri = quote(parsed.path or "/", safe="/-_.~")
    payload_hash = hashlib.sha256(body).hexdigest()

    headers_to_sign = {
        "content-type": content_type,
        "host": host,
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amz_date,
    }
    sorted_keys = sorted(headers_to_sign.keys())
    canonical_headers = "".join(f"{k}:{headers_to_sign[k]}\n" for k in sorted_keys)
    signed_headers = ";".join(sorted_keys)
    canonical_request = f"{method}\n{canonical_uri}\n\n{canonical_headers}\n{signed_headers}\n{payload_hash}"

    scope = f"{date_stamp}/{region}/{service}/aws4_request"
    string_to_sign = f"AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n{hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()}"

    k_date = _hmac_sha256(f"AWS4{secret_key}".encode(), date_stamp)
    k_region = _hmac_sha256(k_date, region)
    k_service = _hmac_sha256(k_region, service)
    k_signing = _hmac_sha256(k_service, "aws4_request")
    signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    auth = f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, SignedHeaders={signed_headers}, Signature={signature}"
    return {
        "Authorization": auth,
        "Content-Type": content_type,
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amz_date,
    }


class ObjectStorageService:
    """Uploads WebP avatars to S3/R2 when configured; otherwise callers use local disk fallback."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @property
    def configured(self) -> bool:
        return self.settings.r2_storage_configured

    def _object_url(self, key: str) -> str:
        bucket = self.settings.storage_bucket or ""
        if self.settings.storage_endpoint_url:
            base = self.settings.storage_endpoint_url.rstrip("/")
            return f"{base}/{bucket}/{key.lstrip('/')}"
        region = self.settings.storage_region or "us-east-1"
        return f"https://{bucket}.s3.{region}.amazonaws.com/{key.lstrip('/')}"

    def put_bytes(self, key: str, data: bytes, content_type: str = "image/webp") -> str | None:
        if not self.configured:
            return None
        url = self._object_url(key)
        headers = _sigv4_headers(
            method="PUT",
            url=url,
            body=data,
            content_type=content_type,
            access_key=self.settings.storage_access_key_id or "",
            secret_key=self.settings.storage_secret_access_key or "",
            region=self.settings.storage_region or "auto",
        )
        try:
            with httpx.Client(timeout=15.0) as client:
                res = client.put(url, headers=headers, content=data)
                res.raise_for_status()
            public_base = (self.settings.storage_public_base_url or "").rstrip("/")
            return f"{public_base}/{key.lstrip('/')}"
        except Exception as exc:
            logger.error("Object storage upload failed", extra={"extra_data": {"error": type(exc).__name__}})
            return None

    def delete_public_url(self, public_url: str | None) -> None:
        if not self.configured or not public_url:
            return
        public_base = (self.settings.storage_public_base_url or "").rstrip("/")
        if not public_base or not public_url.startswith(public_base):
            return
        key = public_url[len(public_base) :].lstrip("/")
        if not key:
            return
        url = self._object_url(key)
        headers = _sigv4_headers(
            method="DELETE",
            url=url,
            body=b"",
            content_type="application/octet-stream",
            access_key=self.settings.storage_access_key_id or "",
            secret_key=self.settings.storage_secret_access_key or "",
            region=self.settings.storage_region or "auto",
        )
        try:
            with httpx.Client(timeout=10.0) as client:
                client.delete(url, headers=headers)
        except Exception:
            pass
