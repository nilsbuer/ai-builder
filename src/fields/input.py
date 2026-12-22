"""InputFields dataclass for input parsing and validation."""

from dataclasses import dataclass, fields as dataclass_fields, asdict
from enum import StrEnum
from pathlib import Path
from typing import Optional, Union, get_type_hints, get_origin, get_args
from fields.output import OutputFields
from fields.types import (
    Text,
    Integer,
    Float,
    Boolean,
    SingleChoice,
    MultiChoice,
    Credential,
    Script,
    Array,
)
from exceptions import DataValidationError
from manager import ExtensionManager

extension_manager = ExtensionManager()


class ActionName(StrEnum):
    """The actions the extension exposes.

    The values match the choice values of the ``action`` field in template.json
    and are used as the keys of the action mapper.
    """

    LIST_OBJECTS = "List Objects"
    UPLOAD_FILE = "Upload File"


@dataclass
class InputFields:
    """Input fields from UAC with validation.

    The field set is deliberately minimal: the action to execute, the AWS
    credential, the region and the bucket for both actions, and the local file
    path plus object key for the Upload File action only.

    All user-defined fields are Optional - the UAC Controller enforces the
    required, choice and visibility constraints of template.json. Validation in
    this file covers only the constraints the template cannot express.
    """

    # User-defined fields - ALWAYS Optional, even if required in template.json
    action: Optional[SingleChoice] = None
    aws_credential: Optional[Credential] = None
    region: Optional[SingleChoice] = None
    bucket: Optional[SingleChoice] = None
    local_file: Optional[Text] = None
    object_key: Optional[Text] = None

    # Previous run output (auto-populated for re-runs)
    previous_output: Optional[OutputFields] = None

    # Skip validation flag (internal use only)
    _skip_validation: bool = False

    @staticmethod
    def preprocess_fields(fields: dict) -> dict:
        """Preprocess raw UAC fields before creating InputFields.

        Converts raw UAC values to wrapper type instances:
        1. Filters out flattened credential fields (containing dots)
        2. Wraps values in appropriate wrapper types based on field type hints
        3. Extracts previous OutputFields if present (from re-runs)
        """

        processed = {}
        previous_output_data = {}

        # Get all OutputFields field names for detection
        output_field_names = {f.name for f in dataclass_fields(OutputFields)}

        # Get type hints to detect wrapper types
        type_hints = get_type_hints(InputFields)

        # Map field names to their wrapper types
        field_wrapper_types = {}
        for field_name, field_type in type_hints.items():
            # Get base type (unwrap Optional)
            base_type = field_type
            if get_origin(field_type) is Union:
                args = get_args(field_type)
                # Filter out NoneType to get the actual type
                non_none_args = [arg for arg in args if arg is not type(None)]
                if non_none_args:
                    base_type = non_none_args[0]

            field_wrapper_types[field_name] = base_type

        for key, value in fields.items():
            # Skip flattened credential fields (e.g., "api_credential.token")
            if "." in key:
                continue

            # Check if this field belongs to OutputFields (previous run data)
            if key in output_field_names:
                previous_output_data[key] = value
                continue

            # Skip None values
            if value is None:
                processed[key] = value
                continue

            # Get the wrapper type for this field
            wrapper_type = field_wrapper_types.get(key)

            # Convert to appropriate wrapper type
            if wrapper_type == SingleChoice:
                # UAC sends as list, SingleChoice expects list
                if isinstance(value, list):
                    value = SingleChoice(_values=value)
                else:
                    value = SingleChoice(_values=[value])

            elif wrapper_type == MultiChoice:
                # UAC sends as list, MultiChoice expects list
                if isinstance(value, list):
                    value = MultiChoice(values=value)
                else:
                    value = MultiChoice(values=[value])

            elif wrapper_type == Script:
                # UAC sends as string path, Script expects Path object
                if isinstance(value, str):
                    value = Script(path=Path(value))

            elif wrapper_type == Credential:
                # UAC sends as dict, Credential expects kwargs
                if isinstance(value, dict):
                    value = Credential.from_dict(value)

            elif wrapper_type == Text:
                # Wrap string in Text
                if isinstance(value, str):
                    value = Text(value=value)

            elif wrapper_type == Integer:
                # Wrap int in Integer
                if isinstance(value, int):
                    value = Integer(value=value)

            elif wrapper_type == Float:
                # Wrap float in Float
                if isinstance(value, (int, float)):
                    value = Float(value=float(value))

            elif wrapper_type == Boolean:
                # Wrap bool in Boolean
                if isinstance(value, bool):
                    value = Boolean(value=value)

            elif wrapper_type == Array:
                # UAC sends as list of dicts, Array expects list of dicts
                if isinstance(value, list):
                    value = Array(pairs=value)

            processed[key] = value

        # If we found previous output fields, create OutputFields instance
        if previous_output_data:
            # Wrap Text fields in previous output
            for key, val in previous_output_data.items():
                if isinstance(val, str):
                    previous_output_data[key] = Text(value=val)
            processed["previous_output"] = OutputFields(**previous_output_data)

        return processed

    def to_dict(self) -> dict:
        """Convert to dict, unwrapping wrapper types and excluding internal fields.

        Returns:
            Dict with unwrapped field values, excluding _skip_validation and None previous_output
        """

        result = {}
        for f in dataclass_fields(self):
            key = f.name

            # Skip internal fields
            if key == "_skip_validation":
                continue

            value = getattr(self, key)

            # Skip None previous_output
            if key == "previous_output" and value is None:
                continue

            result[key] = self._unwrap(value)

        return result

    @staticmethod
    def _unwrap(value):
        """Unwrap a single wrapper-type instance to its raw value.

        Dispatches on the actual instance type rather than dict shape, since
        asdict()-style shape-sniffing breaks for wrapper types that carry
        extra fields alongside `value` (e.g. Integer's min_value/max_value).
        """
        if isinstance(value, SingleChoice):
            return value.value
        if isinstance(value, MultiChoice):
            return value.values
        if isinstance(value, (Text, Integer, Float, Boolean)):
            return value.value
        if isinstance(value, Script):
            return str(value.path)
        if isinstance(value, Array):
            return value.pairs
        if isinstance(value, Credential):
            return asdict(value)
        if isinstance(value, OutputFields):
            return value.to_dict()
        return value

    def __post_init__(self):
        """Validate fields after initialization."""
        if self._skip_validation:
            return

        # Call validation methods
        self._validate_upload_fields()

        # Raise once if errors collected
        if extension_manager.has_errors():
            raise DataValidationError(
                f"Validation failed with {extension_manager.error_count()} error(s)"
            )

    @property
    def action_name(self) -> Optional[str]:
        """Return the selected action name, or None when no action was sent."""
        return self.action.value if self.action is not None else None

    @property
    def region_name(self) -> Optional[str]:
        """Return the selected region name, or None when no region was sent."""
        return self.region.value if self.region is not None else None

    @property
    def bucket_name(self) -> Optional[str]:
        """Return the selected bucket name, or None when no bucket was sent."""
        return self.bucket.value if self.bucket is not None else None

    @property
    def local_file_path(self) -> Optional[str]:
        """Return the typed local_file value, or None when the field is absent."""
        return self.local_file.value if self.local_file is not None else None

    @property
    def object_key_value(self) -> Optional[str]:
        """Return the typed object_key value, or None when the field is absent."""
        return self.object_key.value if self.object_key is not None else None

    def _validate_upload_fields(self) -> None:
        """Validate the cross-field rule of the Upload File action.

        The template expresses the constraint with showIf/requireIfVisible, so
        the UAC Controller normally enforces it. The check here covers the case
        where the extension is invoked with the Upload File action and an empty
        local_file or object_key (UAC sends empty strings for hidden fields).
        """
        if self.action_name != ActionName.UPLOAD_FILE:
            return

        if not self.local_file_path or not self.local_file_path.strip():
            exc = DataValidationError(
                "local_file must not be empty when action is "
                f"'{ActionName.UPLOAD_FILE}'"
            )
            extension_manager.add_error(exc, field="local_file", value=self.local_file_path)

        if not self.object_key_value or not self.object_key_value.strip():
            exc = DataValidationError(
                "object_key must not be empty when action is "
                f"'{ActionName.UPLOAD_FILE}'"
            )
            extension_manager.add_error(
                exc, field="object_key", value=self.object_key_value
            )
