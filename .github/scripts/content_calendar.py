"""Read-only publication gate: three local calendar days, at 10:00 Madrid."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

FIRST_DAY = date(2026, 12, 7)
INTERVAL = timedelta(days=3)
ZONE = ZoneInfo('Europe/Madrid')


def decide(receipts, now):
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError('Se necesita una fecha con zona horaria explicita')
    local = now.astimezone(ZONE)
    dates = [date.fromisoformat(item['date']) for item in receipts.get('articles', [])]
    day = max(FIRST_DAY, max(dates) + INTERVAL) if dates else FIRST_DAY
    day = max(day, local.date())
    deadline = datetime.combine(day, time(10), ZONE)
    return {'due': local >= deadline, 'next_due': deadline.isoformat(), 'local_date': local.date().isoformat(), 'timezone': ZONE.key, 'interval_days': 3}


if __name__ == '__main__':
    import argparse
    import json
    from pathlib import Path
    from datetime import timezone
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default='.')
    parser.add_argument('--now', help='Aware ISO datetime for a read-only simulation')
    args = parser.parse_args()
    root = Path(args.root)
    receipts = json.loads((root / '.github/content-published.json').read_text(encoding='utf-8'))
    now = datetime.fromisoformat(args.now) if args.now else datetime.now(timezone.utc)
    print(json.dumps(decide(receipts, now), ensure_ascii=False))
