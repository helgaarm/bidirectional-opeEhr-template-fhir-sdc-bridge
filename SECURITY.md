# Security

The [security assessment](docs/security/engineering-assessment.md), [advisory findings](docs/security/advisory-scan.md) and [incident procedure](docs/tutorials/operations.md) describe the current limits. Use the [patched readers](docs/security/milestone10-follow-up.md) only for trusted synthetic tests in isolation. Keep the retired Refero 24.1.2 harness disabled, including on older checkouts. The [synthetic container](docs/security/image-inventory.md) includes seven pinned Ubuntu updates. The underlying base still requires those updates. Recheck the final image against current advisories before any deployment review. Keep it local and isolated. No public service or release is supported.

This experimental library is for synthetic data only. A draft can omit mandatory questions even when it passes technical validation. Keep reports, preserved input fragments and generated models in a restricted local directory. Use the [verified export and validation commands](docs/tutorials/milestone3-reverse.md) and read the [security design](docs/security/security.md).

Do not include patient data, credentials or exploit payloads containing sensitive information in public issues. Report a suspected security issue privately to the repository owner through an available private GitHub reporting channel; no dedicated security mailbox has been established.
