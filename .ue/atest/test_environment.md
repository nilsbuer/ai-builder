# Test Environment Configuration

**Generated:** 2026-12-22
**Extension:** ue-aws-object-storage-demo
**Template Name:** ue-aws-object-storage-demo
**Credential Approach:** manually-uac-defined-creds

---

## Summary

The extension is a Universal Extension that performs Amazon S3 operations (List Objects, Upload File) from a Linux UAC Agent host. It authenticates **only** with the AWS access key pair read from the UAC credential selected in the task form's **aws_credential** field (access key ID in the credential's `user` attribute, secret access key in its `password` attribute, session token in its `token` attribute) and talks to the regional S3 endpoint derived from the task form's **region** field. No AWS profile file (`~/.aws`), no AWS environment variable and no instance profile is read, so nothing about credentials lives on the Agent host.

Setup context for this test round:

- Agent host: Linux agent `AGT_LX_USERVERSE`, with one input file `/tmp/test.txt`.
- External service: one existing Amazon S3 bucket `salescommission` in region `eu-central-1`, used with the key prefix `aib-test/` (target object key `aib-test/test.txt`).
- Credentials: a single pre-existing UAC credential entity, `AWS_ACCOUNT_D050320`, defined manually in Universal Controller and selected in the **aws_credential** field. Its values are not recorded here.
- Test scope for this round is **positive only**: `Demo_Upload` and `Demo_List`. No negative tests (no wrong region, no wrong/invalid credential, no permission-failure, no directory/unreadable/relative-path cases) and no empty-value checks are run, so the extra fixture buckets, the invalid/restricted IAM identities and the auxiliary host fixtures listed in the setup guide are **not** part of this environment.

---

## Agent Host

This section records the **actual state** of the UAC Agent machine after setup — source of truth for computing expected test output values.

### Binaries

| Binary | Path | Version |
|--------|------|---------|
| (none — no external binary is invoked) | — | — |

The extension calls S3 through the Python SDK (boto3) inside the task instance; it does **not** shell out to the AWS CLI or to any other program. The AWS CLI is mentioned in the setup guide only for building the generic fixtures, which are not used in this round.

### Test Files

> List every file the tests will interact with. Include the **exact content** of each file — the test-planner uses this to compute expected match counts, line numbers, and output values.

| File Path | Contents (exact lines) |
|-----------|------------------------|
| `/tmp/test.txt` | Line 1: `Hello from UAC AI Integration Builder test` |

`/tmp/test.txt` is the only local file the tests use. It is referenced as an **absolute** path in the task form's **local_file** field (absolute paths are used as-is; no Runtime Directory resolution applies). File is a regular, readable file owned by / readable by the Agent user that runs task instances.

Byte size: the text of line 1 is 42 characters; whether the file ends with a trailing newline was not stated, so the on-disk size is **42 bytes if there is no trailing newline, 43 bytes if it was written with a trailing newline** (e.g. `printf '...\n'`). The extension reports the local file's size in bytes in its completion line, so the expected value depends on this; the size can be confirmed on the Agent host with `stat -c %s /tmp/test.txt` before asserting an exact byte count (see Notes).

### Other Local State

