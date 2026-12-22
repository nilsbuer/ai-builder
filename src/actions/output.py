"""ActionOutput dataclass for action return values.

Carries the payload of the Extension Output result of a run and the data
needed to write the STDOUT output of the run. Also defines the error record
that the actions write to the Extension Output result before they fail.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from exceptions import ExecutionError
from fields.input import ActionName
from utility import BucketListing, ListingOutputFormatter, S3ObjectRecord


@dataclass
class ActionOutput:
    """Output of one action run.

    The Extension Output payload and the STDOUT output of the two actions of
    this extension are produced from the fields below:

    - **List Objects**: the retained listing (``listing``) is the payload -
      ``object_count``, ``objects`` and ``truncated`` - and is what
      ``print_output()`` renders through the Listing Output Formatter.
    - **Upload File**: the payload is ``bucket`` and ``object_key``; the
      resolved local path and the byte count are carried for the STDOUT lines
      of the upload.
    - ``bucket`` holds the bucket the run operated on for both actions (the
      listed bucket, or the bucket the object was written to).
    - ``message`` becomes the status description of the run.

    Failures never reach this dataclass: the action writes the error record of
    the Exception Mapping Strategy to the Extension Output result through
    ``ErrorRecord`` and then raises.
    """

    #: Action that produced this output (a value of ActionName).
    action: Optional[str] = None

    #: List Objects - the complete listing result (total count and retained records).
    listing: Optional[BucketListing] = None

    #: Bucket the run operated on, and the region the run was executed in.
    bucket: Optional[str] = None
    region: Optional[str] = None

    #: Upload File - object key, resolved local path and uploaded size in bytes.
    object_key: Optional[str] = None
    local_path: Optional[str] = None
    size_bytes: Optional[int] = None

    #: Human-readable result message - becomes the status description.
    message: Optional[str] = None

    # Control fields (from template Choice fields). The template of this
    # extension defines no such field, so both lists stay empty and the whole
    # STDOUT output and every result key is produced.
    stdout_options: List[str] = None
    output_options: List[str] = None

    def __post_init__(self):
        """Initialize control fields with defaults."""
        if self.stdout_options is None:
            self.stdout_options = []
        if self.output_options is None:
            self.output_options = []

    def print_output(self) -> None:
        """Write the STDOUT output of the run.

        The template of this extension defines no STDOUT control field, so
        there is nothing to select from and the complete output of the action
        is written.
        """
        if self.action == ActionName.LIST_OBJECTS:
            self._print_listing()
        elif self.action == ActionName.UPLOAD_FILE:
            self._print_upload()

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for Extension Output (unv_output).

        Serialization rules:
        - List Objects → ``object_count`` (int), ``objects`` (list of plain
          dicts) and ``truncated`` (bool).
        - Upload File → ``bucket`` and ``object_key`` (plain strings).
        - No ``errors`` key - extension.py adds the errors array on failure only.
        """
        output: Dict[str, Any] = {}

        if self.action == ActionName.LIST_OBJECTS:
            output.update(self._listing_result())
        elif self.action == ActionName.UPLOAD_FILE:
            output.update(self._upload_result())

        return output

    def _print_listing(self) -> None:
        """Write the header, table, total and truncation notice of a listing."""
        if self.listing is None or self.bucket is None or self.region is None:
            return

        formatter = ListingOutputFormatter()
        for line in formatter.render_listing(self.bucket, self.region, self.listing):
            print(line, flush=True)

    def _print_upload(self) -> None:
        """Write the start and completion line of an upload."""
        if self.bucket is None or self.object_key is None or self.local_path is None:
            return

        destination = f"s3://{self.bucket}/{self.object_key}"
        print(f"Uploading local file {self.local_path} to {destination}", flush=True)

        if self.size_bytes is not None:
            print(
                f"Upload complete: {destination} ({int(self.size_bytes)} bytes)",
                flush=True,
            )

    def _listing_result(self) -> Dict[str, Any]:
        """Return the Extension Output payload of a List Objects run.

        Returns:
            The total object count, the retained records and the truncation flag.
        """
        if self.listing is None:
            return {}

        return {
            "object_count": int(self.listing.object_count),
            "objects": [
                self._record_dict(record) for record in self.listing.records
            ],
            "truncated": bool(self.listing.truncated),
        }

    def _upload_result(self) -> Dict[str, Any]:
        """Return the Extension Output payload of an Upload File run.

        Returns:
            The bucket and the object key the file was written to.
        """
        output: Dict[str, Any] = {}

        if self.bucket is not None:
            output["bucket"] = self.bucket
        if self.object_key is not None:
            output["object_key"] = self.object_key

        return output

    @staticmethod
    def _record_dict(record: S3ObjectRecord) -> Dict[str, Any]:
        """Convert one retained listing record to a plain result dict.

        Args:
            record: The retained listing record.

        Returns:
            The record with its key, size in bytes and last modified timestamp.
        """
        return {
            "key": record.key,
            "size": int(record.size),
            "last_modified": record.last_modified,
        }


class ErrorRecord:
    """The error record written to the Extension Output result of a failed run.

    Every failure of the extension - whatever its category - writes the same
    record shape:

        {"error": {"category": "<category>", "description": "<description>"}}

    The category is the text that starts the status description of the failed
    run and the description is the reason of the failure. The local_file
    validation failures of the Upload File action additionally carry the
    resolved ``path``.

    The exceptions of ``exceptions`` build their message as
    ``<category>: <description>``, where the category is the class-level
    ``message`` of the exception class.
    """

    CATEGORY_SEPARATOR = ": "
    VALIDATION_CATEGORY = "Validation Error"

    @classmethod
    def build(
        cls,
        error: ExecutionError,
        category: Optional[str] = None,
        description: Optional[str] = None,
        path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Return the Extension Output result of a failed run.

        Args:
            error: The raised extension exception.
            category: Category of the failure, when it differs from the
                category of the exception class.
            description: Reason of the failure, when it differs from the
                description derived from the exception message.
            path: The resolved local_file path; added for the validation
                failures of the Upload File action.

        Returns:
            The ``{"error": {...}}`` result object.
        """
        record: Dict[str, Any] = {
            "category": category or cls.category(error),
            "description": description or cls.description(error),
        }
        if path is not None:
            record["path"] = path
        return {"error": record}

    @classmethod
    def category(cls, error: ExecutionError) -> str:
        """Return the failure category of an extension exception.

        Args:
            error: The raised extension exception.

        Returns:
            The class-level message of the exception class, which is the text
            that starts the status description built from its message.
        """
        return type(error).message

    @classmethod
    def description(cls, error: ExecutionError) -> str:
        """Return the failure reason with the category prefix removed.

        Args:
            error: The raised extension exception.

        Returns:
            The message of the exception without its ``<category>: `` prefix.
        """
        prefix = f"{cls.category(error)}{cls.CATEGORY_SEPARATOR}"
        message = error.message
        return message[len(prefix):] if message.startswith(prefix) else message
