"""Upload File action - uploads a local file to the selected S3 bucket.

Resolves the value of the **local_file** field to a filesystem path, runs the
pre-flight checks before any AWS call and uploads the file to the selected
bucket under the object key exactly as typed.
"""

import logging

from actions.output import ActionOutput, ErrorRecord
from exceptions import ExecutionError
from fields import InputFields
from fields.input import ActionName
from fields.output import OutputFields
from manager import ExtensionManager
from utility import AwsClientFactory, LocalFile, LocalFileResolver, S3Operations

logger = logging.getLogger("UNV")
extension_manager = ExtensionManager()


class UploadFile:
    """Uploads the local file to the selected bucket under the given object key.

    Usage:
        ACTION_MAPPER["Upload File"](input_data)

    The credentials handler is initialised once at construction. The S3 client
    is built only after the local file passed its pre-flight checks, so a
    validation failure never reaches AWS.
    """

    def __init__(self, input_data: InputFields) -> None:
        """Store the fields of the run and the credentials handler.

        Args:
            input_data: The validated input fields of the task instance.
        """
        self._input = input_data
        self._output_fields = OutputFields()
        self._resolver = LocalFileResolver()
        self._client_factory = AwsClientFactory(input_data.aws_credential)
        self._bucket = input_data.bucket_name
        self._object_key = input_data.object_key_value
        self._region = input_data.region_name
        self._local_file_value = input_data.local_file_path

    def execute(self) -> ActionOutput:
        """Validate the local file, upload it and report the result.

        Returns:
            ActionOutput carrying the destination and the STDOUT lines of the upload.

        Raises:
            ExecutionError: The local file validation failure, or the
                classified SDK failure.
        """
        logger.info(
            "Starting the Upload File action: bucket=%s, object_key=%s, region=%s",
            self._bucket,
            self._object_key,
            self._region,
        )
        self._ensure_not_cancelled()

        local_file = self._validated_local_file()

        logger.info(
            "Uploading %s (%d bytes) to s3://%s/%s",
            local_file.path,
            local_file.size_bytes,
            self._bucket,
            self._object_key,
        )
        size_bytes = self._upload(local_file.path)

        self._output_fields.update(
            uploaded_bucket=self._bucket,
            uploaded_object_key=self._object_key,
        )
        logger.info(
            "Upload of %s to s3://%s/%s complete: %d bytes",
            local_file.path,
            self._bucket,
            self._object_key,
            size_bytes,
        )

        return ActionOutput(
            action=ActionName.UPLOAD_FILE,
            bucket=self._bucket,
            object_key=self._object_key,
            local_path=local_file.path,
            size_bytes=size_bytes,
            message=(
                f"Success: Uploaded {local_file.path} to "
                f"s3://{self._bucket}/{self._object_key}"
            ),
        )

    def _validated_local_file(self) -> LocalFile:
        """Resolve the local_file value and run the pre-flight checks.

        Returns:
            The resolved path and the byte size of the validated file.

        Raises:
            ExecutionError: The validation failure with the category prefix in
                its message; the error record names the resolved path.
        """
        resolved_path = self._resolver.resolve(self._local_file_value)

        try:
            size_bytes = self._resolver.validate(resolved_path)
        except ExecutionError as exc:
            raise self._validation_failure(exc, resolved_path)

        logger.debug(
            "Local file validated: %s (%d bytes)", resolved_path, size_bytes
        )
        return LocalFile(path=resolved_path, size_bytes=size_bytes)

    def _upload(self, local_path: str) -> int:
        """Upload the file to the selected bucket under the object key.

        Args:
            local_path: The resolved path of the validated local file.

        Returns:
            The size of the uploaded file in bytes.

        Raises:
            ExecutionError: The classified credential or SDK failure, if any.
        """
        try:
            operations = S3Operations(
                self._client_factory.create_s3_client(self._region)
            )
            size_bytes = operations.upload_file(
                self._bucket, self._object_key, local_path
            )
        except ExecutionError as exc:
            self._record_failure(exc)
            raise

        return size_bytes

    def _validation_failure(
        self, exc: ExecutionError, resolved_path: str
    ) -> ExecutionError:
        """Record a local_file validation failure and return the exception to raise.

        The error record carries the ``Validation Error`` category and the
        resolved path; the status description of the run is prefixed with the
        same category.

        Args:
            exc: The validation exception raised by the resolver.
            resolved_path: The path that was checked.

        Returns:
            The exception to raise, with the category prefix in its message.
        """
        description = exc.message
        message = (
            f"{ErrorRecord.VALIDATION_CATEGORY}"
            f"{ErrorRecord.CATEGORY_SEPARATOR}{description}"
        )

        extension_manager.set_result(
            ErrorRecord.build(
                exc,
                category=ErrorRecord.VALIDATION_CATEGORY,
                description=description,
                path=resolved_path,
            )
        )
        logger.error("%s", message)

        exc.message = message
        exc.args = (message,)
        return exc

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
            ExecutionError: The task instance was cancelled before the upload.
        """
        if not extension_manager.is_cancelled():
            return

        logger.warning("The Upload File action was cancelled before it started")
        error = ExecutionError("The run was cancelled")
        self._record_failure(error)
        raise error
