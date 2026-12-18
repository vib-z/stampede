# The job's board: fit it to the job

Follow this step only when the lead brief says the owner requested `--dashboard`. A board on disk alone is no request to add panels. If `<job>/dashboard.toml` is missing, skip this step and continue the job.

## The step

1. After the plan and any required approval, add the panels the job needs before the first `stampede start`. If the base board covers the job, leave it as it is. Add a report panel once the report exists.
2. Check `command -v faceplate`. If Faceplate is missing, leave the base board and continue. The owner can read the job with `stampede dashboard <job>` as text. Never stop a job for its board.
3. **Add** the source and panels from the table below at the end of `<job>/dashboard.toml`, after the base panels. Fill the `<placeholders>`. Keep existing panels and use a distinct id for each source, including `job`.
4. **Check:** run each new source's command once, save its output in `<job>/scratch/`, then `faceplate dash check <job>/dashboard.toml --seed <id>=<file>`. The spec loads and every panel of that source says `ok`; the base panels say `no cached result` until the owner's first y. A `!!` or an error: fix it, or drop the snippet. Never open the board interactively and never answer its y/N.
5. **Tell the owner** once, in the plan or the first update: `stampede dashboard <job>` opens it, and Faceplate asks y/N once for the job's commands, a new one asking again.
6. Another need later (a report is written, a deploy appears): add its snippet the same way and check again.

## Which recipe

| the job is about | add | what it shows |
|---|---|---|
| a pull request | Pull request | its state and each check |
| CI on a branch | CI on a branch | the latest run and the last 20 |
| a deploy or a live site | Live site | the HTTP status and the response time |
| a launch's numbers | Launch numbers | a repo's stars, forks and open issues |
| a research job | Report | an agent's report, read live |

Other needs: copy from Faceplate's `recipes/` (`ship`, `prs`, `repo`, `launch`, `status-page`) and its `docs/GALLERY.md`; the panel kinds are in its `plugins/faceplate/skills/faceplate` skill. `gh run list` is refused (`run` reads as a write): read runs with `gh api`, as below. A source only reads: `exec` has 20 seconds, no shell and no input.

## Pull request

`--jq` makes one row per check: a check run gives `name` and `conclusion` (empty while it runs), a commit status gives `context` and `state`.

```toml
[[source]]
id = "pr"
exec = ["gh", "pr", "view", "<number>", "--repo", "<owner>/<repo>", "--json", "state,isDraft,reviewDecision,statusCheckRollup", "--jq", "{state, isDraft, reviewDecision, checks: [.statusCheckRollup[] | {name: (.name // .context), status: (if (.conclusion // \"\") != \"\" then .conclusion else (.state // .status) end), last: (.completedAt // .startedAt)}]}"]
refresh_every = "1m"

[[panel]]
title = "Pull request"
source = "pr"
kind = "status"
value = "state"
size = "small"

[[panel]]
title = "Checks"
source = "pr"
kind = "checks"
items = "checks"
```

## CI on a branch

```toml
[[source]]
id = "branch"
exec = ["gh", "api", "repos/<owner>/<repo>/actions/runs?branch=<branch>&per_page=20", "--jq", "{workflow_runs: [.workflow_runs[] | {id, name, status, conclusion, event, created_at}]}"]
refresh_every = "1m"

[[panel]]
title = "Latest CI run on <branch>"
source = "branch"
kind = "status"
value = "workflow_runs[0].conclusion ?? workflow_runs[0].status"
size = "small"

[[panel]]
title = "Last 20 runs"
source = "branch"
kind = "table"
size = "large"
columns = [
  { path = "workflow_runs[].name", title = "Workflow" },
  { path = "workflow_runs[].conclusion ?? workflow_runs[].status", title = "Result" },
  { path = "workflow_runs[].created_at | time", title = "Started" },
  { path = "workflow_runs[].id", title = "Run" },
]
```

## Live site

For a deploy: the site answering is the proof.

```toml
[[source]]
id = "site"
exec = ["curl", "-s", "-o", "/dev/null", "-w", "{\"status\": %{http_code}, \"seconds\": %{time_total}}", "<https://your.site>"]
refresh_every = "1m"

[[panel]]
title = "Site status"
source = "site"
kind = "status"
value = "status"
size = "small"

[[panel]]
title = "Response seconds"
source = "site"
kind = "kpi"
value = "seconds"
```

## Launch numbers

```toml
[[source]]
id = "repo"
exec = ["gh", "api", "repos/<owner>/<repo>", "--jq", "{stargazers_count, forks_count, open_issues_count}"]
refresh_every = "5m"

[[panel]]
title = "Stars"
source = "repo"
kind = "kpi"
value = "stargazers_count"
format = "int"

[[panel]]
title = "Forks"
source = "repo"
kind = "kpi"
value = "forks_count"
format = "int"

[[panel]]
title = "Open issues"
source = "repo"
kind = "kpi"
value = "open_issues_count"
format = "int"
```

## Report

A source file must be JSON, so `jq` wraps the Markdown report. Add it once the report exists, one source and panel for each report worth watching.

```toml
[[source]]
id = "report"
exec = ["jq", "-Rs", "{text: .}", "<job>/reports/<agent>.md"]
refresh_every = "10s"

[[panel]]
title = "<agent>'s report"
source = "report"
kind = "text"
value = "text"
size = "full"
```

## Check before you go on

Without the owner's y/N, `faceplate dash check <job>/dashboard.toml` only proves the spec loads: a source says `not confirmed`. To prove a source's paths, save one real result and seed it: `faceplate dash check <job>/dashboard.toml --seed pr=pr.json`. `faceplate --print --width 100 dash <job>/dashboard.toml` draws the board once as text.
