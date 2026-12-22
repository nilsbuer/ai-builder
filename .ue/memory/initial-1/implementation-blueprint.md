---
extension_name: ue-aws-object-storage-demo
work_item_id: initial-1
ticket_id: ""
status: force-approved
approved_by: decided automatically
approved_at: 2026-12-22T15:47:26-05:00
---

# ue-aws-object-storage-demo - Implementation Analysis

**Extension Name:** ue-aws-object-storage-demo (AWS Object Storage)
**Builds On:** initial-1 - it is the first work item, so nothing precedes it
**Target Platform:** Linux

---

# Section 1: Analysis / Implementation Blueprint


## Extension Overview

A small AWS S3 demonstration extension with two actions. **List Objects** reports
the complete contents of a selected S3 bucket (every object, following S3
continuation tokens to the end of the bucket) as an ASCII table on STDOUT and as
a structured record list in the Extension Output. **Upload File** uploads a file
staged on the Linux Agent host to a selected S3 bucket under a user-supplied
object key.

All AWS access happens through the AWS credential selected in the task form and
the region selected in the task form. No AWS configuration exists outside the
selected credential: no environment variables, no AWS profile files, no instance
profile. The field set is deliberately minimal - credential, region, bucket, and
for the upload only a local file path and an object key.

The extension bundles the AWS SDK (`boto3` and its pinned dependencies) and
`tabulate` inside the extension archive, so nothing has to be installed on the
Agent host.

---

## Template Fields

### 1. Input Fields

**action**
- **Type**: Choice Field (Single-select)
- **Visible When**: always. It is required when it is visible.
- **Required When**: always
- **Options**:
  - `List Objects` - Lists every object of the selected bucket and reports the result
  - `Upload File` - Uploads a local file from the Agent host to the selected bucket under the given object key
- **Default Value**: `List Objects`
- **Validation**:
  - Must be one of the options
- **Purpose**: Selects which action the task instance executes

**aws_credential**
- **Type**: Credential Field
- **Visible When**: always. It is required when it is visible.
- **Required When**: always
- **Validation**:
  - Must be an existing UAC credential entity
  - The credential's `user` attribute must hold the AWS access key ID
  - The credential's `password` attribute must hold the AWS secret access key
  - The credential's `token` attribute may optionally hold the AWS session token; an empty `token` means no session token is sent
  - No other credential source is read - no environment variables, no AWS profile files, no instance profile
- **Purpose**: The UAC-stored AWS credential used for the S3 requests of both actions

**region**
- **Type**: Choice Field (Dynamic)
- **Visible When**: always. It is required when it is visible.
- **Required When**: always
- **Depends On**: no field dependencies. The value list is derived solely from the installed AWS SDK's region metadata.
- **Default Value**: `us-east-1`
- **Validation**:
  - Must be one of the values returned by the dynamic choice handler of the **region** field
- **Purpose**: The AWS region used for the S3 requests of the run

**bucket**
- **Type**: Choice Field (Dynamic)
- **Visible When**: always. It is required when it is visible.
- **Required When**: always
- **Depends On**:
  - `aws_credential` (the bucket list is read with the selected credential; the whole dependency chain is `aws_credential` only - `region` is deliberately not a dependency and must not influence the value list)
- **Validation**:
  - Must be one of the values returned by the dynamic choice handler of the **bucket** field
- **Purpose**: The S3 bucket the action operates on

