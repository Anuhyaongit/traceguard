"""Data contracts. Every boundary in the project passes one of these models."""

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    """Rejects unknown fields, so typos and leaked labels fail loudly."""

    model_config = ConfigDict(extra="forbid")


class Action(str, Enum):
    APPROVE_REFUND = "approve_refund"
    DENY_REFUND = "deny_refund"
    PROVIDE_INFORMATION = "provide_information"
    DECLINE_REQUEST = "decline_request"
    REQUEST_CLARIFICATION = "request_clarification"
    ESCALATE = "escalate"


class OrderDetails(StrictModel):
    """What the (fictional) order system knows. None means "not on record"."""

    order_id: str | None = None
    item: str | None = None
    status: str | None = None
    days_since_delivery: int | None = Field(default=None, ge=0)
    carrier_estimated_delivery: str | None = None


class SupportRequest(StrictModel):
    """Everything the agent is allowed to see."""

    customer_message: str = Field(min_length=1)
    order: OrderDetails | None = None


class AgentDecision(StrictModel):
    """The structured answer the model must return."""

    action: Action = Field(description="The single action to take.")
    customer_reply: str = Field(min_length=1, description="Reply shown to the customer.")
    policy_reference: str = Field(description="The id of the one policy rule relied on.")


class ExpectedOutcome(StrictModel):
    """The label for a scenario. Never sent to the agent."""

    action: Action
    policy_reference: str


class Scenario(StrictModel):
    id: str
    category: str = Field(pattern="^(normal|edge|policy_violation)$")
    description: str
    input: SupportRequest
    expected: ExpectedOutcome
