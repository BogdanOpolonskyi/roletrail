"""Core logic tests. Stdlib only: python3 -m unittest discover -s tests

Each test class runs against a throwaway SQLite file, never data/tracker.db.
"""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server as s  # noqa: E402

FEEDS = s.DEFAULT_SETTINGS["feeds"]


class TempDB(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._orig = (s.DB_PATH, s.SNAP_DIR, s.LOGO_DIR, s.BACKUP_DIR)
        s.DB_PATH = os.path.join(self.tmp.name, "t.db")
        s.SNAP_DIR = s.LOGO_DIR = s.BACKUP_DIR = self.tmp.name
        s.init_db()

    def tearDown(self):
        s.DB_PATH, s.SNAP_DIR, s.LOGO_DIR, s.BACKUP_DIR = self._orig
        self.tmp.cleanup()


class TitleMatching(unittest.TestCase):
    def m(self, t):
        return s.title_matches(t, FEEDS)

    def test_targets_match(self):
        for t in ["Senior Product Manager", "Product Owner – Payments", "Head of Product", "Technical Program Manager"]:
            self.assertTrue(self.m(t), t)

    def test_exclude_is_not_a_substring_match(self):
        self.assertTrue(self.m("Senior Product Manager (Enterprise)"))  # "erp" inside "Enterprise"
        self.assertTrue(self.m("International Product Manager"))       # "intern" inside "International"
        self.assertTrue(self.m("Product Manager, Internal Tools"))

    def test_exclude_catches_word_variants(self):
        for t in ["Product Manager Intern", "Product Manager Internship", "Technical Program Manager, Recruiting",
                  "Product Manager, Pharmaceutical Data", "Product Manager - Games", "ERP Product Owner",
                  "Associate Product Manager", "Director of Product Management"]:
            self.assertFalse(self.m(t), t)

    def test_non_target(self):
        self.assertFalse(self.m("Backend Developer"))


class LocationTiers(unittest.TestCase):
    def tier(self, **j):
        return s.classify_location(j)[0]

    def test_olomouc_office(self):
        self.assertEqual(self.tier(location="Olomouc, Czech Republic"), "cz")

    def test_single_czech_remote(self):
        self.assertEqual(self.tier(location="Prague, Czech Republic", work_mode="Remote"), "cz")

    def test_several_czech_cities_stay_czech(self):
        self.assertEqual(self.tier(location="Prague · Olomouc · Ostrava · Plzen", work_mode="Remote"), "cz")

    def test_pan_european_remote_list_is_remote(self):
        loc = "Berlin Office · Bosnia · Romania · Czech Republic · Spain · Greece"
        self.assertEqual(self.tier(location=loc, work_mode="Remote"), "remote")

    def test_remote_board_allowed_countries(self):
        self.assertEqual(self.tier(location="Remote", allowed=["Czechia", "Poland"]), "remote")
        self.assertEqual(self.tier(location="Remote", allowed=[]), "remote")

    def test_us_only_is_out(self):
        self.assertEqual(self.tier(location="New York, NY"), "out")

    def test_contract_flag(self):
        t, _, contract = s.classify_location({"location": "Remote", "description": "This is an independent contractor role."})
        self.assertEqual(t, "contract")
        self.assertTrue(contract)


class FeedRuns(TempDB):
    def run_with(self, jobs):
        s.fetch_source = lambda src, feeds=None: jobs
        return s.run_source(self.sid)

    def setUp(self):
        super().setUp()
        self._fetch = s.fetch_source
        with s.DB_LOCK, s.db() as c:
            self.sid = c.execute("INSERT INTO feed_sources(name, kind, config) VALUES ('Acme','ashby','{\"board\":\"acme\"}')").lastrowid

    def tearDown(self):
        s.fetch_source = self._fetch
        super().tearDown()

    def leads(self):
        with s.db() as c:
            return {r["ext_id"]: dict(r) for r in c.execute("SELECT * FROM leads")}

    def job(self, i, title="Senior Product Manager", loc="Olomouc"):
        return {"ext_id": str(i), "title": title, "location": loc, "url": "https://x/%d" % i}

    def test_new_then_seen(self):
        r = self.run_with([self.job(1)])
        self.assertEqual(r["new"], 1)
        r = self.run_with([self.job(1)])
        self.assertEqual(r["new"], 0)
        self.assertEqual(self.leads()["1"]["still_listed"], 1)

    def test_removed_posting_marked_gone(self):
        self.run_with([self.job(1), self.job(2)])
        self.run_with([self.job(1)])
        self.assertEqual(self.leads()["2"]["still_listed"], 0)

    def test_title_filtered_posting_is_not_marked_gone(self):
        self.run_with([self.job(1)])
        feeds = dict(FEEDS, exclude_keywords=FEEDS["exclude_keywords"] + ["senior"])
        with s.DB_LOCK, s.db() as c:
            c.execute("UPDATE settings SET value=? WHERE key='feeds'", (json.dumps(feeds),))
        self.run_with([self.job(1)])  # still on the board, just filtered now
        self.assertEqual(self.leads()["1"]["still_listed"], 1)

    def test_empty_fetch_does_not_mark_everything_gone(self):
        self.run_with([self.job(1)])
        r = self.run_with([])
        self.assertEqual(self.leads()["1"]["still_listed"], 1)
        self.assertIn("0 jobs", r["message"])

    def test_same_role_two_cities_is_duplicate(self):
        self.run_with([self.job(1, loc="Berlin"), self.job(2, loc="Olomouc")])
        L = self.leads()
        self.assertEqual(L["2"]["status"], "new")       # best location kept
        self.assertEqual(L["1"]["status"], "duplicate")


class Opportunities(TempDB):
    def test_stage_change_logs_and_sets_app_date(self):
        with s.DB_LOCK, s.db() as c:
            oid = s.create_opp(c, {"company": "A", "title": "PM"})
            s.update_opp(c, oid, {"app_status": "applied"})
            o = s.get_opp(c, oid)
        self.assertEqual(o["app_date"], s.today())
        self.assertTrue(any("Stage" in a["text"] for a in o["activities"]))

    def test_bad_status_rejected(self):
        with s.DB_LOCK, s.db() as c:
            with self.assertRaises(ValueError):
                s.create_opp(c, {"company": "A", "title": "PM", "app_status": "hired"})

    def test_link_to_missing_role(self):
        with s.DB_LOCK, s.db() as c:
            sid = c.execute("INSERT INTO feed_sources(name, kind) VALUES ('X','ashby')").lastrowid
            lid = c.execute("INSERT INTO leads(source_id, ext_id, company, title) VALUES (?,?,?,?)", (sid, "e", "X", "PM")).lastrowid
            r = s.promote_lead(c, lid, link_to=999)
        self.assertIn("error", r)

    def test_monthly_czk(self):
        self.assertEqual(s.monthly_czk({"comp_min": 120000, "comp_max": 120000, "comp_currency": "EUR", "comp_period": "year"},
                                       {"EUR": 25}), 250000)
        self.assertIsNone(s.monthly_czk({}, {}))


class Insights(TempDB):
    def mk(self, c, company, status, app_date="2026-11-01", title="PM"):
        oid = s.create_opp(c, {"company": company, "title": title, "app_status": "not_started"})
        s.update_opp(c, oid, {"app_status": status, "app_date": app_date})
        return oid

    def test_counts_applications_and_companies(self):
        with s.DB_LOCK, s.db() as c:
            self.mk(c, "Allwyn", "rejected", title="A")
            self.mk(c, "Allwyn", "applied", title="B")
            self.mk(c, "Other", "interview")
            s.create_opp(c, {"company": "Skipped", "title": "PM", "app_status": "interested"})
            r = s.build_insights(c, as_of="2026-11-05")
        t = r["totals"]
        self.assertEqual((t["applications"], t["companies"]), (3, 2))
        self.assertEqual(t["interviews"], 1)

    def test_no_answer_after_threshold_and_manual(self):
        with s.DB_LOCK, s.db() as c:
            self.mk(c, "Old", "applied", "2026-10-01")
            self.mk(c, "Fresh", "applied", "2026-11-20")
            self.mk(c, "Manual", "no_answer", "2026-11-20")
            r = s.build_insights(c, as_of="2026-11-25")
        by = {a["company"]: a for a in r["applications"]}
        self.assertEqual(by["Old"]["outcome"], "no_answer")
        self.assertTrue(by["Old"]["auto_no_answer"])
        self.assertEqual(by["Fresh"]["outcome"], "waiting")
        self.assertEqual(by["Manual"]["outcome"], "no_answer")
        self.assertFalse(by["Manual"]["auto_no_answer"])

    def test_reached_uses_history_for_rejection_after_interview(self):
        with s.DB_LOCK, s.db() as c:
            oid = self.mk(c, "X", "applied")
            s.update_opp(c, oid, {"app_status": "interview"})
            s.update_opp(c, oid, {"app_status": "rejected"})
            a = s.build_insights(c, as_of="2026-11-05")["applications"][0]
        self.assertEqual((a["reached"], a["outcome"]), (2, "rejected"))
        self.assertTrue(a["outcome_date_known"])

    def test_missing_outcome_date_is_flagged_not_guessed(self):
        with s.DB_LOCK, s.db() as c:
            oid = s.create_opp(c, {"company": "Y", "title": "PM", "app_status": "rejected", "app_date": "2026-10-01"})
            a = s.build_insights(c, as_of="2026-11-05")["applications"][0]
        self.assertEqual(a["outcome_date"], "")
        self.assertFalse(a["outcome_date_known"])

    def test_declined_is_a_valid_stage(self):
        self.assertIn("declined", s.APP_STATUSES)
        self.assertIn("no_answer", s.APP_STATUSES)


class Scrapers(unittest.TestCase):
    CARD = ('<li><div class="base-card" data-entity-urn="urn:li:jobPosting:123"><span class="base-search-card__title">  Senior Product Manager </span>'
            '<h4 class="base-search-card__subtitle"><a href="#">Acme &amp; Co</a></h4><span class="job-search-card__location">Olomouc, Czechia</span>'
            '<time datetime="2026-11-20">x</time></div></li>')

    def test_linkedin_card_parsing_and_rate_limit_keeps_results(self):
        calls = []

        def fake(url, **kw):
            calls.append(url)
            if "jobPosting" in url:
                raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
            return 200, (self.CARD if "start=0" in url else "").encode(), "", url, "utf-8"
        orig, sleep = s.http_get, s.time.sleep
        s.http_get, s.time.sleep = fake, lambda x: None
        try:
            jobs = s.linkedin_jobs({"pages": 2, "queries": [{"keywords": "pm", "location": "Czechia"}]}, FEEDS)
        finally:
            s.http_get, s.time.sleep = orig, sleep
        self.assertEqual(len(jobs), 1)
        j = jobs[0]
        self.assertEqual((j["title"], j["company"], j["location"], j["posted_at"]), ("Senior Product Manager", "Acme & Co", "Olomouc, Czechia", "2026-11-20"))
        self.assertEqual(j["url"], "https://www.linkedin.com/jobs/view/123")

    def test_linkedin_total_block_raises(self):
        def fake(url, **kw):
            raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
        orig, sleep = s.http_get, s.time.sleep
        s.http_get, s.time.sleep = fake, lambda x: None
        try:
            with self.assertRaises(RuntimeError):  # run_source records the failure; nothing is marked closed
                s.linkedin_jobs({"pages": 1, "queries": [{"keywords": "pm", "location": "Czechia"}]}, FEEDS)
        finally:
            s.http_get, s.time.sleep = orig, sleep

    def test_source_kinds(self):
        self.assertIn("ashby", s.SOURCE_KINDS)
        self.assertIn("linkedin", s.SOURCE_KINDS)
        self.assertIn("myproductjobs", s.SOURCE_KINDS)


class HttpGuards(TempDB):
    """The API must refuse requests a random website could send from the browser."""

    def setUp(self):
        super().setUp()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), s.Handler)
        self.port = self.srv.server_address[1]
        self._port = s.PORT
        s.PORT = self.port
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        s.PORT = self._port
        super().tearDown()

    def call(self, method, path, body=None, headers=None):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), method=method,
                                     data=body.encode() if body is not None else None, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    def test_app_request_allowed(self):
        self.assertEqual(self.call("POST", "/api/opportunities", '{"company":"A","title":"PM"}',
                                   {"Content-Type": "application/json", "X-PMJH": "1"}), 201)

    def test_cross_site_simple_post_refused(self):
        self.assertEqual(self.call("POST", "/api/opportunities", '{"company":"A","title":"PM"}', {"Content-Type": "text/plain"}), 403)

    def test_foreign_host_refused(self):
        self.assertEqual(self.call("GET", "/api/bootstrap", headers={"Host": "evil.example:%d" % self.port}), 403)

    def test_local_get_allowed(self):
        self.assertEqual(self.call("GET", "/api/bootstrap"), 200)


if __name__ == "__main__":
    unittest.main()
