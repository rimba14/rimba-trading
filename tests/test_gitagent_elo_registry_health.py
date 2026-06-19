import unittest
import os
import json
import shutil
from gitagent_elo_registry import EvolutionaryConsensusRegistry

class TestEvolutionaryConsensusRegistry(unittest.TestCase):
    def setUp(self):
        self.test_dir = "test_shap_diagnostics"
        self.storage_path = os.path.join(self.test_dir, "proposal_elo.json")
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def tearDown(self):
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_init_creates_dir(self):
        registry = EvolutionaryConsensusRegistry(self.storage_path)
        self.assertTrue(os.path.exists(self.test_dir))
        self.assertEqual(registry.registry["ACCURACY_WEIGHTED"], 1200.0)

    def test_load_existing_registry(self):
        os.makedirs(self.test_dir)
        initial_data = {
            "ratings": {
                "ACCURACY_WEIGHTED": 1300.0,
                "MAX_CONVICTION": 1100.0
            }
        }
        with open(self.storage_path, 'w') as f:
            json.dump(initial_data, f)

        registry = EvolutionaryConsensusRegistry(self.storage_path)
        self.assertEqual(registry.registry["ACCURACY_WEIGHTED"], 1300.0)
        self.assertEqual(registry.registry["MAX_CONVICTION"], 1100.0)
        # SHAP_FILTERED should be default
        self.assertEqual(registry.registry["SHAP_FILTERED"], 1200.0)

    def test_load_legacy_format(self):
        # The code handles data.get("ratings", data)
        os.makedirs(self.test_dir)
        initial_data = {
            "ACCURACY_WEIGHTED": 1400.0
        }
        with open(self.storage_path, 'w') as f:
            json.dump(initial_data, f)

        registry = EvolutionaryConsensusRegistry(self.storage_path)
        self.assertEqual(registry.registry["ACCURACY_WEIGHTED"], 1400.0)
        self.assertEqual(registry.registry["MAX_CONVICTION"], 1200.0)

if __name__ == "__main__":
    unittest.main()
