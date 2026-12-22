## Project
For project environment, registry, and UAC configuration, see .ue/memory/environment.md.

## Artefact Rules
- .ue/memory/{work_item_id}/requirements.md — captured during the requirements phase; do not modify after committing
- .ue/memory/events.jsonl — append-only; never edit existing entries

## Phases
All the commands below are skills that only the user can invoke. Do not start them on your own.

- /ue:requirements — capture requirements and open the work item
- /ue:analysis — refine requirements and produce implementation-blueprint.md
- /ue:implementation — generate extension source files
- /ue:testing — validate against UAC
- /ue:defect-fix — root-cause and fix a defect in an already-built extension, in one command and one commit
- /ue:close-work-item — close a finished work item and promote its design into the extension's current design
- /ue:ask-robi — answer a developer question about Universal Extensions, this builder, or the current project
