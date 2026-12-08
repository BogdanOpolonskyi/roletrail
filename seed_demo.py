#!/usr/bin/env python3
"""Rebuild the demo database with fictional companies, roles and people.

Run:  python3 seed_demo.py     (wipes data/tracker.db in THIS folder and recreates it)
Every company, person and URL below is invented. URLs use the reserved .example domain.
"""
import json
import os
import sys
from datetime import date, timedelta

import server as s

if "demo" not in os.path.basename(s.ROOT).lower():
    sys.exit("Refusing to run: this folder is not the demo copy.")

for suffix in ("", "-wal", "-shm"):
    if os.path.exists(s.DB_PATH + suffix):
        os.remove(s.DB_PATH + suffix)
s.init_db()

TODAY = date.today()


def d(days_ago):
    return (TODAY - timedelta(days=days_ago)).isoformat()


def fut(days):
    return (TODAY + timedelta(days=days)).isoformat()


# (key, company, title, team, family, classification, app_status, app_days_ago, origin, channel, score, confidence,
#  location, work_mode, geo, geo_evidence, comp(min,max,cur,period,basis), domain, mandate, fit, risk, extra)
R = []


def role(**kw):
    R.append(kw)


role(co="Lumora Health", title="Senior Product Manager, Patient Engagement", team="Consumer Apps", fam="Senior Product Manager",
     cls="catalogue", app="interview", app_ago=24, origin="self", channel="Company site", score=86, conf="medium",
     loc="Prague, Czech Republic", mode="hybrid", geo="eligible", ev="“Hybrid, 2 office days per week in Prague.”",
     comp=(95000, 125000, "CZK", "month", "published"),
     domain="digital health app, subscription revenue, 1.2M monthly users",
     mandate="Own the patient engagement roadmap: reminders, care plans and the in-app coach. Targets activation and 90-day retention.",
     fit="Direct overlap with self-serve activation and experimentation work. Regulated health data is new ground.",
     risk="Regulated domain slows experiments. Unclear whether the role owns pricing.",
     next_step="Round 2: product case with the VP Product", next_in=6,
     interview="Round 1 (recruiter, 30 min): done.\nRound 2 (hiring manager, 60 min): done, went well; asked about a past pricing test.\nRound 3 (product case, 90 min): booked, on video.",
     acts=[(24, "email", "Applied via company site."), (19, "call", "Recruiter screen, 30 min. Salary range confirmed."),
           (11, "interview", "Hiring manager interview. Strong discussion on activation metrics."), (6, "note", "Invited to a product case round.")])

role(co="Brightloop", title="Lead Product Manager, Pricing", team="Monetisation", fam="Lead / Group PM",
     cls="catalogue", app="offer", app_ago=52, origin="recruiter", channel="Recruiter outreach", score=91, conf="high",
     loc="Remote, EU", mode="europe", geo="eligible", ev="“Open to candidates based in any EU country.”",
     comp=(5200, 6400, "EUR", "month", "published"),
     domain="B2B billing platform, usage-based pricing, 400 employees",
     mandate="Lead pricing and packaging for the core platform; manage two PMs. Owns the monetisation roadmap and the pricing experimentation practice.",
     fit="Pricing and monetisation ownership is a close match. People management of PMs would be a first.",
     risk="Leading two PMs is a step up. Equity terms still unclear.",
     next_step="Reply to the offer with questions on equity", next_in=3,
     interview="Four rounds completed. Offer received verbally, written offer expected this week.",
     acts=[(52, "email", "Recruiter reached out on LinkedIn."), (45, "call", "Intro call."), (30, "interview", "Panel interview with the CPO."),
           (14, "interview", "Final round with the CEO."), (4, "call", "Verbal offer, written offer to follow.")])

