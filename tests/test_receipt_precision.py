import sys
from pathlib import Path
from datetime import datetime
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from acceptance import delivery_interval


def dt(value):
    return datetime.fromisoformat(value)


class ReceiptPrecisionTests(unittest.TestCase):
    def test_same_minute_publication_does_not_create_negative_latency(self):
        result = delivery_interval(dt('2026-12-27T23:14:40-06:00'), dt('2026-12-27T23:14:00-06:00'), 'minute')
        self.assertEqual((result['lower_seconds'], result['upper_seconds'], result['status']), (0, 20, 'PASS'))

    def test_threshold_crossing_is_pending(self):
        result = delivery_interval(dt('2026-12-27T23:00:30-06:00'), dt('2026-12-27T23:15:00-06:00'), 'minute')
        self.assertEqual(result['status'], 'PENDING')

    def test_definite_late_delivery_fails(self):
        result = delivery_interval(dt('2026-12-27T23:00:00-06:00'), dt('2026-12-27T23:16:00-06:00'), 'minute')
        self.assertEqual(result['status'], 'FAIL')

    def test_impossible_earlier_minute_rejected(self):
        with self.assertRaises(ValueError):
            delivery_interval(dt('2026-12-27T23:29:00-06:00'), dt('2026-12-27T23:21:00-06:00'), 'minute')

    def test_timezone_required(self):
        with self.assertRaises(ValueError):
            delivery_interval(dt('2026-12-27T23:00:00-06:00'), dt('2026-12-27T23:01:00'), 'minute')

    def test_precision_does_not_hide_seconds(self):
        with self.assertRaises(ValueError):
            delivery_interval(dt('2026-12-27T23:00:00-06:00'), dt('2026-12-27T23:01:30-06:00'), 'minute')

    def test_exact_second_compatibility(self):
        result = delivery_interval(dt('2026-12-27T23:00:00-06:00'), dt('2026-12-27T23:01:00-06:00'))
        self.assertEqual(result['lower_seconds'], result['upper_seconds'])
        self.assertEqual(result['upper_seconds'], 60)
