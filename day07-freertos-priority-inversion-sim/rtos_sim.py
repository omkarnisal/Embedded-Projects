"""FreeRTOS-style priority inversion sim.

Three tasks, one mutex, a preemptive fixed-priority scheduler (1 tick = 1 ms):

  L  priority 1 (low)    logger: takes the mutex, writes to flash
  M  priority 2 (medium) telemetry: long CPU burst, never touches the mutex
  H  priority 3 (high)   control loop: needs the mutex, hard-ish deadline

Classic inversion: L holds the mutex, H blocks on it, and M (which H would
normally preempt instantly) keeps running because L can't get the CPU back.
H is effectively running at L's priority -- worse, it's stuck behind M.

Priority inheritance (what FreeRTOS mutexes do): while H waits, L temporarily
inherits H's priority, so M can't preempt it. L finishes, releases the mutex,
drops back to priority 1, and H runs.

Run:  python3 rtos_sim.py
"""

from dataclasses import dataclass, field


@dataclass
class Task:
    name: str
    priority: int          # higher = more important (FreeRTOS convention)
    release: int           # tick it becomes ready
    work: int              # ticks of CPU it needs in total
    # mutex behaviour: ticks of work before taking it / while holding it
    take_at: int | None = None    # take mutex after this many ticks of work
    hold_for: int = 0             # ticks of work while holding it
    done_work: int = 0
    holds_mutex: bool = False
    finished_at: int | None = None
    blocked_ticks: int = 0

    @property
    def done(self):
        return self.finished_at is not None


def default_tasks():
    return [
        Task("L logger", 1, release=0, work=12, take_at=0, hold_for=12),
        Task("M telemetry", 2, release=3, work=20),
        Task("H control", 3, release=5, work=6, take_at=0, hold_for=4),
    ]


def simulate(inheritance=True, tasks=None, max_ticks=200):
    """Run the scheduler. Returns (timeline, tasks).

    timeline[t] = name of the task that ran during tick t (or 'idle').
    """
    tasks = tasks if tasks is not None else default_tasks()
    owner = None            # task holding the mutex
    timeline = []

    def effective_priority(task):
        if inheritance and task is owner:
            waiters = [t for t in tasks
                       if not t.done and t.take_at is not None
                       and t.done_work >= t.take_at and t is not owner
                       and timeline and len(timeline) >= t.release]
            if waiters:
                return max([task.priority] + [w.priority for w in waiters])
        return task.priority

    for tick in range(max_ticks):
        if all(t.done for t in tasks):
            break
        ready = []
        for t in tasks:
            if t.done or tick < t.release:
                continue
            wants_mutex = (t.take_at is not None and not t.holds_mutex
                           and t.done_work >= t.take_at
                           and t.done_work < t.take_at + t.hold_for)
            if wants_mutex and owner is not None and owner is not t:
                t.blocked_ticks += 1
                continue
            ready.append(t)
        if not ready:
            timeline.append("idle")
            continue
        run = max(ready, key=effective_priority)
        # take the mutex at the start of the holding section
        if (run.take_at is not None and not run.holds_mutex
                and run.done_work == run.take_at and run.hold_for > 0):
            run.holds_mutex = True
            owner = run
        run.done_work += 1
        timeline.append(run.name)
        # release the mutex when the holding section is over
        if run.holds_mutex and run.done_work >= run.take_at + run.hold_for:
            run.holds_mutex = False
            if owner is run:
                owner = None
        if run.done_work >= run.work:
            run.finished_at = tick + 1
    return timeline, tasks


def report(inheritance):
    timeline, tasks = simulate(inheritance=inheritance)
    label = "WITH priority inheritance" if inheritance else "WITHOUT inheritance"
    print(f"\n{label}")
    for t in tasks:
        print(f"  {t.name:<14} prio {t.priority}  released t={t.release:>2}  "
              f"finished t={t.finished_at:>2}  blocked {t.blocked_ticks} ticks")
    # compact gantt: one char per tick
    marks = {"L logger": "L", "M telemetry": "M", "H control": "H", "idle": "."}
    print("  cpu: " + "".join(marks[n] for n in timeline))
    return timeline, tasks


if __name__ == "__main__":
    _, plain = report(inheritance=False)
    _, inherit = report(inheritance=True)
    h_plain = next(t for t in plain if t.name.startswith("H"))
    h_inh = next(t for t in inherit if t.name.startswith("H"))
    print(f"\nH control finished at t={h_plain.finished_at} without inheritance, "
          f"t={h_inh.finished_at} with it. "
          f"That gap is the inversion: M ran in between even though "
          f"H outranks it.")
