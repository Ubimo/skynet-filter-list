"""Regression tests for feed transport, host-only IOCs, coverage and CDN reporting."""
from datetime import timedelta
import http.client
import io
import ipaddress
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from feed_analysis import combine, verified_combination
from feed_cdn import CLOUDFLARE_URL
from feed_policy import HTTPSRedirect, NoRedirect, download, parse
from rebuild_snapshot import rebuild
from update_ipv4_feeds import meta_fetcher, refresh_one
import test_ipv4_feeds as fixtures
from test_ipv4_feeds import FEED, NOW


def response(payload, headers='', status=200):
    # Exercise HTTPResponse.read(amt), including the short-read behavior of real responses.
    class Socket:
        def makefile(self, mode):
            return io.BytesIO(f'HTTP/1.1 {status} Test\r\n{headers}\r\n'.encode() + payload)

    reply = http.client.HTTPResponse(Socket())
    reply.begin()
    reply.url = FEED['url']
    return reply


class TransportTests(unittest.TestCase):
    def test_persistent_short_read_preserves_previous_good_data(self):
        setup = fixtures.UpdateTests()
        setup.setUp()
        self.addCleanup(setup.doCleanups)
        setup.run_update()
        old = setup.state()['one']
        with patch('feed_policy.urllib.request.build_opener') as opener, patch('feed_policy.time.sleep'):
            opened = opener.return_value.open
            opened.side_effect = [response(b'8.8.4.1\n', 'Content-Length: 32\r\n') for _ in range(4)]
            _, record, body, nets = refresh_one(setup.root, FEED, old, NOW + timedelta(hours=1), download)
            self.assertEqual(opened.call_count, 4)
        self.assertEqual(record['status'], 'stale')
        self.assertEqual(record['last_success'], old['last_success'])
        self.assertIsNone(body)
        self.assertEqual(nets, parse(fixtures.BODY, FEED).networks)

    def test_short_valid_prefix_retried_before_parsing(self):
        with patch('feed_policy.urllib.request.build_opener') as opener, patch('feed_policy.time.sleep') as sleep:
            opened = opener.return_value.open
            opened.side_effect = [response(b'8.8.4.1\n', 'Content-Length: 32\r\n'),
                                  response(fixtures.BODY.encode(), 'Content-Length: 32\r\n')]
            self.assertEqual(download(FEED['url']), fixtures.BODY)
            sleep.assert_called_once_with(2)
            self.assertEqual(opened.call_count, 2)
            opener.assert_called_once_with(HTTPSRedirect)

    def test_no_truncated_partial_or_ambiguous_responses(self):
        for headers, status, error in (
                ('Content-Length: 32\r\n', 200, http.client.IncompleteRead),
                ('', 206, OSError),
                ('Content-Range: bytes 0-7/32\r\n', 200, OSError),
                ('Content-Length: invalid\r\n', 200, ValueError),
                ('Content-Length: 8\r\nContent-Length: 9\r\n', 200, ValueError),
                ('Transfer-Encoding: chunked\r\nContent-Length: 8\r\n', 200, ValueError),
                ('Transfer-Encoding: chunked\r\n', 200, http.client.IncompleteRead),
                ('Content-Length: 67108865\r\n', 200, ValueError)):
            with self.subTest(headers=headers, status=status), patch('feed_policy.urllib.request.build_opener') as opener:
                opener.return_value.open.return_value = response(b'8.8.4.1\n', headers, status)
                with self.assertRaises(error):
                    download(FEED['url'], retries=0)

    def test_chunked_and_unsized_downloads_stay_bounded(self):
        for header, body in (('', b'8.8.4.1\n'), ('Transfer-Encoding: chunked\r\n', b'8\r\n8.8.4.1\n\r\n0\r\n\r\n')):
            with self.subTest(header=header), patch('feed_policy.urllib.request.build_opener') as opener:
                opener.return_value.open.return_value = response(body, header)
                self.assertEqual(download(FEED['url']), '8.8.4.1\n')
                opener.return_value.open.return_value = response(body, header)
                with patch('feed_policy.MAX_SOURCE_BYTES', 7), self.assertRaisesRegex(ValueError, 'exceeds'):
                    download(FEED['url'], retries=0)

    def test_https_redirects_only_and_no_authenticated_redirects(self):
        request = urllib.request.Request(FEED['url'])
        handler = HTTPSRedirect()
        with self.assertRaises(ValueError):
            download('http://example.org/')
        with self.assertRaises(ValueError):
            handler.redirect_request(request, None, 302, '', {}, 'http://example.org/')
        redirected = handler.redirect_request(request, None, 302, '', {}, 'https://example.org/')
        self.assertEqual(redirected.full_url, 'https://example.org/')
        with patch.dict(os.environ, {'GITHUB_TOKEN': 'test-token'}), \
                patch('feed_policy.urllib.request.build_opener') as opener:
            opener.return_value.open.return_value = response(b'{}')
            meta_fetcher(download)('https://api.github.com/meta')
            opener.assert_called_once_with(NoRedirect)
            with self.assertRaises(ValueError):
                NoRedirect().redirect_request(request, None, 302, '', {}, 'https://example.org/')


