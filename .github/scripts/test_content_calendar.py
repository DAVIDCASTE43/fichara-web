from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import content_calendar


class CalendarTests(unittest.TestCase):
    def test_workflow_uses_madrid_and_calendar_for_every_publication(self):
        workflow = (Path(__file__).resolve().parents[1] / 'workflows/content-editorial.yml').read_text(encoding='utf-8')
        self.assertIn("cron: '0 10 * * *'", workflow)
        self.assertIn('timezone: Europe/Madrid', workflow)
        self.assertNotIn('17 9 * * 2,5', workflow)
        self.assertIn("env.PUBLICAR == 'true' && steps.calendario.outputs.due == 'true'", workflow)
        self.assertIn('DUE: ${{ steps.calendario.outputs.due }}', workflow)
        self.assertIn('if [ "$PUBLICAR" = "true" ] && [ "$DUE" = "true" ]; then', workflow)
        self.assertIn('--date "$LOCAL_DATE"', workflow)

    def test_calendar_boundaries_dst_and_actual_publication_reset(self):
        cases = [
            ('2026-12-29', '2027-01-01T09:00:00Z', '2027-01-01T10:00:00+01:00'),
            ('2027-01-30', '2027-02-02T09:00:00Z', '2027-02-02T10:00:00+01:00'),
            ('2027-03-26', '2027-03-29T08:00:00Z', '2027-03-29T10:00:00+02:00'),
            ('2027-10-29', '2027-11-01T09:00:00Z', '2027-11-01T10:00:00+01:00'),
        ]
        for last, now, deadline in cases:
            with self.subTest(last=last):
                result = content_calendar.decide({'articles': [{'date': last}]}, datetime.fromisoformat(now))
                self.assertTrue(result['due'])
                self.assertEqual(result['next_due'], deadline)
        reset = content_calendar.decide({'articles': [{'date': '2026-12-08'}]}, datetime.fromisoformat('2026-12-08T19:00:00+01:00'))
        self.assertFalse(reset['due'])
        self.assertEqual(reset['next_due'], '2026-12-11T10:00:00+01:00')

    def test_does_not_repeat_on_the_two_intervening_days(self):
        for day in (8, 9):
            result = content_calendar.decide({'articles': [{'date': '2026-12-07'}]}, datetime(2026, 12, day, 19, tzinfo=content_calendar.ZONE))
            self.assertFalse(result['due'])
            self.assertEqual(result['next_due'], '2026-12-10T10:00:00+01:00')

    def test_timezone_is_explicit_not_the_host_default(self):
        with self.assertRaises(ValueError):
            content_calendar.decide({'articles': []}, datetime(2026, 12, 7, 10))

    def test_cli_reports_decision_without_writing_any_repository_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            history = root / '.github/content-published.json'
            history.parent.mkdir()
            history.write_text(json.dumps({'articles': [{'date': '2026-12-04'}]}), encoding='utf-8')
            before = history.read_bytes()
            result = subprocess.run([sys.executable, '-B', str(Path(content_calendar.__file__)), '--root', folder, '--now', '2026-12-07T09:00:00Z'], capture_output=True, text=True, check=True)
            self.assertTrue(result.stdout.strip(), 'CLI must emit the calendar decision')
            self.assertTrue(json.loads(result.stdout)['due'])
            self.assertEqual(history.read_bytes(), before)
            self.assertEqual(len(list(root.rglob('*'))), 2)

    def test_overdue_run_must_still_wait_until_ten_local(self):
        receipts = {'articles': [{'date': '2026-12-04'}]}
        before = content_calendar.decide(receipts, datetime.fromisoformat('2026-12-08T08:59:00Z'))
        after = content_calendar.decide(receipts, datetime.fromisoformat('2026-12-08T09:00:00Z'))
        self.assertFalse(before['due'])
        self.assertEqual(before['next_due'], '2026-12-08T10:00:00+01:00')
        self.assertTrue(after['due'])

    def test_next_publication_is_three_calendar_days_after_latest(self):
        receipts = {'articles': [{'date': '2026-12-03'}, {'date': '2026-12-04'}]}
        result = content_calendar.decide(receipts, datetime.fromisoformat('2026-12-04T19:00:00+01:00'))
        self.assertFalse(result['due'])
        self.assertEqual(result['next_due'], '2026-12-07T10:00:00+01:00')


if __name__ == '__main__':
    unittest.main()