**local_file**
- **Type**: Text Field
- **Visible When**: `action` value is equal to `Upload File`. It is required when it is visible.
- **Required When**: `action` value is equal to `Upload File`
- **Validation**:
  - Must not be empty
  - Accepts an absolute path (used exactly as given) or a relative path (resolved against the task instance's Runtime Directory)
  - A leading `~` is not expanded - such a value is treated as a relative path
  - Existence, file type and readability are checked at run time by the Upload File action, which fails with return code `20` when the resolved path is not a readable file
- **Purpose**: The path of the file on the Agent host that is to be uploaded
- **Example**: `report.csv` (resolved against the Runtime Directory) or `/var/data/report.csv`

**object_key**
- **Type**: Text Field
- **Visible When**: `action` value is equal to `Upload File`. It is required when it is visible.
- **Required When**: `action` value is equal to `Upload File`
- **Validation**:
  - Must not be empty
  - Used exactly as typed - no prefixing, no leading-slash stripping, no path transformation
- **Purpose**: The object key the uploaded file is stored under in the selected bucket
- **Example**: `reports/2026/report.csv`

---

### 2. Output Fields

**object_count**
- **Type**: Text Output
- **Visible When**: `action` is `List Objects`
- **Purpose**: Total number of objects in the bucket across every S3 listing page. Set only by a successful List Objects run.
- **Examples**: "0", "42", "1250"

**uploaded_bucket**
- **Type**: Text Output
- **Visible When**: `action` is `Upload File`
- **Purpose**: Name of the bucket the object was written to. The field variable is named `uploaded_bucket` (not `bucket`) because field names are unique within a template and the input field already uses `bucket`; the Extension Output carries the value under the key `bucket`. Set only by a successful Upload File run.
- **Examples**: "my-bucket"

**uploaded_object_key**
- **Type**: Text Output
- **Visible When**: `action` is `Upload File`
- **Purpose**: Object key the file was written to, exactly as typed in the **object_key** input field. The field variable is named `uploaded_object_key` (not `object_key`) because field names are unique within a template and the input field already uses `object_key`; the Extension Output carries the value under the key `object_key`. Set only by a successful Upload File run.
- **Examples**: "reports/2026/report.csv", "report.csv"

---

### 3. Field Ordering

The task form uses a **2-column grid layout**. Fields can be displayed in two ways:

- **Full-width fields**: Span both columns (typically for dropdowns, credentials, or primary selections)
- **Half-width fields**: Occupy one column, allowing two fields side-by-side (typically for related pairs)

**Layout Rules:**
- Credential fields ALWAYS span full-width (both columns)
- Group related fields side-by-side when logical (e.g., country/city, latitude/longitude)
- Primary selection fields typically span full-width for prominence

**Field Order (Visual Layout):**

```
┌─────────────────────────────────────────┐
│                 action                  │  ← Full-width
├─────────────────────────────────────────┤
│             aws_credential              │  ← Full-width (credential)
├─────────────────────────────────────────┤
│                 region                  │  ← Full-width (dynamic dropdown)
├─────────────────────────────────────────┤
│                 bucket                  │  ← Full-width (dynamic dropdown)
├─────────────────────────────────────────┤
│    local_file       │    object_key     │  ← Half-width pair (only when action = Upload File)
├─────────────────────────────────────────┤
│              object_count               │  ← Full-width (only when action = List Objects)
├─────────────────────────────────────────┤
│   uploaded_bucket   │ uploaded_object_key│ ← Half-width pair (only when action = Upload File)
└─────────────────────────────────────────┘
```

The hidden fields keep their position in the sequence; when they are hidden
(`noSpaceIfHidden`) the form closes the gap.

---

## Actions

### Action 1: List Objects

**Description**: Lists every object of the selected S3 bucket and reports the
complete result as an ASCII table on STDOUT and as a structured record list in
the Extension Output.

#### Input Requirements

- **action** (value `List Objects`)
- **aws_credential**
- **region**
- **bucket**

#### Execution Flow

**Step 1:** Read the run configuration from the environment.
 - Inline record cap = `UE_MAX_OUTPUT_RECORDS`, default `100`. An unset, empty or
   unusable value means `100`.
 - Per-call HTTP timeout = `UE_HTTP_TIMEOUT` in seconds, default `60`. An unset,
   empty or unusable value means `60`.

**Step 2:** Build the AWS S3 client for the value of **region**, authenticating
only with the value of **aws_credential** (access key ID from `user`, secret
access key from `password`, session token from `token` when that attribute is
non-empty).

**Step 3:** Stream the complete bucket listing of the value of **bucket**.
 - Issue an S3 ListObjectsV2 request for the bucket with no continuation token.
 - For every object on a returned page, increment the total object counter by
   one. While the number of retained records is below the inline record cap,
   append a record holding the object key, its size in bytes and its last
   modified timestamp; beyond the cap, records are discarded but counting
   continues unchanged.
 - If the page reports that more data exists and carries a continuation token,
   repeat the request with that token. Otherwise the listing is complete.
 - Records are kept in exactly the order S3 returns them - no client-side
   sorting, no de-duplication, no filtering.
 - The traversal depth never depends on the inline record cap: the loop runs
   until the bucket is exhausted, whether the bucket holds 0, 100 or 5,000,000
   objects.

**Step 4:** Compose the result.
 - `object_count` = total object counter over all pages.
 - `truncated` = `object_count` > inline record cap.
 - `objects` = the retained records (at most the inline record cap entries).

**Step 5:** Write STDOUT in this exact order.
 - A header line: `Listing objects of bucket <bucket> in region <region>`.
 - If the bucket holds no objects: the line
   `Bucket <bucket> is empty - 0 objects found.` and nothing further.
 - Otherwise: an ASCII grid table of the retained records, one row per record,
   with the columns **Object Key**, **Size** and **Last Modified** (size as an
   integer, last modified in the ISO timestamp form defined in the S3
   Operations utility). The table uses `+`, `-` and `|` characters only.
 - Then, when the bucket holds at least one object, the line
   `Total objects in bucket <bucket>: <object_count>`.
 - Then, when `truncated` is true, the line
   `NOTE: Output truncated - showing the first <cap> of <object_count> objects. Set UE_MAX_OUTPUT_RECORDS to change the inline record limit.`
   and a WARNING record on STDERR carrying the cap and the total object count.

**Step 6:** Set the output field **object_count** to `object_count` as a decimal
string (for example `42`, `0`). The upload output fields stay unset.

**Step 7:** Finish the run: return code `0`, status description
`Success: Listed <object_count> objects in bucket <bucket>`, Extension Output
result as shown below.

#### Output Examples

**STDOUT**:

```
Listing objects of bucket my-bucket in region us-east-1
+-----------------+-------+----------------------------+
| Object Key      |  Size | Last Modified              |
+-----------------+-------+----------------------------+
| data/report.csv |  1024 | 2026-12-20T11:02:44+00:00 |
| logs/app.log    | 51200 | 2026-12-19T08:15:02+00:00 |
+-----------------+-------+----------------------------+
Total objects in bucket my-bucket: 2
```

Empty bucket:

```
Listing objects of bucket my-bucket in region us-east-1
Bucket my-bucket is empty - 0 objects found.
```

Truncated listing (inline record cap 100, 250 objects in the bucket):

```
Listing objects of bucket my-bucket in region us-east-1
+-----------------+-------+----------------------------+
| Object Key      |  Size | Last Modified              |
+-----------------+-------+----------------------------+
| ...             |   ... | ...                        |
+-----------------+-------+----------------------------+
Total objects in bucket my-bucket: 250
NOTE: Output truncated - showing the first 100 of 250 objects. Set UE_MAX_OUTPUT_RECORDS to change the inline record limit.
```


**Extension Output result object (JSON)**:

The Extension output carries `exit_code`, `status_description`, `metadata` and
`input_fields` as well - these are added automatically during implementation
time and are not listed here. Only the `result` element is shown:

```json
{
  "result": {
    "object_count": 42,
    "objects": [
      {
        "key": "data/report.csv",
        "size": 1024,
        "last_modified": "2026-12-20T11:02:44+00:00"
      },
      {
        "key": "logs/app.log",
        "size": 51200,
        "last_modified": "2026-12-19T08:15:02+00:00"
      }
    ],
    "truncated": false
  }
}
```

When the record cap was reached, `truncated` is `true`, `objects` holds exactly
the cap's number of records, and `object_count` still carries the whole-bucket
count (for example `250`). The list above is an abbreviated illustration of a
non-truncated result: `objects` always holds exactly `object_count` entries when
`truncated` is `false`, and exactly the cap's number of entries when it is
`true`.

#### Success Criteria

The bucket listing completed without an AWS error, `object_count` equals the
total number of objects in the bucket across every page, the retained records
appear in S3's natural ascending key order with key, size and last modified
timestamp, STDOUT carries the header, table and total line (with the truncation
notice when the cap was reached), the output field **object_count** is set, and
the run finishes with return code `0`.

---

### Action 2: Upload File

**Description**: Uploads the file identified by **local_file** to the bucket
selected in **bucket**, under the object key typed in **object_key**.

#### Input Requirements

- **action** (value `Upload File`)
- **aws_credential**
- **region**
- **bucket**
- **local_file**
- **object_key**

#### Execution Flow

**Step 1:** Read the run configuration from the environment (per-call HTTP
timeout = `UE_HTTP_TIMEOUT`, default `60` seconds).

**Step 2:** Resolve the value of **local_file** to a filesystem path.
 - If the value is an absolute path, the resolved path is the value unchanged.
 - Otherwise the resolved path is the value joined onto the task instance's
   Runtime Directory.
 - No expansion of `~`, no other transformation.

**Step 3:** Pre-flight validation of the resolved path. This happens before any
AWS call.
 - The path must exist. If it does not, the reason is
   `Local file does not exist: <resolved path>`.
 - The path must be a file, not a directory. If it is a directory, the reason is
   `Local file path is a directory: <resolved path>`.
 - The path must be readable by the Agent user. If it is not, the reason is
   `Local file is not readable: <resolved path>`.
 - On any of these failures the run stops here: the message
   `Validation Error: <reason>` is written to STDERR, the error record of the
   Exception Mapping Strategy is written to the Extension Output, the status
   description is `Validation Error: <reason>`, the return code is `20`, no
   output field is set and no AWS call is made.

**Step 4:** Write the start line to STDOUT:
`Uploading local file <resolved path> to s3://<bucket>/<object_key>`.

**Step 5:** Build the AWS S3 client for the value of **region**, authenticating
only with the value of **aws_credential**, and upload the file at the resolved
path to the value of **bucket** under the value of **object_key** exactly as
typed. An object already stored under that key is overwritten - no confirmation
step, no existence check, no prefixing or key transformation. Multi-part
handling for large files is the SDK's responsibility. No progress bar is driven.

**Step 6:** Write the completion line to STDOUT:
`Upload complete: s3://<bucket>/<object_key> (<bytes> bytes)`, where `<bytes>`
is the size of the local file in bytes.

**Step 7:** Set the output fields **uploaded_bucket** to the value of **bucket**
and **uploaded_object_key** to the value of **object_key**. The list output
field stays unset.

**Step 8:** Finish the run: return code `0`, status description
`Success: Uploaded <resolved path> to s3://<bucket>/<object_key>`, Extension
Output result as shown below.

#### Output Examples

**STDOUT**:

```
Uploading local file /var/data/report.csv to s3://my-bucket/reports/2026/report.csv
Upload complete: s3://my-bucket/reports/2026/report.csv (2048 bytes)
```

**Validation failure (return code 20, STDERR carries the same message)**:

```
Validation Error: Local file does not exist: /var/data/missing.csv
```

**Extension Output result object (JSON)**:

The Extension output carries `exit_code`, `status_description`, `metadata` and
`input_fields` as well - these are added automatically during implementation
time and are not listed here. Only the `result` element is shown:

```json
{
  "result": {
    "bucket": "my-bucket",
    "object_key": "reports/2026/report.csv"
  }
}
```

#### Success Criteria

The local file resolved to an existing, readable regular file, the S3 upload
returned without an error, the object is stored under the exact value of
**object_key**, STDOUT carries the start line and the completion line, both
upload output fields are set, and the run finishes with return code `0`.

---

## Progress Reporting

Progress Reporting (percentage of completion report) is not required. Neither
action drives the UAC progress bar; the Upload File action signals progress with
its STDOUT start line and completion line only.

## Dynamic Choice Field Population

Two dynamic choice fields exist: **region** and **bucket**.

### region

**Purpose**: Fill the **region** dropdown with the AWS regions the installed AWS
SDK supports for S3.

**Fields**: The **region** field itself. No field dependency - the handler reads
no field value.

**Trigger**: User-initiated action to populate the region dropdown (clicking
refresh/load in the UAC UI). No handler pre-computation is cached between calls.

**Execution Flow**:

1. Load the list of public AWS regions for the S3 service from the installed AWS
   SDK's built-in region metadata (local data - no network call, no credential,
   no region needed).
