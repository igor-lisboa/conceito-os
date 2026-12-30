"""The catalogue of Brazilian dates (CAL-007): fixed, movable and of one line of business.

Data and date arithmetic only. Every date has a source and the day somebody checked it. A date without a source that
was read does not go in: add it to the agency's own dates, or check it first.
"""

import datetime as dt
from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _

CHECKED_ON = dt.date(2026, 12, 30)

SEGMENTS = (
    ("retail", _("Shops and fashion")),
    ("food", _("Food and drink")),
    ("beauty", _("Beauty")),
    ("health", _("Health")),
    ("fitness", _("Fitness and sport")),
    ("pets", _("Pets")),
    ("education", _("Education")),
    ("tourism", _("Tourism and leisure")),
    ("services", _("Professional services")),
)

NATIONAL, COMMERCIAL, PROFESSION = "national", "commercial", "profession"
KINDS = {
    NATIONAL: _("National holiday"),
    COMMERCIAL: _("Commercial date"),
    PROFESSION: _("Date of one line of business"),
}


@dataclass(frozen=True)
class SeasonalDate:
    key: str
    name: str
    kind: str
    day_in: object  # year -> date
    source: str
    source_url: str
    segments: tuple = ()  # the lines of business it is suggested to. Which ones is Claude's call (D-205).
    movable: bool = False


