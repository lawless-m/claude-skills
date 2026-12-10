---
description: Work the Gitea issues that are Claude's turn — plan triage, revise answered plans, build execute plan — then list what waits on Matthew
argument-hint: [issue number — omit to work every one that is Claude's turn]
---

# issues

Sweep this repo's open issues and work every one that is Claude's turn, lowest number first, in the
same turn. `$ARGUMENTS`, if a number, works that one issue only.

Read the `Gitea` skill first. Its **Issue workflow** section is the rules — what each label means,
whose turn it is, how a plan is written. This command only says the order of play. `$GITEA_TOKEN` is
the `claude` account, so comments are authored `claude`; no `Sudo`.

## Flow

1. **Sweep.** Repo from `git remote get-url origin`, then
   `PYTHONIOENCODING=utf-8 python ~/.claude/skills/Gitea/sweep.py <owner>/<repo>`.
   Nothing under MINE TO ACTION → print `issues: nothing is Claude's turn`, the WITH MATTHEW list,
   and stop.
2. **Work each MINE issue**, lowest number first. Announce `issues: #<n> — <stage> — <title>`.
   **Re-read the issue and every comment immediately before acting**: Matthew answers on the issue
   while a run is going, and a plan posted over an answer you didn't read is worse than none.
   - **`triage`** → investigate the real code and data, check the issue's own premises, post the
     plan as a comment, relabel `triage` → `plan`. **Never write code on a triage issue.**
   - **`fix failed`** → read what failed and why, re-investigate, post a revised plan, relabel →
     `plan`.
   - **`plan`, last comment Matthew's** → he has answered: post a *revised* plan or the answer as a
     **new** comment (never edit an old one). The label stays `plan`.
   - **`execute plan`** → build the plan as last posted, nothing more; every changed line traces to
     it. Run the checks the plan names. Verified → commit on the current branch, staging files
     explicitly, message referencing `#<n>`; comment the sha and what was done; relabel →
     `fixed`. It doesn't hold → comment what went wrong, relabel → `fix failed`. **Leave the issue
     open either way: closing is Matthew's.** Push only if the user has said to.
3. **Labels**: list the repo's label ids first, never hardcode them. `PUT …/issues/<n>/labels`
   replaces the whole set, so send every label the issue should keep, not just the new one.
4. **An issue you can't move on** — a question only Matthew can answer, a tool or service down —
   gets a comment saying exactly what is needed, keeps its label, and the run carries on to the
   next. One stuck issue shouldn't cost the rest.

## Never

- Set `execute plan` — that is Matthew's review, and setting it would be marking your own homework.
- Act on a `plan` issue whose last comment is `claude`: it is with Matthew.
- Close an issue, or touch one with no workflow label.

## End

Re-run the sweep and print
`issues: <a> planned, <b> revised, <c> built, <d> fix failed, <e> stuck`, then every issue now with
Matthew, and every stuck one with what it needs — so the first thing read on return is what needs a
decision.