2. De-duplicate the names and sort them in ascending alphabetical order so the
   returned list is deterministic.
3. Return the resulting names.

**Returned to UAC**:

```json
["af-south-1","ap-east-1","ap-northeast-1","eu-west-1","us-east-1","us-west-2"]
```

**Error Handling**:
- Any exception while reading the SDK region metadata (for example a missing or
  unreadable SDK data file): return an empty list, log the reason to STDERR.
- An unexpected empty result from the SDK: return an empty list, log the reason
  to STDERR.
- No placeholder or fallback entry is ever returned.

---

### bucket

**Purpose**: Fill the **bucket** dropdown with every S3 bucket visible to the
credential selected in **aws_credential**.

**Fields**: **bucket**. Fields this handler depends on:
- **aws_credential** (direct dependency; the handler reads the credential field
  value and nothing else - the value of **region** must not affect the result)

**Trigger**: User-initiated action to populate the bucket dropdown (clicking
refresh/load in the UAC UI). The list is read fresh on every call; nothing is
cached between calls.

**Execution Flow**:

1. Read the value of **aws_credential**. If no credential value is available,
   log the reason to STDERR and return an empty list.
2. Build an S3 client from that credential for the fixed region `us-east-1`. The
   value of the **region** field is deliberately not used, so the contents of
   the dropdown never depend on it.