def easter(year):
    """Sunday of Easter in the Gregorian calendar (the "anonymous" algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    j, k = c // 4, c % 4
    m = (a + 11 * h) // 319
    r = (2 * e + 2 * j - k - h + m + 32) % 7
    month = (h - m + r + 90) // 25
    return dt.date(year, month, (h - m + r + month + 19) % 32)


def _on(month, day):
    return lambda year: dt.date(year, month, day)


def nth_weekday(year, month, weekday, number):
    """The n-th weekday of a month; Monday is 0."""
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (number - 1))


def _black_friday(year):
    # The day after Thanksgiving (4th Thursday). It is not always the 4th Friday: in 2024 it was the 5th.
    return nth_weekday(year, 11, 3, 4) + dt.timedelta(days=1)


_LAW_662 = ("Lei 662/1949, art. 1, redação da Lei 10.607/2002", "https://legis.senado.leg.br/norma/552483")
_UN = ("United Nations, list of international days", "https://www.un.org/en/observances/list-days-weeks")
_HOLIDAYS = "https://www.guiatrabalhista.com.br/guia/feriados.htm"
_CAMARA = "https://www2.camara.leg.br/legin/fed"
_PLANALTO = "https://www.planalto.gov.br/ccivil_03"
_GIFTS = ("retail", "food", "beauty")

CATALOGUE = (
    SeasonalDate("new_year", _("New Year's Day"), NATIONAL, _on(1, 1), *_LAW_662),
    SeasonalDate("tiradentes", _("Tiradentes"), NATIONAL, _on(4, 21), *_LAW_662),
    SeasonalDate("labour_day", _("Labour Day"), NATIONAL, _on(5, 1), *_LAW_662),
    SeasonalDate("independence", _("Independence Day"), NATIONAL, _on(9, 7), *_LAW_662),
    SeasonalDate("aparecida", _("Our Lady of Aparecida"), NATIONAL, _on(10, 12), "Lei 6.802/1980", _HOLIDAYS),
    SeasonalDate("all_souls", _("All Souls' Day"), NATIONAL, _on(11, 2), *_LAW_662),
    SeasonalDate("republic", _("Republic Day"), NATIONAL, _on(11, 15), *_LAW_662),
    SeasonalDate("black_awareness", _("Black Awareness Day"), NATIONAL, _on(11, 20), "Lei 14.759/2023", _HOLIDAYS),
    SeasonalDate("christmas", _("Christmas"), NATIONAL, _on(12, 25), *_LAW_662, segments=_GIFTS),
    SeasonalDate("womens_day", _("International Women's Day"), COMMERCIAL, _on(3, 8), *_UN,
                 segments=("retail", "beauty", "health")),
    SeasonalDate("consumer_day", _("Consumer Day"), COMMERCIAL, _on(3, 15), "Lei 10.504/2002",
                 "https://brasil.justia.com/nacionales/leis/10-504-de-8-7-2002/gdoc", segments=("retail",)),
    SeasonalDate("easter", _("Easter"), COMMERCIAL, easter, _("Rule of the Gregorian calendar"), "",
                 ("retail", "food"), True),
    SeasonalDate("mothers_day", _("Mother's Day"), COMMERCIAL, lambda year: nth_weekday(year, 5, 6, 2),
                 "Decreto 21.366/1932", f"{_PLANALTO}/decreto/1930-1949/d21366.htm", _GIFTS, True),
    SeasonalDate("valentines_day", _("Valentine's Day (Brazil)"), COMMERCIAL, _on(6, 12), "Brasil de Fato, 2024-06-10",
                 "https://www.brasildefato.com.br/2024/06/10/dia-dos-namorados-e-feriado-conheca-a-origem-da-data/",
                 segments=(*_GIFTS, "tourism")),
    SeasonalDate("fathers_day", _("Father's Day"), COMMERCIAL, lambda year: nth_weekday(year, 8, 6, 2), "Calendarr",
                 "https://www.calendarr.com/brasil/dia-dos-pais/", ("retail", "food"), True),
    SeasonalDate("customer_day", _("Customer Day"), COMMERCIAL, _on(9, 15), "Sebrae/PR, 2020-09-15",
                 "https://sebraepr.com.br/comunidade/artigo/"
                 "dia-do-cliente-tudo-o-que-voce-precisa-saber-sobre-esta-data",
                 segments=("retail", "services")),
    SeasonalDate("childrens_day", _("Children's Day"), COMMERCIAL, _on(10, 12), "Calendarr",
                 "https://www.calendarr.com/brasil/dia-das-criancas/", segments=("retail", "food", "education")),
    SeasonalDate("black_friday", _("Black Friday"), COMMERCIAL, _black_friday, "Calendarr",
                 "https://www.calendarr.com/brasil/black-friday/", ("retail", "beauty", "fitness", "education"), True),
    SeasonalDate("beauty_workers", _("Hairdresser and Beautician Day"), PROFESSION, _on(1, 18),
                 "Lei 12.592/2012", f"{_PLANALTO}/_ato2011-2014/2012/lei/l12592.htm", segments=("beauty",)),
    SeasonalDate("health_day", _("World Health Day"), PROFESSION, _on(4, 7), *_UN, segments=("health", "fitness")),
    SeasonalDate("book_day", _("World Book Day"), PROFESSION, _on(4, 23), *_UN, segments=("education",)),
    SeasonalDate("coffee_day", _("National Coffee Day"), PROFESSION, _on(5, 24), "CNA, 2021-05-24",
                 "https://cnabrasil.org.br/noticias/"
                 "dia-nacional-do-cafe-bebida-e-a-mais-popular-entre-os-brasileiros", segments=("food",)),
    SeasonalDate("psychologist", _("Psychologist's Day"), PROFESSION, _on(8, 27), "Lei 13.407/2016",
                 f"{_PLANALTO}/_ato2015-2018/2016/lei/l13407.htm", segments=("health",)),
    SeasonalDate("pe_teacher", _("Physical Education Professional's Day"), PROFESSION, _on(9, 1), "Lei 11.342/2006",
                 f"{_PLANALTO}/_ato2004-2006/2006/lei/l11342.htm", segments=("fitness",)),
    SeasonalDate("vet", _("Veterinarian's Day"), PROFESSION, _on(9, 9), "Decreto 23.133/1933",
                 f"{_CAMARA}/decret/1930-1939/decreto-23133-9-setembro-1933-515793-publicacaooriginal-1-pe.html",
                 segments=("pets",)),
    SeasonalDate("tourism_day", _("World Tourism Day"), PROFESSION, _on(9, 27), *_UN, segments=("tourism",)),
    SeasonalDate("mental_health", _("World Mental Health Day"), PROFESSION, _on(10, 10), *_UN, segments=("health",)),
    SeasonalDate("teachers_day", _("Teachers' Day"), PROFESSION, _on(10, 15), "Calendarr",
                 "https://www.calendarr.com/brasil/dia-do-professor/", segments=("education",)),
    SeasonalDate("food_day", _("World Food Day"), PROFESSION, _on(10, 16), *_UN, segments=("food",)),
)
NAMES = {date.key: date.name for date in CATALOGUE}
SOURCES = {date.key: date.source for date in CATALOGUE}
