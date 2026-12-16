from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date

from users.models import Branch

from .forms import ExpenseForm
from .models import Expense


def _available_branches(user):
    if user.is_superuser or user.role == 'SUPERUSER':
        return Branch.objects.all()
    if user.role == 'OWNER' and user.company_id:
        return Branch.objects.filter(company_id=user.company_id)
    if user.branch_id:
        return Branch.objects.filter(pk=user.branch_id)
    return Branch.objects.none()


def _parse_filter_date(value, fallback):
    parsed = parse_date(value or '')
    return parsed if parsed else fallback


@login_required
def expense_list(request):
    branches = _available_branches(request.user)
    today = timezone.localdate()
    month_start = today.replace(day=1)
    start_date = _parse_filter_date(request.GET.get('from'), month_start)
    end_date = _parse_filter_date(request.GET.get('to'), today)
    selected_branch = request.GET.get('branch', '')

    expenses = Expense.objects.filter(branch__in=branches).select_related(
        'branch', 'recorded_by',
    )
    if start_date <= end_date:
        expenses = expenses.filter(expense_date__range=(start_date, end_date))
    else:
        expenses = expenses.none()
    if selected_branch:
        if branches.filter(pk=selected_branch).exists():
            expenses = expenses.filter(branch_id=selected_branch)
        else:
            selected_branch = ''

    form = ExpenseForm(
        request.POST if request.method == 'POST' else None,
        branches=branches,
        initial={'expense_date': today},
    )
    if request.method == 'POST' and form.is_valid():
        expense = form.save(commit=False)
        expense.recorded_by = request.user
        expense.save()
        messages.success(request, 'Branch expense recorded.')
        expense_date = expense.expense_date.isoformat()
        return redirect(
            f'{reverse("expenses:list")}?from={expense_date}&to={expense_date}'
        )

    total_expenses = expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    return render(request, 'expenses/expense_list.html', {
        'form': form,
        'expenses': expenses,
        'total_expenses': total_expenses,
        'branches': branches,
        'selected_branch': selected_branch,
        'start_date': start_date,
        'end_date': end_date,
        'has_branches': branches.exists(),
    })
