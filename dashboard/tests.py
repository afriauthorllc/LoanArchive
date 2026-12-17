from django.test import TestCase
from django.urls import reverse


class TermsPageTests(TestCase):
    def test_terms_page_is_public_and_uses_expected_template(self):
        response = self.client.get(reverse('dashboard:terms'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/terms.html')
