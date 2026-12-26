import unittest
import json
from pathlib import Path
from check_trace import classify


class TraceTests(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads(Path(__file__).with_name('trace-example.json').read_text())

    def test_fixed_model(self):
        self.assertEqual(classify(self.rows), 'provider_changed')

    def test_two_client_calls(self):
        self.rows[0]['request'] = 'different'
        self.assertEqual(classify(self.rows), 'inconclusive')

    def test_same_provider(self):
        self.rows[0]['provider'] = 'B'
        self.assertEqual(classify(self.rows), 'same_provider_retry')

    def test_model_change(self):
        self.rows[0]['model'] = 'different'
        self.assertEqual(classify(self.rows), 'model_changed')

    def test_partial_stream(self):
        self.rows[0]['output_started'] = True
        self.assertEqual(classify(self.rows), 'unsafe_replay')

    def test_duplicate_or_missing_settlement(self):
        self.assertEqual(classify(self.rows + [self.rows[-1]]), 'inconclusive')
        self.assertEqual(classify(self.rows[:2]), 'inconclusive')

    def test_bad_answer(self):
        self.rows[1]['checked_text'] = False
        self.assertEqual(classify(self.rows), 'inconclusive')

    def test_mismatched_bill(self):
        self.rows[2]['provider'] = 'A'
        self.assertEqual(classify(self.rows), 'inconclusive')

    def test_no_evidence(self):
        self.assertEqual(classify([{}, {}, {}]), 'inconclusive')
        self.assertEqual(classify(None), 'inconclusive')
