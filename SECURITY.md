# Security Policy

Holy Hub controls local desktop features, so security issues should be handled carefully.

## Sensitive Areas

- Electron preload and bridge allowlist.
- Python adapters that start processes or services.
- VPN, Zapret, relay, tunnel, and mobile remote flows.
- SmartLife credentials and device identifiers.
- GitHub tokens, OpenAI keys, VPS secrets, and local settings.

## Reporting

Do not paste secrets into issues. Redact logs before sharing them.

For private reports, contact the repository owner directly through GitHub.

## Local Secrets

The following files must remain local:

```text
.env
assistant_settings.json
mobile_android/HolyHubRemote/local.properties
```

Use `.env.example` for public examples.
