import unittest

from backend.common.validation import ValidationError, validate_report

UID = "11111111-1111-1111-1111-111111111111"
OK = {"type": "LOST", "category": "Electronics", "itemName": "Phone", "description": "Black phone",
      "location": "Library", "lostFoundDate": "2026-11-20"}


class ValidationTests(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(validate_report(OK, UID, "2026-11-30")["itemName"], "Phone")

    def test_rejects(self):
        for patch in ({"type": "X"}, {"category": "Cars"}, {"itemName": ""}, {"lostFoundDate": "2027-01-01"},
                      {"lostFoundDate": "2026-01-01"}, {"lostFoundDate": "bad"}, {"description": "x" * 2000},
                      {"imageKey": "uploads/someone-else/abc.jpg"}):
            with self.assertRaises(ValidationError, msg=str(patch)):
                validate_report({**OK, **patch}, UID, "2026-11-30")

    def test_own_image_key_accepted(self):
        key = f"uploads/{UID}/{'a' * 32}.jpg"
        self.assertEqual(validate_report({**OK, "imageKey": key}, UID, "2026-11-30")["imageKey"], key)


if __name__ == "__main__":
    unittest.main()
