# Setup (models and reasoning budget)

Configure which models and reasoning budget Paper Stack uses per role, adapted from pstack's `setup-pstack` skill. Settings live outside the paper repo so they do not pollute unpublished manuscripts:

- **Cursor:** `~/.cursor/rules/paper-stack-models.mdc` (with `alwaysApply: true` frontmatter)
- **Claude Code:** `~/.claude/rules/paper-stack-models.md`
- **Codex, Antigravity, OpenCode and others:** `~/.agents/paper-stack-models.md`

Read first: `references/hosts.md`.

## Steps

1. **Detect available models.** List the model slugs (or tiers) your host's subagent tool actually accepts:
   - In **Antigravity**, `invoke_subagent` accepts only four tiers (`inherit`, `flash_lite`, `flash`, `pro`) plus aliases `inherit-parent` and `auto`. Never write vendor slugs for `invoke_subagent`.
   - In **Claude Code / Cursor / Codex / OpenCode**, enumerate available slugs from the session or CLI model list. If none can be detected, ask the researcher to paste them. Never write an unconfirmed slug.
   - `inherit-parent` and `auto` are always valid aliases (run the role on the parent session's model).
2. **Load current settings.** If the settings file exists, read it as the current state. Otherwise start from `inherit-parent` for every role (safe default that never sends unpublished work to an unapproved vendor).
3. **Choose budget and role models.** Ask with your host's structured-question tool (or plain text) for a budget tier:
   - `large — maximum rigor` (top frontier reasoning for story, interrogation, review and figure design)
   - `medium — balanced` (one reasoning step lower; good for routine drafting and unslop)
   - `small — fast / low-cost` (two steps lower; suitable for quick sweeps and mechanical checks)
   Show the resulting table for all seven roles and let the researcher accept or override any line:
   - `story and design`: architect, outline, synthesis
   - `prose and unslop`: write, unslop
   - `arena runners`: comma-separated list (1 worker per entry)
   - `interrogate adversaries`: comma-separated list (assigns models across the 4 adversaries)
   - `cross-judge pool`: ordered preference list; Paper Stack picks the first entry from a vendor other than the parent's **that `project.md` allows**
   - `section readers`: review section sweeps and exemplar extraction
   - `figure designers`: candidate figure generation in `figure`
4. **Validate and write.** Confirm every non-alias entry is in the detected set, then write the whole file idempotently:

```markdown
# Paper Stack model configuration. Delete a line to fall back to inherit-parent.
# Confidentiality rule: project.md ("External models allowed") always overrides this file.
# budget: large
story and design: inherit-parent
prose and unslop: inherit-parent
arena runners: inherit-parent, inherit-parent, inherit-parent
interrogate adversaries: inherit-parent, inherit-parent, inherit-parent, inherit-parent
cross-judge pool: inherit-parent
section readers: inherit-parent
figure designers: inherit-parent
```

5. **Confirm.** Report the written file path and remind the researcher that `project.md`'s `External models allowed` always gates cross-vendor calls.
