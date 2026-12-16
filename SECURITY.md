# Security and data handling

This alpha is for controlled evaluations. Use only authorized public targets. Do not forward untrusted user URLs to the provider. Live checks transmit the target and filters to Context.dev. Keep CONTEXT_DEV_API_KEY outside source files and logs.

SQLite contains URLs, selected values, identities and timestamps in plain text. Avoid query tokens, sensitive selectors and secrets in error labels. Restrict access to database files and backups. Delete test databases when the history is no longer needed. A SHA-256 projection can help detect accidental changes. It cannot authenticate a website or protect an entire database from modification.

For security issues, contact the maintainers privately. Use GitHub private vulnerability reporting if enabled. Do not post exploit details, keys, customer information or raw databases in public issues.
