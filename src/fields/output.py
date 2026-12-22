"""OutputFields dataclass for real-time UI updates."""

from dataclasses import dataclass, fields as dataclass_fields
from typing import Optional
from universal_extension import ui
from fields.types import Text


@dataclass
class OutputFields:
    """Real-time output fields for UAC UI updates.

    The extension carries three output fields, each set only by the action that
    produces it:

    - ``object_count`` - total number of objects of the bucket, set by a
      successful List Objects run.
    - ``uploaded_bucket`` - bucket the object was written to, set by a
      successful Upload File run.
    - ``uploaded_object_key`` - object key the file was written to, set by a
      successful Upload File run.

    The field variables of the upload pair are named ``uploaded_bucket`` and
    ``uploaded_object_key`` (not ``bucket`` and ``object_key``) because field
    names are unique within a template and the input fields already use those
    names. The Extension Output result object of the Upload File action carries
    the values under the keys ``bucket`` and ``object_key``.

    All output fields use the Text wrapper type.
    """

    object_count: Optional[Text] = None
    uploaded_bucket: Optional[Text] = None
    uploaded_object_key: Optional[Text] = None

    def update(self, **fields):
        """Update fields and sync with UAC UI in real-time.

        Args:
            **fields: Field names and values to update (strings will be wrapped in Text)
        """
        for field_name, field_value in fields.items():
            if hasattr(self, field_name):
                # Wrap string values in Text type
                if isinstance(field_value, str):
                    field_value = Text(field_value)
                setattr(self, field_name, field_value)
        ui.update_output_fields(fields)

    def to_dict(self) -> dict:
        """Get current fields as dictionary.

        Returns:
            Dict with non-None field values (Text wrappers unwrapped to strings)
        """
        result = {}
        for field in dataclass_fields(self):
            v = getattr(self, field.name)
            if v is not None:
                result[field.name] = v.value if isinstance(v, Text) else v
        return result

    def clear(self):
        """Reset all fields to None."""
        self.object_count = None
        self.uploaded_bucket = None
        self.uploaded_object_key = None
