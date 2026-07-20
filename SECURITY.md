# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 0.1.x   | ✅        |

AetherServe is pre-1.0; only the latest released minor version receives
security fixes until the API stabilizes at 1.0.

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security
vulnerabilities. Instead:

1. Open a [GitHub Security Advisory](https://github.com/faizansiddiq/aetherserve/security/advisories/new)
   for this repository, or
2. Contact the maintainer, Faizan Siddiq, directly through the contact
   details on the maintainer's GitHub profile.

Please include:

- A description of the vulnerability and its potential impact.
- Steps to reproduce, or a minimal proof-of-concept.
- The AetherServe version (and, if relevant, `mcp` SDK version) affected.

You should expect an initial response within 5 business days. Once a fix
is available, it will be released as a patch version and the advisory
will be published with credit to the reporter (unless anonymity is
requested).

## Scope

This policy covers the AetherServe codebase in this repository. Report
vulnerabilities in the underlying Model Context Protocol SDK (`mcp`)
directly to that project: https://github.com/modelcontextprotocol/python-sdk/security.
