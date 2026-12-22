"""S3 operations and SDK error classification.

Performs the S3 work of the extension behind a small set of operations - list
buckets, list the objects of a bucket, upload a local file - and translates SDK
failures into the extension exceptions of the Exception Mapping Strategy.

Records of a bucket listing keep the order S3 returns them: no sorting, no
filtering and no de-duplication. The traversal always runs until the bucket is
exhausted; the inline record cap only limits how many records are retained.
"""

import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Sequence, TypeVar

from boto3.exceptions import S3UploadFailedError
from botocore.client import BaseClient
from botocore.exceptions import (
    BotoCoreError,
    ClientError,
    HTTPClientError,
    NoCredentialsError,
    PartialCredentialsError,
)
from botocore.exceptions import ConnectionError as BotocoreConnectionError

from exceptions import (
    AwsAuthenticationError,
    AwsBucketNotFoundError,
    AwsConnectionError,
    AwsExecutionError,
    AwsPermissionError,
    ExecutionError,
)

logger = logging.getLogger("UNV")

_T = TypeVar("_T")


class PaginationKey(StrEnum):
    """S3 pagination request and response keys used by more than one operation."""

    CONTINUATION_TOKEN = "ContinuationToken"
    NEXT_CONTINUATION_TOKEN = "NextContinuationToken"


@dataclass(frozen=True)
class S3ObjectRecord:
    """One object of a bucket listing.

    Attributes:
        key: The object key.
        size: The size of the object in bytes.
        last_modified: The last modified timestamp as an ISO 8601 UTC string.
    """

    key: str
    size: int
    last_modified: str


@dataclass(frozen=True)
class BucketListing:
    """The result of a complete bucket listing.

    Attributes:
        object_count: Total number of objects in the bucket over every page.
        records: The retained records, in the order S3 returned them.
        record_cap: Maximum number of records that were retained.
    """

    object_count: int
    records: Sequence[S3ObjectRecord]
    record_cap: int

    @property
    def truncated(self) -> bool:
        """Whether the bucket holds more objects than the inline record cap."""
        return self.object_count > self.record_cap


class S3ErrorClassifier:
    """Translates SDK failures into the extension exceptions.

    Classification follows the Exception Mapping Strategy of the extension:

    - authentication conditions (bad key pair, expired or invalid session token)
    - permission conditions (access denied for the bucket or the operation)
    - missing bucket conditions (the bucket does not exist or is not reachable)
    - connection conditions (unreachable endpoint, connect or read timeout)
    - everything else is a general execution failure preserving the original
      error code and message.
    """

    _AUTHENTICATION_CODES: FrozenSet[str] = frozenset({
        "AuthFailure",
        "CredentialsNotSupported",
        "ExpiredToken",
        "ExpiredTokenException",
        "IncompleteSignature",
        "InvalidAccessKeyId",
        "InvalidClientTokenId",
        "InvalidSecurity",
        "InvalidSignatureException",
        "InvalidToken",
        "MissingAuthenticationToken",
        "RequestExpired",
        "SignatureDoesNotMatch",
        "TokenRefreshRequired",
        "UnrecognizedClientException",
    })
    _PERMISSION_CODES: FrozenSet[str] = frozenset({
        "AccessDenied",
        "AccessDeniedException",
        "AllAccessDisabled",
        "UnauthorizedOperation",
    })
    _BUCKET_NOT_FOUND_CODES: FrozenSet[str] = frozenset({"NoSuchBucket"})

    @classmethod
    def classify(cls, exc: Exception, bucket: Optional[str] = None) -> ExecutionError:
        """Translate an SDK failure into the matching extension exception.

        Args:
            exc: The exception raised by the AWS SDK.
            bucket: The bucket the failed request targeted, when there is one.

        Returns:
            The extension exception to raise instead of ``exc``.
        """
        underlying = cls._unwrap(exc)

        if isinstance(underlying, ClientError):
            return cls._classify_client_error(underlying, bucket)
        if isinstance(underlying, (NoCredentialsError, PartialCredentialsError)):
            return AwsAuthenticationError(
                f"The AWS SDK found no usable credential: {underlying}"
            )
        if isinstance(underlying, (BotocoreConnectionError, HTTPClientError)):
            return AwsConnectionError(f"Could not reach the S3 endpoint: {underlying}")
        if isinstance(underlying, BotoCoreError):
            return AwsExecutionError(
                f"AWS SDK error ({type(underlying).__name__}): {underlying}"
            )
        return AwsExecutionError(
            f"Unexpected error ({type(underlying).__name__}): {underlying}"
        )

    @classmethod
    def _classify_client_error(
        cls, exc: ClientError, bucket: Optional[str]
    ) -> ExecutionError:
        """Classify an S3 service error response.

        Args:
            exc: The service error raised by the SDK.
            bucket: The bucket the failed request targeted, when there is one.

        Returns:
            The extension exception to raise instead of ``exc``.
        """
        error = exc.response.get("Error", {}) if isinstance(exc.response, dict) else {}
        code = str(error.get("Code", "") or "")
        message = str(error.get("Message", "") or "")
        detail = f"{code} - {message}" if message else (code or "unknown error code")

        if code in cls._AUTHENTICATION_CODES:
            return AwsAuthenticationError(f"AWS rejected the credential ({detail})")

        if code in cls._PERMISSION_CODES:
            target = f" for bucket {bucket}" if bucket else ""
            return AwsPermissionError(f"Access Denied{target} ({detail})")

        if code in cls._BUCKET_NOT_FOUND_CODES:
            if bucket:
                return AwsBucketNotFoundError(
                    f"Bucket {bucket} does not exist or is not accessible ({detail})"
                )
            return AwsBucketNotFoundError(
                f"The bucket does not exist or is not accessible ({detail})"
            )

        return AwsExecutionError(f"AWS S3 request failed ({detail})")

    @classmethod
    def _unwrap(cls, exc: Exception) -> Exception:
        """Follow the exception context of a wrapping SDK error.

        The transfer manager wraps a failed upload into ``S3UploadFailedError``
        and keeps the original exception as its context; the classification
        uses that original exception.

        Args:
            exc: The exception raised by the SDK.

        Returns:
            The wrapped exception when there is one, otherwise ``exc``.
        """
        current = exc
        while isinstance(current, S3UploadFailedError):
            context = current.__context__
            if not isinstance(context, Exception) or context is current:
                break
            current = context
        return current


