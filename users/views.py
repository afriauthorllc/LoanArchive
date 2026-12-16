import secrets
import string

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth import update_session_auth_hash
from django.core.mail import send_mail
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from .forms import StaffRegistrationForm, StaffUpdateForm
from .models import Branch, Company, User


STAFF_ROLES = (
    User.Role.LOAN_APPROVAL,
    User.Role.MANAGER,
    User.Role.CASHIER,
    User.Role.FIELD_OFFICER,
)


def _can_manage_staff(user):
    return user.is_superuser or user.role == User.Role.OWNER


def _managed_company(user):
    if user.is_superuser:
        return None
    return user.company


def _staff_queryset(user):
    queryset = User.objects.filter(role__in=STAFF_ROLES).select_related('company', 'branch')
    if user.is_superuser:
        return queryset
    if user.company_id:
        return queryset.filter(company_id=user.company_id)
    return queryset.none()


def _generate_temp_password(length=12):
    alphabet = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(length))


def _require_staff_manager(user):
    if not _can_manage_staff(user):
        raise PermissionDenied


def _get_staff(user, pk):
    return get_object_or_404(_staff_queryset(user), pk=pk)


@login_required
def staff_list(request):
    _require_staff_manager(request.user)

    selected_company_id = request.GET.get('company', '')
    staff = _staff_queryset(request.user)
    companies = Company.objects.all()

    if request.user.is_superuser:
        if selected_company_id:
            if companies.filter(pk=selected_company_id).exists():
                staff = staff.filter(company_id=selected_company_id)
            else:
                selected_company_id = ''
    else:
        selected_company_id = str(request.user.company_id or '')
        staff = staff.filter(company_id=request.user.company_id)

    search = request.GET.get('q', '').strip()
    if search:
        from django.db.models import Q
        staff = staff.filter(
            Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(email__icontains=search)
            | Q(username__icontains=search)
        )

    form = StaffRegistrationForm(
        request.POST if request.method == 'POST' else None,
        acting_user=request.user,
    )
    if request.method == 'POST':
        if form.is_valid():
            company = form.cleaned_data.get('company') if request.user.is_superuser else request.user.company
            if company is None:
                form.add_error('company', 'Select a company for this staff account.')
            else:
                temp_password = _generate_temp_password()
                staff_user = User.objects.create(
                    first_name=form.cleaned_data['first_name'],
                    last_name=form.cleaned_data['last_name'],
                    email=form.cleaned_data['email'],
                    username=form.cleaned_data['email'],
                    role=form.cleaned_data['role'],
                    company=company,
                    branch=form.cleaned_data['branch'],
                    must_change_password=True,
                    is_active=True,
                    is_staff=True,
                )
                staff_user.set_password(temp_password)
                staff_user.save()
                try:
                    send_mail(
                        subject='Your LoanArchive staff account is ready',
                        message=(
                            f"Hello {staff_user.first_name},\n\n"
                            f"Your LoanArchive account has been created.\n"
                            f"Email: {staff_user.email}\n"
                            f"Temporary password: {temp_password}\n"
                            f"Role: {staff_user.get_role_display()}\n"
                            "Please sign in and change your password immediately."
                        ),
                        from_email=None,
                        recipient_list=[staff_user.email],
                        fail_silently=True,
                    )
                except Exception:
                    pass
                messages.success(request, f'Staff account created. Temporary password: {temp_password}')
                return redirect('users:staff')

    return render(request, 'users/staff_list.html', {
        'staff': staff.order_by('first_name', 'last_name', 'email'),
        'form': form,
        'companies': companies,
        'selected_company_id': selected_company_id,
        'search': search,
    })


@login_required
def staff_edit(request, pk):
    _require_staff_manager(request.user)
    staff_user = _get_staff(request.user, pk)
    branches = Branch.objects.filter(company=staff_user.company)
    form = StaffUpdateForm(
        request.POST if request.method == 'POST' else None,
        instance=staff_user,
        branches=branches,
    )
    if request.method == 'POST' and form.is_valid():
        updated = form.save(commit=False)
        updated.email = updated.email.strip().lower()
        updated.username = updated.email
        updated.save()
        messages.success(request, f'{updated.get_full_name() or updated.username} was updated.')
        return redirect('users:staff')

    return render(request, 'users/staff_edit.html', {
        'staff_user': staff_user,
        'form': form,
    })


@login_required
def staff_set_active(request, pk):
    _require_staff_manager(request.user)
    if request.method != 'POST':
        raise PermissionDenied
    staff_user = _get_staff(request.user, pk)
    staff_user.is_active = not staff_user.is_active
    staff_user.save(update_fields=['is_active'])
    action = 'reactivated' if staff_user.is_active else 'suspended'
    messages.success(request, f'{staff_user.get_full_name() or staff_user.username} was {action}.')
    return redirect('users:staff')


@login_required
def staff_reset_password(request, pk):
    _require_staff_manager(request.user)
    if request.method != 'POST':
        raise PermissionDenied
    staff_user = _get_staff(request.user, pk)
    temp_password = _generate_temp_password()
    staff_user.set_password(temp_password)
    staff_user.must_change_password = True
    staff_user.save(update_fields=['password', 'must_change_password'])
    try:
        send_mail(
            subject='Your LoanArchive password was reset',
            message=(
                f"Hello {staff_user.first_name},\n\n"
                f"Your temporary password is: {temp_password}\n"
                "Please sign in and change your password immediately."
            ),
            from_email=None,
            recipient_list=[staff_user.email],
            fail_silently=True,
        )
    except Exception:
        pass
    messages.success(request, f'Password reset. Temporary password: {temp_password}')
    return redirect('users:staff')

def profile(request):
    return render(request, 'users/profile.html')
    
def logout_view(request):
    logout(request)
    return redirect('users:login')    

@login_required
def force_password_change(request):
    # If they don't need to change, send them home
    if not request.user.must_change_password:
        return redirect('/')

    if request.method == 'POST':
        form = SetPasswordForm(request.user, request.POST)
        if form.is_valid():
            form.save()
            # Clear the flag
            request.user.must_change_password = False
            request.user.save()
            # Keep them logged in after password change
            update_session_auth_hash(request, request.user)
            return redirect('/')
    else:
        form = SetPasswordForm(request.user)

    return render(request, 'users/force_password_change.html', {'form': form})
        
        
