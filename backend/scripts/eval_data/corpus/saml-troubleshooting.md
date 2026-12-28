# SAML Troubleshooting

Common SSO problems and how to fix them. If login loops, check that your
identity provider's clock is in sync. If users see an invalid-signature error,
re-import the certificate.

If only some users can sign in, confirm they are assigned to the Helios Grid
application in your provider. Always test with a non-admin account before
enforcing SSO.
