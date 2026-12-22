"""AWS credential handling and S3 client construction.

Turns the selected UAC credential and the selected region into an authenticated
S3 client. The credential values are passed to the SDK explicitly, so the SDK
cannot fall back to environment variables, shared profile files or the instance
profile. Credential values are never logged.
"""

import logging
from dataclasses import dataclass
from typing import Optional

import boto3
from botocore.client import BaseClient
from botocore.config import Config

from exceptions import AwsAuthenticationError
from fields.types import Credential
from utility.environment import EnvironmentConfigReader

logger = logging.getLogger("UNV")


@dataclass(frozen=True)
class AwsCredentialValues:
    """The AWS credential values taken from a UAC credential field.

    One credential attribute per value, with no fallback between attributes:

    - ``user`` holds the AWS access key ID
    - ``password`` holds the AWS secret access key
    - ``token`` optionally holds the AWS session token

    Attributes:
        access_key_id: The AWS access key ID.
        secret_access_key: The AWS secret access key.
        session_token: The AWS session token, or ``None`` when none is sent.
    """

    access_key_id: str
    secret_access_key: str
    session_token: Optional[str] = None

    @classmethod
    def from_credential(cls, credential: Optional[Credential]) -> "AwsCredentialValues":
        """Extract the AWS credential values from a UAC credential field.

        Args:
            credential: The credential selected in the task form, or ``None``.

        Returns:
            The credential values with an empty ``token`` mapped to ``None``.

        Raises:
            AwsAuthenticationError: The credential is absent, or carries no
                usable access key ID or secret access key.
        """
        if credential is None:
            raise AwsAuthenticationError("No AWS credential is selected")

        access_key_id = (credential.user or "").strip()
        secret_access_key = (credential.password or "").strip()
        session_token = (credential.token or "").strip() or None

        if not access_key_id:
            raise AwsAuthenticationError(
                "The selected credential carries no AWS access key ID"
            )
        if not secret_access_key:
            raise AwsAuthenticationError(
                "The selected credential carries no AWS secret access key"
            )

        return cls(
            access_key_id=access_key_id,
            secret_access_key=secret_access_key,
            session_token=session_token,
        )


class AwsClientFactory:
    """Builds authenticated AWS S3 clients from the selected UAC credential.

    Usage:
        factory = AwsClientFactory(input_data.aws_credential.value)
        s3 = factory.create_s3_client(input_data.region.value)
        s3 = factory.create_bucket_listing_client()   # bucket dropdown

    The factory applies the HTTP timeout read from ``UE_HTTP_TIMEOUT`` to every
    client it builds and uses the SDK's default retry behaviour with standard
    AWS endpoints - no endpoint override.
    """

    BUCKET_LISTING_REGION = "us-east-1"
    S3_SERVICE_NAME = "s3"

    def __init__(self, credential: Optional[Credential]) -> None:
        """Store the credential selected in the task form.

        Args:
            credential: The UAC credential field value used for every request.
        """
        self._credential = credential
        self._config_reader = EnvironmentConfigReader()

    def create_s3_client(self, region: str) -> BaseClient:
        """Create an S3 client bound to ``region``.

        The client authenticates only with the selected UAC credential: the
        access key pair, and the session token when the credential carries one.

        Args:
            region: The AWS region the client is bound to.

        Returns:
            An authenticated boto3 S3 client.

        Raises:
            AwsAuthenticationError: The selected credential carries no usable
                access key ID or secret access key.
        """
        values = AwsCredentialValues.from_credential(self._credential)
        http_timeout = self._config_reader.read_http_timeout()

        session = boto3.session.Session(
            aws_access_key_id=values.access_key_id,
            aws_secret_access_key=values.secret_access_key,
            aws_session_token=values.session_token,
        )
        config = Config(
            connect_timeout=http_timeout,
            read_timeout=http_timeout,
        )

        logger.debug(
            "Creating S3 client: region=%s, http_timeout=%d, session_token=%s",
            region,
            http_timeout,
            "present" if values.session_token else "absent",
        )
        return session.client(self.S3_SERVICE_NAME, region_name=region, config=config)

    def create_bucket_listing_client(self) -> BaseClient:
        """Create the S3 client used by the bucket dropdown.

        ListBuckets is account-global, so the client is always bound to
        ``us-east-1`` regardless of the region selected in the task form.

        Returns:
            An authenticated boto3 S3 client bound to ``us-east-1``.

        Raises:
            AwsAuthenticationError: The selected credential carries no usable
                access key ID or secret access key.
        """
        return self.create_s3_client(self.BUCKET_LISTING_REGION)
