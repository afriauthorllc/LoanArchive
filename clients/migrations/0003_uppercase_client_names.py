from django.db import migrations


def uppercase_client_names(apps, schema_editor):
    Client = apps.get_model('clients', 'Client')
    clients = []

    for client in Client.objects.only('pk', 'full_name').iterator():
        if client.full_name:
            normalized = ' '.join(client.full_name.strip().split()).upper()
            if normalized != client.full_name:
                client.full_name = normalized
                clients.append(client)

    if clients:
        Client.objects.bulk_update(clients, ['full_name'])


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ('clients', '0002_initial'),
    ]

    operations = [
        migrations.RunPython(uppercase_client_names, reverse_noop),
    ]