class IndicatorTests(unittest.TestCase):
    def test_invalid_iocs_rejected_even_below_threshold(self):
        fixture = fixtures.ParserExtensionTests
        for value, score in (('8.8.4.1/24:443', 90), ('8.8.4.1:0', 90), ('8.8.4.1:65536', 90),
                             ('8.8.4.1:', 90), ('8.8.4.1:http', 90), ('8.8.4.1:４４３', 90),
                             ('8.8.4.1:443', -1), ('8.8.4.1:443', 101), ('8.8.4.1:443', 10.1),
                             ('8.8.4.1/32:443', 20), ('bad:443', 10), ('8.8.4.1:abc', 10),
                             ('[8.8.4.1]:123', 90), ('[2001:db8::1%scope]:443', 90)):
            csv = fixture.row('8.8.4.2:443', 100) + fixture.row(value, score)
            api = fixture.api(('8.8.4.2:443', 'ip:port', 100), (value, 'ip:port', score))
            for feed, body in ((fixture.THREATFOX, csv), (fixture.THREATFOX_API, api)):
                with self.subTest(value=value, score=score, parser=feed['parser']), self.assertRaisesRegex(
                        ValueError, 'ThreatFox'):
                    parse(body, feed)

    def test_valid_boundaries_and_host_only_snapshots(self):
        fixture = fixtures.ParserExtensionTests
        api = fixture.api(('8.8.4.1:1', 'ip:port', 0), ('8.8.4.2:65535', 'ip:port', 100),
                          ('[2001:db8::1]:443', 'ip:port', 80))
        parsed = parse(api, dict(fixture.THREATFOX_API, min_confidence=0, allow_ipv6=True))
        self.assertEqual((len(parsed.networks), parsed.ipv6), (2, 1))
        for feed in (fixture.THREATFOX, fixture.THREATFOX_API):
            with self.assertRaisesRegex(ValueError, 'individual hosts'):
                parse('8.8.4.0/24', feed, published=True)


class CoverageTests(unittest.TestCase):
    def test_omitted_coverage_must_be_contained_after_subtraction(self):
        networks = {'one': {ipaddress.IPv4Network('8.8.4.0/31')},
                    'other': {ipaddress.IPv4Network('8.8.4.0/30')}}
        records = {'one': {'included': True}, 'other': {'included': False}}
        exceptions = [{'cidr': '8.8.4.2/32'}]
        with self.assertRaisesRegex(ValueError, 'lose coverage'):
            verified_combination(networks, records, exceptions, [])
        protected = [ipaddress.IPv4Network('8.8.4.3/32')]
        self.assertEqual(verified_combination(networks, records, exceptions, protected),
                         combine(networks.values(), exceptions, protected))


