import datetime as dt
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch
spec=importlib.util.spec_from_file_location("wave",Path(__file__).with_name("daily-quota-drafts.py"))
w=importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
class DailyQuotaTests(unittest.TestCase):
    def test_parallel_accounts(self):
        with patch.dict(os.environ,{"CF_ACCOUNT_EN":"a"*32,"CF_ACCOUNT_HI":"b"*32,"CF_ACCOUNT_EXTRA":"c"*32,"CF_ACCOUNT_FOURTH":"d"*32,"DRIVE_ROOT_EN":"x","DRIVE_ROOT_HI":"y"}):
            w.verify_distinct()
        with patch.dict(os.environ,{"CF_ACCOUNT_EN":"a"*32,"CF_ACCOUNT_HI":"A"*32,"CF_ACCOUNT_EXTRA":"c"*32,"CF_ACCOUNT_FOURTH":"d"*32,"DRIVE_ROOT_EN":"x","DRIVE_ROOT_HI":"y"}):
            with self.assertRaises(RuntimeError):w.verify_distinct()
    def test_cutoff_and_stale(self):
        slot=dt.datetime(2026,11,30,22,30,tzinfo=w.UTC)
        marker={"utc_day":"2026-11-30","slot":"2026-11-30T22:30:00Z"}
        _,cutoff=w.window(marker,slot)
        self.assertEqual(cutoff,slot+dt.timedelta(hours=1))
        with self.assertRaises(RuntimeError):w.window(marker,cutoff)
        with self.assertRaises(RuntimeError):w.window(marker,slot+dt.timedelta(minutes=21))
    def test_provider_error_does_not_confuse_capacity_with_quota(self):
        self.assertEqual(w.provider_error(RuntimeError("Cloudflare reference-image API HTTP 429; 3036")), "exhausted")
        self.assertEqual(w.provider_error(RuntimeError("Cloudflare reference-image API HTTP 429; 3040")), "temporary")
        self.assertEqual(w.provider_error(RuntimeError("Cloudflare reference-image API HTTP 429")), "temporary")
        self.assertEqual(w.provider_error(RuntimeError("Cloudflare reference-image API HTTP 403")), "other")
    def test_account_pool(self):
        with patch.dict(os.environ,{"CLOUDFLARE_ACCOUNT_ID":"a"*32,"CLOUDFLARE_API_TOKEN":"one","CF_EXTRA_ACCOUNT_ID":"b"*32,"CF_EXTRA_API_TOKEN":"two"}):
            self.assertEqual(w.account_pool(),[("a"*32,"one"),("b"*32,"two")])
        with patch.dict(os.environ,{"CLOUDFLARE_ACCOUNT_ID":"a"*32,"CLOUDFLARE_API_TOKEN":"one","CF_EXTRA_ACCOUNT_ID":"a"*32,"CF_EXTRA_API_TOKEN":"two"}):
            with self.assertRaises(RuntimeError):w.account_pool()
    def test_no_analytics_query_or_balance_gate(self):
        source=Path(w.__file__).read_text()
        self.assertNotIn("overnight-quota-20261130.py",source)
        self.assertNotIn("quota.usage",source)
        self.assertNotIn("remaining_calls",source)
    def test_evening_start(self):
        slot=dt.datetime(2026,12,1,14,30,tzinfo=w.UTC)
        w.window({"utc_day":"2026-12-01","slot":"2026-12-01T14:30:00Z"},slot)
        with self.assertRaises(RuntimeError):
            w.window({"utc_day":"2026-12-01","slot":"2026-12-01T13:30:00Z"},slot)
