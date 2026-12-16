from django.test import TestCase
from django.urls import reverse

from users.models import Branch, Company, User

from .models import Subscription


class BillingPageTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name='Example Lending')
        self.branch = Branch.objects.create(company=self.company, name='Main branch')
        self.user = User.objects.create_user(
            username='billing-owner',
            email='billing-owner@example.com',
            password='test-password',
            branch=self.branch,
            role=User.Role.OWNER,
            must_change_password=False,
        )
        self.client.force_login(self.user)

    def test_basic_is_the_default_plan(self):
        response = self.client.get(reverse('billing'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Free forever')
        self.assertContains(response, 'Basic')
        self.assertContains(response, 'Starter')
        self.assertContains(response, 'Growth')
        self.assertContains(response, 'Portfolio')

    def test_existing_65000_subscription_uses_growth_plan(self):
        Subscription.objects.create(
            branch=self.branch,
            plan_name='1 Branch - 65k',
            amount=65000,
        )

        response = self.client.get(reverse('billing'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Growth')
