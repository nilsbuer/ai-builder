"""Resolution and pre-flight validation of the local_file value.

Turns the value of the **local_file** input field into a filesystem path and
runs the checks that must pass before the Upload File action makes any AWS
call: the path exists, it is a file and it is readable by the Agent user.

An absolute path resolves to itself; a relative path resolves to the value
joined onto the task instance's Runtime Directory. No ``~`` expansion and no
other transformation takes place.
"""

import logging
import os
from dataclasses import dataclass
from typing import Optional

from exceptions import (
    LocalFileNotAFileError,
    LocalFileNotFoundError,
    LocalFileNotReadableError,
)

logger = logging.getLogger("UNV")


@dataclass(frozen=True)
class LocalFile:
    """A validated local file.

    Attributes:
        path: The resolved path that was checked.
        size_bytes: The size of the file in bytes.
    """

    path: str
    size_bytes: int


class LocalFileResolver:
    """Resolves the local_file value and runs the pre-flight checks.

    Usage:
        resolver = LocalFileResolver()
        resolved_path = resolver.resolve(input_data.local_file.value)
        size_bytes = resolver.validate(resolved_path)     # raises on failure

    ``resolve`` is separate from ``validate`` so the caller always holds the
    resolved path - the failure messages and the error record name the path
    that was actually checked.
    """

    def resolve(self, local_file: str, runtime_dir: Optional[str] = None) -> str:
        """Resolve the local_file value to a filesystem path.

        Args:
            local_file: The value of the **local_file** input field.
            runtime_dir: The task instance's Runtime Directory; the working
                directory when not given.

        Returns:
            The value unchanged for an absolute path, otherwise the value
            joined onto the Runtime Directory.
        """
        if os.path.isabs(local_file):
            return local_file

        base_directory = runtime_dir if runtime_dir is not None else os.getcwd()
        return os.path.join(base_directory, local_file)

    def validate(self, resolved_path: str) -> int:
        """Check that a resolved path is an existing readable regular file.

        Args:
            resolved_path: The path to check.

        Returns:
            The size of the file in bytes.

        Raises:
            LocalFileNotFoundError: The path does not exist.
            LocalFileNotAFileError: The path is a directory, not a file.
            LocalFileNotReadableError: The path is not readable by the Agent user.
        """
        if not os.path.exists(resolved_path):
            logger.debug("Local file path does not exist: %s", resolved_path)
            raise LocalFileNotFoundError(resolved_path)

        if not os.path.isfile(resolved_path):
            logger.debug("Local file path is not a file: %s", resolved_path)
            raise LocalFileNotAFileError(resolved_path)

        if not os.access(resolved_path, os.R_OK):
            logger.debug("Local file path is not readable: %s", resolved_path)
            raise LocalFileNotReadableError(resolved_path)

        return os.path.getsize(resolved_path)

    def resolve_and_validate(
        self, local_file: str, runtime_dir: Optional[str] = None
    ) -> LocalFile:
        """Resolve the local_file value and validate the resolved path.

        Args:
            local_file: The value of the **local_file** input field.
            runtime_dir: The task instance's Runtime Directory; the working
                directory when not given.

        Returns:
            The resolved path and the size of the validated file in bytes.

        Raises:
            LocalFileNotFoundError: The path does not exist.
            LocalFileNotAFileError: The path is a directory, not a file.
            LocalFileNotReadableError: The path is not readable by the Agent user.
        """
        resolved_path = self.resolve(local_file, runtime_dir)
        return LocalFile(
            path=resolved_path,
            size_bytes=self.validate(resolved_path),
        )
