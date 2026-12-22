Create a Universal Extension called AWS Object Storage for a simple demo.

Actions: list objects in an S3 bucket, and upload a local file from a Linux agent to S3.

Fields: AWS credential, region (choice), bucket (dynamic choice), and for upload the local file and object key. No other fields.

Let UAC enforce required fields; no runtime checks or tests for empty required values.

Use boto3, packaged with all dependencies.