"""Tests for Siebel REST client and error interpretation."""
import unittest
from motabhai.siebel import explain_siebel_error, SiebelRestError, SiebelConfig, SiebelClient

class TestSiebelIntegration(unittest.TestCase):
    def test_permission_error_explanation(self):
        raw = "The selected record cannot be modified because you do not have permission to modify it.(SBL-DAT-00409)"
        msg = explain_siebel_error(500, raw, "update", "Account", "TRAINEE01")
        self.assertIn("Access Denied", msg)
        self.assertIn("TRAINEE01", msg)
        self.assertIn("Account", msg)

    def test_invalid_fields_error_explanation(self):
        raw = "Input has invalid fields, make sure the field names given in the input are proper fields on Business Component. Invalid fields: 'BadField'.(SBL-EAI-50258)"
        msg = explain_siebel_error(500, raw, "create", "Contact", "TRAINEE00")
        self.assertIn("Data Error", msg)
        self.assertIn("BadField", msg)

    def test_not_found_error_explanation(self):
        raw = "There is no data for the requested resource"
        msg = explain_siebel_error(404, raw, "view", "Account", "TRAINEE02")
        self.assertIn("Record Not Found", msg)

    def test_config_defaults(self):
        cfg = SiebelConfig()
        self.assertEqual(cfg.host_header, "siebelvm.shreejientserv.in")
        self.assertFalse(cfg.verify_ssl)

if __name__ == "__main__":
    unittest.main()
