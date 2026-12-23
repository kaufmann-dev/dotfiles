---
name: scaffold-web
description: Create a new web application and set it up with the standard project conventions by coordinating the ui-design-principles, design-system, oidc-auth, compliance-links, coolify, readme-md, and agents-md skills. Use only when the user explicitly invokes this skill.
---

# Scaffold Web

Create a new web application and bring it to a deployable, documented state by running other
skills in a fixed order. Invoking this skill counts as explicitly invoking each skill it runs. Load
and follow each skill completely; this skill only decides order, conditions, and handoffs.

## 1. Gather Inputs

Before changing files, collect the following from the request, asking once for anything missing:

- What the application does and who uses it.
- Whether it needs login: protected pages, user-owned data, or admin features. Only a fully
  public site skips authentication.
- The canonical production domain, which `compliance-links` requires. Do not infer it.

## 2. Choose the Foundation

- If the working directory already contains a template or starter project, build on it. Keep its
  stack, structure, and tooling, and follow its instruction files. Do not regenerate it or switch
  stacks.
- Otherwise, if the user names SvelteKit or names no stack, create the project from the SvelteKit
  template, with `<dir>` as the new project directory:
  `curl -fsSL https://raw.githubusercontent.com/kaufmann-dev/sveltekit-template/main/create.sh | bash -s -- <dir>`.
  Then follow the generated `AGENTS.md`.
- If the user names a different stack, use it. Scaffold with the stack's official generator,
  non-interactively, using current stable versions.
- Initialize a Git repository if the directory is not already one.

## 3. Build the Application

- Run `design-system` first, so that every screen is built with it. Skip it only if the user asks for
  another look or the project in the working directory already has a deliberate one. The stock theme
  of a generator, component library, or the SvelteKit template is not one.
- Implement the requested functionality following `ui-design-principles`.
- Remove generator demo pages, sample assets, and boilerplate styles.
- Add proper error pages using the stack's native mechanism: at minimum a not-found (404) page and
  a generic server-error (500) page, plus a forbidden (403) page when access is restricted. Each
  uses the application's layout and visual style, explains the problem in plain language, links
  back to a working page, never exposes stack traces or internal details, and is served with the
  matching HTTP status code.

## 4. Add Authentication

Only when the application needs login, run `oidc-auth` to add OIDC sign-in and the login screen.

## 5. Add Compliance Links

Run `compliance-links` with the domain from step 1. Run it after authentication so link
placement accounts for the login screen.

## 6. Configure Deployment

Run `coolify` to add any required `railpack.json` and determine the Coolify UI deployment settings.

## 7. Write the README

Run `readme-md` to create or update `README.md` for the finished application, replacing generator or
template-only content while including the `Coolify Deployment` section with any OIDC sign-in and
Coolify UI settings from steps 4 and 6. Skip the README steps of the skills in steps 4 and 6, since
this one covers them.

## 8. Write AGENTS.md

Run `agents-md` last so its commands reflect the finished project. Create `AGENTS.md` if missing
or update it in place, keeping instructions that remain accurate.

## 9. Verify and Report

- Run the project's type check, lint, and build, and fix any failures.
- Confirm an unknown route renders the not-found page with a 404 status.
- Report the stack and why it was chosen, whether authentication was added, the compliance
  domain, the verification results, and every manual step an administrator must apply, such as
  OIDC client and Coolify settings. Never print secret values.
