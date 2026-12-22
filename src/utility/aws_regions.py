"""AWS region metadata provider.

Reads the region names the installed AWS SDK supports for S3 from the SDK's
local metadata - no network call, no credential and no region needed.
"""

import logging
from typing import List

import boto3
from botocore.exceptions import BotoCoreError

from exceptions import AwsExecutionError

logger = logging.getLogger("UNV")


class AwsRegionProvider:
    """Provides the AWS regions the installed SDK supports for S3.

    Usage:
        regions = AwsRegionProvider().available_s3_regions()

    A failure to read the metadata is logged and raised as ``AwsExecutionError``
    so the caller can turn it into an empty list; no partial list is returned.
    """

    S3_SERVICE_NAME = "s3"

    def available_s3_regions(self) -> List[str]:
        """Return the S3 region names known to the installed AWS SDK.

        Returns:
            The de-duplicated region names in ascending alphabetical order.

        Raises:
            AwsExecutionError: The SDK region metadata could not be read, or
                the SDK reported no region for S3.
        """
        try:
            regions = boto3.session.Session().get_available_regions(
                self.S3_SERVICE_NAME
            )
        except (BotoCoreError, OSError) as exc:
            message = (
                f"Failed to read the AWS region metadata for "
                f"{self.S3_SERVICE_NAME}: {exc}"
            )
            logger.error("%s", message)
            raise AwsExecutionError(message) from exc

        if not regions:
            message = (
                f"The AWS SDK region metadata holds no region for "
                f"{self.S3_SERVICE_NAME}"
            )
            logger.error("%s", message)
            raise AwsExecutionError(message)

        names = sorted(set(regions))
        logger.debug("Found %d S3 regions in the AWS SDK metadata", len(names))
        return names