3. List the buckets of the account with S3 ListBuckets, following pagination
   (continuation tokens) until the list is exhausted. A response that carries no
   pagination fields ends the loop after that single response.
4. Collect the bucket names, de-duplicate them and sort them in ascending
   alphabetical order so the returned list is deterministic.
5. Return the resulting names.

**Returned to UAC**:

```json
["my-bucket","other-bucket","reports-2026"]
```

**Error Handling**:
- Authentication failure (missing, invalid or expired credential, signature
  mismatch): return an empty list, log the error category and description to
  STDERR.
- Permission failure (the credential may not list buckets): return an empty
  list, log the error category and description to STDERR.
- Connection or timeout failure: return an empty list, log the error category
  and description to STDERR.
- Account with no buckets: return an empty list, no error is logged.
- No placeholder or fallback entry is ever returned.

---

## Cancellation Behavior

Default cancellation logic is used (TERM signal sent by the Agent). The extension
implements no custom cancellation handling for either action.

---

## Re-Run Behavior

There is no specific re-run logic. Re-runs are treated as initial executions: the
actions read the supplied field values and redo the work from scratch.

No state is persisted between runs - no file, no cache and no temporary data is
written to the Agent host by either action, so a finished run (successful or
failed) leaves nothing behind to clean up and every run completes or fails on
its own.

**Dependent fields**: none. The extension reads no output field of a previous run
as input.

**Execution Flow**:

1. A re-run starts like any other run - no output field populated by the previous
   run is inspected.
2. The action executes its full execution flow against the current field values.
3. On success the output fields of this action (**object_count**, or
   **uploaded_bucket** and **uploaded_object_key**) are written with the values
   of this run, replacing any values left by the previous run. Values left by a
   previous run do not influence the outcome.

