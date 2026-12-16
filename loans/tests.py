from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone

from clients.models import Client as LoanClient
from loans.models import Loan
from transactions.models import Repayment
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

    def test_active_loan_page_lists_disbursed_loans_with_balances(self):
        active_loan = Loan.objects.create(
            client=self.client_record,
            branch=self.branch,
            principal_amount=Decimal('100000.00'),
            interest_rate=Decimal('10.00'),
            duration_months=2,
            collateral_details='Motorcycle logbook',
            status=Loan.Status.DISBURSED,
            disbursed_at=timezone.now(),
            created_by_officer=self.user,
        )
        Loan.objects.create(
            client=self.client_record,
            branch=self.branch,
            principal_amount=Decimal('50000.00'),
            interest_rate=Decimal('10.00'),
            duration_months=2,
            collateral_details='Household goods',
            status=Loan.Status.APPROVED,
            created_by_officer=self.user,
        )
        Repayment.objects.create(
            loan=active_loan,
            branch=self.branch,
            book_number=1,
            amount_paid=Decimal('20000.00'),
            collected_by=self.user,
        )

        response = self.client.get(reverse('loans:active_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Active Loans')
        self.assertContains(response, 'Amina Namusoke')
        self.assertContains(response, 'UGX 120,000')
        self.assertContains(response, 'UGX 20,000')
        self.assertContains(response, 'UGX 100,000')
        self.assertContains(response, reverse('loans:detail', args=[active_loan.pk]))
        self.assertNotContains(response, 'Household goods')

    def test_sidebar_links_to_active_loans(self):
        response = self.client.get(reverse('loans:active_list'))

        self.assertContains(response, 'href="{}"'.format(reverse('loans:active_list')))