role(co="Fernwood Pay", title="Product Manager, Merchant Onboarding", team="Payments", fam="Product Manager",
     cls="catalogue", app="applied", app_ago=9, origin="self", channel="Referral", score=78, conf="medium",
     loc="Olomouc, Czech Republic", mode="hybrid", geo="eligible", ev="“Office in Olomouc, flexible remote days.”",
     comp=(80000, 105000, "CZK", "month", "estimate"),
     domain="payments for small merchants, 60 employees, Series B",
     mandate="Own the merchant sign-up and KYC funnel; reduce time to first payment from 5 days to 1.",
     fit="Funnel and activation work maps well. Payments compliance knowledge is thin.",
     risk="Heavy regulation; the KYC vendor is a dependency outside the team.",
     next_step="Follow up with the referrer if no reply", next_in=5, acts=[(9, "email", "Applied through a former colleague's referral.")])

role(co="Quillbase", title="Senior Product Manager, Growth", team="Growth", fam="Senior Product Manager",
     cls="catalogue", app="recruiter", app_ago=0, origin="recruiter", channel="Recruiter outreach", score=74, conf="low",
     loc="Remote, Europe", mode="europe", geo="unknown", ev="Posting says “Europe” without listing countries.",
     comp=(None, None, "", "month", "unknown"),
     domain="collaborative notes app, freemium, product-led growth",
     mandate="Run the growth team: signup to activation, referral loops and paid conversion.",
     fit="Product-led growth is a core strength.",
     risk="Company size and runway unknown. Remote scope for CZ unverified.",
     next_step="Intro call with the recruiter", next_in=2, acts=[(3, "email", "Recruiter message received."), (1, "email", "Replied with availability.")])

role(co="Tessera Logistics", title="Product Owner, Route Optimisation", team="Platform", fam="Product Owner",
     cls="catalogue", app="no_answer", app_ago=34, origin="self", channel="Company site", score=63, conf="medium",
     loc="Ostrava, Czech Republic", mode="onsite", geo="eligible", ev="“Office-based in Ostrava.”",
     comp=(70000, 90000, "CZK", "month", "estimate"),
     domain="freight software, dispatchers as users", mandate="Backlog and delivery ownership for the routing engine team.",
     fit="Good delivery scope, less discovery and strategy.", risk="Daily commute to Ostrava is not realistic; on-site only.",
     next_step="Decide whether to chase or let it go", next_in=0, acts=[(34, "email", "Applied via company site.")])

role(co="Northpine Travel", title="Senior Product Manager, Search", team="Search", fam="Senior Product Manager",
     cls="catalogue", app="rejected", app_ago=60, origin="self", channel="LinkedIn", score=80, conf="medium",
     loc="Prague, Czech Republic", mode="hybrid", geo="eligible", ev="“Prague hub, 3 days in office.”",
     comp=(100000, 130000, "CZK", "month", "estimate"),
     domain="online travel marketplace", mandate="Own search ranking and filters.", fit="Travel e-commerce background is relevant.",
     risk="Three office days per week.", next_step="", interview="Two rounds, rejected after the case study.",
     acts=[(60, "email", "Applied on LinkedIn."), (44, "interview", "Hiring manager round."), (36, "interview", "Case study round."),
           (30, "email", "Rejection: they went with an internal candidate.")])

role(co="Orbit & Oak", title="Group Product Manager", team="Core Product", fam="Lead / Group PM",
     cls="catalogue", app="withdrawn", app_ago=40, origin="recruiter", channel="Recruiter outreach", score=70, conf="low",
     loc="Remote, Germany", mode="one_country", geo="ineligible", ev="“Candidates must be based in Germany.”",
     comp=(None, None, "", "month", "unknown"), domain="HR software", mandate="Lead three PMs across the core product.",
     fit="Scope fits the stretch target.", risk="Germany-only hiring.", next_step="",
     acts=[(40, "email", "Recruiter reached out."), (35, "email", "Withdrew: role requires residency in Germany.")])

