"""List Objects action - lists every object of the selected S3 bucket.

Streams the complete bucket listing page by page, reports the result as an
ASCII table on STDOUT and as a structured record list in the Extension Output.
The inline record cap of ``UE_MAX_OUTPUT_RECORDS`` limits how many records are
retained but never how deeply the listing traverses the bucket.
"""

import logging
from typing import Optional

from actions.output import ActionOutput, ErrorRecord
from exceptions import ExecutionError
from fields import InputFields
from fields.input import ActionName
from fields.output import OutputFields
from manager import ExtensionManager
from utility import (
    AwsClientFactory,
    BucketListing,
    EnvironmentConfigReader,
    S3Operations,
)

logger = logging.getLogger("UNV")
extension_manager = ExtensionManager()


class ListObjects:
    """Lists every object of the selected S3 bucket.

    Usage:
        ACTION_MAPPER["List Objects"](input_data)

    The run configuration is read and the S3 client is built once at
    construction; ``execute()`` streams the bucket and reports the result.
    """

    def __init__(self, input_data: InputFields) -> None:
        """Read the run configuration and build the S3 client of the run.

        Args:
            input_data: The validated input fields of the task instance.
        """
        self._input = input_data
        self._output_fields = OutputFields()
        self._record_cap = EnvironmentConfigReader().read_max_output_records()
        self._bucket = input_data.bucket_name
        self._region = input_data.region_name
        self._listing: Optional[BucketListing] = None
        self._operations = self._create_operations()

    def execute(self) -> ActionOutput:
        """List the bucket and report the complete result.

        Returns:
            ActionOutput carrying the listing for STDOUT and the Extension Output.
        """
        logger.info(
            "Starting the List Objects action: bucket=%s, region=%s, record_cap=%d",
            self._bucket,
            self._region,
            self._record_cap,
        )
        self._ensure_not_cancelled()

        self._list_bucket()

        logger.info(
            "Listing of bucket %s complete: %d objects, %d records retained",
            self._bucket,
            self._listing.object_count,
            len(self._listing.records),
        )
        self._output_fields.update(object_count=str(self._listing.object_count))

        return ActionOutput(
            action=ActionName.LIST_OBJECTS,
            listing=self._listing,
            bucket=self._bucket,
            region=self._region,
            message=(
                f"Success: Listed {self._listing.object_count} objects in "
                f"bucket {self._bucket}"
            ),
        )

    def _create_operations(self) -> S3Operations:
        """Build the S3 operations bound to the authenticated client.

        The client authenticates only with the selected UAC credential and is
        bound to the selected region.

        Returns:
            The S3 operations of the run.

        Raises:
            ExecutionError: The classified credential failure, if any.
        """
        try:
            client = AwsClientFactory(self._input.aws_credential).create_s3_client(
                self._region
            )
        except ExecutionError as exc:
            self._record_failure(exc)
            raise

        logger.debug("S3 client created for region %s", self._region)
        return S3Operations(client)

    def _list_bucket(self) -> None:
        """Stream the complete bucket listing into ``self._listing``.

        Raises:
            ExecutionError: The classified SDK failure, if any.
        """
        try:
            listing = self._operations.list_objects(self._bucket, self._record_cap)
        except ExecutionError as exc:
            self._record_failure(exc)
            raise

        self._listing = listing

        if listing.truncated:
            self._warn_truncated()

    def _warn_truncated(self) -> None:
        """Write the WARNING record of a truncated listing to STDERR."""
        logger.warning(
            "Output truncated for bucket %s: showing the first %d of %d objects. "
            "Set %s to change the inline record limit.",
            self._bucket,
            self._listing.record_cap,
            self._listing.object_count,
            EnvironmentConfigReader.MAX_OUTPUT_RECORDS_VAR,
        )

    def _record_failure(self, exc: ExecutionError) -> None:
        """Write the failure record to the Extension Output and log it to STDERR.

        Args:
            exc: The extension exception that is about to be raised.
        """
        extension_manager.set_result(ErrorRecord.build(exc))
        logger.error("%s", exc.message)

    def _ensure_not_cancelled(self) -> None:
        """Stop the run when the Agent cancelled the task instance.

        Raises:
            ExecutionError: The task instance was cancelled before the listing.
        """
        if not extension_manager.is_cancelled():
            return

        logger.warning("The List Objects action was cancelled before it started")
        error = ExecutionError("The run was cancelled")
        self._record_failure(error)
        raise error
