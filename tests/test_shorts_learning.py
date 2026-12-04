from datetime import date
import unittest
from unittest.mock import Mock
from shorts_learning import METRICS, bounds, evaluate
from shorts_learning_youtube import collect

CHANNEL = "UC" + "b" * 22
NOW = date(2026, 12, 20)


def item(n, day, arm="baseline"):
    return {"id":f"{n:011d}", "published_at":f"2026-11-{day:02d}T03:00:00Z",
            "arm":arm, "seconds":30, "format":"shorts", "visibility":"public",
            "channel":CHANNEL, "language":"hi"}


def report(v, engaged=200, watch=60):
    start, end = bounds(v["published_at"])
    return {"from":start.isoformat(), "to":end.isoformat(), "complete":True,
            "metrics":{"views":engaged*2, "engagedViews":engaged,
                       "averageViewPercentage":watch, "likes":8, "shares":2}}


class Learning(unittest.TestCase):
    def setUp(self):
        self.base = [item(n, 20+n) for n in range(1,4)]
        self.test = item(4, 27, "odd_visual")
        self.registry = {"channel":CHANNEL, "language":"hi", "videos":self.base+[self.test]}
        self.rows = {v["id"]:report(v) for v in self.base}

    def test_cold_start_and_exact_pacific_days(self):
        empty = {**self.registry,"videos":[]}
        out = evaluate(empty, {}, NOW)
        self.assertEqual(out["next_arm"], "odd_visual")
        self.assertFalse(out["auto_publish"])
        self.assertEqual(bounds(self.test["published_at"]), (date(2026,11,27),date(2026,11,29)))

    def test_promising_single_result_repeats_once(self):
        self.rows[self.test["id"]] = report(self.test, 245, 64)
        r = evaluate(self.registry, self.rows, NOW)
        self.assertEqual(r["reason"],"replicate_once_new_story")
        self.assertEqual(r["style_evidence"]["odd_visual"],[2,1])
        self.assertFalse(r["causal_claim"])

    def test_underperformance_pivots_but_tiny_sample_does_not(self):
        self.rows[self.test["id"]] = report(self.test, 130, 55)
        r = evaluate(self.registry, self.rows, NOW)
        self.assertEqual(r["reason"],"try_a_different_strategy")
        self.assertNotEqual(r["next_arm"],"odd_visual")
        self.rows[self.test["id"]] = report(self.test, 4, 35)
        self.assertIsNone(evaluate(self.registry, self.rows, NOW)["next_arm"])

    def test_pending_missing_or_baseline_mismatch_never_pivots(self):
        self.assertIsNone(evaluate(self.registry, self.rows, NOW)["next_arm"])
        self.rows[self.test["id"]] = report(self.test, 245, 64)
        self.base[0]["seconds"] = 55
        r = evaluate(self.registry,self.rows,NOW)
        self.assertEqual(r["history"][0]["status"], "insufficient_matched_baselines")
        self.assertIsNone(r["next_arm"])
        self.rows[self.test["id"]]["from"] = "2026-11-26"
        self.assertEqual(evaluate(self.registry,self.rows,NOW)["history"][0]["status"],"waiting_for_finalized_data")

    def test_duplicate_or_foreign_channel_rejected(self):
        for v in (self.test, {**item(6,25),"channel":"UC"+"c"*22}, {**item(6,25),"visibility":"private"}):
            with self.assertRaises(ValueError):
                evaluate({**self.registry,"videos":self.registry["videos"]+[v]},self.rows,NOW)

    def test_analytics_requires_owned_channel_and_returns_only_explicit_video(self):
        yt, an = Mock(), Mock()
        channel = yt.channels.return_value.list.return_value.execute
        channel.return_value = {"items":[{"id":"UC"+"c"*22}]}
        with self.assertRaisesRegex(ValueError,"channel"):
            collect(self.registry,yt,an,NOW)
        an.reports.assert_not_called()
        channel.return_value = {"items":[{"id":CHANNEL}]}
        v = self.test
        yt.videos.return_value.list.return_value.execute.return_value = {
            "items":[{"id":v["id"], "snippet":{"channelId":CHANNEL,"publishedAt":v["published_at"]},
                      "status":{"privacyStatus":"public"},"contentDetails":{"duration":"PT30S"}}]}
        query = an.reports.return_value.query
        query.return_value.execute.return_value = {"columnHeaders":[{"name":k} for k in METRICS],
                                                   "rows":[[250,175,84,2,1]]}
        obs = collect(self.registry,yt,an,NOW)
        self.assertEqual(list(obs),[v["id"]])
        self.assertEqual(query.call_args.kwargs["filters"],"video=="+v["id"])
        self.assertEqual(obs[v["id"]]["metrics"]["engagedViews"],175)

    def test_missing_metric_is_no_evidence(self):
        self.rows[self.test["id"]] = report(self.test, 130, 55)
        del self.rows[self.test["id"]]["metrics"]["engagedViews"]
        with self.assertRaises(ValueError):
            evaluate(self.registry,self.rows,NOW)
