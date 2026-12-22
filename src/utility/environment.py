"""Reader for the operator-tunable run parameters of the extension.

Supplies the two run parameters read from the process environment, each with
its default and its validation:

- ``UE_MAX_OUTPUT_RECORDS`` - the inline record cap of the bucket listing
- ``UE_HTTP_TIMEOUT`` - the per-call HTTP timeout of every S3 request, in seconds

No AWS configuration variable or file is read here or anywhere else in the
extension - the only credential source is the UAC credential field.
"""

import logging
import os
from dataclasses import dataclass

logger = logging.getLogger("UNV")


@dataclass(frozen=True)
class RunConfig:
    """The operator-tunable run parameters of a single run.

    Attributes:
        max_output_records: Maximum number of listing records kept inline.
        http_timeout: Per-call HTTP timeout of every S3 request, in seconds.
    """

    max_output_records: int
    http_timeout: int


class EnvironmentConfigReader:
    """Reads the operator-tunable run parameters from the process environment.

    Every parameter falls back to its default when the environment variable is
    unset, empty, not an integer or lower than ``1``. An empty, non-integer or
    out-of-range value logs a WARNING naming the offending value and the
    default applied; an unset variable silently takes the default.

    Usage:
        reader = EnvironmentConfigReader()
        config = reader.read()
        cap = config.max_output_records
        timeout = config.http_timeout
    """

    MAX_OUTPUT_RECORDS_VAR = "UE_MAX_OUTPUT_RECORDS"
    HTTP_TIMEOUT_VAR = "UE_HTTP_TIMEOUT"
    DEFAULT_MAX_OUTPUT_RECORDS = 100
    DEFAULT_HTTP_TIMEOUT = 60

    def read(self) -> RunConfig:
        """Read both run parameters.

        Returns:
            RunConfig holding the inline record cap and the HTTP timeout.
        """
        return RunConfig(
            max_output_records=self.read_max_output_records(),
            http_timeout=self.read_http_timeout(),
        )

    def read_max_output_records(self) -> int:
        """Read the inline record cap from ``UE_MAX_OUTPUT_RECORDS``.

        Returns:
            The configured cap, or ``100`` when the variable is unusable.
        """
        return self._read_positive_int(
            self.MAX_OUTPUT_RECORDS_VAR,
            self.DEFAULT_MAX_OUTPUT_RECORDS,
        )

    def read_http_timeout(self) -> int:
        """Read the per-call HTTP timeout in seconds from ``UE_HTTP_TIMEOUT``.

        Returns:
            The configured timeout, or ``60`` when the variable is unusable.
        """
        return self._read_positive_int(
            self.HTTP_TIMEOUT_VAR,
            self.DEFAULT_HTTP_TIMEOUT,
        )

    def _read_positive_int(self, variable_name: str, default: int) -> int:
        """Read a positive integer environment variable with its default.

        Args:
            variable_name: Name of the environment variable.
            default: Value used when the variable is absent or unusable.

        Returns:
            The parsed value, or ``default``.
        """
        raw_value = os.environ.get(variable_name)
        if raw_value is None:
            logger.debug("%s is unset, using default %d", variable_name, default)
            return default

        parsed_value = self._parse_positive_int(raw_value)
        if parsed_value is None:
            logger.warning(
                "Unusable value for %s: %r - expected an integer >= 1, applying default %d",
                variable_name,
                raw_value,
                default,
            )
            return default

        logger.debug("%s=%d", variable_name, parsed_value)
        return parsed_value

    @staticmethod
    def _parse_positive_int(raw_value: str) -> int | None:
        """Parse an integer greater than zero.

        Args:
            raw_value: Raw environment variable value.

        Returns:
            The parsed integer, or ``None`` when the value is empty, not an
            integer or lower than ``1``.
        """
        stripped = raw_value.strip()
        if not stripped:
            return None
        try:
            value = int(stripped)
        except ValueError:
            return None
        return value if value >= 1 else None