role(co="Kettle Analytics", title="Product Manager, Self-serve", team="Growth", fam="Product Manager",
     cls="catalogue", app="interested", app_ago=0, origin="", channel="", score=82, conf="medium",
     loc="Remote, EU / EMEA", mode="europe", geo="eligible", ev="“Open to EU and EMEA time zones; Czech Republic is a hiring country.”",
     comp=(4200, 5200, "EUR", "month", "published"),
     domain="product analytics, PLG motion, 150 employees", mandate="Own self-serve signup, onboarding and the free-to-paid upgrade path.",
     fit="Direct match on self-serve funnels and A/B testing.", risk="Small team, so the PM does a lot of analysis work personally.",
     next_step="Tailor the CV and apply", next_in=2, acts=[(2, "note", "Looks like a strong match. Prepare application.")])

role(co="Marlow Cloud", title="Senior PM, Platform Billing", team="Billing", fam="Senior Product Manager",
     cls="catalogue", app="interested", app_ago=0, origin="", channel="", score=76, conf="medium",
     loc="Remote, EMEA", mode="europe", geo="eligible", ev="“EMEA remote; hiring entities in CZ via employer of record.”",
     comp=(5000, 6200, "EUR", "month", "published"), domain="cloud infrastructure, usage metering", mandate="Own invoicing, metering and plan changes.",
     fit="Pricing exposure helps; infrastructure depth is limited.", risk="Deep technical audience.",
     next_step="Read the engineering blog before deciding", next_in=4, acts=[])

# Researched, not yet started
role(co="Pixelmint", title="Product Manager, Creator Tools", team="Creators", fam="Product Manager", cls="catalogue", app="not_started",
     score=72, conf="medium", loc="Remote, worldwide", mode="worldwide", geo="eligible", ev="“Work from anywhere.”",
     comp=(3800, 4800, "EUR", "month", "published"), domain="design marketplace for illustrators",
     mandate="Grow creator supply and sales on the marketplace.", fit="Marketplace dynamics fit; creative domain is new.",
     risk="Revenue depends on a few top creators.")
role(co="Harbor Grid", title="Product Strategy Lead", team="Strategy", fam="Product Strategy", cls="catalogue", app="not_started",
     score=68, conf="low", loc="Prague, Czech Republic", mode="hybrid", geo="eligible", ev="“Hybrid, Prague.”",
     comp=(None, None, "", "month", "unknown"), domain="energy grid software", mandate="Own the three-year product strategy and portfolio reviews.",
     fit="Strategy scope appeals; energy domain is new.", risk="Role may be advisory without decision power.")
role(co="Zephyrly", title="Senior Product Owner", team="Mobile", fam="Product Owner", cls="catalogue", app="not_started",
     score=58, conf="low", loc="Remote, Czech Republic", mode="one_country", geo="eligible", ev="“Remote within Czech Republic.”",
     comp=(75000, 95000, "CZK", "month", "estimate"), domain="weather and outdoor app", mandate="Backlog ownership for the mobile team.",
     fit="Delivery heavy.", risk="Limited strategic scope.")
role(co="Cobalt Freight", title="Technical Program Manager", team="Engineering", fam="Project / Program Manager", cls="catalogue", app="not_started",
     score=52, conf="low", loc="Olomouc, Czech Republic", mode="hybrid", geo="eligible", ev="“Olomouc office, hybrid.”",
     comp=(90000, 115000, "CZK", "month", "estimate"), domain="freight marketplace", mandate="Coordinate delivery across five engineering teams.",
     fit="Adjacent to the main target.", risk="Coordination role with no product ownership.")
role(co="Mosswell Education", title="Senior Product Manager, Learning", team="Learning", fam="Senior Product Manager", cls="catalogue", app="not_started",
     score=77, conf="medium", loc="Remote, Europe", mode="europe", geo="eligible", ev="“Remote across Europe, including CZ.”",
     comp=(4500, 5600, "EUR", "month", "published"), domain="online learning, B2C subscription", mandate="Own the lesson experience and retention.",
     fit="Subscription and retention work maps well.", risk="Content-led business; product influence is modest.")