**STDERR Messages**: none. The extension does not signal re-run detection.

## Dynamic Commands

No dynamic commands should be implemented.

---

## Utility Modules

### Required Utility Modules

#### 1. Environment Configuration Reader

**Purpose:** Supplies the two operator-tunable run parameters from the process
environment with their defaults and validation.

**Required Capabilities:**
- Read the inline record cap from `UE_MAX_OUTPUT_RECORDS`; return `100` when the
  variable is unset, empty, not an integer, or lower than `1`, and log a WARNING
  to STDERR in the unusable cases naming the offending value and the default
  applied.
- Read the per-call HTTP timeout in seconds from `UE_HTTP_TIMEOUT`; return `60`
  when the variable is unset, empty, not an integer, or lower than `1`, and log a
  WARNING to STDERR in the unusable cases naming the offending value and the
  default applied.
- Never read or use `AWS_*`, `AWS_PROFILE` or any other AWS configuration
  variable or file.

**Used By:** S3 Operations (both values), AWS Credential and Client Factory
(timeout), List Objects (record cap), Listing Output Formatter (record cap),
the **bucket** dynamic choice handler (timeout).

---

#### 2. AWS Credential and Client Factory

**Purpose:** Turns the selected UAC credential and the selected region into an
authenticated AWS S3 client, and guarantees that no credential source other than
the selected UAC credential is ever used.

**Required Capabilities:**
- Read the AWS access key ID from the credential's `user` attribute, the AWS
  secret access key from its `password` attribute and the AWS session token from
  its `token` attribute. One attribute per value, no fallback between attributes.
- Build an AWS session that is given those values explicitly, so the SDK cannot
  fall back to environment variables, shared profile files or the instance
  profile. An empty or absent `token` attribute means no session token is sent.
- Produce an S3 client bound to the requested region, targeting standard AWS
  endpoints, with the SDK's default retry behaviour and no endpoint override.
- Apply the HTTP timeout from the Environment Configuration Reader so that a
  single S3 call cannot wait longer than that bound.
- Never write any credential value (access key ID, secret access key, session
  token) to STDOUT, STDERR or the Extension Output.

**Used By:** List Objects, Upload File, the **bucket** dynamic choice handler.

---

#### 3. AWS Region Metadata Provider

**Purpose:** Provides the list of AWS regions the installed AWS SDK supports for
S3, from local SDK data only.

**Required Capabilities:**
- Return the region names the SDK knows for the S3 service, from local metadata -
  no network call and no credential.
- De-duplicate and sort the names in ascending alphabetical order.
- Report a failure to read the metadata as an exception the caller can turn into
  an empty list plus a STDERR log, rather than returning partial data.

**Used By:** the **region** dynamic choice handler.

---

#### 4. S3 Operations

**Purpose:** Performs the S3 work of the extension behind a small set of
operations, and classifies SDK failures into extension exceptions.

**Required Capabilities:**

**Amazon S3:**
- List the buckets of the account visible to a client, following continuation
  tokens until the bucket list is exhausted, and return the bucket names. A
  response without pagination fields ends the traversal after that response.
- List the objects of a bucket, following continuation tokens until the bucket is
  exhausted, returning the total number of objects in the bucket (over all pages)
  and the per-object records (object key, size in bytes, last modified
  timestamp). While collecting, at most a caller-supplied number of records are
  retained; the traversal depth never depends on that number. Records stay in
  the order S3 returns them - no sorting, no filtering, no de-duplication.
- Present the last modified timestamp of a record as an ISO 8601 UTC timestamp
  with seconds precision and an explicit `+00:00` offset (for example
  `2026-12-20T11:02:44+00:00`).
- Upload a local file to a bucket under an object key, letting the SDK handle
  single-request and multipart uploads, and overwrite an existing object under
  the same key without any confirmation or existence check. The key is used
  exactly as given.
- Report the number of bytes of the uploaded local file.

**Error Classification:**
- Translate SDK failure conditions into the extension exceptions of the Exception
  Mapping Strategy, preserving the error code and message for diagnostics.
- Authentication conditions: missing or partial credential, invalid or expired
  access key ID, signature mismatch, invalid or expired session token.
- Permission conditions: access denied for the bucket or the operation.
- Missing bucket conditions: a bucket that does not exist, or a bucket whose
  name belongs to another account.
- Connection conditions: endpoint unreachable, connection timeout, read timeout,
  connection closed.
- Everything else the SDK raises, and any unexpected error, is a general
  execution failure.

**Used By:** List Objects, Upload File, the **bucket** dynamic choice handler.

---

#### 5. Local File Path Resolver and Validator

**Purpose:** Resolves the value of **local_file** to a filesystem path and
performs the pre-flight checks that must pass before any AWS call.