class MonitorTests(unittest.TestCase):
    setUp = fixtures.UpdateTests.setUp
    run_update = fixtures.UpdateTests.run_update
    result = fixtures.UpdateTests.result
    audit = fixtures.UpdateTests.audit
    reference = '8.8.4.0/24\n9.9.9.0/24\n1.1.1.0/24\n4.4.4.0/24\n'

    def configure(self):
        config = {'monitor_cloudflare': True, 'networks': [{'cidr': '8.8.4.2/32', 'reason': 'test'}]}
        (self.root / 'protected.json').write_text(json.dumps(config))
        (self.root / 'allowlist.json').write_text(json.dumps([
            {'cidr': '8.8.4.1/32', 'reason': 'test', 'expires_at': (NOW + timedelta(days=1)).isoformat()}]))

    def refresh(self, hour, reference, extra=''):
        bodies = {FEED['url']: '8.8.4.0/30\n' + extra, self.feeds[1]['url']: '8.8.4.3\n5.5.5.5\n',
                  CLOUDFLARE_URL: reference}
        now = NOW + timedelta(hours=hour)
        self.assertFalse(self.run_update(now, bodies))
        self.audit(now)
        return json.loads((self.root / 'generated/status.json').read_text()).get('cdn_monitor')

    def test_overlap_is_observational_deduplicated_and_after_exclusions(self):
        self.configure()
        (self.root / 'protected.json').write_text(json.dumps({'networks': [{'cidr': '8.8.4.2/32', 'reason': 'test'}]}))
        self.assertIsNone(self.refresh(0, self.reference))
        path = self.root / 'generated/combined.ipv4'
        original = path.read_bytes()
        self.configure()
        rebuild(self.root)
        self.audit()
        first = self.refresh(1, self.reference)
        self.assertEqual(original, path.read_bytes())
        self.assertEqual(first['addresses'], 2)
        self.assertEqual(first['matches'], ['8.8.4.0', '8.8.4.3'])
        self.assertIsNone(first['previous_matches'])
        self.assertEqual(first['new_addresses'], 0)
        self.assertEqual(first['by_source']['one']['addresses'], 2)
        self.assertEqual(first['by_source']['two']['addresses'], 1)
        second = self.refresh(2, self.reference, '8.8.4.4/31\n')
        self.assertEqual((second['addresses'], second['new_addresses'], second['removed_addresses']), (4, 2, 0))
        self.assertEqual(second['new_matches'], ['8.8.4.4/31'])
        self.assertEqual(second['by_source']['one']['new'], 2)
        self.assertEqual(second['by_source']['two']['new'], 0)
        rebuild(self.root)
        self.audit(NOW + timedelta(hours=2))
        self.assertEqual(second, json.loads((self.root / 'generated/status.json').read_text())['cdn_monitor'])
        self.assertEqual(self.refresh(3, self.reference)['removed_addresses'], 2)

    def test_reference_failure_warns_and_recovers_without_changing_list(self):
        self.configure()
        missing = self.refresh(0, OSError('offline'))
        self.assertEqual(missing['reference']['status'], 'missing')
        self.assertIsNone(missing['addresses'])
        path = self.root / 'generated/combined.ipv4'
        original = path.read_bytes()
        first = self.refresh(1, self.reference)
        for hour, bad in enumerate((OSError('offline'), '', self.reference + '10.0.0.0/8\n',
                                    self.reference + 'bad\n', self.reference + '1.1.1.0/24\n'), 2):
            stale = self.refresh(hour, bad)
            self.assertEqual(stale['reference']['status'], 'stale')
            self.assertEqual(stale['reference']['last_success'], first['reference']['last_success'])
            self.assertEqual(stale['addresses'], 2)
            self.assertFalse(self.result()['alert'])
            self.assertIn('Cloudflare', self.result()['warnings'][0])
            self.assertEqual(original, path.read_bytes())
        self.assertEqual(self.refresh(8, self.reference)['reference']['status'], 'ok')
        self.assertFalse(self.result()['warnings'])

    def test_audit_recomputes_counts_and_checks_reference_hash(self):
        self.configure()
        self.refresh(0, self.reference)
        path = self.root / 'generated/status.json'
        original = path.read_text()
        for key in ('addresses', 'reference'):
            state = json.loads(original)
            if key == 'reference':
                state['cdn_monitor']['reference']['sha256'] = 'bad'
            else:
                state['cdn_monitor']['addresses'] += 1
            path.write_text(json.dumps(state))
            with self.assertRaisesRegex(ValueError, 'CDN'):
                self.audit()

    def test_zero_overlap_is_distinct_from_missing_and_configuration_is_checked(self):
        self.configure()
        no_hits = self.refresh(0, self.reference.replace('8.8.4.', '8.8.5.'))
        self.assertEqual((no_hits['addresses'], no_hits['matches']), (0, []))
        self.assertEqual(self.refresh(1, self.reference)['new_addresses'], 2)
        (self.root / 'protected.json').write_text('{"monitor_cloudflare": "false"}')
        with self.assertRaisesRegex(ValueError, 'boolean'):
            self.audit(NOW + timedelta(hours=1))
