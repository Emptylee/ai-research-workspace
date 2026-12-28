# Authentication

Every request to the Grid API must include a credential in the `Authorization`
header using the form `Bearer <api_key>`. Keys are created per project under
Settings -> API keys. Each key has a scope — read, write, or admin — chosen at
creation time.

Rotate keys from the same page; the old key keeps working for a 24-hour grace
period so you can deploy the new one safely. Do not embed keys in client-side
or browser code; call the API from your own backend, where the secret can be
kept private.
