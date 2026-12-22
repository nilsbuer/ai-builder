"""Rendering of the bucket listing for STDOUT.

Renders the retained object records as a plain-ASCII grid table and produces
the listing notices, exactly as worded in the List Objects execution flow. The
table uses ``+``, ``-`` and ``|`` characters only - no Unicode box-drawing
characters and no ANSI escapes.
"""

import logging
from typing import List, Sequence

from tabulate import tabulate

from utility.environment import EnvironmentConfigReader
from utility.s3_operations import BucketListing, S3ObjectRecord

logger = logging.getLogger("UNV")


class ListingOutputFormatter:
    """Renders the retained object records and the listing notices.

    Usage:
        formatter = ListingOutputFormatter()
        lines = formatter.render_listing(bucket, region, listing)

    The individual lines are available as well - ``header_line``,
    ``empty_bucket_line``, ``render_table``, ``total_line`` and
    ``truncation_notice`` - so the caller can write them in its own order.
    """

    TABLE_FORMAT = "pretty"
    COLUMN_HEADERS = ("Object Key", "Size", "Last Modified")
    COLUMN_ALIGN = ("left", "right", "left")

    def header_line(self, bucket: str, region: str) -> str:
        """Render the line that opens the listing output.

        Args:
            bucket: Name of the listed bucket.
            region: The region the listing ran in.

        Returns:
            The header line.
        """
        return f"Listing objects of bucket {bucket} in region {region}"

    def empty_bucket_line(self, bucket: str) -> str:
        """Render the line written instead of a table for an empty bucket.

        Args:
            bucket: Name of the listed bucket.

        Returns:
            The empty-bucket line.
        """
        return f"Bucket {bucket} is empty - 0 objects found."

    def total_line(self, bucket: str, object_count: int) -> str:
        """Render the total line of a non-empty bucket.

        Args:
            bucket: Name of the listed bucket.
            object_count: Total number of objects in the bucket.

        Returns:
            The total line.
        """
        return f"Total objects in bucket {bucket}: {object_count}"

    def truncation_notice(self, record_cap: int, object_count: int) -> str:
        """Render the notice written when the inline record cap was reached.

        Args:
            record_cap: The record cap that was applied.
            object_count: Total number of objects in the bucket.

        Returns:
            The truncation notice naming the cap and the total object count.
        """
        return (
            f"NOTE: Output truncated - showing the first {record_cap} of "
            f"{object_count} objects. Set "
            f"{EnvironmentConfigReader.MAX_OUTPUT_RECORDS_VAR} to change the "
            f"inline record limit."
        )

    def render_table(self, records: Sequence[S3ObjectRecord]) -> str:
        """Render the retained records as a plain-ASCII grid table.

        Args:
            records: The retained listing records.

        Returns:
            The rendered table, or an empty string when there is no record - an
            empty list renders as no table at all.
        """
        if not records:
            return ""

        rows = [[record.key, record.size, record.last_modified] for record in records]
        return tabulate(
            rows,
            headers=list(self.COLUMN_HEADERS),
            tablefmt=self.TABLE_FORMAT,
            colalign=self.COLUMN_ALIGN,
            disable_numparse=True,
        )

    def render_listing(self, bucket: str, region: str, listing: BucketListing) -> List[str]:
        """Render the complete listing output of a bucket.

        The lines are produced in the order of the List Objects execution flow:
        the header line, then either the empty-bucket line or the table, the
        total line, and the truncation notice when the record cap was reached.

        Args:
            bucket: Name of the listed bucket.
            region: The region the listing ran in.
            listing: The result of the complete bucket listing.

        Returns:
            The output lines; the table entry is a multi-line string.
        """
        lines = [self.header_line(bucket, region)]

        if listing.object_count == 0:
            lines.append(self.empty_bucket_line(bucket))
            return lines

        table = self.render_table(listing.records)
        if table:
            lines.append(table)

        lines.append(self.total_line(bucket, listing.object_count))

        if listing.truncated:
            lines.append(
                self.truncation_notice(listing.record_cap, listing.object_count)
            )

        return lines
