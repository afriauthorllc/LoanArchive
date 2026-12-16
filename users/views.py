import secrets
import string

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth import update_session_auth_hash
from django.core.mail import send_mail
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render

from billing.models import Subscription
from billing.plans import PLANS
from clients.models import Client
from loans.models import Loan
from transactions.models import Repayment

from .forms import BranchForm, StaffRegistrationForm, StaffUpdateForm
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


def _require_branch_manager(user):
    if user.role != User.Role.OWNER or not user.company_id:
        raise PermissionDenied


def _get_staff(user, pk):
    return get_object_or_404(_staff_queryset(user), pk=pk)


def _company_branch(user, pk):
    return get_object_or_404(Branch, pk=pk, company_id=user.company_id)


@login_required
def branch_management(request):
    _require_branch_manager(request.user)
    company_branches = list(
        Branch.objects.filter(company_id=request.user.company_id).order_by('name')
    )
    branch_ids = [branch.pk for branch in company_branches]

    loan_stats = {
        row['branch_id']: row
        for row in Loan.objects.filter(branch_id__in=branch_ids)
        .values('branch_id')
        .annotate(
            loan_count=Count('pk'),
            active_loan_count=Count('pk', filter=Q(status=Loan.Status.DISBURSED)),
            defaulted_loan_count=Count('pk', filter=Q(status=Loan.Status.DEFAULTED)),
            disbursed_principal=Sum(
                'principal_amount',
                filter=Q(status__in=[
                    Loan.Status.DISBURSED,
                    Loan.Status.FULLY_PAID,
                    Loan.Status.DEFAULTED,
                ]),
            ),
        )
    }
    client_counts = {
        row['branch_id']: row['total']
        for row in Client.objects.filter(branch_id__in=branch_ids)
        .values('branch_id')
        .annotate(total=Count('pk'))
    }
    staff_counts = {
        row['branch_id']: row['total']
        for row in User.objects.filter(branch_id__in=branch_ids, role__in=STAFF_ROLES)
        .values('branch_id')
        .annotate(total=Count('pk'))
    }
    collection_totals = {
        row['branch_id']: row['total']
        for row in Repayment.objects.filter(branch_id__in=branch_ids, is_voided=False)
        .values('branch_id')
        .annotate(total=Sum('amount_paid'))
    }
    subscriptions = {
        subscription.branch_id: subscription
        for subscription in Subscription.objects.filter(branch_id__in=branch_ids)
    }

    for branch in company_branches:
        stats = loan_stats.get(branch.pk, {})
        branch.client_count = client_counts.get(branch.pk, 0)
        branch.staff_count = staff_counts.get(branch.pk, 0)
        branch.loan_count = stats.get('loan_count', 0)
        branch.active_loan_count = stats.get('active_loan_count', 0)
        branch.defaulted_loan_count = stats.get('defaulted_loan_count', 0)
        branch.disbursed_principal = stats.get('disbursed_principal') or 0
        branch.collections_total = collection_totals.get(branch.pk) or 0
        branch.subscription = subscriptions.get(branch.pk)
        if branch.subscription is None:
            branch.subscription, _ = Subscription.objects.get_or_create(branch=branch)
        branch.plan = next(
            (
                plan for plan in PLANS
                if branch.subscription and plan['amount'] == branch.subscription.amount
            ),
            PLANS[0],
        )
        if branch.subscription and branch.plan is PLANS[0] and branch.subscription.amount:
            branch.plan = {
                'slug': 'custom',
                'name': branch.subscription.plan_name,
                'amount': branch.subscription.amount,
            }

    create_form = BranchForm()
    if request.method == 'POST' and request.POST.get('action') == 'create':
        create_form = BranchForm(request.POST)
        if create_form.is_valid():
            branch = create_form.save(commit=False)
            branch.company = request.user.company
            branch.save()
            messages.success(request, f'{branch.name} was created.')
            return redirect('users:branches')

    return render(request, 'users/branch_management.html', {
        'branches': company_branches,
        'create_form': create_form,
        'plans': PLANS,
    })


@login_required
def branch_update(request, pk):
    _require_branch_manager(request.user)
    if request.method != 'POST':
        raise PermissionDenied
    branch = _company_branch(request.user, pk)
    form = BranchForm(request.POST, instance=branch)
    if form.is_valid():
        branch = form.save()
        messages.success(request, f'{branch.name} details were updated.')
    else:
        messages.error(request, 'Branch details were not saved. Enter a branch name and try again.')
    return redirect('users:branches')


@login_required
def branch_update_plan(request, pk):
    _require_branch_manager(request.user)
    if request.method != 'POST':
        raise PermissionDenied
    branch = _company_branch(request.user, pk)
    selected_plan = next(
        (plan for plan in PLANS if plan['slug'] == request.POST.get('plan')),
        None,
    )
    if selected_plan is None:
        messages.error(request, 'Select a valid subscription plan.')
        return redirect('users:branches')

    subscription, _ = Subscription.objects.get_or_create(branch=branch)
    subscription.plan_name = selected_plan['name']
    subscription.amount = selected_plan['amount']
    subscription.save(update_fields=['plan_name', 'amount'])
    messages.success(
        request,
        f'{branch.name} is set to the {selected_plan["name"]} plan. This does not process a payment.',
    )
    return redirect('users:branches')


@login_required
def staff_list(request):
    _require_staff_manager(request.user)

    selected_company_id = request.GET.get('company', '')
    selected_branch_id = request.GET.get('branch', '')
    staff = _staff_queryset(request.user)
    companies = Company.objects.all()
    company_branches = Branch.objects.none()

    if request.user.is_superuser:
        if selected_company_id:
            if companies.filter(pk=selected_company_id).exists():
                staff = staff.filter(company_id=selected_company_id)
                company_branches = Branch.objects.filter(company_id=selected_company_id)
            else:
                selected_company_id = ''
        if selected_branch_id and company_branches.filter(pk=selected_branch_id).exists():
            staff = staff.filter(branch_id=selected_branch_id)
        else:
            selected_branch_id = ''
    else:
        selected_company_id = str(request.user.company_id or '')
        staff = staff.filter(company_id=request.user.company_id)
        company_branches = Branch.objects.filter(company_id=request.user.company_id)
        if selected_branch_id and company_branches.filter(pk=selected_branch_id).exists():
            staff = staff.filter(branch_id=selected_branch_id)
        else:
            selected_branch_id = ''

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
        'company_branches': company_branches,
        'selected_company_id': selected_company_id,
        'selected_branch_id': selected_branch_id,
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
        
        
