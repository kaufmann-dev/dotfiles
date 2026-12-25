# Repository Instructions

This file governs work inside the `dotfiles` repository. Do not confuse it with `.chezmoitemplates/AGENTS.md`, which is the global user rules template deployed to tool-specific instruction files.

## Verification

- Preview rendered changes without modifying `$HOME`:

```sh
chezmoi diff --source .
chezmoi managed --source .
```

- Format any created or modified Markdown table:

```sh
python3 dot_agents/skills/md-table-formatter/format-table.py --write <file>
```

## Project Structure and Templates

- **Repo-only files**: `.chezmoiignore` excludes `AGENTS.md`, `archive`, `docs`, `**/README.md`, `**/tests`, `**/__pycache__`, and `**/*.pyc` from `$HOME`. There is no `.chezmoiroot`.
- **Global agent instructions**: `.chezmoitemplates/AGENTS.md` is rendered only into tool-specific targets via `dot_codex/AGENTS.md.tmpl` (`~/.codex/AGENTS.md`), `dot_config/opencode/AGENTS.md.tmpl` (`~/.config/opencode/AGENTS.md`), `dot_gemini/GEMINI.md.tmpl` (`~/.gemini/GEMINI.md`), and `dot_claude/CLAUDE.md.tmpl` (`~/.claude/CLAUDE.md`). No `~/AGENTS.md` is installed.
- **Unrestricted execution defaults**: `.chezmoitemplates/codex-config.toml`, `dot_gemini/antigravity-cli/modify_private_settings.json`, `dot_claude/modify_settings.json`, and `.chezmoitemplates/opencode.jsonc` configure tools to run without confirmation prompts. Keep these settings consistent when adding or updating a tool config.
- **Config merging**: Tool configs use `modify_*` scripts backed by `.chezmoitemplates/merge-config.tmpl`. Managed top-level keys replace existing ones, while the tool's MCP server map is merged per server so user-added servers and tool-written settings survive `chezmoi apply`. Codex's `[tui]` table is merged per key as well, because Codex saves its theme there. Removing a server from `.chezmoitemplates/` does not remove it from existing target files.
- **OpenCode JSON constraint**: `.chezmoitemplates/opencode.jsonc` must remain valid plain JSON without comments because `merge-config.tmpl` parses it with `fromJson`.
- **Hook shebang constraint**: `run_before_10_secure_chezmoi_config.sh.tmpl` must trim trailing whitespace on its opening Go-template action (`{{- ... -}}`) so the rendered script begins with `#!/bin/sh` on byte 1.

## Skills Management

- Active skills live in `dot_agents/skills/<name>/` and deploy to `~/.agents/skills/` (symlinked to `~/.claude/skills` via `dot_claude/symlink_skills.tmpl`).
- To archive a skill without deleting it, move its directory from `dot_agents/skills/` to `archive/skills/`. `.chezmoiignore` skips `archive/`, and `.chezmoiremove` automatically removes any skill present in `archive/skills/` from `~/.agents/skills/` on `chezmoi apply`.
