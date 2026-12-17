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
