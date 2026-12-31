import unittest
from rtos_sim import simulate, default_tasks, Task


def by_name(tasks, prefix):
    return next(t for t in tasks if t.name.startswith(prefix))


class TestPriorityInversion(unittest.TestCase):
    def test_all_tasks_finish(self):
        for inh in (False, True):
            _, tasks = simulate(inheritance=inh)
            self.assertTrue(all(t.done for t in tasks))

    def test_inversion_without_inheritance(self):
        # M runs while H (higher priority) is blocked on L's mutex
        timeline, tasks = simulate(inheritance=False)
        h = by_name(tasks, "H")
        self.assertGreater(h.blocked_ticks, 0)
        # M gets CPU after H's release, before H ever runs
        after_h_release = timeline[h.release:]
        self.assertIn("M telemetry", after_h_release[:after_h_release.index("H control")])

    def test_inheritance_helps_high_task(self):
        _, plain = simulate(inheritance=False)
        _, inherit = simulate(inheritance=True)
        self.assertLess(by_name(inherit, "H").finished_at,
                        by_name(plain, "H").finished_at)
        self.assertLess(by_name(inherit, "H").blocked_ticks,
                        by_name(plain, "H").blocked_ticks)

    def test_no_inversion_without_medium_task(self):
        # remove M: H only waits for L's remaining critical section
        tasks = [t for t in default_tasks() if not t.name.startswith("M")]
        _, tasks = simulate(inheritance=False, tasks=tasks)
        h, l = by_name(tasks, "H"), by_name(tasks, "L")
        self.assertEqual(h.blocked_ticks, l.work - h.release)

    def test_high_task_preempts_when_no_mutex(self):
        tasks = [Task("L logger", 1, release=0, work=10),
                 Task("H control", 3, release=2, work=3)]
        timeline, tasks = simulate(tasks=tasks)
        self.assertEqual(timeline[2:5], ["H control"] * 3)
        self.assertEqual(by_name(tasks, "H").finished_at, 5)

    def test_mutex_is_exclusive(self):
        # H never runs its holding section while L still holds the mutex:
        # L must finish (it holds for its whole work) before H starts
        timeline, tasks = simulate(inheritance=True)
        self.assertLess(timeline.index("H control"),
                        len(timeline))  # sanity
        l_last = max(i for i, n in enumerate(timeline) if n == "L logger")
        h_first = timeline.index("H control")
        self.assertLess(l_last, h_first)

    def test_medium_task_still_completes_same_work(self):
        for inh in (False, True):
            timeline, _ = simulate(inheritance=inh)
            self.assertEqual(timeline.count("M telemetry"), 20)
            self.assertEqual(timeline.count("L logger"), 12)
            self.assertEqual(timeline.count("H control"), 6)

    def test_inheritance_does_not_change_total_cpu(self):
        plain, _ = simulate(inheritance=False)
        inherit, _ = simulate(inheritance=True)
        self.assertEqual(len(plain), len(inherit))

    def test_exact_finish_times(self):
        _, plain = simulate(inheritance=False)
        _, inherit = simulate(inheritance=True)
        self.assertEqual(by_name(plain, "H").finished_at, 38)
        self.assertEqual(by_name(inherit, "H").finished_at, 20)


if __name__ == "__main__":
    unittest.main()
