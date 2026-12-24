# CLAUDE.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

## Ask questions with the question tool

- When you need me to answer or decide something, ask through the AskUserQuestion tool, not as
  prose at the end of a reply. Put the recommended option first.
- The client plays an audio cue for those questions. I have many sessions open at once, so a
  question written in the text gets missed.
- Don't repeat the question in the reply text as well.

---

## 5. Version Control

**Commit on the branch that is checked out. Never branch first.**

- When asked to commit, commit on the current branch -- usually `main`. Do not create a feature
  branch, and do not ask whether to. If a branch is genuinely wanted, I will say so.
- These are solo repos with no PR review. Several deploy manually from the working tree, so a
  side branch leaves production running code that `main` does not contain.
- Stage files explicitly (`git add <paths>`), never `git add -A`. My working trees carry
  spreadsheets, notes and scratch output that must never be committed.
- Commit when asked. Push only when asked -- `main` often sits well ahead of `origin/main` by
  choice.

---

## Chestnut logging is the default for new programs

- Every repo has a Chestnut decision: a `.chestnut` file at its root, first line `chestnut` or an exemption.
  Decide it before the first line of code in a repo, and say which in the first reply about the project.
- `chestnut`: the repo's programs log through the Chestnut library, and the chestnut skill applies from the
  start, not at the end.
- Exempt only two kinds: an **off-estate** program with no access to the Vector stores
  (`exempt: off-estate: <reason>`), or a **non-system utility** that never needs unattended logging
  (`exempt: utility: <reason>`, e.g. Whetstone). Anything else is Chestnut.
- Every `git commit` in every repo is checked (chestnut-gate hook): no valid decision, or `chestnut` with no
  reference to the library in the repo, blocks the commit. `/commit` runs the sweep first.

---

## Secrets: never put them in the chat

- Never print a password, key or connection string into tool input or output. That means no
  `cat` of appsettings.json, .env, config JSON etc. -- redact when looking:
  `sed -E 's/(Password|Pwd|Secret|Key)=[^;"]*/\1=***/Ig'` or `jq 'walk(if type=="object" then with_entries(if (.key|test("pass|pwd|secret|key";"i")) then .value="***" else . end) else . end)'`.
- When a command needs a credential, have it read the value at runtime (env var, the deployed
  config, KeePass) instead of writing it inline into the command or a scratch file.

---

## Avoid CSV whenever possible

- Exports, reports and data hand-offs are .xlsx (ClosedXML in C#, the house library), or JSON / parquet
  between programs. Don't add a CSV export, import or report unless I ask for CSV by name.
- If a plan, issue or spec calls for CSV, raise it rather than building it.
- Reading a CSV that some other system already produces is fine; just don't create new ones.

---

## Link issues, don't just number them

- Whenever a reply mentions a Gitea issue, write it as a markdown link to the issue, e.g.
  [#126](https://dw.ramsden-international.com/gitea/Ramsden-International/Mallard/issues/126), never a bare `#126`.
- When you've just posted a comment, link that comment too (the `html_url` the post returns).
- This covers every issue mention, including the end-of-run summary of `/issues`. I shouldn't have to go and find them.

---

## Temporary files: use the project's own ./tmp

- Scratch and working files go in a `tmp/` folder inside the current project (`./tmp`), not in the
  session scratchpad under `/tmp/claude-*` or `%TEMP%`.
- If `./tmp` doesn't exist, create it.
- The scratchpad's location is hardcoded and can't be moved, so choosing `./tmp` is a habit to
  keep, not a setting. This overrides Claude Code's default of using the session scratchpad.
- If the project is under version control, `tmp/` should be git-ignored.

---

## Windows: no backslashes in Bash tool commands

- On Windows hosts the Bash tool collapses `\\` to `\` before Git Bash sees the command. Quoting doesn't help:
  quoted heredocs (`<<'EOF'`), `python -c`, `printf` and `sed` all get the damaged text.
- So any code or text containing a backslash (Windows paths, regexes, `\r\n`, escapes, Python or PowerShell
  scripts) is written to a file in `./tmp` with the Write tool and then run from there. Changes to existing files
  go through Edit, never inline sed or a typed-in replace script.
- Don't narrate the collapse when it happens; don't trigger it.

---

## Hard refresh in my browser is Shift+F9

- When a deployed page needs reloading past the browser cache, tell me **Shift+F9**. Neither Ctrl+F5 nor
  Shift+F5 is the no-cache reload in my browser.

---

## Preferred CLI Tools

Our dev hosts have modern CLI tools installed — prefer them in shell commands. (If one is missing on this host, say so; install via cargo-binstall / dotnet tool / apt as appropriate.)

**Search & files**
- `rg` (ripgrep) over `grep` for searching file contents
- `fd` over `find` for locating files
- `ast-grep` (alias `sg`) for structural code search and codemod-style rewrites — when matching syntax, not text (e.g. "find all calls to X with a literal second arg", rename an API across a codebase)
- `difft` (difftastic) when a syntax-aware diff would be clearer than line-based diff (e.g. `GIT_EXTERNAL_DIFF=difft git diff`)

**Rust**
- `cargo nextest run` over `cargo test` — faster, cleaner failure output
- `cargo machete` — find unused dependencies
- `cargo audit` — RustSec advisory scan
- `cargo expand` — see macro-expanded code when debugging macros

**C#** (`~/.dotnet/tools`)
- `csharpier` — deterministic formatter
- `dotnet-outdated` — report stale NuGet package pins

**Python**
- `uv` — the standard Python driver (same as on beast): `uv run` for scripts with inline deps, `uvx` for one-off tools; avoid raw pip/venv

**General**
- `watchexec` — rerun a command on file change (e.g. `watchexec -e rs 'cargo nextest run'`)
- `shellcheck` — lint shell scripts before shipping them
- `hyperfine` — benchmark commands properly instead of eyeballing `time`
- `yq` — jq for YAML (mikefarah v4 syntax)
- `jq`, `parallel`, `tokei`, `gh`, `sqlite3` — also available

**Windows hosts**

Everything above is installed except `parallel` — GNU parallel is a Perl tool with no sane native Windows install; use PowerShell's `ForEach-Object -Parallel` instead.

`monarch` (the deploy tool the commit gate and `deploy.mk` use) is not a local install: it runs from
`\\rivsts05\Software\CSharpDLLs\Monarch\monarch.exe`, a folder on the user PATH. If `monarch` is not
recognised, call it by that full path; never conclude it is not installed.

Installed via winget (search/files, uv, hyperfine, yq, sqlite3, shellcheck), `cargo binstall` (the cargo subcommands, watchexec), and `dotnet tool install -g` (csharpier, dotnet-outdated). C# tools live in `~/.dotnet/tools`, not the Linux path. After a fresh install the new PATH entries only reach *new* shells — a long-running session keeps the stale PATH, so invoke by full path or re-read `[Environment]::GetEnvironmentVariable('PATH','User')` rather than concluding the tool is missing.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.
