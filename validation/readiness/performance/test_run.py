#!/usr/bin/env python3
"""Check benchmark accounting and drift detection without comparing elapsed times across hosts."""
from copy import deepcopy
import json
import unittest

from run import CASES, HERE, JVM, metrics, summarize, verify


class PerformanceTests(unittest.TestCase):
    def test_nearest_rank_and_throughput(self):
        stats = metrics([i * 1_000_000 for i in range(20, 0, -1)])
        self.assertEqual(stats, {"calls": 20, "totalNs": 210_000_000, "p50Ns": 10_000_000,
                                  "p95Ns": 19_000_000, "maxNs": 20_000_000, "callsPerSecond": 95.238})
        self.assertEqual(metrics([3, 2, 1])["p50Ns"], 2)

    def test_invalid_timing(self):
        for values in ([], [0], [-1, 2], [True], [2.5]):
            with self.assertRaises(ValueError):
                metrics(values)

    @staticmethod
    def run_data(ns):
        return {"warmup": 100, "samples": 200, "collections": 0, "runtime": {},
                "cases": {name: {"bytes": {"input": 1}, "allocatedBytes": 2000,
                                 "elapsedNs": [ns] * 200} for name in CASES}}

    def test_pool_samples_across_jvms(self):
        runs = [self.run_data(ns) for ns in (1, 2, 30)]
        case = summarize(runs, False)["cases"]["forward"]
        self.assertEqual(case["p50NsByJvm"], [1, 2, 30])
        self.assertEqual((case["calls"], case["p50Ns"], case["p95Ns"]), (600, 2, 30))
        self.assertEqual(case["meanThreadAllocatedBytes"], 10)

    def test_missing_or_divergent_measurements(self):
        runs = [self.run_data(3) for _ in range(3)]
        with self.assertRaises(ValueError):
            summarize(runs[:-1], False)
        for field, value in (("elapsedNs", [1]), ("allocatedBytes", 0), ("bytes", {"input": 2})):
            changed = deepcopy(runs)
            changed[2]["cases"]["response-64"][field] = value
            with self.assertRaises(ValueError):
                summarize(changed, False)

    def test_only_stable_contracts_are_compared(self):
        sample = json.loads((HERE / "evidence.json").read_bytes())
        changed = deepcopy(sample)
        changed["cases"]["inspect"]["p95Ns"] *= 2
        verify(changed, sample)
        for field in ("inputSha256", "outputSha256"):
            changed = deepcopy(sample)
            changed["cases"]["inspect"]["bytes"][field] = "0" * 64
            with self.assertRaises(ValueError):
                verify(changed, sample)
        with self.assertRaises(ValueError):
            verify(dict(sample, coreLockSha256="0" * 64), sample)
        with self.assertRaises(ValueError):
            verify(dict(sample, cases={}), sample)

    def test_reference_sample(self):
        sample = json.loads((HERE / "evidence.json").read_bytes())
        self.assertEqual(sample["mode"], "sample")
        self.assertEqual(sample["javaOptions"], JVM)
        self.assertEqual(len(sample["collectionsByJvm"]), 3)
        self.assertEqual(tuple(sample["cases"]), CASES)
        for case in sample["cases"].values():
            self.assertEqual(case["calls"], 600)
            self.assertTrue(0 < case["p50Ns"] <= case["p95Ns"] <= case["maxNs"] <= case["totalNs"])
            self.assertEqual(case["callsPerSecond"], round(case["calls"] * 1e9 / case["totalNs"], 3))
            self.assertGreater(case["meanThreadAllocatedBytes"], 0)
            for field in ("inputSha256", "outputSha256"):
                self.assertRegex(case["bytes"][field], r"^[0-9a-f]{64}$")
        cases = sample["cases"]
        self.assertEqual(cases["response-new-plan"]["bytes"], cases["response-2"]["bytes"])


if __name__ == "__main__":
    unittest.main()
