"""Actions module - Business logic implementations."""

from actions.output import ActionOutput, ErrorRecord
from manager import ExtensionManager
extension_manager = ExtensionManager()

# Import your action classes here
from actions.list_objects import ListObjects
from actions.upload_file import UploadFile
from fields.input import ActionName

# Map action names to lambdas that instantiate the class and call execute()
# The keys match the choice values of the ``action`` field in template.json.
ACTION_MAPPER = {
    ActionName.LIST_OBJECTS: lambda input_data: ListObjects(input_data).execute(),
    ActionName.UPLOAD_FILE: lambda input_data: UploadFile(input_data).execute(),
}
