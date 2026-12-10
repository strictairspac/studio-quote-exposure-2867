from unittest import TestCase

from app.domain.contracts import POLICY, RECORDS
from app.domain.engine import evaluate
from app.domain.workflow import apply

CONTEXT = {"actor": "demo-viewer", "role": "viewer", "generation": 1, "revision": 1}


class WorkflowTests(TestCase):
    def result(self, query, records=RECORDS, policy=POLICY):
        return evaluate(query, records, policy, CONTEXT)

    def test_live_change_recomputes_result(self):
        query = {'minute': 130, 'speakers': 3, 'lane': 'podcast'}
        change = apply('halt_trial', {'trial': 'TR-early', 'epoch': 2, 'case': 'OPS-217'}, RECORDS, POLICY, CONTEXT)
        by_id = {row["id"]: row for row in RECORDS}
        for record in change.get("changes", []):
            if record.get("withdrawn"):
                by_id.pop(record["id"], None)
            else:
                by_id[record["id"]] = record
        before = self.result(query)["items"]
        after = self.result(query, list(by_id.values()), change.get("policy", POLICY))["items"]
        key = lambda matches: matches[0]["id"] if matches else None
        self.assertEqual(key(after), 'RM-ORCHID')
        self.assertNotEqual(key(before), key(after))

    def test_one_trial_per_entry(self):
        query = {'minute': 130, 'speakers': 3, 'lane': 'podcast'}
        result = self.result(query)
        self.assertEqual(result["assignment"]["trial"], 'TR-early')

    def test_different_entry_next_trial(self):
        query = {'minute': 130, 'speakers': 3, 'lane': 'short-form'}
        result = self.result(query)
        self.assertEqual(result["assignment"]["trial"], 'TR-spots')

    def test_rank_uses_fast_arm(self):
        query = {'minute': 130, 'speakers': 3, 'lane': 'podcast'}
        result = self.result(query)
        self.assertEqual(result["items"][0]["id"], 'RM-RIVER')

    def test_fee_still_hard_filter(self):
        query = {'minute': 130, 'speakers': 3, 'lane': 'podcast', 'max_fee': 3500}
        result = self.result(query)
        self.assertEqual(result["items"][0]["id"], 'RM-ORCHID')

    def test_capacity_still_hard_filter(self):
        query = {'minute': 130, 'speakers': 9, 'lane': 'podcast'}
        result = self.result(query)
        self.assertEqual(result["items"], [])

    def test_earliest_slot_inclusive(self):
        query = {'minute': 155, 'speakers': 3, 'lane': 'podcast'}
        result = self.result(query)
        self.assertEqual(result["items"][0]["id"], 'RM-RIVER')

    def test_bad_entry_labeled(self):
        query = {'minute': 130, 'speakers': 3, 'lane': 'other'}
        with self.assertRaises(ValueError):
            self.result(query)

    def test_quote_cannot_name_unexposed_offer(self):
        payload = {'quote_query': {'minute': 130, 'speakers': 3, 'lane': 'podcast'},
 'quote_ref': 'SQ-1',
 'offered': 'RM-ORCHID',
 'status': 'conflict'}
        with self.assertRaisesRegex(ValueError, '曝光'):
            apply('record_quote', payload, RECORDS, POLICY, CONTEXT)
