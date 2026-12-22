"""
Exceptions module template for UAC Universal Extensions.

This module provides:
- Base ExecutionError class
- Standard exception types (DataValidationError, ConnectionError, etc.)
- ErrorManager singleton for error collection
- Exit code conventions

CUSTOMIZE:
- Add custom exception types for your extension
- Modify ErrorManager methods if needed
"""
from typing import Optional

class ExecutionError(Exception):
    """
    The default error raised by an extension.

    All extension errors must inherit from it.

    Attrs:
        exit_code: The exit code of the extension (for UAC)
        message: The error message for status description
    """

    exit_code: int = 1
    message: str = "Execution Failed"

    def __init__(self, message: Optional[str] = None):
        """
        Initialize exception.

        Args:
            message: Optional message that will be appended to the default message.

        Note:
            To return result data with errors, use error_manager.set_result()
            before raising the exception.
        """
        if message:
            self.message = f"{self.message}: {message}"

        super().__init__(self.message)

class DataValidationError(ExecutionError):
    """Raised when an input field is invalid."""
    exit_code = 20
    message = "Data Validation Error"

class UnexpectedSystemError(ExecutionError):
    """Raised for unexpected system errors."""
    exit_code = 1
    message = "System Error"

class LocalFileNotFoundError(ExecutionError):
    """
    Raised when the resolved local_file path does not exist.

    Raised by the Local File Path Resolver and Validator during the pre-flight
    check of the Upload File action, before any AWS call is made. The message
    argument is the resolved path, producing
    ``Local file does not exist: <resolved path>``.
    """
    exit_code = 20
    message = "Local file does not exist"

class LocalFileNotAFileError(ExecutionError):
    """
    Raised when the resolved local_file path is a directory, not a file.

    Raised by the Local File Path Resolver and Validator during the pre-flight
    check of the Upload File action, before any AWS call is made. The message
    argument is the resolved path, producing
    ``Local file path is a directory: <resolved path>``.
    """
    exit_code = 20
    message = "Local file path is a directory"

class LocalFileNotReadableError(ExecutionError):
    """
    Raised when the resolved local_file path is not readable by the Agent user.

    Raised by the Local File Path Resolver and Validator during the pre-flight
    check of the Upload File action, before any AWS call is made. The message
    argument is the resolved path, producing
    ``Local file is not readable: <resolved path>``.
    """
    exit_code = 20
    message = "Local file is not readable"

class AwsAuthenticationError(ExecutionError):
    """
    Raised when AWS rejects the selected credential.

    Used when the credential carries no usable access key ID or secret access
    key, or when S3 rejects it as unknown, malformed or expired (invalid access
    key ID, signature mismatch, expired or invalid session token). The message
    argument is the error description, producing
    ``Authentication Error: <description>``.
    """
    exit_code = 1
    message = "Authentication Error"

class AwsPermissionError(ExecutionError):
    """
    Raised when the credential lacks the permission for the bucket or operation.

    Used when S3 refuses a request because the credential is not allowed to
    list buckets, list the bucket or write the object. The message argument is
    the error description, producing ``Permission Error: <description>``.
    """
    exit_code = 1
    message = "Permission Error"

class AwsBucketNotFoundError(ExecutionError):
    """
    Raised when the selected bucket does not exist or is not accessible.

    Used when S3 reports the bucket as non-existent, or when the bucket name
    belongs to another account and cannot be reached. The message argument is
    the error description naming the bucket, producing
    ``Bucket Error: <description>``.
    """
    exit_code = 1
    message = "Bucket Error"

class AwsConnectionError(ExecutionError):
    """
    Raised when the S3 endpoint cannot be reached or a request times out.

    Used when the endpoint cannot be resolved or reached, or a request exceeds
    the HTTP timeout read from ``UE_HTTP_TIMEOUT``. The condition is transient -
    a retry may succeed. The message argument is the error description,
    producing ``Connection Error: <description>``.
    """
    exit_code = 1
    message = "Connection Error"

class AwsExecutionError(ExecutionError):
    """
    Raised for every other AWS SDK failure or unexpected error.

    Used when the SDK raises anything not covered by the authentication,
    permission, missing-bucket or connection conditions (for example request
    parameter errors, throttling that survived the SDK retries, service-side
    errors), and when any other unexpected exception occurs. The message
    argument is the error description, which preserves the original error code
    and message, producing ``Execution Error: <description>``.
    """
    exit_code = 1
    message = "Execution Error"
