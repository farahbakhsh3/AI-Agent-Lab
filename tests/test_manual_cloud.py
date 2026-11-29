import unittest

from app.providers.manual_cloud import ManualCloudProvider


class ManualCloudProviderTests(unittest.TestCase):
    def setUp(self):
        self.provider = ManualCloudProvider()
        self.task = {'task_id': 7, 'title': 'Create a Python tool', 'description': 'Build a small command-line tool.'}

    def test_developer_prompt_requires_separate_reviewable_files(self):
        prompt = self.provider.build_prompt('Developer', {'role': 'developer', 'description': 'Writes code.'}, self.task)
        self.assertIn('FILE: relative/path/from/workspace.ext', prompt)
        self.assertIn('```language', prompt)
        self.assertIn('review and approve each file', prompt)

    def test_non_developer_prompt_does_not_include_file_contract(self):
        prompt = self.provider.build_prompt('Planner', {'role': 'planner', 'description': 'Plans work.'}, self.task)
        self.assertNotIn('DEVELOPER FILE OUTPUT RULES', prompt)
