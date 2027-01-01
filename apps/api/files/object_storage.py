from __future__ import annotations

from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

REMOTE_ENVIRONMENTS = frozenset({"staging", "production"})
LOCAL_PLACEHOLDER_BUCKETS = frozenset({"businessos-local", "businessos-ci"})
LOCAL_PLACEHOLDER_SECRETS = frozenset({"businessos-local-storage"})


def _required(name: str, value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ImproperlyConfigured(f"{name} must be set for private object storage.")
    return cleaned


def object_storage_config() -> dict[str, str]:
    return {
        "app_env": str(getattr(settings, "APP_ENV", "")).strip() or "local",
        "endpoint": str(getattr(settings, "OBJECT_STORAGE_ENDPOINT", "")).strip(),
        "bucket": str(getattr(settings, "OBJECT_STORAGE_BUCKET", "")).strip(),
        "access_key": str(getattr(settings, "OBJECT_STORAGE_ACCESS_KEY", "")).strip(),
        "secret_key": str(getattr(settings, "OBJECT_STORAGE_SECRET_KEY", "")).strip(),
        "region": str(getattr(settings, "OBJECT_STORAGE_REGION", "")).strip() or "us-east-1",
    }


def require_object_storage_settings(config: dict[str, str] | None = None) -> dict[str, str]:
    config = object_storage_config() if config is None else config
    app_env = config["app_env"]
    endpoint = _required("OBJECT_STORAGE_ENDPOINT", config["endpoint"])
    bucket = _required("OBJECT_STORAGE_BUCKET", config["bucket"])
    access_key = _required("OBJECT_STORAGE_ACCESS_KEY", config["access_key"])
    secret_key = _required("OBJECT_STORAGE_SECRET_KEY", config["secret_key"])
    if app_env in REMOTE_ENVIRONMENTS:
        if bucket in LOCAL_PLACEHOLDER_BUCKETS:
            raise ImproperlyConfigured(
                "Staging and production must use a dedicated object-storage bucket."
            )
        if secret_key in LOCAL_PLACEHOLDER_SECRETS:
            raise ImproperlyConfigured(
                "Staging and production must not use local object-storage credentials."
            )
        if endpoint.startswith("http://127.0.0.1") or endpoint.startswith("http://localhost"):
            raise ImproperlyConfigured(
                "Staging and production must not use the local object-storage emulator."
            )
    if app_env == "local" and bucket != "businessos-local":
        raise ImproperlyConfigured("Local object storage must use the businessos-local bucket.")
    if app_env in {"ci", "test"} and bucket != "businessos-ci":
        raise ImproperlyConfigured("CI object storage must use the businessos-ci bucket.")
    return {
        **config,
        "endpoint": endpoint,
        "bucket": bucket,
        "access_key": access_key,
        "secret_key": secret_key,
    }


def _is_missing_object(exc: Exception) -> bool:
    response = getattr(exc, "response", None)
    if not isinstance(response, dict):
        return False
    error = response.get("Error") or {}
    code = str(error.get("Code") or "")
    status = int((response.get("ResponseMetadata") or {}).get("HTTPStatusCode") or 0)
    return code in {"404", "NoSuchKey", "NotFound", "NoSuchBucket"} or status == 404


def head_object(object_key: str) -> dict[str, Any] | None:
    from botocore.exceptions import ClientError

    config = require_object_storage_settings()
    try:
        return s3_client().head_object(Bucket=config["bucket"], Key=object_key)
    except ClientError as exc:
        if _is_missing_object(exc):
            return None
        raise


def delete_object(object_key: str) -> None:
    config = require_object_storage_settings()
    s3_client().delete_object(Bucket=config["bucket"], Key=object_key)


def list_object_keys(*, prefix: str) -> list[str]:
    config = require_object_storage_settings()
    keys: list[str] = []
    token: str | None = None
    while True:
        kwargs: dict[str, Any] = {"Bucket": config["bucket"], "Prefix": prefix}
        if token:
            kwargs["ContinuationToken"] = token
        page = s3_client().list_objects_v2(**kwargs)
        for item in page.get("Contents") or []:
            key = str(item.get("Key") or "")
            if key:
                keys.append(key)
        if not page.get("IsTruncated"):
            break
        token = str(page.get("NextContinuationToken") or "")
        if not token:
            break
    return keys


def read_object_bytes(object_key: str, *, max_bytes: int) -> bytes:
    config = require_object_storage_settings()
    body = s3_client().get_object(Bucket=config["bucket"], Key=object_key)["Body"]
    try:
        return body.read(max_bytes + 1)
    finally:
        body.close()


def s3_client() -> Any:
    import boto3
    from botocore.config import Config

    config = require_object_storage_settings()
    return boto3.client(
        "s3",
        endpoint_url=config["endpoint"],
        aws_access_key_id=config["access_key"],
        aws_secret_access_key=config["secret_key"],
        region_name=config["region"],
        config=Config(s3={"addressing_style": "path"}, signature_version="s3v4"),
    )


def _ensure_bucket(client: Any, bucket: str) -> None:
    from botocore.exceptions import ClientError

    try:
        client.head_bucket(Bucket=bucket)
        return
    except ClientError:
        client.create_bucket(Bucket=bucket)


def anonymous_object_url(object_key: str) -> str:
    config = require_object_storage_settings()
    endpoint = config["endpoint"].rstrip("/")
    return f"{endpoint}/{config['bucket']}/{object_key.lstrip('/')}"


def assert_anonymous_access_denied(object_key: str) -> None:
    request = Request(anonymous_object_url(object_key), method="GET")
    try:
        with urlopen(request, timeout=5) as response:
            status = getattr(response, "status", 200)
            body = response.read(64)
    except HTTPError as exc:
        try:
            if exc.code in {401, 403, 404}:
                return
            raise ImproperlyConfigured(
                f"Anonymous object access returned unexpected status {exc.code}."
            ) from exc
        finally:
            exc.close()
    except URLError as exc:
        raise ImproperlyConfigured("Object storage is not reachable.") from exc
    raise ImproperlyConfigured(
        f"Anonymous object access succeeded with status {status} and {len(body)} bytes."
    )


def ensure_private_bucket() -> str:
    config = require_object_storage_settings()
    client = s3_client()
    bucket = config["bucket"]
    _ensure_bucket(client, bucket)
    try:
        client.put_public_access_block(
            Bucket=bucket,
            PublicAccessBlockConfiguration={
                "BlockPublicAcls": True,
                "IgnorePublicAcls": True,
                "BlockPublicPolicy": True,
                "RestrictPublicBuckets": True,
            },
        )
    except Exception:
        # Some S3-compatible emulators omit PublicAccessBlock. The anonymous
        # probe remains the fail-closed check.
        pass
    try:
        client.put_bucket_acl(Bucket=bucket, ACL="private")
    except Exception:
        pass
    probe_key = "health/private-probe.txt"
    client.put_object(
        Bucket=bucket,
        Key=probe_key,
        Body=b"private-probe",
        ContentType="text/plain",
    )
    assert_anonymous_access_denied(probe_key)
    client.get_object(Bucket=bucket, Key=probe_key)["Body"].read()
    return bucket