role(co="Ironleaf Energy", title="Product Manager, Energy Apps", team="Apps", fam="Product Manager", cls="catalogue", app="not_started",
     score=61, conf="low", loc="Olomouc, Czech Republic", mode="hybrid", geo="eligible", ev="“Hybrid in Olomouc.”",
     comp=(None, None, "", "month", "unknown"), domain="home energy monitoring", mandate="Own the consumer app for solar customers.",
     fit="Consumer app experience is relevant.", risk="Hardware dependency slows releases.")

# To verify
role(co="Skyline Mobility", title="Senior Product Manager, Rider App", team="Rider", fam="Senior Product Manager", cls="verify", app="not_started",
     score=75, conf="low", loc="Remote", mode="remote_unclear", geo="unknown", ev="Posting says only “Remote”.",
     verify_q="Is remote open to Czech residents, and which contract type is offered?", comp=(None, None, "", "month", "unknown"),
     domain="micro-mobility", mandate="Own the rider app experience.", fit="Consumer app fit.", risk="Eligibility unknown.")
role(co="Plume Studio", title="Product Manager, Collaboration", team="Collab", fam="Product Manager", cls="verify", app="not_started",
     score=70, conf="low", loc="Remote, Europe", mode="remote_unclear", geo="unknown", ev="“Europe” is mentioned in the intro; the form lists a country dropdown.",
     verify_q="Is the Czech Republic a hiring country? The country dropdown is not proof.", comp=(None, None, "", "month", "unknown"),
     domain="design collaboration", mandate="Own comments and review flows.", fit="Reasonable.", risk="Eligibility unknown.")
role(co="Vantage Ledger", title="Lead Product Manager, Treasury", team="Treasury", fam="Lead / Group PM", cls="verify", app="not_started",
     score=79, conf="low", loc="Remote, EU", mode="europe", geo="unknown", ev="“EU remote” but entity list not published.",
     verify_q="Which EU countries can the entity employ in?", comp=(5500, 7000, "EUR", "month", "published"),
     domain="corporate treasury software", mandate="Lead the treasury product area.", fit="Stretch role.", risk="Finance domain depth needed.")

# Unsuitable and archived
role(co="Granite Bank", title="Senior Product Manager, Cards", team="Cards", fam="Senior Product Manager", cls="unsuitable", app="not_started",
     score=60, conf="medium", loc="Warsaw, Poland", mode="onsite", geo="ineligible", ev="“On-site in Warsaw, relocation required.”",
     unsuitable_reason="On-site in Warsaw with no remote option.", comp=(None, None, "", "month", "unknown"),
     domain="retail bank", mandate="Cards product.", fit="Fine on paper.", risk="Location conflict.")
role(co="Helio Retail", title="Product Owner, Loyalty", team="Loyalty", fam="Product Owner", cls="unsuitable", app="not_started",
     score=48, conf="medium", loc="Madrid, Spain", mode="onsite", geo="ineligible", ev="“Fluent Spanish required; Madrid office.”",
     unsuitable_reason="Requires fluent Spanish and Madrid office presence.", comp=(None, None, "", "month", "unknown"),
     domain="retail", mandate="Loyalty product.", fit="Weak.", risk="Language and location conflict.")
role(co="Riverbend Software", title="Product Manager, Workflow", team="Workflow", fam="Product Manager", cls="archive", app="not_started",
     score=66, conf="medium", loc="Remote, Europe", mode="europe", geo="eligible", ev="“Remote Europe.”", archive_reason="Posting removed (404) on " + d(5) + ".",
     comp=(None, None, "", "month", "unknown"), domain="workflow automation", mandate="Own workflow builder.", fit="Good.", risk="Posting is gone.")


