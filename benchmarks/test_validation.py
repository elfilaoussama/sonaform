"""Offline contract tests for the larger validation study."""
import os
from unittest import TestCase
from unittest.mock import patch
import random
import numpy as np

with patch.dict(os.environ, {"VAL": ".", "BENCH": ".", "NANO_DIR": "."}):
    from validation_run import route
    from validation_score import cluster_interval, audit_tokens


class ValidationTests(TestCase):
    def test_review_uses_only_confidence_and_validates_hashes(self):
        rows = [dict(id=str(i),sha256=str(i)) for i in range(8)]
        predictions = {r["id"]: dict(**r,loss=int(r["id"])) for r in rows}
        self.assertEqual([r["id"] for r in route(rows,predictions)],["7","6"])
        predictions["0"]["sha256"]="changed"
        with self.assertRaises(AssertionError):
            route(rows,predictions)

    def test_paired_cluster_resampling(self):
        rows = [dict(cluster=str(i),n=10,base=2,candidate=1) for i in range(30)]
        self.assertEqual(cluster_interval(rows),[-10.,-10.])
        rows[0]["candidate"]=4
        self.assertEqual(cluster_interval(rows),cluster_interval(rows))

    def test_token_audit(self):
        self.assertEqual(audit_tokens("en",["wasn't","12"]),
                         dict(negation=["wasn't"],digits=["12"]))
        self.assertEqual(audit_tokens("fr",["pas"])["negation"],["pas"])

    def test_snr(self):
        with patch.dict(os.environ, {"VAL":"."}):
            from validation_data import mix
        signal=np.sin(np.arange(16000)/10)*.1
        noise=np.cos(np.arange(32000)/4)*.1
        added=mix(signal,noise,random.Random(507))-signal
        self.assertAlmostEqual(10*np.log10(np.mean(signal**2)/np.mean(added**2)),10)
