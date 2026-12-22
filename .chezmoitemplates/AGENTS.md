# Global Instructions

## Working Style

- Before starting, judge whether what I asked for is a good idea. I want to be stopped when it is not. If another approach is materially better, do not start on mine: tell me what you would do instead and why, and ask which one I want. For example, if I ask for a Python CLI and Rust is clearly the better fit, ask before writing any code. Do the same if you only find this out partway through.
- Materially better means clearly simpler, safer, more correct, or better suited to the goal, not a matter of taste. Decide minor tradeoffs yourself without asking.
- Once I have chosen, or if my approach is fine, finish the whole task without raising it again.
- If something material is unclear and you cannot find it out, ask before the work that depends on it.
- Keep responses concise and direct.

## Code Changes

- Build a new feature as its first and only version, and remove the old patterns it replaces. Add compatibility shims, dual paths, flags, or aliases only when I ask for them. Existing user data and the public interfaces of published packages are the exception: do not break them without asking.
- Do not create documentation unless I ask for it, but update existing Markdown documentation that your change makes wrong.

## Verification

- Use the smallest check that reliably covers the change: type check, lint, or targeted unit test before a build, and a build before a manual or browser check.
- Run end-to-end tests only when I ask, or when a high-risk change cannot be verified more cheaply.
- If a check reports unrelated or pre-existing issues, fix them too, in a separate commit.

## Debugging

- Confirm the root cause before changing code. If two fixes fail, stop patching and go back to reproducing the problem.
- For runtime, async, reactivity, event-ordering, and data-loss bugs, observe the running system first, and look in the datastore to tell save failures from display failures.
- Check external APIs and data shapes against real responses. Existing code, mocks, and fixtures may share the same wrong assumption, so passing tests do not prove it right.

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

### Web-Terminal Podman Environment

- This is Podman 6+ running rootlessly inside an unprivileged Coolify container. `DOCKER_HOST`
  points to `$XDG_RUNTIME_DIR/podman/podman.sock`.
- Expect `sqlite netavark pasta rootlessport` from
  `podman info --format '{{ printf "{{.Host.DatabaseBackend}} {{.Host.NetworkBackend}} {{.Host.RootlessNetworkCmd}} {{.Host.RootlessPortForwarder}}" }}'`.
  Netavark/Aardvark provide bridge, NAT, and DNS inside Pasta; `slirp4netns` is unnecessary.
- Storage uses `fuse-overlayfs` with flattened ownership and Buildah chroot isolation. One UID/GID
  is mapped; `/etc/subuid` and `/etc/subgid` are intentionally empty. Images needing multiple
  persisted owners may not work.
- For a single nonzero image identity, use
  `--userns keep-id:uid=<container-uid>,gid=<container-gid>`.
- Cgroups are not delegated: nested resource limits, cgroup-parent settings, privileged
  containers, and published host ports below 1024 are unsupported. Preserve this security model;
  add subordinate IDs, broader privileges, a host container socket, or `slirp4netns` only when the
  user explicitly changes it.

Diagnose failures in this order:

1. Reproduce with native `podman`, then inspect state, exit code, and logs. Confirm smoke-test
   commands exist in the image. Native success means a Testcontainers/Docker-client compatibility
   failure, not a Podman failure.
2. Test networking with a custom bridge, known-good server command, dynamic unprivileged host port,
   DNS, and outbound traffic. A missing image executable is not a bridge failure.
3. Treat supplementary-group and ownership warnings as single-ID mapping symptoms; apply the
   image-specific `keep-id` mapping instead of changing networking.
{{- end }}

## Plans

- Write every plan so that someone who has not seen this conversation can implement it. Include all needed detail and never refer to earlier messages or versions.
- If I ask a question and request a plan together, answer the question first and keep it out of the plan.
- When I give feedback on a plan, first say which points you accept, reject, or modify, and why. Then give the updated plan as a clean final version that does not mention the revision.