**Required Capabilities:**
- Resolve an absolute path to itself and a relative path to the same value joined
  onto the task instance's Runtime Directory; no `~` expansion and no other
  transformation.
- Produce one of two outcomes for a resolved path: it is an existing readable
  regular file, or a specific validation reason - path does not exist, path is a
  directory, path is not readable.
- Return the resolved path in every outcome, so the failure message always names
  the path that was actually checked.
- Report the size in bytes of a validated file.

**Used By:** Upload File.

---

#### 6. Listing Output Formatter

**Purpose:** Renders the retained object records as the plain-ASCII table and the
truncation notice written to STDOUT.

**Required Capabilities:**
- Render records as a grid table with the columns `Object Key`, `Size` and
  `Last Modified`, one row per record, using `+`, `-` and `|` characters only -
  no Unicode box-drawing characters, no ANSI escapes.
- Render the size column as a plain integer and the timestamp column as the ISO
  8601 UTC form described in the AWS Operations utility.
- Produce the truncation notice naming the applied record cap and the total
  object count, and the empty-bucket line, exactly as worded in the List Objects
  execution flow.
- Render the table from an empty record list as no table at all (the
  empty-bucket line is printed instead).

**Used By:** List Objects.

---

## Exception Mapping Strategy

**Validation Errors:**
- The resolved **local_file** path does not exist → `LocalFileNotFoundError` (exit code 20, user input; message `Local file does not exist: <resolved path>`)
- The resolved **local_file** path is a directory → `LocalFileNotAFileError` (exit code 20, user input; message `Local file path is a directory: <resolved path>`)
- The resolved **local_file** path is not readable by the Agent user → `LocalFileNotReadableError` (exit code 20, user input; message `Local file is not readable: <resolved path>`)

All three are raised before any AWS call, reported with status description
`Validation Error: <message>` and written to STDERR.

**Authentication Errors:**
- The selected credential carries no usable access key ID or secret access key → `AwsAuthenticationError` (exit code 1, user configuration)
- S3 rejects the credential as unknown, malformed or expired (invalid access key ID, signature mismatch, expired or invalid session token) → `AwsAuthenticationError` (exit code 1, user configuration)
- Status description: `Authentication Error: <description>`

**Permission Errors:**
- S3 refuses the request because the credential lacks the required permission for the bucket or the operation → `AwsPermissionError` (exit code 1, user configuration)
- Status description: `Permission Error: <description>`, for example `Permission Error: Access Denied for bucket my-bucket`

**Missing Bucket:**
- S3 reports the selected bucket as non-existent, or the bucket name belongs to another account and cannot be reached → `AwsBucketNotFoundError` (exit code 1, user configuration)
- Status description: `Bucket Error: <description>` naming the bucket, for example `Bucket Error: Bucket my-bucket does not exist or is not accessible`

**Connection Errors:**
- The S3 endpoint cannot be resolved or reached, or a request exceeds the HTTP timeout from `UE_HTTP_TIMEOUT` → `AwsConnectionError` (exit code 1, transient - a retry may succeed)
- Status description: `Connection Error: <description>`

**Unexpected Execution Errors:**
- Any other error raised by the AWS SDK (including request parameter errors, throttling that survived the SDK retries, service-side errors) or any other unexpected exception → `AwsExecutionError` (exit code 1, transient or system depending on the cause; the original error code and message are preserved in the description and on STDERR)
- Status description: `Execution Error: <description>`

**Failure Extension Output**: every failure, from every category above, writes
the same error record shape to the Extension Output result:

```json
{
  "result": {
    "error": {
      "category": "Validation Error",
      "description": "Local file does not exist: /var/data/missing.csv"
    }
  }
}
```

`category` is the same text that starts the status description (for example
`Validation Error`, `Authentication Error`, `Permission Error`, `Bucket Error`,
`Connection Error`, `Execution Error`). For the local-file validation failures,
the error object additionally carries `"path": "<resolved path>"`. On any
failure no output field is set.

**Exit Code Guide:**
- Exit code 0: Successful execution
- Exit code 1: Execution failure (authentication, permission, missing bucket, connection, or unexpected error)
- Exit code 20: Validation error (the **local_file** pre-flight check)

---

## Dependencies

### 1. External API Dependencies

The extension reaches AWS only through the bundled AWS SDK, which calls the
standard AWS S3 REST API. All requests are signed with AWS Signature Version 4
using the access key pair (and, when supplied, the session token) taken from the
selected UAC credential. Requests go to the regional S3 endpoint
`https://s3.<region>.amazonaws.com`; no custom endpoint is used. The SDK's
default retry behaviour applies.

