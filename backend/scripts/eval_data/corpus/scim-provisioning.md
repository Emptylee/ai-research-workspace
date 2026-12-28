# SCIM Provisioning

SCIM lets your identity provider push users and groups into Helios Grid
automatically. It is available on Enterprise only. Point your provider at the
SCIM base URL and use a bearer token generated in Settings -> SSO.

Group membership is synced every 15 minutes; removing a user from the provider
deactivates them here within one sync cycle. SCIM complements SAML but does not
replace it.
