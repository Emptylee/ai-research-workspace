# SSO Setup

SAML single sign-on is available on Team and Enterprise plans. In the console,
open Settings -> SSO and download the service-provider metadata.

Configure your identity provider with the ACS URL and entity ID from that
metadata. Map the `email` attribute to the user's primary email address and the
`displayName` attribute for provisioning. After a successful test login, enable
enforcement to require SSO for every member of the workspace. SCIM provisioning
is a separate, optional feature.
