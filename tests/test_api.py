"""Integration tests for the MPLADS Insight FastAPI REST service."""

from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from backend.main import app


class TestAuditApi(unittest.TestCase):
    """End-to-end tests against FastAPI TestClient using UP scored artifacts."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._ctx = TestClient(app)
        cls.client = cls._ctx.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._ctx.__exit__(None, None, None)

    def test_health_and_overview(self) -> None:
        r_health = self.client.get("/api/health")
        self.assertEqual(r_health.status_code, 200)
        health = r_health.json()
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["works_loaded"], 16764)
        self.assertEqual(health["transactions_loaded"], 20226)

        r_ov = self.client.get("/api/overview")
        self.assertEqual(r_ov.status_code, 200)
        ov = r_ov.json()
        self.assertEqual(ov["total_works"], 16764)
        self.assertEqual(ov["matched_works"], 13859)
        self.assertEqual(len(ov["top_hhi_idas"]), 10)
        self.assertEqual(set(ov["risk_tier_counts"].keys()), {"Critical", "High", "Medium", "Low"})
        labels = {b["threshold_label"] for b in ov["threshold_bins"]}
        self.assertEqual(labels, {"5L", "10L", "25L"})

    def test_works_filtering_pagination_and_dossier(self) -> None:
        r_list = self.client.get("/api/works", params={"risk_tier": "Critical", "search": "141045", "page": 1, "page_size": 10})
        self.assertEqual(r_list.status_code, 200)
        page = r_list.json()
        self.assertGreaterEqual(page["total"], 1)
        self.assertEqual(page["items"][0]["work_id"], "WS/MP18201/2024-2025/141045")

        r_dossier = self.client.get("/api/works/WS/MP18201/2024-2025/141045")
        self.assertEqual(r_dossier.status_code, 200)
        dossier = r_dossier.json()
        self.assertEqual(dossier["work_id"], "WS/MP18201/2024-2025/141045")
        self.assertGreater(len(dossier["top_reasons"]), 0)
        self.assertGreater(len(dossier["transactions"]), 0)
        self.assertIn("peer_benchmarks", dossier)

        r_404 = self.client.get("/api/works/WS/MP999/2025-2026/000000")
        self.assertEqual(r_404.status_code, 404)

    def test_network_endpoint(self) -> None:
        r_net = self.client.get("/api/network", params={"constituency": "AONLA", "limit": 20})
        self.assertEqual(r_net.status_code, 200)
        net = r_net.json()
        self.assertGreater(len(net["nodes"]), 0)
        self.assertGreater(len(net["edges"]), 0)
        self.assertGreater(len(net["top_triads"]), 0)
        self.assertGreater(len(net["vendor_shares"]), 0)
        self.assertGreater(net["slice_hhi"], 0.0)

    def test_realtime_score_endpoint(self) -> None:
        baseline_payload = {
            "sanction_amount": 300000,
            "total_disbursed": 300000,
            "payment_count": 2,
            "exact_dup_tx_count": 0,
            "max_same_day_vendor_batch_size": 1,
            "ida_vendor_hhi": 1200,
            "constituency_vendor_hhi": 1200,
            "primary_vendor_ida_spend_share": 0.08,
            "mp_vendor_repeat_spend_share": 0.10,
        }
        high_risk_payload = {
            "sanction_amount": 2495000,
            "total_disbursed": 2495000,
            "payment_count": 1,
            "exact_dup_tx_count": 12,
            "max_same_day_vendor_batch_size": 10,
            "ida_vendor_hhi": 9200,
            "constituency_vendor_hhi": 8500,
            "primary_vendor_ida_spend_share": 0.90,
            "mp_vendor_repeat_spend_share": 0.75,
        }
        r_base = self.client.post("/api/score", json=baseline_payload)
        r_high = self.client.post("/api/score", json=high_risk_payload)
        self.assertEqual(r_base.status_code, 200)
        self.assertEqual(r_high.status_code, 200)

        base_res = r_base.json()
        high_res = r_high.json()
        self.assertGreaterEqual(base_res["composite_risk_score"], 0.0)
        self.assertLessEqual(high_res["composite_risk_score"], 100.0)
        self.assertGreater(high_res["composite_risk_score"], base_res["composite_risk_score"])
        self.assertGreater(len(high_res["top_reasons"]), 0)


if __name__ == "__main__":
    unittest.main()
