"""Testes rápidos do vocabulário de correção; executáveis após instalar requirements."""
import unittest
from app import app

class SuggestionTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_agruindustria(self):
        data = self.client.get('/api/suggest?q=agruindustria').get_json()
        self.assertEqual(data['corrected'], 'agroindústria')
        self.assertIn('agroindústria', data['suggestions'])

    def test_agro_industria_accent_normalization(self):
        data = self.client.get('/api/suggest?q=agro industria').get_json()
        self.assertTrue(any('agroindústria' in x for x in data['suggestions']))

if __name__ == '__main__':
    unittest.main()