class S3Operations:
    """Performs the S3 operations of the extension.

    Usage:
        operations = S3Operations(s3_client)
        names = operations.list_bucket_names()
        listing = operations.list_objects(input_data.bucket.value, record_cap)
        size = operations.upload_file(bucket, object_key, resolved_path)

    Every SDK failure is raised as the extension exception of the Exception
    Mapping Strategy, preserving the original error code and message.
    """

    _LIST_BUCKETS_OPERATION = "ListBuckets"
    _LIST_OBJECTS_OPERATION = "ListObjectsV2"
    _UPLOAD_FILE_OPERATION = "UploadFile"

    def __init__(self, client: BaseClient) -> None:
        """Store the S3 client used for every request.

        Args:
            client: An authenticated boto3 S3 client.
        """
        self._client = client

    def list_bucket_names(self) -> List[str]:
        """List the names of every bucket visible to the client.

        The continuation tokens of the account bucket list are followed until
        the list is exhausted; a response without a continuation token ends the
        traversal.

        Returns:
            The de-duplicated bucket names in ascending alphabetical order.

        Raises:
            ExecutionError: The classification of the SDK failure, if any.
        """
        names: List[str] = []
        continuation_token: Optional[str] = None

        while True:
            request: Dict[str, Any] = {}
            if continuation_token:
                request[PaginationKey.CONTINUATION_TOKEN] = continuation_token

            response = self._execute(
                self._LIST_BUCKETS_OPERATION,
                None,
                lambda: self._client.list_buckets(**request),
            )

            for bucket in response.get("Buckets") or []:
                name = bucket.get("Name")
                if name:
                    names.append(str(name))

            continuation_token = self._continuation_token(
                response,
                PaginationKey.CONTINUATION_TOKEN,
                PaginationKey.NEXT_CONTINUATION_TOKEN,
            )
            if not continuation_token:
                break

        sorted_names = sorted(set(names))
        logger.debug("Listed %d bucket names", len(sorted_names))
        return sorted_names

    def list_objects(self, bucket: str, record_cap: int) -> BucketListing:
        """List every object of a bucket, retaining at most ``record_cap`` records.

        The listing follows the continuation tokens until the bucket is
        exhausted. Every object on every page is counted; a record is retained
        only while fewer than ``record_cap`` records are held. Records stay in
        the order S3 returns them.

        Args:
            bucket: Name of the bucket to list.
            record_cap: Maximum number of records to retain.

        Returns:
            The total object count over all pages and the retained records.

        Raises:
            ExecutionError: The classification of the SDK failure, if any.
        """
        records: List[S3ObjectRecord] = []
        object_count = 0
        continuation_token: Optional[str] = None

        while True:
            request: Dict[str, Any] = {"Bucket": bucket}
            if continuation_token:
                request[PaginationKey.CONTINUATION_TOKEN] = continuation_token

            response = self._execute(
                self._LIST_OBJECTS_OPERATION,
                bucket,
                lambda: self._client.list_objects_v2(**request),
            )

            for item in response.get("Contents") or []:
                object_count += 1
                if len(records) < record_cap:
                    records.append(self._to_record(item))

            logger.debug(
                "Bucket %s page listed: %d objects so far, %d records retained",
                bucket,
                object_count,
                len(records),
            )

            continuation_token = self._continuation_token(
                response, PaginationKey.NEXT_CONTINUATION_TOKEN
            )
            if not response.get("IsTruncated") or not continuation_token:
                break

        return BucketListing(
            object_count=object_count,
            records=records,
            record_cap=record_cap,
        )

    def upload_file(self, bucket: str, object_key: str, local_path: str) -> int:
        """Upload a local file to a bucket under an object key.

        The SDK handles single-request and multipart uploads. The key is used
        exactly as given; an object already stored under that key is
        overwritten.

        Args:
            bucket: Name of the target bucket.
            object_key: The object key, used exactly as given.
            local_path: Path of the local file to upload.

        Returns:
            The size of the uploaded local file in bytes.

        Raises:
            ExecutionError: The classification of the SDK failure, if any.
        """
        size_bytes = os.path.getsize(local_path)

        logger.debug(
            "Uploading %d bytes from %s to s3://%s/%s",
            size_bytes,
            local_path,
            bucket,
            object_key,
        )
        self._execute(
            self._UPLOAD_FILE_OPERATION,
            bucket,
            lambda: self._client.upload_file(
                Filename=local_path,
                Bucket=bucket,
                Key=object_key,
            ),
        )
        return size_bytes

    @staticmethod
    def to_utc_iso(timestamp: Optional[datetime]) -> str:
        """Render a timestamp as an ISO 8601 UTC string with seconds precision.

        Args:
            timestamp: The timestamp returned by S3, or ``None``.

        Returns:
            The timestamp with an explicit ``+00:00`` offset (for example
            ``2026-12-20T11:02:44+00:00``), or an empty string for ``None``.
        """
        if timestamp is None:
            return ""
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        return (
            timestamp.astimezone(timezone.utc)
            .replace(microsecond=0)
            .isoformat()
        )

    def _to_record(self, item: Dict[str, Any]) -> S3ObjectRecord:
        """Build a listing record from one entry of a ListObjectsV2 response.

        Args:
            item: One entry of the ``Contents`` list of the response.

        Returns:
            The record holding the key, the size and the last modified time.
        """
        return S3ObjectRecord(
            key=str(item.get("Key", "")),
            size=int(item.get("Size", 0) or 0),
            last_modified=self.to_utc_iso(item.get("LastModified")),
        )

    @staticmethod
    def _continuation_token(response: Dict[str, Any], *keys: str) -> Optional[str]:
        """Read the continuation token of a paginated response.

        Args:
            response: The SDK response of a paginated call.
            *keys: The response keys that may carry the token, in order.

        Returns:
            The continuation token, or ``None`` when the response carries none.
        """
        for key in keys:
            token = response.get(key)
            if token:
                return str(token)
        return None

    def _execute(
        self,
        operation: str,
        bucket: Optional[str],
        call: Callable[[], _T],
    ) -> _T:
        """Run one SDK call and raise classified extension exceptions.

        Args:
            operation: Name of the S3 operation, used for diagnostics.
            bucket: The bucket the call targets, when there is one.
            call: The SDK call to run.

        Returns:
            The value returned by the SDK call.

        Raises:
            ExecutionError: The classification of the SDK failure, if any.
        """
        try:
            return call()
        except Exception as exc:
            error = S3ErrorClassifier.classify(exc, bucket)
            logger.debug("S3 %s failed: %s", operation, error.message)
            raise error from exc
