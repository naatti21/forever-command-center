import unittest
from export_profile import HERE, extract

class ExportTests(unittest.TestCase):
    def test_roundtrip(self):
        for name in ('cat','bear','pair','slot','acquisition','factorial'):
            f=next((HERE/(name+'-runs')).glob('*.json.gz'))
            record=extract(name,f.name.split('.')[0])
            self.assertIn('encounter',record['request'])
            self.assertGreater(int(record['request']['simOptions']['randomSeed']),0)

    def test_reject_path(self):
        with self.assertRaises(ValueError): extract('../gate','abc')
