from datetime import date, timedelta

from django.db import connection
from django.test import TestCase

from fastapi_app.practitioner_native_service import RELATED_NAMES_SQL

from ..models import IndividualToName, ProviderView
from .fixtures.practitioner import DefaultIndividual, DefaultPractitioner

# fhir_name_use ids from R__0_reference_data.sql
USUAL = 1
OFFICIAL = 2
OLD = 6
MAIDEN = 7

PAST = date(2015, 6, 1)
FUTURE = date.today() + timedelta(days=365)


def make_practitioner(names):
    """Create a practitioner whose names are (last_name, name_use_id, end_date)."""
    individual = DefaultIndividual(names=[])
    for last_name, name_use_id, end_date in names:
        IndividualToName.objects.create(
            individual_id=individual.id,
            first_name="JANE",
            middle_name="A",
            last_name=last_name,
            name_use_id=name_use_id,
            end_date=end_date,
        )
    DefaultPractitioner(individual=individual)
    return individual.id


def related_last_names(individual_id):
    with connection.cursor() as cursor:
        cursor.execute(RELATED_NAMES_SQL, {"provider_ids": [str(individual_id)]})
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row))["last_name"] for row in cursor.fetchall()]


def view_last_name(individual_id):
    return ProviderView.objects.get(provider_id=individual_id).last_name


class PractitionerNameOrderTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Former name marked old with an end date; it sorts first alphabetically
        cls.old_then_official = make_practitioner(
            [("BAKER", OLD, PAST), ("CARTER", OFFICIAL, None)]
        )
        # Former name marked maiden, with no end date; it sorts first alphabetically
        cls.maiden_then_official = make_practitioner(
            [("ABBOTT", MAIDEN, None), ("YOUNG", OFFICIAL, None)]
        )
        # Former name not marked old, but its end_date has passed
        cls.ended_official = make_practitioner(
            [("ADAMS", OFFICIAL, PAST), ("YATES", OFFICIAL, None)]
        )
        # An end_date in the future means the name is still in use
        cls.future_end = make_practitioner([("ALLEN", OFFICIAL, FUTURE), ("ZANE", OLD, None)])
        # Among current names, usual still comes before official
        cls.usual_and_official = make_practitioner(
            [("ABEL", OFFICIAL, None), ("ZIMMER", USUAL, None)]
        )
        # Only a former name: it is still used rather than no name at all
        cls.only_former = make_practitioner([("BAKER", OLD, PAST)])
        ProviderView.refresh_materialized_view()

    def test_related_names_list_current_name_before_old_name(self):
        self.assertEqual(related_last_names(self.old_then_official), ["CARTER", "BAKER"])

    def test_related_names_list_current_name_before_maiden_name(self):
        self.assertEqual(related_last_names(self.maiden_then_official), ["YOUNG", "ABBOTT"])

    def test_related_names_list_ended_name_last(self):
        self.assertEqual(related_last_names(self.ended_official), ["YATES", "ADAMS"])

    def test_related_names_treat_future_end_date_as_current(self):
        self.assertEqual(related_last_names(self.future_end), ["ALLEN", "ZANE"])

    def test_related_names_keep_usual_before_official(self):
        self.assertEqual(related_last_names(self.usual_and_official), ["ZIMMER", "ABEL"])

    def test_provider_view_uses_current_name_over_old_name(self):
        self.assertEqual(view_last_name(self.old_then_official), "CARTER")

    def test_provider_view_uses_current_name_over_maiden_name(self):
        self.assertEqual(view_last_name(self.maiden_then_official), "YOUNG")

    def test_provider_view_uses_current_name_over_ended_name(self):
        self.assertEqual(view_last_name(self.ended_official), "YATES")

    def test_provider_view_keeps_usual_before_official(self):
        self.assertEqual(view_last_name(self.usual_and_official), "ZIMMER")

    def test_provider_view_falls_back_to_former_name(self):
        self.assertEqual(view_last_name(self.only_former), "BAKER")
