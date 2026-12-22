"""Utility package - reusable helpers of the extension.

Public names:

- ``EnvironmentConfigReader`` / ``RunConfig`` - run parameters from the environment
- ``AwsClientFactory`` / ``AwsCredentialValues`` - credential handling and S3 clients
- ``AwsRegionProvider`` - AWS region metadata for the region dropdown
- ``S3Operations`` / ``S3ObjectRecord`` / ``BucketListing`` / ``S3ErrorClassifier``
  - the S3 operations and the SDK error classification
- ``LocalFileResolver`` / ``LocalFile`` - local file path resolution and pre-flight checks
- ``ListingOutputFormatter`` - the STDOUT table and listing notices
"""

from utility.aws_credentials import AwsClientFactory, AwsCredentialValues
from utility.aws_regions import AwsRegionProvider
from utility.environment import EnvironmentConfigReader, RunConfig
from utility.listing_formatter import ListingOutputFormatter
from utility.local_file import LocalFile, LocalFileResolver
from utility.s3_operations import (
    BucketListing,
    S3ErrorClassifier,
    S3ObjectRecord,
    S3Operations,
)

__all__ = [
    "AwsClientFactory",
    "AwsCredentialValues",
    "AwsRegionProvider",
    "BucketListing",
    "EnvironmentConfigReader",
    "ListingOutputFormatter",
    "LocalFile",
    "LocalFileResolver",
    "RunConfig",
    "S3ErrorClassifier",
    "S3ObjectRecord",
    "S3Operations",
]
