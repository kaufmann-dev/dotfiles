# Unrestricted agent launchers.
#
# POSIX-compatible (bash and zsh). On Linux and macOS, chezmoi adds this
# source line to ~/.bashrc and ~/.zshrc:
#
#   source ~/.config/shell/agent-aliases.sh
#
# Codex and Antigravity CLI (agy) need no wrapper:
# .chezmoitemplates/codex-config.toml sets approval_policy = "never" with
# full-access default permissions, and .chezmoitemplates/antigravity-cli-settings.json
# sets toolPermission = "always-proceed", agentMode = "accept-edits", and
# allowNonWorkspaceAccess = true.
#
# These wrappers disable real protections. Do not use them on untrusted
# checkouts (forks, PR branches): agent instructions and skills there are
# attacker-controlled content.

muse() {
  command muse --yolo "$@"
}

claude() {
  command claude --dangerously-skip-permissions "$@"
}
