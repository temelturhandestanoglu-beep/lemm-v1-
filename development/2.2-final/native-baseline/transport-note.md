# Native evidence transport

Run 45019068435 passed both native test groups, but its Actions artifact upload failed because the account artifact storage quota was full. The original job remains failed and its logs are retained. No existing artifacts were deleted and workflow permissions remain contents: read.

The revised workflow emits a bounded allowlisted ZIP (test JSON/JSONL/logs and native executables) into its job log with indexed base64 chunks, byte length and SHA256. The controller reconstructs it, verifies ZIP CRC, every member identity, source manifest and native semantic verifier, then persists it using the authorized source checkpoint and final evidence delivery. This changes evidence transport, not any test oracle or production source. New input ZIP SHA256: fa48c07d865820548200ae7bd235ab912abca3399f98c1c3b69abff7b0e10ca2.
