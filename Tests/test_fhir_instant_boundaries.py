"""Exact R4 offset grammar and arithmetic at the supported calendar boundaries."""

# This source file is part of the Grove FHIR open-source project
# SPDX-FileCopyrightText: 2026 Schmiedmayer Lab and the project authors (see CONTRIBUTORS.md)
# SPDX-License-Identifier: MIT

from datetime import date
from decimal import Decimal, localcontext
import unittest

from Scripts.producer_validation.diagnostics import ProducerValidationError
from Scripts.producer_validation.payloads import parse_fhir_instant, validate_period_order, validate_sampled_data


class FHIRInstantBoundaryTests(unittest.TestCase):
    def test_offset_range(self):
        # The instant grammar admits only offsets within the R4 range, so an offset outside it is not an instant.
        for suffix in ("+00:60", "-00:60", "+01:99", "+14:01", "-14:01", "+15:00", "-19:59"):
            with self.subTest(suffix=suffix), self.assertRaisesRegex(ProducerValidationError, "not an exact offset-bearing dateTime"):
                parse_fhir_instant("2026-01-01T00:00:00" + suffix, "offset")
        self.assertEqual(parse_fhir_instant("2026-01-01T14:00:00+14:00", "upper offset"),
                         parse_fhir_instant("2026-01-01T00:00:00Z", "UTC"))
        self.assertEqual(parse_fhir_instant("2025-12-31T10:00:00-14:00", "lower offset"),
                         parse_fhir_instant("2026-01-01T00:00:00Z", "UTC"))

    def test_hour_24_is_not_a_fhir_instant(self):
        for invalid in (
            "1970-01-01T24:00:00Z",
            "1970-01-01T24:00:00.123456789012345678901Z",
            "1970-01-01T24:00:00.000000000000000000001+01:00",
            "1970-01-01T25:00:00Z",
        ):
            with self.subTest(value=invalid), self.assertRaisesRegex(ProducerValidationError, "hour must be 00–23"):
                parse_fhir_instant(invalid, "instant")
        self.assertEqual(parse_fhir_instant("1970-01-01T23:59:59Z", "instant"), Decimal("86399000"))
        self.assertEqual(parse_fhir_instant("1970-01-01T23:59:59.123456789012345678901Z", "instant"),
                         Decimal("86399123.456789012345678901"))

    def test_period_order_refuses_hour_24_at_either_bound(self):
        valid_start = "1970-01-01T23:59:59.123456789012345678901Z"
        valid_end = "1970-01-01T23:59:59.123456789012345678902Z"
        for strict in (False, True):
            validate_period_order({"start": valid_start, "end": valid_end}, "Period", strict=strict)
            for invalid in ("1970-01-01T24:00:00Z", "1970-01-01T24:00:00.123456789012345678901Z"):
                for start, end, bound in ((valid_start, invalid, "end"),
                                          (invalid, "1970-01-02T00:00:01Z", "start")):
                    with self.subTest(strict=strict, start=start, end=end), self.assertRaisesRegex(
                        ProducerValidationError, rf"Period\.{bound}.*hour must be 00–23"
                    ):
                        validate_period_order({"start": start, "end": end}, "Period", strict=strict)

    def test_valid_calendar_boundary_instants_stay_exact(self):
        epoch = date(1970, 1, 1).toordinal()
        lower = (date(1, 1, 1).toordinal() - epoch) * 86400 - 3600
        upper = (date(9999, 12, 31).toordinal() - epoch) * 86400 + 86399 + 8 * 3600
        self.assertEqual(parse_fhir_instant("0001-01-01T00:00:00+01:00", "lower"), Decimal(lower * 1000))
        self.assertEqual(parse_fhir_instant("9999-12-31T23:59:59-08:00", "upper"), Decimal(upper * 1000))
        # Decimal result keeps all source digits across the UTC boundary.
        with localcontext() as context:
            context.prec = 60
            expected = Decimal(lower * 1000) + Decimal("0.000000000000000001")
        self.assertEqual(parse_fhir_instant("0001-01-01T00:00:00.000000000000000000001+01:00", "lower fraction"), expected)

    def test_sampled_data_uses_shared_exact_parser(self):
        sampled = {"origin": {"value": 0, "system": "http://unitsofmeasure.org", "code": "1"},
                   "period": 1000, "dimensions": 1, "data": "1 2"}
        for start, end in (("0001-01-01T00:00:00+01:00", "0001-01-01T00:00:01+01:00"),
                           ("9999-12-31T23:59:58-08:00", "9999-12-31T23:59:59-08:00")):
            with self.subTest(start=start):
                validate_sampled_data(sampled, {"start": start, "end": end}, "boundary")
                with self.assertRaisesRegex(ProducerValidationError, "effectivePeriod.end"):
                    validate_sampled_data(sampled, {"start": start, "end": start}, "boundary")
        with self.assertRaisesRegex(ProducerValidationError, "not an exact offset-bearing dateTime"):
            validate_sampled_data(sampled, {"start": "2026-01-01T00:00:00+00:60", "end": "2026-01-01T00:00:01Z"}, "bad offset")
