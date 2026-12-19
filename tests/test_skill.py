"""Offline tests for the HAL Open Archives Scraper agent skill package."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "hal-open-archives-scraper"
SKILL_MD = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts" / "query_hal_open_archives.py"
ACTOR_URL = "https://apify.com/benthepythondev/hal-open-archives-scraper"

sys.path.insert(0, str(SKILL_DIR / "scripts"))
import query_hal_open_archives as q  # noqa: E402


class FrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.text = SKILL_MD.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", self.text, re.S)
        self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
        self.meta = {}
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            self.meta[key.strip()] = value.strip()
        self.body = m.group(2)

    def test_name_format(self):
        self.assertEqual(self.meta.get("name"), "hal-open-archives-scraper")
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(self.meta["name"]), 64)

    def test_description(self):
        desc = self.meta.get("description", "")
        self.assertTrue(20 <= len(desc) <= 1024, len(desc))
        for word in ("HAL", "CNRS", "Apify", "theses", "preprints"):
            self.assertIn(word, desc)

    def test_progressive_disclosure(self):
        self.assertLess(len(self.text.splitlines()), 220)
        self.assertIn("references/actor-inputs.md", self.body)
        self.assertIn("references/output-fields.md", self.body)
        self.assertIn("references/hal-api.md", self.body)
        self.assertIn("examples/real-sample-output.json", self.body)

    def test_public_prose_hygiene(self):
        for path in [
            SKILL_MD, ROOT / "README.md", ROOT / "llms.txt",
            SKILL_DIR / "references" / "actor-inputs.md",
            SKILL_DIR / "references" / "output-fields.md",
            SKILL_DIR / "references" / "hal-api.md",
        ]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"em dash in {path.name}")
            self.assertNotIn("\u2013", text, f"en dash in {path.name}")
            self.assertNotIn("github.io", text)
            self.assertNotIn("stripe.com", text)
            self.assertNotIn("gumroad", text)
            self.assertNotIn("rapidapi", text.lower())
            self.assertNotIn("paypal.com", text.lower())

    def test_attribution_and_cost(self):
        self.assertIn(ACTOR_URL, self.text)
        self.assertIn("0.002", self.text)
        self.assertIn("maxTotalChargeUsd", self.text)
        self.assertIn("maxResults", self.text)
        self.assertIn("query", self.text)

    def test_documented_input_traps(self):
        refs = (SKILL_DIR / "references" / "actor-inputs.md").read_text(encoding="utf-8")
        api = (SKILL_DIR / "references" / "hal-api.md").read_text(encoding="utf-8")
        out = (SKILL_DIR / "references" / "output-fields.md").read_text(encoding="utf-8")
        for text in (self.body, refs, (ROOT / "README.md").read_text(encoding="utf-8")):
            self.assertIn("maxResults", text)
            self.assertIn("query", text)
        self.assertIn("unfiltered archive", refs)
        self.assertIn("whitespace-only", refs)
        self.assertIn("returned no matching records", refs)
        self.assertIn("halId_s:halshs-00910707v1", api)
        self.assertIn("halId_s:halshs-00910707", api)
        self.assertIn("docType_s:THESE", api)
        self.assertIn("cursorMark", api)
        self.assertIn("document_id", out)
        self.assertIn("publication_url", out)
        self.assertIn("null", out)


class ScriptTests(unittest.TestCase):
    def args(self, **over):
        base = dict(
            query="climate", max_results=10, contains="", url_host="",
            document_id="", max_charge_usd=None, timeout=300, token=None,
            dry_run=True, output=None,
        )
        base.update(over)
        return argparse.Namespace(**base)

    def test_payload_and_validation(self):
        self.assertEqual(q.build_payload(self.args()), {"query": "climate", "maxResults": 10})
        self.assertEqual(q.build_payload(self.args(query=" docType_s:THESE ", max_results=1)),
                         {"query": "docType_s:THESE", "maxResults": 1})
        self.assertEqual(q.build_payload(self.args(max_results=1000))["maxResults"], 1000)
        with self.assertRaises(ValueError):
            q.build_payload(self.args(max_results=0))
        with self.assertRaises(ValueError):
            q.build_payload(self.args(max_results=1001))
        with self.assertRaises(ValueError):
            q.build_payload(self.args(query=""))
        with self.assertRaises(ValueError):
            q.build_payload(self.args(query="   "))

    def test_cost_cap(self):
        self.assertEqual(q.cost_cap({"maxResults": 10}, None), 0.02005)
        self.assertEqual(q.cost_cap({"maxResults": 1}, None), 0.00205)
        self.assertEqual(q.cost_cap({"maxResults": 3}, None), 0.00605)
        self.assertEqual(q.cost_cap({"maxResults": 1000}, None), 2.00005)
        self.assertEqual(q.cost_cap({"maxResults": 10}, 0.05), 0.05)
        with self.assertRaises(ValueError):
            q.cost_cap({"maxResults": 10}, 0)
        with self.assertRaises(ValueError):
            q.cost_cap({"maxResults": 10}, -1)

    def test_dry_run_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", "climate", "--max-results", "5", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertTrue(out["dry_run"])
        self.assertEqual(out["body"], {"query": "climate", "maxResults": 5})
        self.assertEqual(out["max_total_charge_usd"], 0.01005)
        self.assertEqual(out["estimated_cost_usd"], 0.01005)
        self.assertNotIn("APIFY_TOKEN=", proc.stdout)
        self.assertNotIn("Bearer ey", proc.stdout)
        self.assertIn("whitespace-only", out["note"])

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", 'docType_s:THESE AND "machine learning"',
             "--max-results", "3", "--url-host", "theses.hal.science",
             "--contains", "privacy", "--document-id", "3592540", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {
            "query": 'docType_s:THESE AND "machine learning"', "maxResults": 3,
        })
        self.assertEqual(out["max_total_charge_usd"], 0.00605)
        self.assertEqual(out["local_filters"], {
            "contains": "privacy", "url_host": "theses.hal.science", "document_id": "3592540",
        })

    def test_empty_query_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", "   ", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("non-empty", proc.stderr)

    def test_invalid_max_results_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", "climate", "--max-results", "1001", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("between 1 and 1000", proc.stderr)

    def test_missing_token_exits_2(self):
        env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", "climate", "--max-results", "1"],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("APIFY_TOKEN", proc.stderr)

    def test_local_filters(self):
        rows = [
            {"document_id": "922600",
             "label": "Hachani Samir. Contrôle par les pairs. ⟨tel-00922600⟩",
             "publication_url": "https://theses.hal.science/tel-00922600v1"},
            {"document_id": "1815122",
             "label": "Hanae Lrhoul. Production scientifique. ⟨tel-01815122⟩",
             "publication_url": "https://theses.hal.science/tel-01815122v1"},
            {"document_id": "5228972",
             "label": "R Balaram. Derailment and Wrath of Climate in India. ⟨hal-05228972⟩",
             "publication_url": "https://hal.science/hal-05228972v1"},
            {"document_id": "1057111",
             "label": "G. Gogoladze. DBAASP: Database of Antimicrobial Activity. ⟨hal-01057111⟩",
             "publication_url": "https://hal.science/hal-01057111v1"},
        ]
        self.assertEqual([r["document_id"] for r in q.local_filters(rows, contains="pairs")],
                         ["922600"])
        self.assertEqual([r["document_id"] for r in q.local_filters(rows, contains="CLIMATE")],
                         ["5228972"])
        self.assertEqual([r["document_id"] for r in q.local_filters(rows, url_host="theses.hal.science")],
                         ["922600", "1815122"])
        self.assertEqual([r["document_id"] for r in q.local_filters(rows, url_host="hal.science")],
                         ["5228972", "1057111"])
        self.assertEqual([r["document_id"] for r in q.local_filters(rows, document_id="1815122")],
                         ["1815122"])
        self.assertEqual([r["document_id"] for r in q.local_filters(
            rows, url_host="theses.hal.science", contains="Lrhoul", document_id="1815122")],
            ["1815122"])
        self.assertEqual(q.local_filters(rows, contains="no-such-text"), [])


class BundleTests(unittest.TestCase):
    def test_snapshot_contract(self):
        snap = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snap["actor"], "benthepythondev/hal-open-archives-scraper")
        self.assertEqual(snap["store_url"], ACTOR_URL)
        self.assertEqual(snap["actor_id"], "DUsn0zc8FGIAzIP59")
        prices = {e["event"]: e["price_usd"] for e in snap["pricing_events"]}
        self.assertEqual(prices.get("apify-default-dataset-item"), 0.002)
        self.assertEqual(prices.get("apify-actor-start"), 0.00005)

    def test_sample_output(self):
        rows = json.loads(
            (SKILL_DIR / "examples" / "real-sample-output.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["document_id"], "922600")
        self.assertEqual(rows[1]["document_id"], "1815122")
        required = {"document_id", "label", "publication_url", "source", "scraped_at"}
        for row in rows:
            self.assertEqual(set(row), required)
            self.assertEqual(row["source"], "HAL Open Science")
            self.assertTrue(row["publication_url"].startswith("https://theses.hal.science/tel-"))
            self.assertTrue(row["publication_url"].endswith("v1"))
            self.assertIn("⟨", row["label"])
            self.assertTrue(row["scraped_at"].endswith("+00:00"))

    def test_input_example(self):
        inp = json.loads(
            (SKILL_DIR / "examples" / "input-theses.json").read_text(encoding="utf-8")
        )
        self.assertEqual(inp, {"query": 'docType_s:THESE AND "open access"', "maxResults": 2})

    def test_docs_install_and_links(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for text in (readme, llms):
            self.assertIn("npx skills add benthepythondev00/hal-open-archives-scraper-skill", text)
            self.assertIn(ACTOR_URL, text)
            self.assertIn("https://mcp.apify.com/?tools=benthepythondev/hal-open-archives-scraper", text)

    def test_no_prohibited_links_in_bundle(self):
        bad = ("github.io", "stripe.com", "gumroad.com", "rapidapi.com", "paypal.com",
               "api.market", "whop.com")
        for path in ROOT.rglob("*"):
            if not path.is_file() or "tests" in path.parts or path.suffix == ".pyc":
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for needle in bad:
                self.assertNotIn(needle, text, f"{needle} in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
