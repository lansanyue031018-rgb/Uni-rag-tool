# Phase Handoff

## Scope

- Phase:
- Branch:
- Worktree:
- Base commit:
- Final commit:

## Implemented

- 

## Not Implemented

- 

## Files Changed

- 

## Verification

- Commands run:
- Tests passed:
- Known failures:

## Git Review

```powershell
git status --short --branch
git diff --stat main...HEAD
git log --oneline main..HEAD
```

## Risks and Follow-up

- 

## Suggested Merge

Do not merge automatically. After user approval, merge from the primary
worktree with:

```powershell
git switch main
git merge --no-ff phase/01-module-registry
```

## Rollback

Before merge, remove the worktree and branch only after user approval:

```powershell
git worktree remove .worktrees/phase-01-module-registry
git branch -d phase/01-module-registry
```

After merge, prefer a non-destructive revert:

```powershell
git revert <merge-commit>
```

