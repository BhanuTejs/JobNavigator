# Experience filtering

Explicit requirements use the **minimum** years: 2–8 years belongs in 0–2, not 5+.
The default dashboard keeps all jobs. The Experience dropdown offers 0–2 (high
priority), 3 (consider), 4 (manual review), 5+, adjustable bounds, inclusion of
unknown experience (on by default), and unknown-only review. Cards and details
show the extracted range and priority.

The extractor handles numeric/word years, ranges, HTML, Markdown headings, common experience
qualifiers (including "or more"), and explicit no-experience requirements. Separate
required/preferred clauses on the same line are handled independently. Preferred clauses and
sections do not impose requirements. Alternatives, conflicting numeric clauses,
approximate/unsupported wording, waivers, and missing requirements remain NULL/unknown.
It deliberately favors review over inferring requirements from a title. It is an
English heuristic, not an exhaustive language parser; review the original posting.
Preferred-only jobs are displayed as unknown requirements, not as a mandatory range.

Extraction runs on ORM description assignment, covering JobSpy, every other current
scraper, manual/extension creation, and description enrichment. The shared inline
analyzer also applies it. Loading an existing row does not change it. Future raw
SQL or bulk-mapping description writers must explicitly apply the extractor.

## API

`GET /api/jobs`, `/api/jobs/facets`, company/source/verdict lists,
`/api/jobs/feed-stats`, `/api/jobs/unscored-ids`, and `/api/stats` accept:

- `min_experience`, `max_experience`: inclusive bounds on **experience_min**, integers 0–40.
- `include_unknown_experience=true`: retain NULL alongside selected known years.
- `unknown_experience_only=true`: show NULL only, ignoring the known-year bounds.

Reversed bounds return 422. Lists and details include `experience_min` and
`experience_max`. Facets return `experience_bands` with other active filters
applied and the experience filter lifted. `/api/stats` returns `experience_counts`
and filters its job totals; application totals stay global. Other statistics
endpoints (timeline, LLM costs, score distribution) retain their existing scope.

## Optional automatic scoring gate

Settings → Scoring behavior → Experience scoring gate (`experience_scoring_gate`)
is **false by default**. When enabled, automatic sweeps, extension auto-score,
on-save scoring, and chained tailoring scores skip explicit minimums of 5+ years.
The gate checks the actual description/cached/fetched text before the LLM call,
so it works before backfill and after fetching a missing description. Jobs with
0–4 years or unknown requirements remain eligible. A 4-year job is labelled for
manual review but is not blocked by this gate.

Use the existing manual **Score** action (including explicit bulk scoring) to
override. Skipping never deletes a job, changes its status, or writes a permanent
score sentinel. Disabling the gate makes those unscored jobs eligible again.

## Deployment and backfill (not performed in this workspace)

1. Run the integration/regression tests with the project's complete dependencies
   and an isolated SQLite database. Build the dashboard and inspect the Experience
   menu, narrow card layout, and detail pane in a browser.
2. Back up the deployment database. Deploy the backend and frontend together;
   ensure the existing startup migration in `backend/seed.py` adds the two nullable
   integer columns before ingestion/scoring workers use the updated model. Keep
   the gate disabled initially.
3. In the deployed backend environment, preview the all-account backfill:
   `python -m backend.scripts.backfill_experience --batch-size 500`
4. Review the reported changed/unknown counts, then explicitly apply it:
   `python -m backend.scripts.backfill_experience --batch-size 500 --commit`
5. Repeat the dry run: unchanged data should report zero changes. Review sample
   results, then optionally enable the scoring gate in Settings.

Backfill is bounded and account-scoped, commits once per batch, updates only the
two derived fields when they differ, and compares the original description and
both values before writing. Concurrent changes are counted as conflicts and left
for the next run. It also corrects stale values from the earlier extractor,
including clearing requirements that are now identified as optional/ambiguous.
It is safe to repeat after interruption. Dry run makes no writes. There is no
automatic backfill on startup and no external API/LLM calls.

## Validation in this workspace

- 46 extraction/gate cases passed using the locally available pytest interpreter
  (each extraction case also checks the enabled scoring gate):
  `PYTHONPATH=. /usr/local/py-utils/venvs/pytest/bin/python -m pytest --confcutdir=backend/tests/experience backend/tests/experience/test_extractor.py`
- 4 UI helper cases passed: `offline-codex/node frontend/scripts/check-experience.mjs`.
- All 12 feature Python files parsed successfully; `git diff --check` passed.
- SQLite/API/backfill/scoring integration tests were added in
  `backend/tests/test_experience_integration.py`, but collection is blocked by
  missing `pytest_asyncio`; SQLAlchemy and the rest of the backend runtime are
  also unavailable locally. These tests have **not passed locally**.
  Coverage includes actual mocked JobSpy ingestion (retained and filtered rows),
  ORM description replacement, API bounds/counts, backfill repeat/conflicts,
  automatic sweep progress, and manual scoring override.
- Vite/Vitest/React dependencies are absent locally, so no production frontend
  build or browser rendering check was performed. The JSX checks reported in the
  earlier workspace notes were not repeated in this pass. Syntax checks do not
  replace a production build or browser checks.
- Pytest emitted one configuration warning because `pytest_asyncio` is absent
  (`asyncio_mode` is unknown); the standalone extraction suite is synchronous.

Suggested isolated regression run with full dependencies:

```sh
PYTHON_DOTENV_DISABLED=1 DATABASE_URL=sqlite:///:memory: pytest \
  backend/tests/experience backend/tests/test_experience_integration.py \
  backend/tests/test_sources_jobspy.py backend/tests/test_shared_analysis.py \
  backend/tests/test_cv_scorer_analyze_unscored.py \
  backend/tests/test_save_triggers_tracked_score.py \
  backend/tests/test_tailor_auto_quick_score.py backend/tests/test_jobs_brief.py
```

The workspace work did not access credentials or a live database, run backfill
against deployment data, restart containers, commit, or push. Existing changes
to Dockerfile.runner, Dockerfile.runner-manager, and offline-codex were preserved.

## Files changed for this feature

- `backend/analyzer/experience_extractor.py`: conservative extraction and shared gate predicate.
- `backend/models/db.py`, `backend/scraper/_shared/analysis.py`: automatic extraction on description assignment and shared analysis.
- `backend/api/routes_jobs.py`, `backend/main.py`: experience query parameters, counts/facets/statistics, serialized fields, automatic scoring launch metadata.
- `backend/analyzer/cv_scorer.py`, `backend/api/routes_resumes.py`: gate automatic sweeps and chained scores, preserve manual override.
- `backend/accounts/settings.py`, `backend/seed.py`: account-aware, disabled-by-default gate setting; preserve the existing experience migration.
- `backend/scripts/backfill_experience.py`: dry-run-first idempotent backfill.
- `frontend/src/screens/JobFeed.jsx`, `frontend/src/experience.js`: dropdown, custom bounds, unknown controls, labels, filtered counters.
- `frontend/src/screens/Settings.jsx`: optional scoring gate toggle.
- `backend/tests/experience/test_extractor.py`, `backend/tests/test_experience_integration.py`, `frontend/scripts/check-experience.mjs`: unit and integration coverage.
- `docs/experience-filter.md`: behavior, validation limits, and deployment instructions.
- `.gitignore`: allow the feature deployment document to be tracked.
