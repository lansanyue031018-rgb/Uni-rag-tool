# Repository Bootstrap and Worktree Workflow

## Repository Role

`E:\Codexprogram\workspace4-unirag` is the primary Git worktree. Keep it on
`main` and use it for baseline maintenance, review, and user-approved merges.

The original `hermes-vecmem` source is imported under `vecmem/`. The import
baseline is upstream commit:

```txt
06bcda542af3e0d6f9abd9e5b0f4e85ae6f6a424
```

Phase implementation must happen in an isolated worktree. Phase 1 has not been
implemented in the baseline.

## Required Reading

Before editing:

1. `AGENTS.md`
2. `agent.md`
3. `specs/15-phase-plan.md`
4. The specs relevant to the active phase

For Phase 1, also read:

- `specs/01-architecture-spec.md`
- `specs/08-console-api-spec.md`
- `specs/13-module-registry-webui-spec.md`

## Create the Phase 1 Worktree

Run these commands from the primary worktree after confirming it is clean:

```powershell
git status --short --branch
git worktree add .worktrees/phase-01-module-registry `
  -b phase/01-module-registry main
```

The project-local `.worktrees/` directory is ignored by Git. Do not create the
phase branch in the primary worktree.

## Phase 1 Boundary

Implement only the module registry and configuration-system scope defined by
`specs/15-phase-plan.md`:

- `ModuleInfo`
- `ModuleRegistry`
- placeholder registrations for embedding, vector store, retrieval,
  evaluation, and visualization
- an API/WebUI-observable module listing
- friendly `coming_soon` behavior

Do not begin Phase 2 schema or migration work in the Phase 1 branch.

## Baseline Verification

Before Phase 1 edits, record:

```powershell
git status --short --branch
git log --oneline -5
git diff main...HEAD
python -m compileall vecmem/plugins
```

If project tests are added or discovered, run them before editing and record
any pre-existing failures in the handoff.

## Review and Merge

The phase implementer must not merge into `main`. When Phase 1 is complete:

```powershell
git status --short --branch
git diff --stat main...HEAD
git log --oneline main..HEAD
```

Complete `templates/phase-handoff.md` and return control to the user. The user
will choose whether to merge, request revisions, or discard the branch.

