# Extension Development Environment

## Project Registry
extension_name: ue-aws-object-storage-demo
uses_ticketing_system: no

## UAC Configuration
The AI Integration Builder Integration passes the Controller connection for each run; no credentials are stored in the workspace.

## Workspace Structure

```
1797963564686064490FMNSA57MZUUCW/
├── CLAUDE.md                     # Project context
├── src/                          # Extension source code
├── .ue/                          # Working directories
│   ├── atest/                    # Acceptance test definitions
│   ├── memory/                   # Permanent work item artifacts
│   │   ├── {work_item_id}/       # Scoped per work item
│   │   ├── events.jsonl          # Append-only event log
│   │   └── environment.md        # This file
│   ├── memory-ephemeral/         # Ephemeral working files (not committed)
│   └── logs/                     # Run logs (not committed)
└── ue-dev-env/                   # Python virtual environment (not committed)
```
