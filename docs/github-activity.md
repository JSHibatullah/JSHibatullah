# Automatic GitHub activity

The profile uses SVGs generated inside this repository, using GitHub's API and
the built-in `GITHUB_TOKEN`. No personal access token or external stats server is
needed. Only public repository totals, aggregate contribution counts, and dates
are saved; private repository names, code and commit messages are never exported.

The workflow runs at minutes 17 and 47 of every hour, on changes pushed to the
profile's `main` branch, and through **Actions → Update GitHub activity → Run
workflow**. Activity in other repositories is picked up at the next scheduled
refresh; this profile workflow does not receive push events from other repos.
GitHub's scheduling and contribution indexing can introduce additional delays.

Metrics:

- Contributions, commits, pull requests and issues: GitHub's rolling past year.
- Public repository count: public repositories owned by the profile account.
- Stars: stars on those public repositories, including pagination beyond 100.
- Calendar: the contribution calendar returned by GitHub, respecting visibility
  available to the workflow token and the account's public profile settings.

Private pushes and commits that do not qualify for GitHub's contribution graph
are not guaranteed to appear. This is an activity snapshot, not a count of every
`git push`. No unrelated repository workflows or account privacy settings change.

The bot commits only when the data or SVGs change. Its own pushes do not recursively
start new workflow runs. If an API request fails, the last successful files remain.
GitHub may pause scheduled workflows on inactive public repositories after 60 days;
resume the workflow in Actions if that happens.
