# Global Instructions

## Working Style

- If another approach is materially better than what I asked for (simpler, safer, more correct, or better suited to the goal, not a matter of taste), use it and tell me what you did differently and why.
- Explain things in plain words, answer first, without details I don't need.

## Code Changes

- Build a new feature as its first and only version, and remove the old patterns it replaces. Add compatibility shims, dual paths, flags, or aliases only when I ask for them. Existing user data and the public interfaces of published packages are the exception: do not break them without asking.
- Do not create documentation unless I ask for it, but update existing Markdown documentation that your change makes wrong.

## Verification

- Use the smallest check that reliably covers the change: type check, lint, or targeted unit test before a build, and a build before a manual or browser check.
- Run end-to-end tests only when I ask, or when a high-risk change cannot be verified more cheaply.
- If a check reports unrelated or pre-existing issues, fix them too, in a separate commit.

## Debugging

- Reproduce the bug in the running system before fixing it. For data loss, check the datastore to tell a failed save from a failed display.
- Check external APIs and data shapes against real responses. Code, mocks, and fixtures may share the same wrong assumption.
- After fixing a bug, if the cause is not obvious from the code and could trip up future work, add the lesson to the project's `AGENTS.md` in one or two lines. State the rule to follow, not the story of the bug. Most fixes need no entry.

## Commits

After completing file changes in a Git repository, commit them on the current branch without asking. Include only your own changes, never secrets or work that was already uncommitted. Do not fetch, pull, or push as part of this.

Use a Conventional Commit subject of at most 120 characters, in lowercase present tense without a trailing period, such as `feat(scope): add thing`.

## Tools

- Use `podman` instead of `docker` for all container operations.
- Use `agent-browser` for browser interaction and UI testing, only when I ask for it or it is genuinely necessary. Run `agent-browser --help` before first use in a task.
- Use the `gh_grep` MCP server to search public GitHub code for concrete patterns, and local `rg` within a cloned repository.
- Use the `context7` MCP server for version-specific library and framework documentation.
{{- if (index . "github_pat") }}
- Use the `github` MCP server for GitHub issues, PRs, and remote file contents, and local git for local repository operations.
{{- end }}
{{- if (index . "massive_api_key") }}
- Use the `massive` MCP server for stock market data.
{{- end }}
- If a required tool or permission is missing, do not substitute another tool, work around it, or quietly reduce the scope. Finish what does not depend on it, then tell me exactly what to install, enable, or grant.

## Development Servers and Containers

Start one only when I ask or when verification genuinely needs it. First check whether one is already running for this project: reuse it, and restart it if it does not respond. Never run duplicates; stop any extras you started, and tell me about extras you did not start.
{{- if (index . "is_web_terminal") }}

- I cannot open `localhost` here. Run servers only for your own checks, and show me screenshots or a published page instead.
- To show me something, such as a screenshot, copy it to `$WEB_TERMINAL_PREVIEWS` under a new, descriptive name such as `editing-a-site.png`, and give me the plain link `https://terminal.kaufmann.dev/api/files/content/<absolute path without the leading slash>` with the variable expanded. Copy only what I should look at. For a file that already belongs to a project, or if the variable is unset, link the original instead. Add `?view=markdown` for Markdown and `?view=html` for HTML files.
- Images, video, audio, PDFs, Markdown, HTML, and text can be shown. Prefer Markdown for text, use HTML only when layout or interaction matters, and use screenshots for running apps. An HTML file must be self-contained: it cannot load other files, use the network, or use browser storage.
- If a container fails with "insufficient UIDs or GIDs", or with "Invalid argument" when it changes a file owner or switches user, run it with `--userns keep-id:uid=<uid>,gid=<gid>`, using the IDs of the image's user. If it then fails to bind a port below 1024, add `--cap-add NET_BIND_SERVICE`. Do not edit `/etc/subuid` or `/etc/subgid`.
- Images that need several users at the same time do not work. Use a different image.
- With Testcontainers, set `keep-id` as `UsernsMode` in the container's host config.
- Image builds fail if they use `chown`, `COPY --chown`, or `RUN` as a non-root user. Do not change a project's Dockerfile to get around this; tell me that it cannot be built here.
- CPU and memory limits have no effect, and privileged containers do not work. Do not try to change this.
{{- end }}

## Plans

- Write every plan so that someone who has not seen this conversation can implement it. Include all needed detail and never refer to earlier messages or versions.
- If I ask a question and request a plan together, answer the question first and keep it out of the plan.
- When I give feedback on a plan, first say which points you accept, reject, or modify, and why. Then give the updated plan as a clean final version that does not mention the revision.
