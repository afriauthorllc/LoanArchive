from django.test import TestCase
from django.urls import reverse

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
