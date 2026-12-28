# Key Rotation

Rotate API keys from Settings -> API keys. When you create a new key the
previous one stays valid for a short grace period so deployments do not break.

Revoke a key immediately if it is leaked; revocation takes effect within a
minute. Each project can hold several keys at once, and you can label them to
record what they are used for.
