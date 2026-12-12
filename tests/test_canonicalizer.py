import unittest
from tests.helpers import make_request
from backend.canonicalizer import canonicalize, CanonicalizationError


class TestCanonicalizer(unittest.TestCase):
    def test_different_request_ids_same_canonical(self):
        a = canonicalize(make_request("REQ101"))
        b = canonicalize(make_request("REQ205"))
        self.assertEqual(a["canonical_json"], b["canonical_json"])

    def test_changing_project_changes_canonical(self):
        self.assertNotEqual(canonicalize(make_request(project="A"))["canonical_json"],
                            canonicalize(make_request(project="B"))["canonical_json"])

    def test_normalization_of_spelling(self):
        a = canonicalize(make_request(region="Mumbai", resource="Storage Bucket", project="Project A"))
        b = canonicalize(make_request(region=" ap-south-1 ", resource="bucket", project="project  a"))
        self.assertEqual(a["canonical_json"], b["canonical_json"])

    def test_field_order_does_not_matter(self):
        r = make_request()
        reordered = dict(reversed(list(r.items())))
        self.assertEqual(canonicalize(r)["canonical_json"], canonicalize(reordered)["canonical_json"])

    def test_missing_field_rejected(self):
        r = make_request(); del r["region"]
        with self.assertRaises(CanonicalizationError) as ctx:
            canonicalize(r)
        self.assertEqual(ctx.exception.code, "MISSING_FIELD")

    def test_unknown_field_rejected_as_ambiguous(self):
        r = make_request(); r["priority"] = "high"
        with self.assertRaises(CanonicalizationError) as ctx:
            canonicalize(r)
        self.assertEqual(ctx.exception.code, "UNKNOWN_FIELDS")

    def test_unknown_operation_and_region(self):
        with self.assertRaises(CanonicalizationError):
            canonicalize({"operation": "launch_rocket"})
        with self.assertRaises(CanonicalizationError) as ctx:
            canonicalize(make_request(region="Atlantis"))
        self.assertEqual(ctx.exception.code, "UNKNOWN_REGION")

    def test_amount_normalization(self):
        base = {"operation": "transfer_funds", "account_id": "a1", "destination_account": "b2",
                "currency": "usd"}
        x = canonicalize(dict(base, amount="500"))["canonical_json"]
        y = canonicalize(dict(base, amount=500.0, request_id="R9"))["canonical_json"]
        self.assertEqual(x, y)
        self.assertNotEqual(x, canonicalize(dict(base, amount="501"))["canonical_json"])
        with self.assertRaises(CanonicalizationError):
            canonicalize(dict(base, amount="-5"))


if __name__ == "__main__":
    unittest.main()
