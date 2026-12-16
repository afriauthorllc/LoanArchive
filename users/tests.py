from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from billing.models import Subscription
from clients.models import Client
from loans.models import Loan
from transactions.models import Repayment
from .models import Branch, Company, User


class StaffManagementTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name='Test Company')
        self.branch = Branch.objects.create(company=self.company, name='Central')
        self.owner = User.objects.create_user(
            username='owner',
            email='owner@example.com',
            password='test-password',
            role=User.Role.OWNER,
            company=self.company,
            is_staff=True,
            must_change_password=False,
        )

    def test_owner_can_register_staff(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse('users:staff'), {
            'first_name': 'Jane',
            'last_name': 'Doe',
            'email': 'jane@example.com',
            'role': User.Role.CASHIER,
            'branch': self.branch.pk,
        })
        self.assertRedirects(response, reverse('users:staff'))
        staff = User.objects.get(email='jane@example.com')
        self.assertEqual(staff.company, self.company)
        self.assertEqual(staff.branch, self.branch)
        self.assertTrue(staff.is_active)
        self.assertTrue(staff.is_staff)
        self.assertTrue(staff.must_change_password)

    def test_owner_can_change_role_and_suspend_staff(self):
        staff = User.objects.create_user(
            username='staff',
            email='staff@example.com',
            password='test-password',
            role=User.Role.FIELD_OFFICER,
            company=self.company,
            branch=self.branch,
            must_change_password=False,
        )
        self.client.force_login(self.owner)

        edit_response = self.client.post(reverse('users:staff_edit', args=[staff.pk]), {
            'first_name': 'Staff',
            'last_name': 'Member',
            'email': 'staff@example.com',
            'role': User.Role.MANAGER,
            'branch': self.branch.pk,
        })
        self.assertRedirects(edit_response, reverse('users:staff'))
        staff.refresh_from_db()
        self.assertEqual(staff.role, User.Role.MANAGER)

        suspend_response = self.client.post(reverse('users:staff_set_active', args=[staff.pk]))
        self.assertRedirects(suspend_response, reverse('users:staff'))
        staff.refresh_from_db()
        self.assertFalse(staff.is_active)

    def test_owner_cannot_manage_another_company_staff(self):
        other_company = Company.objects.create(name='Other Company')
        other_staff = User.objects.create_user(
            username='other',
            email='other@example.com',
            password='test-password',
            role=User.Role.CASHIER,
            company=other_company,
            must_change_password=False,
        )
        self.client.force_login(self.owner)
        response = self.client.post(reverse('users:staff_set_active', args=[other_staff.pk]))
        self.assertEqual(response.status_code, 404)

    def test_owner_can_create_branch_and_default_trial_subscription(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse('users:branch_create'), {
            'action': 'create',
            'name': 'East',
            'location': 'Jinja',
        })

        self.assertRedirects(response, reverse('users:branches'))
        branch = Branch.objects.get(company=self.company, name='East')
        subscription = Subscription.objects.get(branch=branch)
        self.assertTrue(subscription.is_trial)

    def test_branch_management_shows_company_performance_and_updates_plan(self):
        other_company = Company.objects.create(name='Other Company')
        other_branch = Branch.objects.create(company=other_company, name='Outside')
        self.client.force_login(self.owner)

        response = self.client.get(reverse('users:branches'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Central')
        self.assertNotContains(response, 'Outside')
        self.assertContains(response, 'Active loans')
        self.assertContains(response, 'Manage staff')

        response = self.client.post(
            reverse('users:branch_update_plan', args=[self.branch.pk]),
            {'plan': 'starter'},
        )
        self.assertRedirects(response, reverse('users:branches'))
        subscription = Subscription.objects.get(branch=self.branch)
        self.assertEqual(subscription.plan_name, 'Starter')
        self.assertEqual(subscription.amount, 25000)

        response = self.client.post(
            reverse('users:branch_update_plan', args=[other_branch.pk]),
            {'plan': 'portfolio'},
        )
        self.assertEqual(response.status_code, 404)

    def test_branch_performance_aggregates_branch_loans_and_collections(self):
        client = Client.objects.create(
            passport_photo='test.jpg',
            full_name='Test Borrower',
            nin='A1234567890123',
            telephone_number='0770000000',
            district='Kampala',
            branch=self.branch,
        )
        loan = Loan.objects.create(
            client=client,
            branch=self.branch,
            principal_amount=Decimal('50000.00'),
            interest_rate=Decimal('10.00'),
            duration_months=1,
            collateral_details='Test collateral',
            status=Loan.Status.DISBURSED,
        )
        Repayment.objects.create(
            book_number=1,
            branch=self.branch,
            loan=loan,
            amount_paid=Decimal('1000.00'),
            collected_by=self.owner,
        )
        self.client.force_login(self.owner)

        response = self.client.get(reverse('users:branches'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'UGX 50,000')
        self.assertContains(response, 'UGX 1,000')

    def test_staff_cannot_access_branch_management(self):
        staff = User.objects.create_user(
            username='staff',
            email='staff@example.com',
            password='test-password',
            role=User.Role.MANAGER,
            company=self.company,
            branch=self.branch,
            must_change_password=False,
        )
        self.client.force_login(staff)

        response = self.client.get(reverse('users:branches'))

        self.assertEqual(response.status_code, 403)

    def test_owner_can_filter_staff_by_branch(self):
        second_branch = Branch.objects.create(company=self.company, name='East')
        central_staff = User.objects.create_user(
            username='central-staff',
            email='central@example.com',
            password='test-password',
            role=User.Role.CASHIER,
            company=self.company,
            branch=self.branch,
            must_change_password=False,
        )
        east_staff = User.objects.create_user(
            username='east-staff',
            email='east@example.com',
            password='test-password',
            role=User.Role.CASHIER,
            company=self.company,
            branch=second_branch,
            must_change_password=False,
        )
        self.client.force_login(self.owner)

        response = self.client.get(reverse('users:staff'), {'branch': self.branch.pk})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, central_staff.email)
        self.assertNotContains(response, east_staff.email)
