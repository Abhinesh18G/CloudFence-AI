import re
import unittest
from tests.helpers import make_request
from backend.digest_generator import compute_digest, fingerprint, same_operation


class TestDigest(unittest.TestCase):
    def test_known_sha256_vector(self):
        self.assertEqual(compute_digest("abc"),
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_digest_format(self):
        self.assertTrue(re.fullmatch(r"[0-9a-f]{64}", fingerprint(make_request())["digest"]))

    def test_identical_operations_same_digest(self):
        self.assertTrue(same_operation(make_request("REQ101"), make_request("REQ205")))

    def test_modified_operation_different_digest(self):
        self.assertFalse(same_operation(make_request(project="A"), make_request(project="B")))
        self.assertFalse(same_operation(make_request(region="Mumbai"), make_request(region="Ireland")))
        self.assertFalse(same_operation(make_request(account="x"), make_request(account="y")))


if __name__ == "__main__":
    unittest.main()
