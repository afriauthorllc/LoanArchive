from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

from clients.models import Client as LoanClient
from loans.models import Loan
from users.models import Branch, Company


class LoanRequestPageTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='officer',
            email='officer@example.com',
            password='test-password',
            must_change_password=False,
        )
        self.company = Company.objects.create(name='Test Company')
        self.branch = Branch.objects.create(company=self.company, name='Main Branch')
        self.client_record = LoanClient.objects.create(
            full_name='Amina Namusoke',
            nin='CM123456789012',
            telephone_number='0771234567',
            district='Kampala',
            branch=self.branch,
        )
        self.client.force_login(self.user)

    def test_loan_list_shows_new_request_action_and_search(self):
        response = self.client.get(reverse('loans:list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '+ New Loan Request')
        self.assertContains(response, 'id="loanRequestModal"')
        self.assertContains(response, 'action="{}"'.format(reverse('loans:create_application')))
        self.assertNotContains(response, '<a class="btn-primary" href="{}">'.format(reverse('loans:create_loan')))
        self.assertContains(response, 'Search by client name, NIN or phone')

    def test_new_request_page_renders_form(self):
        response = self.client.get(reverse('loans:create_loan'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Submit Loan Request')
        self.assertContains(response, 'Principal amount')

    def test_new_request_creates_pending_loan(self):
        response = self.client.post(reverse('loans:create_loan'), {
            'client': self.client_record.pk,
            'branch': self.branch.pk,
            'principal_amount': '100000',
            'interest_rate': '10.00',
            'duration_months': '6',
            'collateral_details': 'Motorcycle logbook',
        })

        self.assertRedirects(response, reverse('loans:list'))
        loan = Loan.objects.get()
        self.assertEqual(loan.client, self.client_record)
        self.assertEqual(loan.created_by_officer, self.user)
        self.assertEqual(loan.status, Loan.Status.PENDING)
