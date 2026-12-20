"""Isolated SQLite/API coverage; no production database or network required."""
from unittest.mock import AsyncMock
import pytest
from backend.tests.r4_support import client, make_job  # noqa: F401
from backend.models.db import Job, Setting
from backend.scripts.backfill_experience import backfill


def test_jobspy_ingests_experience_for_kept_and_filtered_rows(test_db, monkeypatch):
    import pandas as pd
    from backend.models.db import Search
    from backend.scraper.sources import jobspy

    search = Search(name='Experience fixture', search_term='Engineer', sources=['indeed'],
                    title_exclude_keywords=['Director'])
    test_db.add(search)
    test_db.commit()
    rows = pd.DataFrame([
        {'site': 'indeed', 'company': 'Fixture', 'title': title,
         'job_url': f'https://example.invalid/jobs/{index}', 'description': description}
        for index, (title, description) in enumerate([
            ('Engineer', '2–8 years experience required'),
            ('Analyst', '5 years experience preferred'),
            ('Director', '6 years experience required'),
        ])
    ])
    import jobspy as jobspy_package
    monkeypatch.setattr(jobspy_package, 'scrape_jobs', lambda **kw: rows)
    monkeypatch.setattr(jobspy, '_apply_h1b_inline', lambda *a, **kw: None)
    monkeypatch.setattr(jobspy, '_employer_link', lambda *a: None)
    monkeypatch.setattr(jobspy, '_fill_linkedin_descriptions', lambda *a: 0)
    result = jobspy._run_sync(search)
    assert result['error'] is None
    jobs = {job.title: job for job in test_db.query(Job).all()}
    assert set(jobs) == {'Engineer', 'Analyst', 'Director'}
    assert (jobs['Engineer'].experience_min, jobs['Engineer'].experience_max) == (2, 8)
    assert jobs['Analyst'].experience_min == 5
    assert jobs['Analyst'].experience_type == 'preferred'
    assert jobs['Director'].experience_min == 6
    assert jobs['Director'].status == 'ignored'


def test_ingest_and_description_updates(test_db):
    # JobSpy and the other ingesters construct the shared ORM model.
    job = make_job(test_db, source='indeed', description='2-5 years experience required')
    assert (job.experience_min, job.experience_max) == (2, 5)
    job.description = '5 years experience preferred'
    test_db.commit()
    assert (job.experience_min, job.experience_max) == (5, None)
    assert job.experience_type == 'preferred'
    job.description = '3 years experience required'
    test_db.commit()
    test_db.refresh(job)
    assert job.experience_min == 3


def test_filters_counts_and_stats(client, test_db):
    for description in ['2-8 years experience', '3 years experience', '4 years experience', '5 years experience', 'Preferred: 9 years experience', 'Skills in SQL and reporting']:
        make_job(test_db, company='Experience Co', description=description, status='new')
    params = {'max_experience': 2}
    result = client.get('/api/jobs', params=params).json()
    assert result['total'] == 2
    assert {j['experience_min'] for j in result['jobs']} == {2, None}
    params['include_unknown_experience'] = 'false'
    assert client.get('/api/jobs', params=params).json()['total'] == 1
    assert client.get('/api/jobs/companies/list', params={**params, 'counts': 'true'}).json()[0]['count'] == 1
    facets = client.get('/api/jobs/facets', params=params).json()
    assert sum(x['count'] for x in facets['statuses']) == 1
    assert sum(x['count'] for x in facets['experience_bands']) == 6
    assert client.get('/api/jobs/feed-stats', params=params).json()['unscored'] == 1
    assert len(client.get('/api/jobs/unscored-ids', params=params).json()['ids']) == 1
    assert client.get('/api/stats', params=params).json()['total_jobs'] == 1
    assert client.get('/api/jobs', params={'unknown_experience_only': 'true'}).json()['total'] == 1
    for invalid in [{'min_experience': -1}, {'max_experience': 41}, {'min_experience': 4, 'max_experience': 2}]:
        assert client.get('/api/jobs', params=invalid).status_code == 422
    job = result['jobs'][0]
    detail = client.get('/api/jobs/' + job['id']).json()
    assert detail['experience_min'] == job['experience_min']


def test_backfill_dry_run_repeat_and_correct_stale(test_db):
    job = make_job(test_db, description='2-5 years experience')
    optional = make_job(test_db, description='8 years experience preferred')
    job.experience_min = None
    job.experience_max = None
    optional.experience_min = 8
    optional.experience_type = None
    test_db.commit()
    assert backfill(test_db, batch_size=1)['changed'] == 2
    test_db.expire_all()
    assert job.experience_min is None
    assert optional.experience_min == 8
    assert backfill(test_db, commit=True, batch_size=1)['written'] == 2
    test_db.expire_all()
    assert (job.experience_min, job.experience_max) == (2, 5)
    assert optional.experience_min == 8
    assert optional.experience_type == 'preferred'
    assert backfill(test_db, commit=True)['written'] == 0
    assert test_db.query(Job).count() == 2


