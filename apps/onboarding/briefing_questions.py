"""The questions of the client's briefing (ONB-005, ONB-020; wording is Claude's call, D-200, PROPOSAL).

Data only. A question may depend on the answer to an earlier one: it is asked only when that answer is one of
`needs[1]`. `visible_questions` is the one place that decides it; the page repeats the rule only to hide fields.
"""

from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _

from apps.production.domain.content import Network

TEXT, ONE, MANY = "text", "one", "many"
YES_NO = (("yes", _("Yes")), ("no", _("No")))


@dataclass(frozen=True)
class Question:
    key: str
    label: str
    kind: str = TEXT
    options: tuple = ()
    needs: tuple = ()  # (key of an earlier question, the answers that open this one)
    required: bool = False
    help: str = ""


# The seven topics of ONB-005, in its order.
SECTIONS = (
    ("goals", _("Goals"), (
        Question("goal", _("What do you want most from social media?"), ONE, (
            ("sell", _("Sell more")),
            ("known", _("Be better known")),
            ("contacts", _("Get contacts of interested people")),
            ("launch", _("Launch something new")),
            ("other", _("Another goal")),
        ), required=True),
        Question("goal_other", _("What is it?"), needs=("goal", ("other",)), required=True),
        Question("goal_launch", _("What are you launching, and when?"), needs=("goal", ("launch",)), required=True),
        Question("goal_result", _("What would be a good result for you?")),
    )),
    ("audience", _("Audience"), (
        Question("sells_to", _("Who do you sell to?"), ONE, (
            ("people", _("People")), ("companies", _("Companies")), ("both", _("Both")),
        ), required=True),
        Question("audience_people", _("Who are these people? Age, city, what they like."),
                 needs=("sells_to", ("people", "both")), required=True),
        Question("audience_companies", _("What kind of company, and who decides there?"),
                 needs=("sells_to", ("companies", "both")), required=True),
    )),
    ("tone", _("Tone of voice"), (
        Question("tone", _("How should your brand sound?"), MANY, (
            ("friendly", _("Friendly")), ("formal", _("Formal")), ("fun", _("Fun")),
            ("expert", _("Expert")), ("unsure", _("I am not sure")),
        )),
        Question("tone_avoid", _("Is there any word or subject we should avoid?")),
    )),
    ("competitors", _("Competitors"), (
        Question("has_competitors", _("Is there a competitor we should know about?"), ONE, YES_NO),
        Question("competitors", _("Who are they, and what do they do well?"),
                 needs=("has_competitors", ("yes",)), required=True),
    )),
    ("products", _("Products and services"), (
        Question("products", _("What do you sell?"), required=True),
        Question("has_priority", _("Should any of them get more attention?"), ONE, YES_NO),
        Question("priority", _("Which one, and why?"), needs=("has_priority", ("yes",)), required=True),
    )),
    ("channels", _("Channels"), (
        Question("channels", _("Which networks do you use today?"), MANY,
                 tuple((network.value, network.label) for network in Network)),
        Question("channels_worked", _("What has worked well there so far?"),
                 needs=("channels", tuple(Network.values()))),
    )),
    ("files", _("Files"), (
        Question("has_files", _("Do you have a logo, photos or a brand guide to share?"), ONE, YES_NO),
        Question("files", _("Paste the links, one per line."), needs=("has_files", ("yes",)), required=True,
                 help=_("Links only, for example to a shared folder. Never write a password here.")),
    )),
)

QUESTIONS = tuple(question for _key, _label, questions in SECTIONS for question in questions)


def is_asked(question, answers):
    """Whether this question is asked, given the answers so far."""
    if not question.needs:
        return True
    key, opening = question.needs
    given = answers.get(key) or []
    return any(answer in opening for answer in (given if isinstance(given, list) else [given]))


def visible_questions(answers):
    return [question for question in QUESTIONS if is_asked(question, answers)]
