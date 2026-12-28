# Webhooks

Webhooks deliver project events — for example `reading.created` and
`meter.offline` — to an HTTPS endpoint you register. Each delivery includes an
`X-Helios-Signature` header so you can verify authenticity.

If a delivery fails, we retry 5 times with exponential backoff over roughly 6
hours, then mark the event as failed and surface it in the console. Webhook
payloads are not counted against API rate limits. You can replay a failed event
manually for up to 7 days after it was created.
