"""Recompute derived experience fields; dry-run by default, --commit to write.

Scans in bounded batches, per account. Only changed fields are written. An
optimistic predicate prevents overwriting concurrent description/experience edits.
Safe to repeat or resume after interruption. Never changes descriptions or scores.
"""
import argparse
import json
from collections import Counter

from backend.analyzer.experience_extractor import classify_experience


def backfill(db, commit=False, batch_size=500):
    from backend.models.db import Job
    if batch_size < 1:
        raise ValueError('batch_size must be positive')
    tally = Counter(scanned=0, changed=0, written=0, conflicts=0, unknown=0)
    cursor = None
    while True:
        query = db.query(Job.id, Job.description, Job.experience_min, Job.experience_max, Job.experience_type).order_by(Job.id)
        if cursor is not None:
            query = query.filter(Job.id > cursor)
        rows = query.limit(batch_size).all()
        if not rows:
            break
        for row in rows:
            tally['scanned'] += 1
            low, high, kind = classify_experience(row.description)
            tally['unknown'] += low is None
            if (low, high, kind) == (row.experience_min, row.experience_max, row.experience_type):
                continue
            tally['changed'] += 1
            if commit:
                updated = db.query(Job).filter(
                    Job.id == row.id, Job.description == row.description,
                    Job.experience_min == row.experience_min,
                    Job.experience_max == row.experience_max,
                    Job.experience_type == row.experience_type,
                ).update({Job.experience_min: low, Job.experience_max: high, Job.experience_type: kind}, synchronize_session=False)
                tally['written'] += updated
                tally['conflicts'] += not updated
        cursor = rows[-1].id
        if commit:
            db.commit()
    return dict(tally)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--commit', action='store_true')
    parser.add_argument('--batch-size', type=int, default=500)
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error('--batch-size must be positive')
    from backend.models.db import SessionLocal
    from backend.accounts.background import acting_as, all_account_ids
    total = Counter()
    for account in all_account_ids():
        with acting_as(account), SessionLocal() as db:
            total.update(backfill(db, args.commit, args.batch_size))
    print(json.dumps({'mode': 'commit' if args.commit else 'dry-run', **total}, sort_keys=True))


if __name__ == '__main__':
    main()
