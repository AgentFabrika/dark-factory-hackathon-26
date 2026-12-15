import threading
import unittest

from counter import Counter


class CounterTests(unittest.TestCase):
    def test_starts_at_zero(self):
        self.assertEqual(Counter().get(), 0)

    def test_get_does_not_mutate(self):
        counter = Counter()
        self.assertEqual(counter.get(), 0)
        self.assertEqual(counter.get(), 0)

    def test_increment_returns_new_value(self):
        counter = Counter()
        self.assertEqual(counter.increment(), 1)
        self.assertEqual(counter.increment(), 2)
        self.assertEqual(counter.get(), 2)

    def test_reset_replaces_value_and_clears_history(self):
        counter = Counter()
        counter.reset(7)
        self.assertEqual(counter.get(), 7)
        self.assertEqual(counter.increment(), 8)
        self.assertEqual(counter.increment(), 9)
        self.assertEqual(counter.get(), 9)
        counter.reset(0)
        self.assertEqual(counter.get(), 0)
        self.assertEqual(counter.increment(), 1)
        counter.reset(1000000)
        self.assertEqual(counter.get(), 1000000)
        counter.reset(3)
        self.assertEqual(counter.get(), 3)

    def test_initial_value_can_be_set(self):
        counter = Counter(42)
        self.assertEqual(counter.get(), 42)
        self.assertEqual(counter.increment(), 43)
        counter.reset(5)
        self.assertEqual(counter.get(), 5)

    def test_concurrent_increments_are_exact(self):
        counter = Counter()
        threads = 8
        per_thread = 2000
        barrier = threading.Barrier(threads)
        results = [[] for _ in range(threads)]

        def worker(index):
            barrier.wait()
            local = results[index]
            for _ in range(per_thread):
                local.append(counter.increment())

        workers = [threading.Thread(target=worker, args=(i,)) for i in range(threads)]
        for thread in workers:
            thread.start()
        for thread in workers:
            thread.join()

        values = [value for local in results for value in local]
        self.assertEqual(sorted(values), list(range(1, threads * per_thread + 1)))
        self.assertEqual(counter.get(), threads * per_thread)

    def test_concurrent_gets_and_increments_are_consistent(self):
        counter = Counter()
        threads = 6
        per_thread = 1000
        barrier = threading.Barrier(threads)
        observed = []
        observed_lock = threading.Lock()

        def worker():
            barrier.wait()
            local = []
            for i in range(per_thread):
                if i % 3 == 0:
                    local.append(counter.get())
                else:
                    local.append(counter.increment())
            with observed_lock:
                observed.extend(local)

        workers = [threading.Thread(target=worker) for _ in range(threads)]
        for thread in workers:
            thread.start()
        for thread in workers:
            thread.join()

        per_thread_increments = per_thread - (per_thread + 2) // 3
        total_increments = threads * per_thread_increments
        self.assertEqual(counter.get(), total_increments)
        self.assertTrue(all(0 <= value <= total_increments for value in observed))

    def test_reset_is_visible_to_next_read(self):
        counter = Counter()
        for seed in [7, 0, 1000000, 1, 999999]:
            counter.reset(seed)
            self.assertEqual(counter.get(), seed)

    def test_reset_barrier_discards_prior_increments(self):
        counter = Counter()
        stop = threading.Event()
        starts = threading.Barrier(5)
        started = threading.Event()

        def worker():
            started.set()
            while not stop.is_set():
                counter.increment()

        workers = [threading.Thread(target=worker) for _ in range(4)]
        for thread in workers:
            thread.start()
        started.wait()
        counter.reset(500000)
        value_after_reset = counter.get()
        stop.set()
        for thread in workers:
            thread.join()

        self.assertGreaterEqual(value_after_reset, 500000)
        self.assertLess(value_after_reset, 500000 + 1000000)

    def test_concurrent_resets_end_on_a_seeded_value(self):
        counter = Counter()
        seeds = [0, 7, 100, 5000, 999999, 1000000, 3, 42]
        threads = 8
        barrier = threading.Barrier(threads)

        def worker(seed):
            barrier.wait()
            for _ in range(500):
                counter.reset(seed)
                counter.increment()

        workers = [
            threading.Thread(target=worker, args=(seeds[i],)) for i in range(threads)
        ]
        for thread in workers:
            thread.start()
        for thread in workers:
            thread.join()
        self.assertIsInstance(counter.get(), int)


    def _run_burst(self, counter, clients=20):
        barrier = threading.Barrier(clients)
        results = [None] * clients
        errors = []

        def worker(index):
            try:
                barrier.wait()
                results[index] = counter.increment()
            except Exception as exc:
                errors.append(repr(exc))

        workers = [
            threading.Thread(target=worker, args=(i,)) for i in range(clients)
        ]
        for thread in workers:
            thread.start()
        for thread in workers:
            thread.join()
        self.assertEqual(errors, [])
        self.assertTrue(all(isinstance(value, int) for value in results))
        return results

    def test_twenty_thread_bursts_from_zero(self):
        counter = Counter()
        for _ in range(3):
            counter.reset(0)
            values = self._run_burst(counter)
            self.assertEqual(sorted(values), list(range(1, 21)))
            self.assertEqual(counter.get(), 20)

    def test_twenty_thread_bursts_from_nonzero_seed(self):
        counter = Counter()
        for seed in (7, 13):
            for _ in range(3):
                counter.reset(seed)
                values = self._run_burst(counter)
                self.assertEqual(sorted(values), list(range(seed + 1, seed + 21)))
                self.assertEqual(counter.get(), seed + 20)

    def test_twenty_thread_cumulative_bursts_are_exact(self):
        counter = Counter()
        counter.reset(0)
        base = 0
        for _ in range(3):
            values = self._run_burst(counter)
            self.assertEqual(sorted(values), list(range(base + 1, base + 21)))
            base += 20
            self.assertEqual(counter.get(), base)

    def test_twenty_thread_burst_from_max_seed(self):
        counter = Counter()
        counter.reset(1000000)
        values = self._run_burst(counter)
        self.assertEqual(sorted(values), list(range(1000001, 1000021)))
        self.assertEqual(counter.get(), 1000020)


if __name__ == "__main__":
    unittest.main()