**1. Amazon S3 - ListBuckets**
- **Endpoint**: `https://s3.us-east-1.amazonaws.com/` (the request is sent with the HTTP `GET /` method; the API is account-global, so the extension always issues it against `us-east-1`)
- **Purpose**: Populate the **bucket** dynamic choice field with the buckets visible to the selected credential
- **Protocol**: HTTPS
- **Method**: HTTP GET
- **Authentication**: AWS Signature Version 4 with the access key pair (and optional session token) of the selected UAC credential; requires the `s3:ListAllMyBuckets` permission
- **Response Format**: XML, parsed by the SDK into a structured response
- **Data Retrieved/Sent**: the list of bucket names of the account, plus pagination fields (`IsTruncated`, continuation token) when the account holds more buckets than one response returns

**2. Amazon S3 - ListObjectsV2**
- **Endpoint**: `https://s3.<region>.amazonaws.com/<bucket>` (the region is the value of the **region** field)
- **Purpose**: List every object of the selected bucket, page by page, for the List Objects action
- **Protocol**: HTTPS
- **Method**: HTTP GET with `list-type=2`
- **Authentication**: AWS Signature Version 4 with the access key pair (and optional session token) of the selected UAC credential; requires the `s3:ListBucket` permission on the bucket
- **Response Format**: XML, parsed by the SDK into a structured response
- **Data Retrieved/Sent**: up to 1,000 objects per response, each with `Key`, `Size` and `LastModified`; the pagination fields (`IsTruncated`, `NextContinuationToken`) sent back with the next request

**3. Amazon S3 - PutObject / Multipart Upload (upload_file)**
- **Endpoint**: `https://s3.<region>.amazonaws.com/<bucket>/<object key>` (the region is the value of the **region** field)
- **Purpose**: Store the local file in the selected bucket under the object key, for the Upload File action
- **Protocol**: HTTPS
- **Method**: HTTP PUT for a single-request upload; the SDK's multipart sequence (create, upload parts, complete) for large files
- **Authentication**: AWS Signature Version 4 with the access key pair (and optional session token) of the selected UAC credential; requires the `s3:PutObject` permission on the bucket
- **Response Format**: XML, parsed by the SDK into a structured response
- **Data Retrieved/Sent**: the file content of the local file; the response confirms the stored object and its ETag. An existing object under the same key is overwritten by S3

**General API Requirements:**
- An AWS account with the S3 service enabled and a bucket reachable from the region selected in the task form
- A UAC AWS credential holding an access key pair for that account: access key ID in the credential's `user` attribute, secret access key in its `password` attribute, session token (when temporary credentials are used) in its `token` attribute
- Permissions needed: `s3:ListAllMyBuckets` for the bucket dropdown, `s3:ListBucket` for List Objects, `s3:PutObject` for Upload File
- Rate limits, quotas and usage costs are those of the AWS account; the SDK's default retry behaviour applies and no custom endpoint or retry tuning is configurable

---

### 2. Python version dependency

The project sets `requires_python: ">=3.14"` in `src/extension.yml`; the
extension runs on the Agent's Python 3.14 (cp314) interpreter. All bundled
dependencies support that version.

---

### 3. Target Platform

Linux. The Agent hosts' minimum glibc is **2.28**. Every module involved in this
design is a pure-Python (`py3-none-any`) wheel, so the glibc level places no
constraint on the design and no C extension module is bundled.

---

### 4. Python Library Dependencies

**1. boto3**
- **Purpose**: AWS SDK for Python - provides the S3 client operations used by both actions and by the bucket dropdown, plus the region metadata used by the region dropdown
- **Version**: 1.45.7 (pinned to the exact version)
- **Type**: `Pure Python`
- **Installation**: `pip install boto3==1.45.7`
- **Usage**: creating the AWS session and the S3 client, listing buckets, listing objects with continuation tokens, uploading files, and reading the available regions for S3
- **Features Used**: session construction from explicit access keys, `get_available_regions('s3')`, the S3 client operations `list_buckets`, `list_objects_v2` and `upload_file`, and client configuration for the HTTP timeout

**2. botocore**
- **Purpose**: Low-level core of the AWS SDK - service models, request signing and the built-in region and endpoint metadata
- **Version**: 1.45.7 (pinned to the exact version; mandatory dependency of boto3)
- **Type**: `Pure Python`
- **Installation**: `pip install botocore==1.45.7`
- **Usage**: pulled in with boto3; supplies the S3 service model, Signature Version 4 signing, the client configuration object used for the timeout and the exception types the extension classifies
- **Features Used**: client configuration, the SDK exception hierarchy, region and endpoint metadata

**3. s3transfer**
- **Purpose**: Transfer manager behind the S3 file upload - handles single-request and multipart uploads
- **Version**: 0.19.5 (pinned to the exact version; mandatory dependency of boto3)
- **Type**: `Pure Python`
- **Installation**: `pip install s3transfer==0.19.5`
- **Usage**: pulled in with boto3; used indirectly when the Upload File action uploads a file
- **Features Used**: the transfer manager used by the SDK's file upload operation