- Agent host: **Linux**, registered in Universal Controller as agent `AGT_LX_USERVERSE`. Task instances of the tests run on this agent under the task instance's Runtime Directory.
- `/tmp` exists and is writable by the Agent user; `/tmp/test.txt` already exists there and is **not** modified, moved or re-uploaded by the test setup. Uploading it is read-only with respect to the local file, so repeated runs leave the fixture unchanged.
- No other input file, directory, unreadable file, 12 MB multipart fixture or Runtime-Directory copy is staged on the host for this round (the setup guide's `$HOME/ue-aws-s3-testdata` fixtures and `adir` / `unreadable.csv` cases belong to tests that are out of scope).
- Network: outbound HTTPS (TCP 443) with working DNS from the Agent host to the S3 endpoint of the bucket's region, `https://s3.eu-central-1.amazonaws.com`, is required (Upload and List) and to `https://s3.amazonaws.com` for the **bucket** dynamic choice field (ListBuckets). An unauthenticated `curl` to those endpoints is expected to return `403`, which proves reachability. No proxy or endpoint override is configurable in the extension.
- The Agent host's `~/.aws/credentials` and `~/.aws/config` (if any) are ignored by the extension and need no preparation.

---

## External Service

This section records the **actual service configuration** provided by the user — source of truth for test field values such as URLs, usernames, and entity names.

### Service: Amazon S3 (AWS)

**Bucket (single bucket used by all tests in this round)**

| Field | Value |
|-------|-------|
| Bucket name | `salescommission` |
| Region | `eu-central-1` |
| Regional endpoint | `https://s3.eu-central-1.amazonaws.com` |
| Key prefix used by the tests | `aib-test/` |
| Upload target object key | `aib-test/test.txt` (full S3 URI `s3://salescommission/aib-test/test.txt`) |
| Pre-existing objects | **Unconfirmed** — the bucket may already hold other objects, inside and/or outside the `aib-test/` prefix. |

Notes on the bucket:

- `aib-test/` is a **key prefix** inside the bucket `salescommission`, not a separate bucket. There is no sub-bucket and no folder object to create.
- The bucket already exists; no bucket creation is part of the test setup, and no object is deleted or cleaned up afterwards by the tests.
- The bucket must be in `eu-central-1`, so the task form's **region** field is `eu-central-1` for every test in this round. A different region is out of scope (no wrong-region test).
- Whether the AWS account behind the credential holds other buckets is unconfirmed; the **bucket** dynamic choice field (ListBuckets) must at least offer `salescommission`.

**Credential (UAC credential entity)**

| Field | Value |
|-------|-------|
| UAC credential name | `AWS_ACCOUNT_D050320` |
| Defined in | Universal Controller → Credentials (created/entered manually by the user) |
| Type | Generic user/password credential type as required by the extension |
| Attribute mapping | `user` = AWS access key ID, `password` = AWS secret access key, `token` = AWS session token (empty for long-term IAM user keys) |
| Secret values | **Not recorded in this document.** The values are maintained in Universal Controller by the user. |

The credential is preselected/selected in the task form's **aws_credential** field. It is the only credential used in this round — no invalid credential, no restricted-permission credential, and therefore no authentication or permission error path is exercised.

**AWS permissions exercised (informational — already granted to the identity behind `AWS_ACCOUNT_D050320`)**

- `s3:ListAllMyBuckets` — the **bucket** dynamic choice field (ListBuckets).
- `s3:ListBucket` on `arn:aws:s3:::salescommission` — `Demo_List` (ListObjectsV2).
- `s3:PutObject` on `arn:aws:s3:::salescommission/aib-test/*` — `Demo_Upload` (PutObject / multipart upload).

**Task form values used by the scenarios**

| Form field | Value |
|------------|-------|
| `aws_credential` | `AWS_ACCOUNT_D050320` |
| `region` | `eu-central-1` |
| `bucket` | `salescommission` |
| `object_key` | `aib-test/test.txt` |
| `local_file` | `/tmp/test.txt` |

**Scenarios in scope**

1. `Demo_Upload` — Upload `/tmp/test.txt` to `aib-test/test.txt`. Positive: the task must succeed (exit code 0) and the object `aib-test/test.txt` must exist in bucket `salescommission` afterwards.
2. `Demo_List` — Upload `/tmp/test.txt`, then list the bucket's objects. Positive: the listing must succeed (exit code 0) and the output must include `aib-test/test.txt`. Because the bucket may already hold other objects, the listing is asserted by **presence/containment**, never by exact object count, exact table row count or exact total list.

---

## Notes

- **Positive-only scope.** Only `Demo_Upload` and `Demo_List` are planned. Negative tests are explicitly excluded: no wrong region, no wrong or invalid credential, no permission-failure identity, no missing/directory/unreadable file, no relative (`~` or bare filename) path. Empty-value checks are also skipped. Consequently, the following setup-guide items are **not** part of this environment and no test may depend on them: buckets `ue-s3-demo-populated`, `ue-s3-demo-empty`, `ue-s3-demo-paging`, `ue-s3-demo-upload`; IAM user `ue-s3-demo-restricted`; credentials `ue-aws-s3-demo-cred`, `ue-aws-s3-demo-cred-bad`, `ue-aws-s3-demo-cred-restricted`; host fixtures `report.csv`, `app.log`, `empty.txt`, `large.bin`, `adir`, `unreadable.csv` and the Runtime-Directory copy of `report.csv`.
- **Bucket contents are not clean.** `salescommission` may already contain objects, including possibly `aib-test/test.txt` itself. Assertions for `Demo_List` must be of the form "the listing succeeds and contains `aib-test/test.txt`" — not "there are N objects" and not "this is the only object". Object counts, sizes of other objects and `LastModified` values of unrelated objects are unknown and must not be asserted.
- **Upload is an overwrite.** `Demo_Upload` writes `/tmp/test.txt` under the exact key `aib-test/test.txt` and overwrites any object already stored at that key. Re-running the tests is therefore idempotent; no cleanup step is needed and none is planned. After a successful upload the stored object's size must equal the size of `/tmp/test.txt` on the Agent host.
- **Byte-count caveat.** The uploaded object's size (and the size reported in the extension's completion line) is the on-disk size of `/tmp/test.txt`. The confirmed text is `Hello from UAC AI Integration Builder test` (42 characters, one line, no other lines); the trailing-newline state of the file was not stated, so the size is 42 or 43 bytes. Confirm with `stat -c %s /tmp/test.txt` on the Agent host before asserting an exact number, or assert the size only loosely (matches the local file size).
- **Ordering in `Demo_List`.** `Demo_List` uploads `/tmp/test.txt` itself before listing, so `aib-test/test.txt` is guaranteed to be present in the listing even if the bucket was empty before the run. Do not rely on cross-run leftovers.
- **Region coupling.** The `region` field value must be `eu-central-1` to match the bucket; the setup guide's default examples using `us-east-1` do not apply here. `Demo_Upload` and `Demo_List` are the only actions exercised, so the only S3 API calls made are ListBuckets (bucket dropdown), ListObjectsV2 and PutObject/multipart.
- **Credentials are never written down here.** The actual access key ID, secret access key and session token of `AWS_ACCOUNT_D050320` live in Universal Controller and must be retrieved there when a test needs the credential entity (e.g. to select it in the task form). No AWS-side values are required in test code.
- **Extension/template naming.** The extension name and the template name used in the header are both taken from the setup guide header (`ue-aws-object-storage-demo`); the person's configuration did not state a different UAC template name.
- **Reachability precondition.** If the Agent host cannot reach `https://s3.eu-central-1.amazonaws.com` on port 443, both scenarios fail with a connection error rather than a result; a `403` from an unauthenticated `curl` confirms the endpoint is reachable and the environment is sound.
