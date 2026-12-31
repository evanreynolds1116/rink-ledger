# ADR 0020: The nightly run commits the dashboard's data

- **Date:** 2026-12-30
- **Status:** Proposed. The project owner approved saving the files straight to `main`; the
  rest is up for review in the pull request.

## Context

The dashboard reads six small files committed in `dashboard/data` (ADR 0018). Until now they
changed only when someone ran the export by hand, so the public site fell behind. The app
is hosted from `main` and redeploys when `main` changes.

## Options

| Option | For | Against |
| --- | --- | --- |
| **Commit the files to `main` each night** | Nothing new to host; every version is kept; code and data stay together | The run needs write access; the repository grows |
| Open a pull request each night | Reviewed | Someone has to merge it every day |
| Have the app read MotherDuck | Always current, no commits | The public app would need a token and use free compute; it would go around the metrics |

## Decision

After the warehouse is pushed, the nightly run exports the files from the database it just
tested, and opens every dashboard page on them. If anything changed, a second job commits
the files to `main`.

1. **Only the second job can write to the repository.** It installs no packages, holds no
   MotherDuck token, and adds nothing but `dashboard/data`.
2. **It pushes only on top of the commit the run tested.** If `main` moved during the run,
   the new code has not been tried with this data, so the push is refused and the next
   night publishes. It never forces.
3. **It runs only from `main`.** Started from another branch, the push would carry that
   branch's code.
4. **Only real changes count.** Sums differ in the last decimals from run to run, so the
   export ignores differences up to 0.000000001. Without that, there would be a commit
   every night of the summer.
5. **The dashboard cannot go back in time.** The export stops if its database ends earlier
   than the saved files.

## Result

Rehearsed on a laptop on 2026-12-30, with a throwaway copy of the repository in place of
GitHub:

| Case | Result |
| --- | --- |
| Same games as the saved files | no file changes, so no commit |
| One more day of games | all six files change, and all dashboard tests pass on them |
| A database a day behind the saved files | refused, all six files kept |
| Normal push | one commit, touching only `dashboard/data` |
| `main` moved during the run | push refused, `main` untouched |

The two jobs passing files to each other, the push with GitHub's token and the redeploy are
not covered by this. The first run after the merge will be the first test of them.

## Consequences

- These commits have no CI run of their own, because GitHub does not start workflows for
  pushes made with a workflow's own token. The nightly run has already tested the data.
- Requiring pull requests on `main` would block the push, unless the workflow is exempt.
- The files are about 270 KB in all and barely compress further, so history grows by up to
  50 MB a season. If that becomes a problem, past seasons could move to files of their own.
- A new kind of value, such as a team without a badge, fails the page tests. The site then
  keeps the previous night's data and GitHub sends an email.
- To export by hand, for example after adding a column, the local database has to be as new
  as the site. Run `rink pull` and build first.
