from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


class Expense(models.Model):
    class Category(models.TextChoices):
        RENT = 'RENT', _('Rent')
        UTILITIES = 'UTILITIES', _('Utilities')
        TRANSPORT = 'TRANSPORT', _('Transport')
        SALARIES = 'SALARIES', _('Salaries')
        SUPPLIES = 'SUPPLIES', _('Office supplies')
        MAINTENANCE = 'MAINTENANCE', _('Maintenance')
        OTHER = 'OTHER', _('Other')

    branch = models.ForeignKey(
        'users.Branch',
        on_delete=models.PROTECT,
        related_name='expenses',
    )
    category = models.CharField(max_length=20, choices=Category.choices)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    description = models.CharField(max_length=255)
    expense_date = models.DateField(db_index=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='recorded_expenses',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-expense_date', '-created_at']

    def __str__(self):
        return f'{self.get_category_display()} - UGX {self.amount} ({self.branch.name})'
