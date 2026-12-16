from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clients.models import Client
from loans.models import Loan
from transactions.models import Repayment
from users.models import Branch, Company, User

from .models import Expense


class ExpenseManagementTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name='Example Company')
        self.branch = Branch.objects.create(company=self.company, name='Central')
        self.other_branch = Branch.objects.create(company=self.company, name='East')
        self.user = User.objects.create_user(
            username='manager',
            email='manager@example.com',
            password='test-password',
            role=User.Role.MANAGER,
            company=self.company,
            branch=self.branch,
            must_change_password=False,
        )

    def test_staff_can_record_expense_for_own_branch(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('expenses:list'), {
            'branch': self.branch.pk,
            'category': Expense.Category.RENT,
            'amount': '250000.00',
            'expense_date': '2026-12-01',
            'description': 'December office rent',
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response['Location'],
            f"{reverse('expenses:list')}?from=2026-12-01&to=2026-12-01",
        )
        expense = Expense.objects.get()
        self.assertEqual(expense.branch, self.branch)
        self.assertEqual(expense.recorded_by, self.user)
        self.assertEqual(expense.amount, Decimal('250000.00'))

    def test_staff_cannot_record_expense_for_another_branch(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('expenses:list'), {
            'branch': self.other_branch.pk,
            'category': Expense.Category.RENT,
            'amount': '250000.00',
            'expense_date': '2026-12-01',
            'description': 'Unauthorized branch expense',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Expense.objects.count(), 0)
        self.assertTrue(response.context['form'].errors)

    def test_expense_list_and_total_are_branch_scoped(self):
        Expense.objects.create(
            branch=self.branch,
            category=Expense.Category.UTILITIES,
            amount=Decimal('30000.00'),
            description='Power',
            expense_date=date(2026, 12, 2),
            recorded_by=self.user,
        )
        Expense.objects.create(
            branch=self.other_branch,
            category=Expense.Category.UTILITIES,
            amount=Decimal('80000.00'),
            description='Other branch power',
            expense_date=date(2026, 12, 2),
            recorded_by=self.user,
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse('expenses:list'))

        self.assertEqual(response.context['expenses'].count(), 1)
        self.assertEqual(response.context['total_expenses'], Decimal('30000.00'))

    def test_owner_can_view_expenses_across_company_branches(self):
        owner = User.objects.create_user(
            username='owner',
            email='owner@example.com',
            password='test-password',
            role=User.Role.OWNER,
            company=self.company,
            must_change_password=False,
        )
        Expense.objects.create(
            branch=self.branch,
            category=Expense.Category.RENT,
            amount=Decimal('30000.00'),
            description='Rent',
            expense_date=date(2026, 12, 2),
            recorded_by=owner,
        )
        Expense.objects.create(
            branch=self.other_branch,
            category=Expense.Category.RENT,
            amount=Decimal('80000.00'),
            description='Rent',
            expense_date=date(2026, 12, 2),
            recorded_by=owner,
        )
        self.client.force_login(owner)

        response = self.client.get(reverse('expenses:list'))

        self.assertEqual(response.context['expenses'].count(), 2)
        self.assertEqual(response.context['total_expenses'], Decimal('110000.00'))

    def test_report_calculates_branch_profit_after_expenses(self):
        client_record = Client.objects.create(
            full_name='Amina Namusoke',
            nin='CM123456789012',
            telephone_number='0771234567',
            district='Kampala',
            branch=self.branch,
        )
        loan = Loan.objects.create(
            client=client_record,
            branch=self.branch,
            principal_amount=Decimal('100000.00'),
            interest_rate=Decimal('20.00'),
            duration_months=1,
            collateral_details='Household goods',
            status=Loan.Status.DISBURSED,
            disbursed_at=timezone.now(),
            created_by_officer=self.user,
        )
        Repayment.objects.create(
            loan=loan,
            branch=self.branch,
            book_number=1,
            amount_paid=Decimal('60000.00'),
            collected_by=self.user,
        )
        Expense.objects.create(
            branch=self.branch,
            category=Expense.Category.UTILITIES,
            amount=Decimal('30000.00'),
            description='Power',
            expense_date=timezone.localdate(),
            recorded_by=self.user,
        )
        Expense.objects.create(
            branch=self.other_branch,
            category=Expense.Category.UTILITIES,
            amount=Decimal('80000.00'),
            description='Other branch power',
            expense_date=timezone.localdate(),
            recorded_by=self.user,
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse('loans:reports_page'))

        self.assertEqual(response.context['total_expenses'], Decimal('30000.00'))
        self.assertEqual(response.context['interest_collected'], Decimal('10000.00'))
        self.assertEqual(response.context['net_profit'], Decimal('-20000.00'))
