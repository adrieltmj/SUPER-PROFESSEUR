"""Conservative local admission tuning; caller serializes access."""
import time


class AdaptiveAdmission:
    def __init__(self, clock=time.monotonic, cooldown=30, successes=3):
        self.clock, self.cooldown, self.successes = clock, cooldown, successes
        self.slots = 1
        self.clean = 0
        self.until = float('-inf')
        self.epoch = 0

    def capacity(self, base):
        return min(base, self.slots)

    def begin(self, base):
        if base < 2:
            self.slots = 1
            self.clean = 0
            self.epoch += 1
        return self.epoch

    def pressure(self):
        self.slots = 1
        self.clean = 0
        self.epoch += 1
        self.until = max(self.until, self.clock()+self.cooldown)

    def success(self, ticket):
        if ticket != self.epoch or self.clock() < self.until or self.slots >= 2:
            return
        self.clean += 1
        if self.clean >= self.successes:
            self.slots = 2

    def snapshot(self):
        return {'slot_ceiling': self.slots, 'clean_completions': self.clean,
                'cooldown_active': self.clock() < self.until,
                'scope': 'local_process_admission_only', 'performance_gain_measured': False}
