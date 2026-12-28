# Common Errors

**HG-401** — missing or invalid credential; check the `Authorization` header and
the key's scope. **HG-429** — too many requests; honour the `Retry-After` header
and back off. **HG-402** — the monthly event quota is exhausted; upgrade the
plan or wait for the next cycle. **HG-500** — unexpected server error; retry,
and contact support with the request id if it persists. **HG-403** — the API key
scope does not allow this operation; create a key with a wider scope.
