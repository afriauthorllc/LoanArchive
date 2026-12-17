from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class ClientListModalTests(TestCase):
    def test_new_client_form_is_available_in_modal(self):
        user = get_user_model().objects.create_user(
            username='client-modal-test',
            email='client-modal-test@example.com',
            password='test-password',
            must_change_password=False,
        )
        self.client.force_login(user)

        response = self.client.get(reverse('clients:list'))

        self.assertContains(response, 'onclick="openClientModal()"')
        self.assertContains(response, 'role="dialog"')
        self.assertContains(response, 'action="{}"'.format(reverse('clients:add_new_client')))
        self.assertContains(response, 'enctype="multipart/form-data"')
        self.assertContains(response, 'id="passportPhotoInput"')
        self.assertContains(response, 'id="passportPhotoPreview"')


class ClientEditTests(TestCase):
    def setUp(self):
        from users.models import Branch, Company
        self.company = Company.objects.create(name='Test Company')
        self.branch = Branch.objects.create(company=self.company, name='Main Branch')
        self.user = get_user_model().objects.create_user(
            username='client-edit-test',
            email='client-edit-test@example.com',
            password='test-password',
            must_change_password=False,
        )
        from .models import Client
        self.client_obj = Client.objects.create(
            full_name='Old Name',
            nin='CM123456789012',
            telephone_number='0770000000',
            district='Gulu',
            village='Layibi',
            branch=self.branch,
            assigned_field_officer=self.user,
        )
        self.client.force_login(self.user)

    def test_edit_link_opens_edit_page(self):
        response = self.client.get(reverse('clients:detail', args=[self.client_obj.pk]))
        self.assertContains(response, reverse('clients:edit', args=[self.client_obj.pk]))

    def test_edit_view_updates_client(self):
        response = self.client.post(reverse('clients:edit', args=[self.client_obj.pk]), {
            'full_name': 'Updated Name',
            'nin': 'CM123456789012',
            'telephone_number': '0771111111',
            'district': 'Gulu',
            'sub_county': 'Bardege',
            'parish': 'Bar Dege',
            'village': 'Layibi',
            'landmark': 'Near the market',
        })

        self.assertRedirects(response, reverse('clients:detail', args=[self.client_obj.pk]))
        self.client_obj.refresh_from_db()
        self.assertEqual(self.client_obj.full_name, 'UPDATED NAME')

    def test_client_name_is_stored_in_uppercase(self):
        self.client_obj.full_name = '  Mixed   Case Name  '
        self.client_obj.save()
        self.client_obj.refresh_from_db()

        self.assertEqual(self.client_obj.full_name, 'MIXED CASE NAME')
