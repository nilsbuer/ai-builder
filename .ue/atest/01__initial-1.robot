*** Settings ***
Documentation    ue-aws-object-storage-demo — initial work item test suite (positive scenarios only).
...    Covers the List Objects and Upload File actions against the existing S3 bucket
...    salescommission in region eu-central-1, authenticated with the pre-defined UAC
...    credential AWS_ACCOUNT_D050320 (manually defined on the Controller).
Library          %{UE_CLAUDE_CODE_UAC_LIBRARY_PATH}/robot/UACLibrary.py
Resource         common.resource


*** Variables ***
${WORK_ITEM}    initial-1
# ${AGENT} is set in common.resource — not re-declared here


*** Test Cases ***
TC001_ListObjects_Salescommission_Minimal
    [Documentation]    Validates the List Objects action with the required fields only: the
    ...    pre-defined AWS credential and region eu-central-1 are used to list the bucket
    ...    salescommission and report the result. Proves that the extension deploys,
    ...    imports cleanly and that the most basic action call succeeds end to end.
    [Tags]    TC001    initial-1    status:passed
    Generate And Create Task    TC001_ListObjects_Salescommission_Minimal    ${AGENT}
    ...    template_path=src/templates/template.json
    ...    action=List Objects
    ...    aws_credential=AWS_ACCOUNT_D050320
    ...    region=eu-central-1
    ...    bucket=salescommission
    Launch Task    TC001_ListObjects_Salescommission_Minimal
    Exit Code Should Be    0
    Status Description Should Contain    Success: Listed
    Status Description Should Contain    objects in bucket salescommission
    STDOUT Should Contain    Listing objects of bucket salescommission in region eu-central-1
    # The bucket may already hold objects, so the listing closes either with the
    # empty-bucket line "Bucket salescommission is empty - 0 objects found." or with
    # the total line "Total objects in bucket salescommission: <object_count>".
    STDOUT Should Match    (Bucket salescommission is empty - 0 objects found\\.|Total objects in bucket salescommission: \\d+)
    # object_count is a decimal string; the bucket contents are not known in advance.
    Output Field Should Match    object_count    ^\\d+$
    Extension Output Should Match Schema    .ue/atest/data/schemas/extension_output.json

TC002_UploadFile_TestTxt_Full
    [Documentation]    Demo_Upload — uploads /tmp/test.txt from the Agent host to the bucket
    ...    salescommission under the object key aib-test/test.txt. All input fields of the
    ...    template are populated (action, credential, region, bucket, local_file,
    ...    object_key). Validates that the upload runs against AWS with the selected
    ...    credential, reports the destination and the uploaded byte count, and sets both
    ...    upload output fields.
    [Tags]    TC002    initial-1    dep:TC001    status:passed
    Generate And Create Task    TC002_UploadFile_TestTxt_Full    ${AGENT}
    ...    template_path=src/templates/template.json
    ...    action=Upload File
    ...    aws_credential=AWS_ACCOUNT_D050320
    ...    region=eu-central-1
    ...    bucket=salescommission
    ...    local_file=/tmp/test.txt
    ...    object_key=aib-test/test.txt
    Launch Task    TC002_UploadFile_TestTxt_Full
    Exit Code Should Be    0
    Status Description Should Contain    Success: Uploaded /tmp/test.txt to s3://salescommission/aib-test/test.txt
    STDOUT Should Contain    Uploading local file /tmp/test.txt to s3://salescommission/aib-test/test.txt
    STDOUT Should Contain    Upload complete: s3://salescommission/aib-test/test.txt
    # Completion line carrying the byte count of the local file: the exact size of
    # /tmp/test.txt on the Agent host is not stated in the test environment document.
    STDOUT Should Match    Upload complete: s3://salescommission/aib-test/test\\.txt \\(\\d+ bytes\\)
    Output Field Should Be    uploaded_bucket    salescommission
    Output Field Should Be    uploaded_object_key    aib-test/test.txt
    Extension Output Should Match Schema    .ue/atest/data/schemas/extension_output.json

TC003_ListObjects_Salescommission_AfterUpload
    [Documentation]    Demo_List — lists the bucket salescommission after the preceding upload of
    ...    /tmp/test.txt into aib-test/test.txt. Validates that the listing succeeds and
    ...    reports the uploaded object. Because the bucket may already hold other objects,
    ...    the result is asserted by containment of aib-test/test.txt, never by an exact
    ...    object count, row count or complete listing.
    [Tags]    TC003    initial-1    dep:TC002    dep:TC001    status:passed
    Generate And Create Task    TC003_ListObjects_Salescommission_AfterUpload    ${AGENT}
    ...    template_path=src/templates/template.json
    ...    action=List Objects
    ...    aws_credential=AWS_ACCOUNT_D050320
    ...    region=eu-central-1
    ...    bucket=salescommission
    Launch Task    TC003_ListObjects_Salescommission_AfterUpload
    Exit Code Should Be    0
    Status Description Should Contain    Success: Listed
    Status Description Should Contain    objects in bucket salescommission
    STDOUT Should Contain    Listing objects of bucket salescommission in region eu-central-1
    STDOUT Should Contain    aib-test/test.txt
    # Table row of the uploaded object: object key aib-test/test.txt, its size in bytes
    # and its ISO 8601 UTC last-modified timestamp.
    STDOUT Should Match    \\|\\s*aib-test/test\\.txt\\s*\\|\\s*\\d+\\s*\\|\\s*\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}\\+00:00\\s*\\|
    STDOUT Should Contain    Total objects in bucket salescommission:
    # object_count as a decimal string, at least 1 because aib-test/test.txt was uploaded.
    Output Field Should Match    object_count    ^[1-9]\\d*$
    Extension Output Should Match Schema    .ue/atest/data/schemas/extension_output.json