def research(r):
    c, dom = r["co"], r["domain"]
    return {
        "role_mandate": "[Employer claim] %s\n[Interpretation] Scope looks like %s." % (r["mandate"], "full product ownership" if r["fam"] != "Product Owner" else "delivery-focused ownership"),
        "requirements": "[Employer claim] 5+ years in product, comfortable with metrics and experimentation, strong written English.\n[Interpretation] Seniority matches a Senior PM.",
        "company_context": "[Employer claim] %s: %s.\n[Estimate] Fictional demo company; figures are illustrative." % (c, dom),
        "compensation_benefits": ("[Fact] Range published on the posting (%s)." % r["comp"][4]) if r["comp"][0] else "[Fact] No range published. Ask the recruiter.",
        "fit": "[Interpretation] " + r["fit"], "risks": "[Interpretation] " + r["risk"],
        "interview_prep": "Stories to prepare: an experiment that changed a roadmap, a pricing decision, a stakeholder disagreement.",
        "recruiter_questions": "What does success look like after 6 months?\nHow are priorities set between product and engineering?\nIs the range negotiable?",
        "evidence_links": "https://jobs.example.com/%s (posting)" % c.lower().replace(" ", "-").replace("&", "and"),
        "fit_provisional": True, "researched_at": d(4) + "T10:00:00",
    }


def slug(r):
    return r["co"].lower().replace(" & ", "-").replace(" ", "-")


