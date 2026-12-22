---
extension_name: ue-aws-object-storage-demo
work_item_id: initial-1
ticket_id: ""
status: force-approved
approved_by: decided automatically
approved_at: 2026-12-22T15:45:36-05:00
---

# Universal Extension Requirements (Refined)

**Extension Name:** ue-aws-object-storage-demo (AWS Object Storage)
**Created** 2026-12-22T15:45:13-05:00
**Work Item:** initial-1
**Initial Requirements Assessment:** Moderate Detail
**Target Platform:** Linux

---

# Table of Contents

1. [Overview](#overview)
2. [Actions](#actions)
   1. [List Objects](#1-list-objects)
   2. [Upload File](#2-upload-file)
3. [Input Requirements](#input-requirements)
   1. [Connection Parameters](#connection-parameters)
   2. [Selection Parameters](#selection-parameters)
   3. [Upload Parameters](#upload-parameters)
4. [Output Requirements](#output-requirements)
   1. [On Success](#on-success)
   2. [On Error](#on-error)
5. [Authentication Requirements](#authentication-requirements)
6. [Environment Variables](#environment-variables)
7. [Operational Behavior Section](#operational-behavior-section)
   1. [Dynamic Choice Fields](#dynamic-choice-fields)
   2. [Cancel Action](#cancel-action)
   3. [Re-run Capability](#re-run-capability)
   4. [Progress Reporting](#progress-reporting)
   5. [Dynamic Commands](#dynamic-commands)
8. [Implementation Notes](#implementation-notes)
   1. [Python Compatibility](#python-compatibility)
   2. [Target Platform](#target-platform)
   3. [Third-Party Services and Tools Section](#third-party-services-and-tools-section)
   4. [Error Handling](#error-handling)
   5. [Resource Cleanup](#resource-cleanup)
9. [References](#references)

---

# Overview

This document specifies the refined requirements for the Universal Extension `ue-aws-object-storage-demo`, a simple AWS S3 demonstration extension that lists the objects of an S3 bucket and uploads a local file from a Linux Agent to an S3 bucket.

**Integration Purpose:** The extension provides two AWS S3 actions that a UAC workflow can use: reporting the complete contents of a selected bucket, and uploading a file staged on the Agent host into a selected bucket under a user-supplied object key. All AWS access uses a UAC-stored AWS credential and a region and bucket selected from dropdown fields; no AWS configuration exists outside the selected credential.

---

# Actions

## 1. List Objects

Lists the objects of the selected S3 bucket and reports the complete result.

**Functional Requirements:**

1. The action must list every object contained in the bucket selected in the **Bucket** field, of the account selected in the **AWS Credential** field, in the region selected in the **Region** field.
2. The action must follow S3 continuation tokens until the bucket is exhausted; the reported object count must equal the bucket's total object count. The listing must not stop at the first S3 response page (1,000 keys).
3. The action must report the following attributes for each listed object: **object key**, **size**, and **last modified date**.
4. Objects must be reported in S3's natural ascending key order. No client-side sorting must be applied.
5. The listing result must be written inline to STDOUT as an ASCII table, and must also be carried in the Extension Output as a structured list of records.
6. The inline listing output (STDOUT table and Extension Output records) must be capped at 100 records by default. The cap may be changed with the `UE_MAX_OUTPUT_RECORDS` environment variable. When the cap is reached, a truncation notice must be part of the result.
7. The cap affects only the amount of output written per object. It must not change how deeply the listing traverses the bucket: the object count reported always reflects the whole bucket.
8. An empty bucket is a success: the action must finish with return code `0` and report an object count of `0`.

---

## 2. Upload File

Uploads a local file present on the Linux Agent host to the selected S3 bucket under the given object key.

**Functional Requirements:**

1. The action must upload the file identified by the **Local File** field to the bucket selected in the **Bucket** field, using the account selected in the **AWS Credential** field and the region selected in the **Region** field.
2. The **Local File** field must accept both an absolute path and a relative path:
   - If the value is an absolute path, it must be used exactly as given.
   - If the value is a relative path, it must be resolved against the task instance's Runtime Directory.
3. Before any AWS call, the action must verify that the resolved path exists and is a readable file. If it does not, the action must fail with return code `20` and a validation error message that names the path.
4. The uploaded object must be stored under the object key exactly as typed in the **Object Key** field. No prefixing and no path transformation must be applied.
5. If an object already exists under that key in the bucket, it must be overwritten, following standard S3 behaviour. No confirmation step is performed.
6. The action must not drive the UAC progress bar. It must print a start line to STDOUT when the upload begins and a completion line to STDOUT when the upload finishes.
7. The action must report the bucket and the object key that was written as output fields.

---

# Input Requirements

The extension's field set is deliberately minimal: an AWS credential, a region, a bucket, and - for the Upload File action only - a local file and an object key. No other fields must be added.

Required-field enforcement is delegated to UAC: every field listed below is a required field, and UAC enforces required values. The extension performs no runtime check and requires no test for empty required values.

### Connection Parameters

- **AWS Credential** (credential, required): The UAC-stored AWS credential used to authenticate against AWS S3. The extension builds its AWS session only from this credential; no fallback to environment variables, AWS profile files or an instance profile is performed.
  - Example: a UAC AWS credential entry holding an access key pair for the target account
  - Applicability: List Objects, Upload File
  - Default Value: none

### Selection Parameters

- **Region** (choice, required, dynamic): The AWS region to use for the S3 request.
  - All available options: the public AWS regions for S3 returned by the installed AWS SDK's region metadata. The list is read from local SDK data; no network call is made when the form loads.
  - Default presented option: `us-east-1`
  - Example: `us-east-1`
  - Applicability: List Objects, Upload File
  - Default Value: `us-east-1`

- **Bucket** (choice, required, dynamic): The S3 bucket that the action operates on.
  - All available options: every bucket visible to the credential selected in the **AWS Credential** field, regardless of the selected **Region**. The **Region** field must not affect the contents of this dropdown.
  - Default presented option: none (no default selection is defined)
  - Example: `my-bucket`
  - Applicability: List Objects, Upload File
  - Default Value: none

### Upload Parameters

- **Local File** (string, required): The path of the file on the Agent host that is to be uploaded. Accepts an absolute path or a path relative to the task instance's Runtime Directory.
  - Example: `report.csv` (resolved against the Runtime Directory) or `/var/data/report.csv`
  - Applicability: Upload File
  - Default Value: none

- **Object Key** (string, required): The object key the uploaded file is stored under in the bucket. The value is used exactly as typed.
  - Example: `reports/2026/report.csv`
  - Applicability: Upload File
  - Default Value: none

---

# Output Requirements

## On Success

- **Return code:** `0`
- **Status description pattern:** `Success: <Description>`
- **Output-only fields:**
  - `object_count` (number): Total number of objects in the bucket. Applicability: List Objects.
  - `bucket` (string): Name of the bucket the object was written to. Applicability: Upload File.
  - `object_key` (string): Object key the file was written to. Applicability: Upload File.
- **Extension output (JSON):**

  List Objects:
  ```json
  {
    "object_count": 42,
    "objects": [
      {
        "key": "data/report.csv",
        "size": 1024,
        "last_modified": "2026-12-20T11:02:44+00:00"
      }
    ],
    "truncated": false
  }
  ```

  Upload File:
  ```json
  {
    "bucket": "my-bucket",
    "object_key": "reports/2026/report.csv"
  }
  ```
- **STDOUT output:**
  - List Objects: the listing rendered as an ASCII table with one row per object and columns for object key, size, and last modified date. A truncation notice is written when the inline record cap is reached.
  - Upload File: a start line when the upload begins and a completion line when the upload finishes.
- **Success Criteria:**
  1. The S3 request completed without an error.
  2. For List Objects: the object count output reflects every object in the bucket, and the listing was written to STDOUT and to the Extension Output up to the inline record cap.
  3. For Upload File: the local file was validated, and S3 reported the object write under the requested object key.

## On Error

- **Failure Scenarios:**

  - **Validation Error: Local file not found or not readable**
    - Description: The **Local File** value does not resolve to an existing readable file.
    - Root causes: the path does not exist; the path is a directory; the Agent has no read permission on the file.
    - Return code: `20`
    - Status description pattern: `Validation Error: <Description naming the path>`
    - Extension output: an error record describing the invalid path.
    - Applicability: Upload File.
  - **Authentication Error**
    - Description: The selected AWS credential could not be authenticated.
    - Root causes: missing, invalid or expired credential.
    - Return code: `1`
    - Status description pattern: `Authentication Error: <Description>`
  - **Permission Error**
    - Description: The credential is not permitted to perform the request.
    - Root causes: the credential lacks the required S3 permission for the bucket.
    - Return code: `1`
    - Status description pattern: `Permission Error: <Description>`, for example `Permission Error: Access Denied for bucket my-bucket`
  - **Missing Bucket**
    - Description: The selected bucket does not exist or cannot be reached.
    - Root causes: the bucket was deleted; the bucket name belongs to another account.
    - Return code: `1`
    - Status description pattern: `<Category>: <Description>` naming the bucket.
  - **Connection Error**
    - Description: The S3 endpoint could not be reached or did not respond in time.
    - Root causes: no network route to AWS; a request that exceeds the HTTP timeout.
    - Return code: `1`
    - Status description pattern: `Connection Error: <Description>`

- **STDERR:** The error category and description of the failure are reported on STDERR.
- **Input Validation:** Empty required field values are enforced by UAC and are not re-checked by the extension. Beyond that, the only input validation the extension performs is the Upload File pre-flight check of the **Local File** path described above; it reports return code `20` with a message naming the path.
- **Exit code convention:** `0` for success, `1` for execution failures (authentication, connection, permission, missing bucket), `20` for validation errors. Status descriptions follow the `<Category>: <Description>` form.

---

# Authentication Requirements

The extension authenticates to AWS using the AWS credential selected in the **AWS Credential** field only. No other credential source is used: no environment variables, no AWS profile files, and no instance profile. Requests are made against standard AWS endpoints using the AWS SDK's default retry behaviour; no custom endpoint URL and no retry tuning are configurable.

---

# Environment Variables

- `UE_MAX_OUTPUT_RECORDS` (default `100`): Caps the number of listing records written inline to the Extension Output. It affects only the inline output cap and never changes how deeply the listing traverses the bucket.
- `UE_HTTP_TIMEOUT` (default `60` seconds): Bounds how long a single S3 call may wait before the run fails.

---

# Operational Behavior Section

**Dynamic Choice Fields:**

- The **Region** field is populated dynamically from the installed AWS SDK's built-in list of public AWS regions for S3. The values come from local SDK metadata; the handler makes no network call and needs no credentials.
- The **Bucket** field is populated dynamically by listing the buckets visible to the credential selected in the **AWS Credential** field. The selected **Region** does not affect the returned list.
- If the bucket list cannot be loaded (for example, a missing or under-privileged credential), the dropdown must be returned empty, and the reason must be logged to STDERR. No placeholder entry must be returned.

**Cancel Action:**

No custom cancellation logic is defined. Cancelling a run uses the platform's default behaviour.

**Re-run Capability:**

No state is persisted between runs. Each run is independent; a re-run performs the action again from the supplied field values.

**Progress Reporting:**

No progress bar is driven, for either action. The Upload File action prints a start line and a completion line to STDOUT. No other progress or logging behaviour is specified.

**Dynamic Commands:**

None. No dynamic commands are defined.

---

# Implementation Notes

## Python Compatibility

Not specified in the requirements. Targeting the project's Python version (`requires_python: ">=3.14"` in `src/extension.yml`).

## Target Platform

Linux. The Agent hosts' minimum glibc is 2.28.

All modules involved in this design are pure-Python (`py3-none-any`) wheels, so the glibc level places no constraint on the implementation.

## Third-Party Services and Tools Section

- **Amazon S3 (AWS)**
  - Short Description: Object storage service accessed over standard AWS endpoints.
  - Version constraints: none beyond the AWS SDK version below.
  - Integration approach at requirements level: access through the boto3 S3 client; region-specific requests to standard AWS endpoints with the SDK's default retry behaviour.

- **boto3 1.45.7**
  - Short Description: AWS SDK for Python, providing the S3 operations used by both actions (bucket listing, object listing with continuation tokens, file upload and region metadata).
  - Version constraints: pinned to the exact version; requires Python >= 3.10, project is cp314.
  - Integration approach at requirements level: packaged with the extension together with all its mandatory dependencies.

- **Mandatory boto3 dependencies (bundled and pinned)**
  - botocore 1.45.7 - AWS service models, request signing and built-in region/endpoint metadata.
  - s3transfer 0.19.5 - transfer manager used for file uploads (multipart handling).
  - jmespath 1.1.0 - required by botocore; not used directly by the extension.
  - python-dateutil 4.0.0 and urllib3 2.8.1 - transitive dependencies of botocore.

- **tabulate 0.10.0**
  - Short Description: Renders tabular data as an ASCII table; used for the STDOUT listing.
  - Version constraints: pinned to the exact version; the optional `widechars` extra is not used.
  - Integration approach at requirements level: packaged with the extension.

All bundled dependencies must be pinned to the exact versions listed above, and all are pure-Python wheels compatible with the Agent hosts' minimum glibc (2.28).

## Error Handling

- **High Level Error categories:** validation errors (local file path), authentication errors, permission errors, missing bucket, connection/timeout errors, and other execution errors raised by the AWS SDK.
- **Error handling strategy:** validation failures are detected before any AWS call and reported with return code `20`; execution failures are reported with return code `1`; all status descriptions follow the `<Category>: <Description>` form and diagnostics are written to STDERR.
- **Recovery mechanisms:** none beyond the AWS SDK's default retry behaviour. No state is persisted, so a failed run is recovered by correcting the field values and re-running the action.

## Resource Cleanup

- **Cleanup scenarios:** each run completes or fails on its own; no state, temporary data or cached results are kept between runs.
- **Strategy description:** no persistence between runs is required or performed. Nothing else is specified.

---

# References

- Original Requirements Document: `.ue/memory/initial-1/requirements.md`
- Original Requirements Q&A Document: `.ue/memory-ephemeral/initial-1/requirements-QnA.md`
