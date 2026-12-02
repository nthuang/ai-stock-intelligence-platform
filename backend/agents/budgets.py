"""Atomic in-process request reservations; persistent provider quotas are separate."""
from threading import Lock
from time import monotonic
from backend.agents.state import Limits, Usage


class BudgetExceeded(RuntimeError):
    pass


class Budget:
    def __init__(self, limits: Limits, clock=monotonic, *, journal=None, started_at=None, cancel=None):
        self.limits = limits.model_copy(deep=True)
        self.usage = Usage()
        self.clock = clock
        self.started = clock()
        self.lock = Lock()
        self.journal=journal
        self.cancel=cancel
        if journal is not None:
            from datetime import datetime,timezone
            self.usage=journal.initialize(limits,started_at)
            self.started-=max(0.,(datetime.now(timezone.utc)-started_at).total_seconds())

    def check_deadline(self):
        if self.cancel is not None and self.cancel.is_set():
            raise BudgetExceeded('Research client disconnected or interrupted')
        if self.clock() - self.started >= self.limits.seconds:
            raise BudgetExceeded('Research deadline reached')

    def reserve(self, domain, *, tool=False, llm=False, news=False, slot=None):
        with self.lock:
            self.check_deadline()
            if self.journal is not None:
                self.usage=self.journal.reserve(domain,tool=tool,llm=llm,news=news,slot=slot)
                return
            if self.usage.steps >= self.limits.steps:
                raise BudgetExceeded('Execution step limit reached')
            if tool and (self.usage.tool_calls >= self.limits.tool_calls or
                         self.usage.per_domain.get(domain, 0) >= self.limits.calls_per_domain):
                raise BudgetExceeded('Tool call limit reached')
            if llm and self.usage.llm_calls >= self.limits.llm_calls:
                raise BudgetExceeded('Model call limit reached')
            if news and self.usage.news_calls >= self.limits.news_calls:
                raise BudgetExceeded('News provider call limit reached')
            self.usage.news_calls += int(news)
            self.usage.steps += 1
            if tool:
                self.usage.tool_calls += 1
                self.usage.per_domain[domain] = self.usage.per_domain.get(domain, 0) + 1
            if llm:
                self.usage.llm_calls += 1

    def remaining(self):
        return max(0., self.limits.seconds - (self.clock() - self.started))

    def add_tokens(self, count):
        with self.lock:
            if self.journal is not None:
                self.usage=self.journal.add_tokens(count)
            else:
                self.usage.tokens += max(0, int(count))
