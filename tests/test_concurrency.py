import threading
import unittest
from tests.helpers import ProxyTestCase, make_request


class TestConcurrency(ProxyTestCase):
    def test_identical_concurrent_requests_execute_once(self):  # TEST 5
        n = 10
        tokens = []
        for i in range(n):
            req = make_request(f"REQ{i}")
            tokens.append((req, self.proxy.authorize("agent-1", req)))
        results, barrier = [], threading.Barrier(n)

        def worker(req, tok):
            barrier.wait()  # release all threads at the same moment
            results.append(self.proxy.execute("agent-1", req, tok))

        threads = [threading.Thread(target=worker, args=t) for t in tokens]
        [t.start() for t in threads]
        [t.join() for t in threads]
        executed = [r for r in results if r.get("final_decision") == "EXECUTED"]
        self.assertEqual(len(results), n)
        self.assertEqual(len(executed), 1)
        self.assertEqual(self.proxy.stats()["cloud_resources"], 1)
        self.assertEqual(self.proxy.stats()["transactions"], 1)

    def test_same_token_used_concurrently_only_once(self):
        req = make_request("REQ1")
        token = self.proxy.authorize("agent-1", req)
        n, results, barrier = 8, [], threading.Barrier(8)

        def worker():
            barrier.wait()
            results.append(self.proxy.execute("agent-1", req, token))
        ts = [threading.Thread(target=worker) for _ in range(n)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(sum(1 for r in results if r.get("final_decision") == "EXECUTED"), 1)
        self.assertEqual(self.proxy.stats()["cloud_resources"], 1)


if __name__ == "__main__":
    unittest.main()
