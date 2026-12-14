# Live state and recovery

Read this when selecting, creating, updating, or restoring durable task state.

## Select one owner and one location

1. Identify the project root and task. Use an existing README/current-task section if it already provides adequate state.
2. Otherwise use `work/CONTEXT_NOTE.md`, starting from [the template](../assets/CONTEXT_NOTE.template.md). Do not also keep a duplicate current-state section elsewhere.
3. Record the state location in the existing human entry when it is not obvious. This is a pointer, not a second copy of the state.
4. One main executor owns shared state. Workers return evidence and use their assigned paths. Concurrent independent tasks use their existing task directories; a project index may link to them but does not repeat their decisions.

The project entry holds stable purpose/scope and pointers. Live state holds changing decisions and the next action. The review entry holds actual deliverables and verification. Code and artifacts remain authoritative for implementation detail.

## When state is worth saving

Save it proactively when losing it could violate a user correction, repeat costly/rejected work, lose a deferred decision, confuse a task, or misstate verification. Multi-turn debugging and multiple coordinated workflows commonly qualify.

Do not create it for a tiny edit, a one-off answer, a small read-only check, or facts cheap to recover from one authoritative file. Having multiple skills alone is not a reason to create duplicate project records.

## What to retain

- Task identity: project root and scope/task ID; relevant branch or input version only when it prevents ambiguity.
- Current objective and authoritative artifacts.
- User-confirmed constraints and material corrections. Distinguish **currently implemented** from **confirmed but deferred**. Include effective date/version and what prior output must remain unchanged.
- Rejected paths/no-go areas likely to recur after context loss.
- Confirmed verification and material gaps.
- One next action and a real blocker if present.
- Skill names needed for the next action, with purpose; do not copy their instructions.

No chat transcript, hidden reasoning, raw logs/code/payloads, routine tool chronology, resolved transient errors, easily rediscovered repo facts, credentials, or unnecessary personal data. Link evidence instead.

## Update cost

- Update after material decisions/verification changes and before an expensive pause/handoff; normally coalesce to at most once per assistant turn.
- Record a correction before further mutation when it invalidates that mutation's path.
- No state change means no write. Do not update only a timestamp.
- Replace stale state; do not append a diary or archive every note revision.
- Aim for at most 60 lines/4 KB. Remove duplicated/resolved material before growing it; unusually complex work may use up to 8 KB with links.

## Recovery

1. Read the latest user request, the human entry's last relevant period and this task's state. Check root/task identity; a stale note from another task is not fallback authority.
2. Read the relevant state and actual artifacts. Resolve conflicts using latest user instructions, then live artifact/runtime evidence, then the note, then older summaries/memory. Project constraints still apply; the note does not redefine instruction priority.
3. Reopen the current SKILL.md completely for skills needed by the next action. Skills from finished phases remain dormant until relevant again. Read required references for the active step only.
4. Preserve uncertain reconstructions as uncertain. Ask only for missing information that changes the action and cannot be recovered from evidence.
5. Continue from the recorded next action. Do not redo completed work or revive rejected paths. For a returning reader, briefly explain what changed and why before the next action. Do not maintain that summary as a second live state.

If state is missing, recover the smallest useful facts from surviving evidence. Do not invent prior approval or a rejected approach. When the task is accepted/cancelled/superseded, mark that state and keep the final pointer and continuation condition. Broader memory/skill updates require the user's request.
