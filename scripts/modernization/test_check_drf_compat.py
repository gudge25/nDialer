import tempfile
import unittest
from pathlib import Path

from check_drf_compat import scan


class DRFCompatibilityScannerTests(unittest.TestCase):
    def test_detects_legacy_request_serializer_and_view_apis(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "newfies" / "sample.py"
            source.parent.mkdir(parents=True)
            source.write_text(
                "data = request.DATA\n"
                "value = serializer.object\n"
                "initial = self.init_data\n"
                "def pre_save(self, obj):\n"
                "    pass\n"
                "authentication = (BasicAuthentication,)\n"
                "permissions = (IsAuthenticated,)\n"
                "field = serializers.Field(source='user')\n",
                encoding="utf-8",
            )
            report = scan(root)
            categories = report["finding_categories"]
            self.assertEqual(categories["request.data"]["count"], 1)
            self.assertEqual(categories["serializer.object"]["count"], 1)
            self.assertEqual(categories["serializer.init_data"]["count"], 1)
            self.assertEqual(categories["view.pre_save"]["count"], 1)
            self.assertEqual(categories["view.legacy_authentication_attr"]["count"], 1)
            self.assertEqual(categories["view.legacy_permissions_attr"]["count"], 1)
            self.assertEqual(categories["serializer.legacy_field"]["count"], 1)

    def test_ignores_comment_lines_and_empty_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "newfies" / "sample.py"
            source.parent.mkdir(parents=True)
            source.write_text(
                "# request.DATA is a legacy API\n"
                "value = request.data\n",
                encoding="utf-8",
            )
            report = scan(root)
            self.assertNotIn("request.data", report["finding_categories"])

    def test_reports_native_and_action_patterns(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "newfies" / "sample.py"
            source.parent.mkdir(parents=True)
            source.write_text(
                "def from_native(self, value):\n"
                "    return value\n"
                "@action(methods=['GET'])\n"
                "def endpoint(self, request):\n"
                "    pass\n",
                encoding="utf-8",
            )
            categories = scan(root)["finding_categories"]
            self.assertEqual(categories["serializer.from_native"]["count"], 1)
            self.assertEqual(categories["action.missing_detail_review"]["count"], 1)


if __name__ == "__main__":
    unittest.main()
