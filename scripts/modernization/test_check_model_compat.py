import tempfile
import unittest
from pathlib import Path

from check_model_compat import scan


class ModelCompatibilityScannerTests(unittest.TestCase):
    def test_detects_missing_on_delete_and_generic_relation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "newfies" / "sample"
            app.mkdir(parents=True)
            (app / "models.py").write_text(
                "from django.db import models\n"
                "from django.contrib.contenttypes.fields import GenericForeignKey\n"
                "class Item(models.Model):\n"
                "    owner = models.ForeignKey(User)\n"
                "    parent = models.ForeignKey(User, on_delete=models.PROTECT)\n"
                "    tags = models.ManyToManyField(Tag)\n"
                "    target = GenericForeignKey('type', 'id')\n",
                encoding="utf-8",
            )
            report = scan(root)
            self.assertEqual(report["summary"]["relation_fields"], 3)
            self.assertEqual(report["summary"]["missing_explicit_on_delete"], 1)
            self.assertEqual(report["summary"]["generic_relations"], 1)

    def test_ignores_migration_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            migrations = root / "newfies" / "sample" / "migrations"
            migrations.mkdir(parents=True)
            (migrations / "0001_initial.py").write_text(
                "models.ForeignKey(User)", encoding="utf-8"
            )
            report = scan(root)
            self.assertEqual(report["summary"]["relation_fields"], 0)

    def test_reports_signal_transaction_and_lifecycle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "newfies" / "sample"
            app.mkdir(parents=True)
            (app / "models.py").write_text(
                "from django.db import transaction\n"
                "post_save.connect(handler)\n"
                "@transaction.atomic\n"
                "def work(): pass\n"
                "class Item:\n"
                "    def save(self): pass\n",
                encoding="utf-8",
            )
            report = scan(root)
            self.assertEqual(report["summary"]["signal_registrations"], 1)
            self.assertEqual(report["summary"]["transaction_usage"], 1)
            self.assertEqual(report["summary"]["model_lifecycle_overrides"], 1)


if __name__ == "__main__":
    unittest.main()
