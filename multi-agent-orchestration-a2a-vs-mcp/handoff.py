"""A task slip for work between agents, and the checks a coordinator makes when a result comes back."""
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class Task(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    customer: str
    assigned_to: str
    goal: str
    plan_version: int
    due: float


class Result(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: str
    customer: str
    plan_version: int
    status: Literal["done", "failed", "needs input"]
    price: float | None = Field(default=None, gt=0, le=20_000)
    note: str = Field(default="", max_length=300)


@dataclass
class Coordinator:
    version: int = 1
    tasks: dict = field(default_factory=dict)
    accepted: dict = field(default_factory=dict)

    def assign(self, task):
        self.tasks[task.id] = task
        return task

    def receive(self, sender, payload, now):
        """sender comes from the signed-in connection. It is never read from the payload."""
        try:
            result = Result.model_validate(payload)
        except ValidationError as error:
            return f"rejected: {error.errors()[0]['loc'][0]} is not valid"
        task = self.tasks.get(result.task_id)
        if not task or sender != task.assigned_to:
            return "rejected: not this agent's task"
        if result.customer != task.customer:
            return "rejected: another customer"
        if result.plan_version != self.version:
            return "rejected: made for an old plan"
        if now > task.due:
            return "rejected: too late"
        if task.id in self.accepted:
            return "ignored: already have a result"
        if result.status != "done":
            return f"open: {result.status}"
        self.accepted[task.id] = result
        return "accepted"
