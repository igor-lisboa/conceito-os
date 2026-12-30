"""The AI providers behind one interface (ARC-007, D-06, D-108).

To add a real one: write a class with `name`, `simulated` and `write`, and list it in PROVIDERS. Nothing else in the
product changes. Its key goes in the hosting settings, never in the code.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from django.utils.translation import gettext


@dataclass(frozen=True)
class Answer:
    text: str
    units_in: int = 0
    units_out: int = 0
    cost: Decimal | None = None  # None = the provider did not say


class Provider(Protocol):
    name: str
    simulated: bool

    def write(self, task: str, facts: dict[str, str]) -> Answer:
        """Write one text from these facts only. Raises an exception when it cannot."""


class SimulatedProvider:
    """Calls nobody. It puts the facts in a fixed text, so the whole flow can be tried and tested."""

    name = "simulated"
    simulated = True

    def write(self, task, facts):
        text = gettext(
            "Hello! I am from {agency}. I looked at your work and noticed this: {evidence}\n\n"
            "I would like to show you an idea about it. Can we talk this week?"
        ).format(agency=facts["agency"], evidence=facts["evidence"])
        return Answer(text=text, units_in=sum(map(len, facts.values())), units_out=len(text), cost=Decimal(0))


PROVIDERS = {provider.name: provider for provider in (SimulatedProvider,)}
