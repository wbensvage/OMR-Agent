"""Minimal C1 interface; symbolic reward is experimental and is NOT music accuracy."""
from __future__ import annotations

from dataclasses import dataclass

from omr_agent.env.state import ScoreState
from omr_agent.judge.symbolic import SymbolicJudge


@dataclass(frozen=True)
class Action:
    kind: str  # propose | repair | accept
    abc: str | None = None
    rule_id: str | None = None


class TranscriptionEnv:
    def __init__(self, judge=None, max_steps=8):
        self.judge = judge or SymbolicJudge()
        self.max_steps = max_steps

    def reset(self, page_images):
        self.images = list(page_images)
        if not self.images:
            raise ValueError("Empty score")
        self.state = ScoreState()
        self.index = 0
        self.steps = 0
        self.candidate = None
        self.report = None
        self.done = False
        self.accepted = []
        return self.observation()

    def observation(self):
        import copy
        return {"page": self.index, "image": None if self.done else self.images[self.index],
                "state": copy.deepcopy(self.state), "candidate": self.candidate,
                "checks": dict(self.report.checks) if self.report else {}}

    def step(self, action: Action):
        if self.done:
            raise RuntimeError("Episode finished")
        if action.kind == 'repair':
            from omr_agent.agent.operators import apply_operator
            if self.candidate is None or action.rule_id is None:
                raise ValueError('A candidate and rule ID are required')
            repaired,log=apply_operator(self.candidate,action.rule_id)
            observation,reward,done,info=self.step(Action('propose',repaired))
            info['repair_log']=log
            return observation,reward,done,info
        if action.kind == "propose":
            if not action.abc or not action.abc.strip():
                raise ValueError("Empty candidate")
            report = self.judge.judge(action.abc, image=self.images[self.index], state=self.state)
            # Expose components; do not silently equate validity with correctness.
            reward = {"symbolic_delta": self.report.score-report.score if self.report else 0.,
                      "parse_failure": report.checks.get("parse_fail", 0.), "action_cost": -1.}
            self.candidate, self.report = action.abc, report
            self.steps += 1
        elif action.kind == "accept":
            if self.report is None or self.report.checks.get("parse_fail", 0):
                raise ValueError("A readable candidate is required")
            self.state.observe(self.candidate)
            self.accepted.append(self.candidate)
            self.index += 1
            self.steps = 0
            self.candidate = self.report = None
            self.done = self.index == len(self.images)
            reward = {"accepted": 1.}
        else:
            raise ValueError(action.kind)
        truncated = self.steps >= self.max_steps
        if truncated:
            self.done = True
        return self.observation(), reward, self.done, {"truncated": truncated}
