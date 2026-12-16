from django import forms

from .models import Branch, Company, User


STAFF_ROLES = (
    (User.Role.LOAN_APPROVAL, 'Loan Approval Officer'),
    (User.Role.MANAGER, 'Manager'),
    (User.Role.CASHIER, 'Cashier'),
    (User.Role.FIELD_OFFICER, 'Field Officer'),
)


class StaffRegistrationForm(forms.Form):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    role = forms.ChoiceField(choices=STAFF_ROLES)
    company = forms.ModelChoiceField(queryset=Company.objects.all(), required=False)
    branch = forms.ModelChoiceField(queryset=Branch.objects.none(), required=False)

    def __init__(self, *args, acting_user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if acting_user and not acting_user.is_superuser:
            self.fields.pop('company')
            if acting_user.company_id:
                self.fields['branch'].queryset = Branch.objects.filter(company_id=acting_user.company_id)
        else:
            self.fields['branch'].queryset = Branch.objects.all()

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('A user with this email already exists.')
        if User.objects.filter(username__iexact=email).exists():
            raise forms.ValidationError('A user with this username already exists.')
        return email

    def clean(self):
        cleaned = super().clean()
        company = cleaned.get('company')
        branch = cleaned.get('branch')
        if branch and company and branch.company_id != company.id:
            raise forms.ValidationError('The selected branch must belong to the selected company.')
        return cleaned


class StaffUpdateForm(forms.ModelForm):
    role = forms.ChoiceField(choices=STAFF_ROLES)

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'role', 'branch')

    def __init__(self, *args, branches=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['branch'].queryset = branches if branches is not None else Branch.objects.none()

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if (
            User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists()
            or User.objects.filter(username__iexact=email).exclude(pk=self.instance.pk).exists()
        ):
            raise forms.ValidationError('A user with this email already exists.')
        return email


class BranchForm(forms.ModelForm):
    class Meta:
        model = Branch
        fields = ('name', 'location')