@pytest.mark.parametrize('endpoint', [
    '/api/jobs', '/api/jobs/facets', '/api/jobs/companies/list',
    '/api/jobs/sources/list', '/api/jobs/feed-stats', '/api/jobs/unscored-ids', '/api/stats',
])
def test_reversed_experience_bounds_rejected_everywhere(client, endpoint):
    response = client.get(endpoint, params={'min_experience': 5, 'max_experience': 2})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_gate_manual_override_and_fetched_text(test_db, monkeypatch):
    from backend.analyzer import cv_scorer as scorer
    job = make_job(test_db, description='5 years experience. ' * 20)
    test_db.add(Setting(key='experience_scoring_gate', value='true'))
    test_db.commit()
    monkeypatch.setattr(scorer, '_get_default_resume', lambda db: {'Resume': 'candidate'})
    monkeypatch.setattr(scorer, '_find_company_for_job', lambda *a: None)
    score = AsyncMock(return_value=None)
    monkeypatch.setattr(scorer, 'score_job_sync', score)
    assert 'skipped' in await scorer.score_single_job(job.id, automatic=True)
    score.assert_not_awaited()
    await scorer.score_single_job(job.id)
    assert score.await_count == 1
    score.reset_mock()
    job.description = None
    test_db.commit()
    monkeypatch.setattr(scorer, '_fetch_job_text', AsyncMock(return_value='6 years experience'))
    assert 'skipped' in await scorer.score_single_job(job.id, automatic=True)
    score.assert_not_awaited()
    test_db.refresh(job)
    assert not job.cv_scores


@pytest.mark.asyncio
async def test_sweep_does_not_starve_eligible_jobs_or_write_skip_sentinels(test_db, monkeypatch):
    from backend.analyzer import cv_scorer as scorer
    for _ in range(21):  # more than one sweep batch
        make_job(test_db, saved=True, description='5 years experience required. ' + 'Detail. ' * 10)
    make_job(test_db, saved=True, description='2-8 years experience required. ' + 'Detail. ' * 10)
    make_job(test_db, saved=True, description='Experience unknown. ' + 'Detail. ' * 10)
    monkeypatch.setattr(scorer, '_get_default_resume', lambda db: {'Resume': 'candidate'})
    monkeypatch.setattr(scorer, '_find_company_for_job', lambda *a: None)
    enabled = True
    monkeypatch.setattr(scorer, 'get_setting', lambda db, key, default=None:
                        ('true' if enabled else 'false') if key == 'experience_scoring_gate' else default)
    score = AsyncMock(return_value=None)
    monkeypatch.setattr(scorer, 'score_job_sync', score)
    await scorer.analyze_unscored_jobs('saved')
    assert score.await_count == 2
    assert not scorer.claimed_jobs()
    test_db.expire_all()
    assert all(not job.cv_scores for job in test_db.query(Job))
    enabled = False
    score.reset_mock()
    await scorer.analyze_unscored_jobs('saved')
    assert score.await_count == 23


def test_backfill_does_not_overwrite_description_changed_since_read(test_db, monkeypatch):
    from backend.scripts import backfill_experience as script
    job = make_job(test_db, description='5 years experience')
    job.experience_min = None
    test_db.commit()
    original = script.classify_experience
    def changed_after_read(description):
        test_db.query(Job).filter(Job.id == job.id).update(
            {Job.description: '2 years experience'}, synchronize_session=False)
        return original(description)
    monkeypatch.setattr(script, 'classify_experience', changed_after_read)
    report = backfill(test_db, commit=True)
    assert report['conflicts'] == 1
    assert report['written'] == 0
    test_db.refresh(job)
    assert job.description == '2 years experience'
    assert job.experience_min is None


def test_experience_priority_filters(client, test_db):
    cases = [
        ("2 years experience required", "high"),
        ("3 years experience required", "high"),
        ("4 years experience required", "manual"),
        ("8 years experience preferred", "manual"),
        ("2-3 years experience or equivalent experience", "high"),
        ("Skills in SQL and reporting", "manual"),
        ("5 years experience required", "low"),
        ("8 years experience required", "low"),
    ]

    expected = {"high": set(), "manual": set(), "low": set()}

    for description, priority in cases:
        job = make_job(test_db, description=description, status="new")
        expected[priority].add(str(job.id))

    unknown_ids = {
        str(j.id) for j in test_db.query(Job).all()
        if j.experience_min is None
    }

    for priority, original_ids in expected.items():
        ids = original_ids | unknown_ids
        params = {"experience_priority": priority}

        response = client.get("/api/jobs", params=params)
        assert response.status_code == 200
        result = response.json()

        assert result["total"] == len(ids)
        assert {str(j["id"]) for j in result["jobs"]} == ids

        stats = client.get("/api/stats", params=params)
        assert stats.status_code == 200
        assert stats.json()["total_jobs"] == len(ids)

    response = client.get("/api/jobs/facets")
    assert response.status_code == 200
    counts = {
        x["name"]: x["count"]
        for x in response.json()["experience_priorities"]
    }
    assert counts == {"high": 4, "manual": 3, "low": 3}

    for priority, original_ids in expected.items():
        ids = original_ids - unknown_ids
        params = {
            "experience_priority": priority,
            "include_unknown_experience": "false",
        }
        result = client.get("/api/jobs", params=params)
        assert result.status_code == 200
        assert result.json()["total"] == len(ids)
        assert {str(j["id"]) for j in result.json()["jobs"]} == ids

        stats = client.get("/api/stats", params=params)
        assert stats.status_code == 200
        assert stats.json()["total_jobs"] == len(ids)

    response = client.get("/api/jobs/facets", params={
        "include_unknown_experience": "false"
    })
    assert response.status_code == 200
    counts = {
        x["name"]: x["count"]
        for x in response.json()["experience_priorities"]
    }
    assert counts == {"high": 3, "manual": 2, "low": 2}

    assert client.get(
        "/api/jobs",
        params={"experience_priority": "invalid"}
    ).status_code == 422
