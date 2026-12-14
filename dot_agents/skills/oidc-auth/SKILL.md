---
name: oidc-auth
description: Design and implement project-appropriate OpenID Connect authentication for a new or existing application, replacing any local authentication while preserving intended access and app-owned data. Use only when the user explicitly invokes this skill.
---

# OIDC Auth

Add OIDC authentication to the application, replacing any existing local authentication. Inspect
the repository and use a mature OIDC or framework integration to design the solution that best fits
the application. Do not mutate the identity provider or deployment platform; report the settings an
administrator must apply.

## Requirements

- Derive the design from the application's code, data ownership, authorization, runtime,
  deployment configuration, tests, and existing documentation.
- Configure the authentication parameters with environment variables using repository conventions.
  Never hardcode or expose secret values.
- For confidential clients, use Pocket ID's `client_secret_post`. Do not force
  `client_secret_basic`. For example, with `openid-client`, use `ClientSecretPost`.
- For every interactive Authorization Code flow, use PKCE with S256, including for confidential clients.
- Show an application-owned login screen before starting an interactive OIDC flow. Visiting the
  application or a protected document must route to that screen, not redirect immediately to the
  identity provider. Start OIDC only from the screen's explicit sign-in action, and preserve a
  validated same-origin return destination so authentication resumes the intended workflow.
- Determine whether protected resources are global, shared, or user-owned.
- For a single-user or admin-only application, use the OIDC provider's access policy as the sole
  admission control. Do not add application-level identity or claim allowlists.
- Otherwise, if the intended access model is not evident from the code or request, stop and ask
  whether provider admission must be restricted or the application must add per-user authorization
  and isolation.
- After OIDC login, use the chosen library's server-side session with an HttpOnly cookie. Sessions
  expire seven days after login and are never extended; require login afterwards. Do not request
  `offline_access` or use provider tokens as the application session.
- Logout must end the local session and use OIDC RP-Initiated Logout, even when it ends
  provider-wide SSO. If the library does not do this natively, redirect to the discovered
  `end_session_endpoint` with `id_token_hint` and `post_logout_redirect_uri`. Do not implement
  back-channel logout.
- Run the smallest reliable checks and focused authentication tests appropriate to the solution.

## Replacing Existing Authentication

When the application already has local authentication:

- Preserve app-owned data, authorization, and security-sensitive behavior.
- If the change could broaden access to shared or privileged resources, stop and ask before
  proceeding.
- Remove obsolete local authentication without adding a compatibility path unless explicitly
  requested.

## Better Auth

When the application uses or adopts Better Auth (1.7 or later), use the `genericOAuth` plugin with
the provider's `discoveryUrl`. PKCE is on by default and the default token authentication is
`client_secret_post`; do not override either. Disable email/password sign-in. Start sign-in from
the login screen with `authClient.signIn.social({ provider: providerId, callbackURL })`, passing
the validated return destination as `callbackURL`; no generic OAuth client plugin is needed. Set
`session: { expiresIn: 60 * 60 * 24 * 7, disableSessionRefresh: true }`. The callback path is
`/api/auth/callback/<providerId>`. `authClient.signOut({ callbackURL })` performs
provider logout through the discovered `end_session_endpoint`.

## README Handoff

Use the `readme-md` skill to record the OIDC sign-in settings and authentication environment
variables in `README.md`. Skip this step when running inside a parent workflow (such as
`scaffold-web`) that invokes `readme-md` afterwards.

## Final Response

Report the chosen auth and session design, any preserved and removed behavior, verification
results, manual steps, and whether `README.md` was updated. Never print secret values.
