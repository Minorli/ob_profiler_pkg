import unittest
from pathlib import Path

from insurance_pkg_generator import PackageConfig, generate_package_sql


class InsurancePkgGeneratorTest(unittest.TestCase):
    def test_deterministic_output(self):
        cfg = PackageConfig(
            package_name="INSURANCE_WORKLOAD_PKG",
            proc_count=5,
            lines_per_proc=10,
            type_count=3,
            param_count=8,
            seed=7,
        )
        sql1, meta1 = generate_package_sql(cfg)
        sql2, meta2 = generate_package_sql(cfg)
        self.assertEqual(sql1, sql2)
        self.assertEqual(meta1["procedure_names"], meta2["procedure_names"])

    def test_contains_required_sections(self):
        cfg = PackageConfig(
            package_name="INSURANCE_WORKLOAD_PKG",
            proc_count=3,
            lines_per_proc=5,
            type_count=2,
            param_count=6,
            seed=1,
        )
        sql_text, meta = generate_package_sql(cfg)
        self.assertIn("CREATE OR REPLACE PACKAGE INSURANCE_WORKLOAD_PKG AS", sql_text)
        self.assertIn("CREATE OR REPLACE PACKAGE BODY INSURANCE_WORKLOAD_PKG AS", sql_text)
        self.assertIn("PROCEDURE run_profile_workload", sql_text)
        self.assertEqual(len(meta["procedure_names"]), 3)

    def test_line_count_scales(self):
        cfg = PackageConfig(
            package_name="INSURANCE_WORKLOAD_PKG",
            proc_count=4,
            lines_per_proc=20,
            type_count=2,
            param_count=6,
            seed=2,
        )
        sql_text, _meta = generate_package_sql(cfg)
        line_count = sql_text.count("\n")
        self.assertGreater(line_count, 200)


if __name__ == "__main__":
    unittest.main()
