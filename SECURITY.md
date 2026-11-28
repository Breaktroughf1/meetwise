# Security policy

MeetWise handles meeting recordings, which are sensitive. We take reports seriously.

## Reporting a vulnerability

Please **do not open a public issue**. Report privately through GitHub: the repository's
**Security** tab, then **Report a vulnerability**. Include:
- what is affected and how to reproduce it;
- the impact you expect (for example cross-user data access);
- the version or commit you tested.

Use synthetic data only. Never send real recordings or personal data.

We aim to acknowledge reports within 5 working days and to agree a disclosure date with you once a
fix is ready.

## Supported versions

Security fixes go into the latest release on `main`. Please upgrade before you report.

## Scope

In scope:
- the code in this repository;
- the default Docker stack configuration.

Out of scope:
- deployments that change the security settings;
- third-party services (Supabase cloud, AssemblyAI, Google);
- denial of service by volume;
- findings that need a compromised host.

The security design and the past audits are in `docs/15-security-privacy-rai.md` and
`docs/security/`.
