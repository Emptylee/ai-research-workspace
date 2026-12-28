# Rate Limits

The Grid API is rate limited per project. Starter allows 60 requests per
minute; Team allows 600; Enterprise limits are negotiable. Limits apply to the
REST API only — webhook deliveries and scheduled exports are not counted.

When you exceed a limit the API returns HTTP 429 together with a `Retry-After`
header telling you how many seconds to wait. Use exponential backoff and batch
your writes where possible. Repeatedly ignoring 429 responses can lead to a
temporary project-level throttle.
