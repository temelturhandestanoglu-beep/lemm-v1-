import io
from email.message import Message
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import transfer


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []
    def monotonic(self):
        return self.now
    def wall(self):
        return 1700000000 + self.now
    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def http_error(code, headers=None, body='rate limit exceeded'):
    message = Message()
    for key, value in (headers or {}).items():
        message[key] = value
    return HTTPError('https://api.github.com/', code, 'controlled', message, io.BytesIO(body.encode()))


class Opener:
    def __init__(self, clock, results):
        self.clock, self.results, self.starts = clock, iter(results), []
    def open(self, request, timeout):
        self.starts.append(self.clock.now)
        value = next(self.results)
        if isinstance(value, Exception):
            raise value
        return io.BytesIO(json.dumps(value).encode())


class GitHubPacingTests(unittest.TestCase):
    def client(self, results):
        clock = FakeClock()
        opener = Opener(clock, results)
        with patch.dict(os.environ, {'GITHUB_TOKEN': 'fake-test-token'}):
            post = transfer.github_post(opener=opener, clock=clock.monotonic,
                                        wall_time=clock.wall, sleep=clock.sleep)
        return post, clock, opener

    def test_serial_writes_are_at_least_one_second_apart_including_first(self):
        post, clock, opener = self.client([{'sha': 'one'}, {'sha': 'two'}])
        post('git/blobs', {}); post('git/trees', {})
        self.assertEqual(opener.starts, [1.0, 2.0])

    def test_retry_after_and_primary_reset_headers_are_honored(self):
        post, clock, opener = self.client([
            http_error(429, {'Retry-After': '7'}),
            http_error(403, {'X-RateLimit-Remaining': '0', 'X-RateLimit-Reset': '1700000100'}),
            {'sha': 'ok'}])
        self.assertEqual(post('git/blobs', {}), {'sha': 'ok'})
        self.assertEqual(opener.starts, [1.0, 8.0, 101.0])

    def test_secondary_limits_wait_sixty_seconds_then_back_off(self):
        post, clock, opener = self.client([
            http_error(403, body='You have exceeded a secondary rate limit.'),
            http_error(429), http_error(403), {'sha': 'ok'}])
        post('git/commits', {})
        self.assertEqual(opener.starts, [1.0, 61.0, 181.0, 421.0])

    def test_primary_reset_cannot_be_shortened_by_retry_after(self):
        post, clock, opener = self.client([
            http_error(403, {'Retry-After': '2', 'X-RateLimit-Remaining': '0',
                             'X-RateLimit-Reset': '1700000030'}), {'sha': 'ok'}])
        post('git/blobs', {})
        self.assertEqual(opener.starts, [1.0, 31.0])

    def test_permission_denial_excessive_wait_and_ambiguous_ref_are_not_retried(self):
        for endpoint, error in [
            ('git/blobs', http_error(403, body='Resource not accessible by integration')),
            ('git/blobs', http_error(429, {'Retry-After': '900'})),
            ('git/refs', URLError('ambiguous result')),
            ('git/refs', http_error(429, {'Retry-After': '7'})),
        ]:
            with self.subTest(endpoint=endpoint, error=type(error).__name__):
                post, clock, opener = self.client([error])
                with self.assertRaises(ValueError) as raised:
                    post(endpoint, {})
                self.assertEqual(opener.starts, [1.0])
                self.assertNotIn('fake-test-token', str(raised.exception))


if __name__ == '__main__':
    unittest.main()
