from django import forms

from users.models import Branch

from .models import Expense


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ['branch', 'category', 'amount', 'expense_date', 'description']
        widgets = {
            'branch': forms.Select(attrs={'class': 'input'}),
            'category': forms.Select(attrs={'class': 'input'}),
            'amount': forms.NumberInput(attrs={
                'class': 'input',
                'min': '0.01',
                'step': '0.01',
                'placeholder': 'e.g. 50000',
            }),
            'expense_date': forms.DateInput(attrs={
                'class': 'input',
                'type': 'date',
            }),
            'description': forms.TextInput(attrs={
                'class': 'input',
                'placeholder': 'What was this expense for?',
                'maxlength': 255,
            }),
        }

    def __init__(self, *args, branches=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['branch'].queryset = branches if branches is not None else Branch.objects.none()