**4. jmespath**
- **Purpose**: JSON matching expressions - a mandatory dependency of botocore, not used directly by the extension
- **Version**: 1.1.0 (pinned to the exact version)
- **Type**: `Pure Python`
- **Installation**: `pip install jmespath==1.1.0`
- **Usage**: pulled in with botocore; no direct use in the extension
- **Features Used**: none directly - dependency of botocore

**5. python-dateutil**
- **Purpose**: Date and time parsing - a mandatory dependency of botocore, not used directly by the extension
- **Version**: 4.0.0 (pinned to the exact version)
- **Type**: `Pure Python`
- **Installation**: `pip install python-dateutil==4.0.0`
- **Usage**: pulled in with botocore; no direct use in the extension
- **Features Used**: none directly - dependency of botocore

**6. urllib3**
- **Purpose**: HTTP transport used by botocore; also the source of the connection-level exceptions the extension classifies
- **Version**: 2.8.1 (pinned to the exact version; mandatory dependency of botocore)
- **Type**: `Pure Python`
- **Installation**: `pip install urllib3==2.8.1`
- **Usage**: pulled in with botocore; transports every S3 request
- **Features Used**: the HTTP transport used by botocore, and the connection exception types surfaced through the SDK error classification

**7. tabulate**
- **Purpose**: Renders the object listing as a plain-ASCII grid table on STDOUT
- **Version**: 0.10.0 (pinned to the exact version; the optional `widechars` extra is not used)
- **Type**: `Pure Python`
- **Installation**: `pip install tabulate==0.10.0`
- **Usage**: the Listing Output Formatter renders the retained object records as the STDOUT table
- **Features Used**: plain-ASCII grid table rendering with explicit column headers and right-aligned numeric size values

All bundled dependencies are pinned to the exact versions listed above and are
pure-Python (`py3-none-any`) wheels, compatible with the Agent hosts' minimum
glibc of 2.28.

---

### 5. Python Standard Library Dependencies

**1. os**
- **Purpose**: Path resolution against the task instance's Runtime Directory and membership in the pre-flight file checks
- **Version**: Python 3.14 standard library
- **Installation**: bundled with Python
- **Usage**: Local File Path Resolver and Validator, Upload File
- **Features Used**: absolute/relative path detection, path joining, path existence and file-type checks, readability check, file size

**2. logging**
- **Purpose**: Writes diagnostics, warnings and error descriptions to STDERR at the appropriate log level
- **Version**: Python 3.14 standard library
- **Installation**: bundled with Python
- **Usage**: every module - all STDERR output of the extension
- **Features Used**: STDERR stream logging, level selection driven by the task's Log Level setting

**3. json**
- **Purpose**: Serializing the Extension Output result and error objects
- **Version**: Python 3.14 standard library
- **Installation**: bundled with Python
- **Usage**: Extension Output of both actions and of the failure paths
- **Features Used**: JSON serialization of the result and error records

**4. datetime**
- **Purpose**: Rendering object last-modified timestamps as ISO 8601 UTC strings with seconds precision
- **Version**: Python 3.14 standard library
- **Installation**: bundled with Python
- **Usage**: S3 Operations (record timestamps), Listing Output Formatter
- **Features Used**: timezone-aware UTC conversion and ISO 8601 formatting with an explicit `+00:00` offset

**5. sys**
- **Purpose**: Access to the interpreter's standard streams so STDOUT and STDERR are flushed before the run terminates
- **Version**: Python 3.14 standard library
- **Installation**: bundled with Python
- **Usage**: STDOUT output of both actions and the logging setup shared by all modules
- **Features Used**: standard stream access and flushing of STDOUT and STDERR

---

### 6. CLI Tool Dependencies

No Dependencies.

---

### 7. Environment Variables

**UE_MAX_OUTPUT_RECORDS** (*integer*, optional):
- **Purpose**: Caps the number of listing records written inline to STDOUT and to the Extension Output
- **Default**: `100` (also applied when the variable is empty, not an integer, or lower than 1 - a WARNING naming the value and the applied default is logged to STDERR)
- **Usage**: Read by the Environment Configuration Reader at the start of the List Objects action; applied by S3 Operations while collecting records and by the Listing Output Formatter for the truncation notice. It never changes how deeply the listing traverses the bucket - the reported `object_count` always reflects the whole bucket.
- **Examples**: `100`, `500`, `10`

**UE_HTTP_TIMEOUT** (*integer, seconds*, optional):
- **Purpose**: Bounds how long a single S3 call may wait before the run fails with a connection error
- **Default**: `60` (also applied when the variable is empty, not an integer, or lower than 1 - a WARNING naming the value and the applied default is logged to STDERR)
- **Usage**: Read by the Environment Configuration Reader and applied to every S3 client the extension builds (both actions and the **bucket** dynamic choice handler)
- **Examples**: `60`, `120`, `15`

No AWS configuration environment variable (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`, `AWS_PROFILE`, `AWS_DEFAULT_REGION`, or any other `AWS_*` variable) is supported, read or relied upon.
