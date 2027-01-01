import contextlib
from datetime import timedelta
import io
import json
from pathlib import Path
import tempfile
import unittest

import test_ipv4_feeds as fixtures
from test_ipv4_feeds import NOW, ROOT
from audit_sources import validate
from feed_policy import load_feeds
from rebuild_snapshot import rebuild
from update_ipv4_feeds import update

FEED = dict(fixtures.ParserExtensionTests.THREATFOX_API, min_confidence=0,
            retention={'days': 23, 'min_confidence': 75})
OTHER = {'name': 'other', 'url': 'https://example.com/other', 'max_unchanged_hours': None}
api = fixtures.ParserExtensionTests.api


class RetentionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / 'allowlist.json').write_text('[]')
        self.configure(FEED, OTHER)

    def configure(self, *feeds):
        (self.root / 'sources.json').write_text(json.dumps(feeds))

    def run_day(self, day, *hosts, body=None):
        bodies = {FEED['url']: body or api(*((f'{ip}:443', 'ip:port', level) for ip, level in hosts)),
                  OTHER['url']: '9.9.8.8\n'}
        now = NOW + timedelta(days=day)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            update(self.root, now=now, fetch=bodies.__getitem__)
            validate(self.root, now=now)
        self.output = output.getvalue()
        return set((self.root / 'generated/one.ipv4').read_text().split())

    def record(self):
        return json.loads((self.root / 'generated/status.json').read_text())['sources']['one']

    def test_only_confident_hosts_are_kept_and_expire(self):
        self.assertEqual(self.run_day(0, ('8.8.8.8', 75), ('8.8.4.4', 74)), {'8.8.8.8', '8.8.4.4'})
        self.assertEqual(self.run_day(1, ('8.8.1.1', 50)), {'8.8.8.8', '8.8.1.1'})
        self.assertEqual(self.record()['retention']['retained'], 1)
        self.assertIn('8.8.8.8', (self.root / 'generated/combined.ipv4').read_text())
        self.assertEqual(self.run_day(23, ('8.8.1.2', 50)), {'8.8.8.8', '8.8.1.2'})
        self.assertEqual(self.run_day(24, ('8.8.1.3', 50)), {'8.8.1.3'})

    def test_new_report_renews_and_lower_confidence_ends_retention(self):
        self.run_day(0, ('8.8.8.8', 100), ('8.8.4.4', 100))
        self.run_day(5, ('8.8.8.8', 100), ('8.8.4.4', 10))
        self.assertEqual(self.run_day(26, ('8.8.1.1', 0)), {'8.8.8.8', '8.8.1.1'})

    def test_failed_fetch_keeps_history_for_recovery(self):
        self.run_day(0, ('8.8.8.8', 100))
        self.assertEqual(self.run_day(1, body=api(status='error')), {'8.8.8.8'})
        self.assertEqual(self.record()['status'], 'stale')
        self.run_day(6, body=api(status='error'))
        self.assertEqual(self.record()['status'], 'disabled')
        self.assertEqual(self.run_day(7, ('8.8.1.1', 0)), {'8.8.8.8', '8.8.1.1'})

    def test_port_errors_count_once_and_do_not_enter_history(self):
        self.configure(dict(FEED, max_invalid_rows=1), OTHER)
        good = ('8.8.8.8:443', 'ip:port', 90)
        bad = ('8.8.4.4:0', 'ip:port', 100)
        self.assertEqual(self.run_day(0, body=api(good, bad)), {'8.8.8.8'})
        self.assertEqual(self.record()['excluded_invalid'], 1)
        self.assertEqual(self.record()['retention']['entries'], 1)
        self.assertEqual(self.output.count("Invalid ThreatFox port: '0'"), 1)
        self.assertEqual(self.run_day(1, body=api(good, bad, bad)), {'8.8.8.8'})
        self.assertEqual(self.record()['status'], 'stale')
        self.run_day(4, body=api(good, bad, bad))
        self.assertEqual(self.record()['status'], 'disabled')
        self.assertEqual(self.run_day(5, ('8.8.1.1', 0)), {'8.8.8.8', '8.8.1.1'})
        self.assertEqual(self.record()['status'], 'ok')
        self.assertEqual(self.record()['excluded_invalid'], 0)

    def test_frozen_upstream_is_detected_although_retained_hosts_expire(self):
        self.run_day(0, ('8.8.8.8', 100))
        for day in (3, 6):
            self.run_day(day, ('8.8.1.1', 0))
        self.run_day(9, ('8.8.1.1', 0))
        self.assertEqual(self.record()['status'], 'ok')
        self.run_day(11, ('8.8.1.1', 0))
        self.assertIn('Content unchanged', self.record()['error'])

    def test_damaged_history_fails_audit_but_not_the_next_update(self):
        self.run_day(0, ('8.8.8.8', 100))
        path = self.root / 'generated/one.history'
        for damage in ('8.8.8.8 2027-01-01\n', 'garbage', None):
            path.unlink() if damage is None else path.write_text(damage)
            with self.subTest(damage=damage), self.assertRaises((ValueError, OSError)):
                validate(self.root)
        self.assertEqual(self.run_day(1, ('8.8.1.1', 100)), {'8.8.1.1'})
        self.assertIn('history discarded', self.output)

    def test_enabling_disabling_and_removing(self):
        self.configure({k: v for k, v in FEED.items() if k != 'retention'}, OTHER)
        self.run_day(0, ('8.8.8.8', 100))
        self.configure(FEED, OTHER)
        validate(self.root)  # PR check: configured, but the snapshot predates it
        self.run_day(1, ('8.8.8.8', 100))
        path = self.root / 'generated/one.history'
        self.assertTrue(path.exists())
        self.configure({k: v for k, v in FEED.items() if k != 'retention'}, OTHER)
        self.assertEqual(self.run_day(2, ('8.8.1.1', 100)), {'8.8.1.1'})
        self.assertFalse(path.exists())
        self.configure(FEED, OTHER)
        self.run_day(3, ('8.8.8.8', 100))
        self.configure(OTHER)
        rebuild(self.root)
        self.assertFalse(path.exists())

    def test_configuration_is_validated(self):
        for policy in ({'days': 23}, {'days': 0, 'min_confidence': 75}, {'days': 91, 'min_confidence': 75},
                       {'days': True, 'min_confidence': 75}, {'days': 23, 'min_confidence': 101}, 23):
            self.configure(dict(FEED, retention=policy))
            with self.subTest(policy=policy), self.assertRaisesRegex(ValueError, 'retention'):
                load_feeds(self.root)
        self.configure(dict(OTHER, retention=FEED['retention']))
        with self.assertRaisesRegex(ValueError, 'retention'):
            load_feeds(self.root)

    def test_repository_configuration(self):
        feeds = {f['name']: f for f in load_feeds(ROOT)}
        self.assertEqual(feeds['threatfox-ipport']['retention'], {'days': 23, 'min_confidence': 75})
        self.assertNotIn('max_unchanged_hours', feeds['firehol-blocklist-net-ua'])


if __name__ == '__main__':
    unittest.main()
