"""Unit tests using mocked Ollama responses, no downloads or real GPU required."""
import unittest
from unittest.mock import patch
import benchmark as b


class Tests(unittest.TestCase):
    def test_math(self):
        self.assertAlmostEqual(b.rate(209, 3410000000), 61.29, places=2)
        self.assertIsNone(b.rate(5, 0))
        self.assertEqual(b.placement({"size":100, "size_vram":81}),81)
        self.assertEqual(b.max_context({"model_info":{"general.architecture":"example", "example.context_length":32768}}),32768)
        self.assertEqual(b.summarize([{"phase":"warm","decode_rate":x} for x in [60,70,80]])["warm_median_decode_rate"],70)

    def test_cloud_rejected(self):
        with self.assertRaises(ValueError):
            b.local_metadata({"name":"model:cloud","size":1}, {"model_info":{"a":1}})
        with self.assertRaises(ValueError):
            b.local_metadata({"name":"model","size":1}, {"remote_host":"example","model_info":{"a":1}})

    def case(self, actual):
        active = []
        calls = []
        def fake(path, payload=None, timeout=20):
            if path == "/api/ps":
                return {"models":active.copy()}
            calls.append(payload)
            if payload.get("keep_alive") == 0:
                active.clear()
                return {"done":True}
            active[:] = [{"name":"model:tag","size":100,"size_vram":100,"context_length":actual}]
            return {"done":True, "done_reason":"stop","response":"test","eval_count":100,"eval_duration":2000000000}
        with patch.object(b,"api",side_effect=fake), patch.object(b,"check_headroom"), patch.object(b,"gpu_sample",return_value=None), patch.object(b,"available_ram",return_value=4*b.GIB):
            result = b.run_case("model:tag",4096,"prompt",{"capabilities":["thinking"]},3,20,[],0)
        self.assertEqual(calls[-1]["keep_alive"],0)
        self.assertEqual(calls[0]["think"],False)
        return result

    def test_cold_warm(self):
        result=self.case(4096)
        self.assertEqual(result["status"],"ok")
        self.assertEqual([r["phase"] for r in result["runs"]],["cold","warm","warm","warm"])
        self.assertEqual(result["summary"]["warm_median_decode_rate"],50)

    def test_wrong_context(self):
        result=self.case(2048)
        self.assertEqual(result["status"],"error")
        self.assertEqual(len(result["runs"]),1)


if __name__ == "__main__":
    unittest.main()
