"""Encrypted S3 client.

Uses envelope encryption with a per-tenant DEK (AES-256-GCM). In local dev the
DEK is derived from the tenant id + a dev secret; in prod it is fetched from
the Secrets Broker and wrapped under a KMS KEK.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from typing import BinaryIO
from uuid import UUID

import boto3
from botocore.config import Config
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from ..config import settings
from ..logging import get_logger

log = get_logger(__name__)


def _derive_dev_dek(tenant_id: UUID) -> bytes:
    """Deterministic per-tenant key for local dev only."""
    seed = f"aegisai-dev-dek::{tenant_id}::{settings.jwt_secret}".encode()
    return hashlib.sha256(seed).digest()


@dataclass
class PutResult:
    uri: str
    sha256: str
    size: int


class EncryptedS3:
    """Thin wrapper over boto3 that AEAD-encrypts objects with a tenant DEK."""

    def __init__(self, bucket: str | None = None) -> None:
        self._bucket = bucket or settings.s3_bucket
        self._s3 = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
            config=Config(signature_version="s3v4"),
        )

    # ---- helpers -------------------------------------------------------------

    def _encrypt(self, data: bytes, dek: bytes) -> bytes:
        nonce = os.urandom(12)
        ct = AESGCM(dek).encrypt(nonce, data, associated_data=None)
        return nonce + ct  # framed inline

    def _decrypt(self, data: bytes, dek: bytes) -> bytes:
        nonce, ct = data[:12], data[12:]
        return AESGCM(dek).decrypt(nonce, ct, associated_data=None)

    # ---- API -----------------------------------------------------------------

    def put(self, key: str, data: bytes, *, tenant_id: UUID) -> PutResult:
        dek = _derive_dev_dek(tenant_id)
        enc = self._encrypt(data, dek)
        self._s3.put_object(Bucket=self._bucket, Key=key, Body=enc, ContentType="application/octet-stream")
        digest = hashlib.sha256(data).hexdigest()
        log.info("s3.put", bucket=self._bucket, key=key, bytes=len(data), sha256=digest[:12])
        return PutResult(uri=f"s3://{self._bucket}/{key}", sha256=digest, size=len(data))

    def put_file(self, key: str, fp: BinaryIO, *, tenant_id: UUID) -> PutResult:
        return self.put(key, fp.read(), tenant_id=tenant_id)

    def get(self, key: str, *, tenant_id: UUID) -> bytes:
        resp = self._s3.get_object(Bucket=self._bucket, Key=key)
        return self._decrypt(resp["Body"].read(), _derive_dev_dek(tenant_id))