with s.DB_LOCK, s.db() as c:
    now = s.now_iso()
    s_ = {r["key"]: json.loads(r["value"]) for r in c.execute("SELECT * FROM settings")}
    s_["targets"]["compensation_min_monthly"] = 90000
    s_["targets"]["compensation_note"] = "Demo value."
    c.execute("UPDATE settings SET value=? WHERE key='targets'", (json.dumps(s_["targets"]),))

    for i, r in enumerate(R):
        comp = r["comp"]
        added = d(r.get("app_ago", 6 + i * 2) + 3)
        url = "https://jobs.example.com/%s/%d" % (slug(r), 1000 + i)
        vals = {
            "company": r["co"], "title": r["title"], "team": r.get("team", ""), "job_url": url, "source_urls": json.dumps([url]),
            "req_id": "REQ-%d" % (2100 + i), "role_family": r["fam"], "classification": r["cls"],
            "posting_status": "closed" if r["cls"] == "archive" else "active", "location_text": r["loc"], "work_mode": r["mode"],
            "geo_eligibility": r["geo"], "geo_evidence": r["ev"], "verify_question": r.get("verify_q", ""),
            "unsuitable_reason": r.get("unsuitable_reason", ""), "archive_reason": r.get("archive_reason", ""),
            "priority_score": r["score"], "research_confidence": r["conf"],
            "priority_explanation": "Attractiveness only, not hiring odds. " + r["fit"],
            "comp_min": comp[0], "comp_max": comp[1], "comp_currency": comp[2], "comp_period": comp[3], "comp_basis": comp[4],
            "app_status": r["app"], "app_date": d(r["app_ago"]) if r["app"] not in ("not_started", "interested") else "",
            "app_origin": r.get("origin", ""), "channel": r.get("channel", ""), "next_step": r.get("next_step", ""),
            "next_step_date": fut(r["next_in"]) if r.get("next_step") and "next_in" in r else "",
            "interview_details": r.get("interview", ""), "notes": "", "date_added": added, "published_at": added,
            "last_verified": d(2), "archived_at": d(5) if r["cls"] == "archive" else "", "research": json.dumps(research(r)),
            "is_sample": 0, "created_at": now, "updated_at": now,
        }
        cols = ", ".join(vals)
        cur = c.execute("INSERT INTO opportunities(%s) VALUES (%s)" % (cols, ", ".join("?" * len(vals))), list(vals.values()))
        oid = cur.lastrowid
        c.execute("INSERT INTO activities(opp_id, date, kind, text, created_at) VALUES (?,?,?,?,?)",
                  (oid, added, "system", "Role added.", now))
        for ago, kind, text in r.get("acts", []):
            c.execute("INSERT INTO activities(opp_id, date, kind, text, created_at) VALUES (?,?,?,?,?)", (oid, d(ago), kind, text, now))
        if i < 8:  # offline copy of the posting for the active roles
            s.save_text_snapshot(c, oid, "%s\n%s\n\nAbout the role\n%s\n\nWhat we look for\n5+ years in product, data-driven, clear writer.\n\nLocation: %s" %
                                 (r["title"], r["co"], r["mandate"], r["loc"]), url, "Saved copy", r["title"])

    # Feed sources with fixture jobs. "demo_pending" jobs only appear on the next scan, so a live scan has something to find.
    def job(i, co, title, loc, mode, comp="", team="Product", posted=3, allowed=None):
        return {"ext_id": "demo-%d" % i, "company": co, "title": title, "location": loc, "work_mode": mode,
                "url": "https://jobs.example.com/%s/%d" % (co.lower().replace(" ", "-"), 5000 + i), "posted_at": d(posted),
                "description": "%s at %s. Own a product area end to end with a small cross-functional team." % (title, co),
                "comp_text": comp, "team": team, "employment": "Full-time"}

    sources = [
        ("Fixture board A (demo)", "greenhouse", {"board": "demo-a"}, [
            job(1, "Amberfield", "Senior Product Manager", "Prague, Czech Republic", "Hybrid", "CZK 100k to 130k per month", posted=2),
            job(2, "Amberfield", "Product Owner, Integrations", "Remote, Europe", "Remote", posted=5),
            job(3, "Copperwave", "Product Manager, Onboarding", "Remote, EMEA", "Remote", "EUR 4k to 5k per month", posted=1),
            job(4, "Copperwave", "Senior Product Designer", "Remote, EMEA", "Remote", posted=4),
            job(5, "Daybreak Labs", "Group Product Manager", "Berlin, Germany", "On-site", posted=8)],
         [job(6, "Amberfield", "Lead Product Manager, Platform", "Remote, Europe", "Remote", "EUR 5.5k to 6.5k per month", posted=0)]),
        ("Fixture board B (demo)", "ashby", {"board": "demo-b"}, [
            job(11, "Evergreen Mobility", "Product Manager, Rider Growth", "Olomouc, Czech Republic", "Hybrid", posted=3),
            job(12, "Foxglove", "Technical Program Manager", "Remote, Czech Republic", "Remote", posted=6),
            job(13, "Glasshouse", "Senior Product Manager, Payments", "Warsaw, Poland", "On-site", posted=9)],
         [job(14, "Foxglove", "Senior Product Manager, Data Products", "Remote, EU", "Remote", "EUR 5k to 6k per month", posted=0),
          job(15, "Glasshouse", "Product Strategy Manager", "Prague, Czech Republic", "Hybrid", posted=0)]),
        ("Remote roles feed (demo)", "himalayas", {"country": "CZ"}, [
            job(21, "Hazelnut Health", "Product Manager, Clinical Apps", "Remote, worldwide", "Remote", posted=2),
            job(22, "Inkwell", "Senior Product Manager", "Remote, US only", "Remote", posted=7)], []),
    ]
    for name, kind, cfg, shown, pending in sources:
        cfg = dict(cfg, demo_jobs=shown)
        cur = c.execute("INSERT INTO feed_sources(name, kind, config, website, enabled, created_at) VALUES (?,?,?,?,1,?)",
                        (name, kind, json.dumps(cfg), "", now))
        sid = cur.lastrowid
        c.commit()
        s.run_source(sid, "auto")
        cfg["demo_pending"] = pending
        c.execute("UPDATE feed_sources SET config=? WHERE id=?", (json.dumps(cfg), sid))

    c.execute("INSERT INTO audits(created_at, kind, title, summary, items) VALUES (?,?,?,?,?)",
              (now, "scan", "Scan: demo job list", "Inspected 12 postings across 2 boards, 1 skipped (bot wall). Coverage incomplete; skipped item not proof the role closed.",
               json.dumps([{"title": "Senior PM, Billing", "company": "Marlow Cloud", "outcome": "tracked as role"}])))

print("Demo database ready: %d roles. Start it with: python3 server.py  (http://127.0.0.1:%d)" % (len(R), s.PORT))
