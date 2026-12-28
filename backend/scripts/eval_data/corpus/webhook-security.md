# Webhook Security

Verify every webhook with its signature header before trusting the payload.
Rotate your signing secret periodically.

Only HTTPS endpoints are accepted, and self-signed certificates are rejected.
Treat webhook payloads as untrusted input and validate fields before use.
