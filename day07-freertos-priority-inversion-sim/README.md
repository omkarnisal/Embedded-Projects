# day 7 — freertos priority inversion sim

Three tasks, one mutex, a preemptive fixed-priority scheduler:

- **L logger** (priority 1) takes the mutex, writes to flash (12 ticks)
- **M telemetry** (priority 2) arrives at t=3 with a long CPU burst (20 ticks), never touches the mutex
- **H control** (priority 3) arrives at t=5, needs the mutex

Without priority inheritance, M preempts L, so L can't release the mutex and
H — the highest-priority task — blocks for 27 ticks and finishes at t=38.
With inheritance (what FreeRTOS mutexes do), L temporarily runs at H's
priority while H waits, M can't preempt it, and H finishes at t=20.
Same total CPU either way; inheritance only changes who waits.

That's also the practical rule: use a mutex, not a binary semaphore, to guard
a shared resource — binary semaphores don't do priority inheritance.

## Run

```bash
python3 rtos_sim.py          # prints both scenarios + CPU gantt
python3 -m unittest -v       # 9 tests
```

Live dashboard: https://omkarnisal.github.io/Embedded-Projects/day07-freertos-priority-inversion-sim/
(toggle inheritance on/off, drag M's burst length, watch H's blocked time)
