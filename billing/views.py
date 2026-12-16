# billing/views.py
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import Subscription

PLANS = [
    {
        'slug': 'basic',
        'name': 'Basic',
        'amount': 0,
        'description': 'The essentials to get started.',
        'fit': 'For solo lenders getting organized',
        'features': ['1 branch', 'Up to 50 active clients', 'Loan and repayment tracking', 'Essential reports'],
    },
    {
        'slug': 'starter',
        'name': 'Starter',
        'amount': 25000,
        'description': 'More room for your growing portfolio.',
        'fit': 'For small, growing teams',
        'features': ['1 branch', 'Up to 500 active clients', 'Team access for 3 staff', 'Reports and payment reminders'],
    },
    {
        'slug': 'growth',
        'name': 'Growth',
        'amount': 65000,
        'description': 'Everything you need to scale confidently.',
        'fit': 'For established lending teams',
        'featured': True,
        'features': ['1 branch', 'Unlimited clients and loans', 'Team access for 10 staff', 'Advanced reports and priority support'],
    },
    {
        'slug': 'portfolio',
        'name': 'Portfolio',
        'amount': 150000,
        'description': 'More control across multiple locations.',
        'fit': 'For multi-branch operations',
        'features': ['Up to 5 branches', 'Unlimited clients and loans', 'Unlimited team access', 'Consolidated reports and priority support'],
    },
]

@login_required
def billing_page(request):
    # Get branch from logged in user
    branch = getattr(request.user, 'branch', None)
    if not branch:
        # If user model has branch_id or similar, adjust here
        branch = request.user.branch_set.first() if hasattr(request.user, 'branch_set') else None
    
    subscription = None
    payments = []
    if branch:
        subscription = getattr(branch, 'billing_subscription', None)
        payments = branch.billing_payments.all().order_by('-created_at')[:10]

    current_plan = next(
        (plan for plan in PLANS if subscription and plan['amount'] == subscription.amount),
        PLANS[0],
    )
    if subscription and current_plan is PLANS[0] and subscription.amount:
        current_plan = {
            'slug': 'custom',
            'name': subscription.plan_name,
            'amount': subscription.amount,
        }
    
    return render(request, 'billing.html', {
        'branch': branch,
        'subscription': subscription,
        'days_left': subscription.days_left if subscription else 0,
        'progress_percent': subscription.progress_percent if subscription else 0,
        'payments': payments,
        'plans': PLANS,
        'current_plan': current_plan,
    })

@login_required
def billing_pay(request):
    # For now just redirect - we will add MoMo logic later
    return redirect('billing')
    
    