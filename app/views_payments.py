# app/views_payments.py
"""
Payment Management Views for VlogX Admin Panel

Provides views for:
- Transaction History
- Revenue Dashboard
- Driver Earnings
- Payment Verification
"""

from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse, HttpResponse
from .firebase_service import FirebaseService
from datetime import datetime, timedelta
import csv
import logging

logger = logging.getLogger(__name__)


@staff_member_required
def transactions_list(request):
    """View all transactions with filtering"""
    try:
        firebase = FirebaseService()
        
        # Get filter parameters
        payment_method = request.GET.get('payment_method', '')
        status = request.GET.get('status', '')
        date_range = request.GET.get('date_range', '')
        
        # Parse date range
        start_date = None
        end_date = None
        if date_range:
            if date_range == 'today':
                start_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            elif date_range == 'week':
                start_date = datetime.now() - timedelta(days=7)
            elif date_range == 'month':
                start_date = datetime.now() - timedelta(days=30)
        
        # Fetch transactions
        transactions = firebase.get_all_transactions(
            limit=500,
            payment_method=payment_method if payment_method else None,
            status=status if status else None,
            start_date=start_date,
            end_date=end_date
        )
        
        # Calculate summary
        total_amount = sum(t.get('deliveryAmount', 0) for t in transactions)
        verified_count = sum(1 for t in transactions if t.get('paymentVerified', False))
        
        context = {
            'transactions': transactions,
            'total_count': len(transactions),
            'total_amount': total_amount,
            'verified_count': verified_count,
            'filters': {
                'payment_method': payment_method,
                'status': status,
                'date_range': date_range,
            }
        }
        
        return render(request, 'payments/transactions_list.html', context)
    except Exception as e:
        logger.error(f"Error in transactions_list: {str(e)}")
        messages.error(request, f"Error loading transactions: {str(e)}")
        return render(request, 'payments/transactions_list.html', {'transactions': []})


@staff_member_required
def revenue_dashboard(request):
    """Revenue analytics dashboard"""
    try:
        firebase = FirebaseService()
        analytics = firebase.get_revenue_analytics()
        
        # Get top drivers
        driver_earnings = firebase.get_driver_earnings_report()[:5]  # Top 5 drivers
        
        context = {
            'analytics': analytics,
            'top_drivers': driver_earnings,
        }
        
        return render(request, 'payments/revenue_dashboard.html', context)
    except Exception as e:
        logger.error(f"Error in revenue_dashboard: {str(e)}")
        messages.error(request, f"Error loading revenue data: {str(e)}")
        return render(request, 'payments/revenue_dashboard.html', {'analytics': {}})


@staff_member_required
def driver_earnings_list(request):
    """Driver earnings summary"""
    try:
        firebase = FirebaseService()
        
        # Get specific driver if requested
        driver_id = request.GET.get('driver_id', '')
        
        earnings = firebase.get_driver_earnings_report(driver_id if driver_id else None)
        
        # Calculate totals
        total_earnings = sum(e.get('total_earnings', 0) for e in earnings)
        total_deliveries = sum(e.get('total_deliveries', 0) for e in earnings)
        
        context = {
            'earnings': earnings,
            'total_earnings': total_earnings,
            'total_deliveries': total_deliveries,
            'driver_count': len(earnings),
            'selected_driver': driver_id,
        }
        
        return render(request, 'payments/driver_earnings.html', context)
    except Exception as e:
        logger.error(f"Error in driver_earnings_list: {str(e)}")
        messages.error(request, f"Error loading driver earnings: {str(e)}")
        return render(request, 'payments/driver_earnings.html', {'earnings': []})


@staff_member_required
def payment_verification_list(request):
    """List all card payments with verification status"""
    try:
        firebase = FirebaseService()
        
        # Get filter parameter
        status_filter = request.GET.get('status', '')  # '', 'verified', 'unverified'
        
        # Get card payments with optional filter
        payments = firebase.get_card_payments(
            verified_filter=status_filter if status_filter else None
        )
        
        # Calculate totals
        total_amount = sum(p.get('deliveryAmount', 0) for p in payments)
        verified_count = sum(1 for p in payments if p.get('paymentVerified', False))
        unverified_count = len(payments) - verified_count
        
        context = {
            'payments': payments,
            'total_count': len(payments),
            'total_amount': total_amount,
            'verified_count': verified_count,
            'unverified_count': unverified_count,
            'status_filter': status_filter,
        }
        
        return render(request, 'payments/payment_verification.html', context)
    except Exception as e:
        logger.error(f"Error in payment_verification_list: {str(e)}")
        messages.error(request, f"Error loading payments: {str(e)}")
        return render(request, 'payments/payment_verification.html', {'payments': []})


@staff_member_required
def verify_payment(request, delivery_id):
    """Manually verify a payment"""
    if request.method == 'POST':
        try:
            firebase = FirebaseService()
            collection = request.POST.get('collection', 'DeliveryRequests')
            
            success = firebase.verify_payment_manually(delivery_id, collection)
            
            if success:
                messages.success(request, f"Payment verified successfully")
            else:
                messages.error(request, "Failed to verify payment")
                
        except Exception as e:
            logger.error(f"Error verifying payment: {str(e)}")
            messages.error(request, f"Error: {str(e)}")
    
    return redirect('payment_verification_list')


@staff_member_required
def flag_payment(request, delivery_id):
    """Flag a payment for review"""
    if request.method == 'POST':
        try:
            firebase = FirebaseService()
            collection = request.POST.get('collection', 'DeliveryRequests')
            reason = request.POST.get('reason', 'Flagged by admin')
            
            success = firebase.flag_payment(delivery_id, reason, collection)
            
            if success:
                messages.success(request, f"Payment flagged for review")
            else:
                messages.error(request, "Failed to flag payment")
                
        except Exception as e:
            logger.error(f"Error flagging payment: {str(e)}")
            messages.error(request, f"Error: {str(e)}")
    
    return redirect('payment_verification_list')


@staff_member_required
def export_transactions_csv(request):
    """Export transactions to CSV"""
    try:
        firebase = FirebaseService()
        
        # Get filter parameters
        payment_method = request.GET.get('payment_method', '')
        status = request.GET.get('status', 'ended')
        
        transactions = firebase.get_all_transactions(
            limit=1000,
            payment_method=payment_method if payment_method else None,
            status=status if status else None
        )
        
        # Create CSV response
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="transactions_{datetime.now().strftime("%Y%m%d")}.csv"'
        
        writer = csv.writer(response)
        writer.writerow([
            'Order ID', 'Customer', 'Driver', 'Amount', 'Payment Method',
            'Status', 'Verified', 'Date', 'Pickup', 'Dropoff'
        ])
        
        for t in transactions:
            date_created = t.get('dateCreated', '')
            if hasattr(date_created, 'strftime'):
                date_created = date_created.strftime('%Y-%m-%d %H:%M')
            elif hasattr(date_created, 'timestamp'):
                date_created = datetime.fromtimestamp(date_created.timestamp()).strftime('%Y-%m-%d %H:%M')
            
            writer.writerow([
                t.get('id', '')[:8],
                t.get('userName', 'N/A'),
                t.get('driverID', 'N/A')[:8] if t.get('driverID') else 'Unassigned',
                t.get('deliveryAmount', 0),
                t.get('paymentMethod', 'N/A'),
                t.get('status', 'N/A'),
                'Yes' if t.get('paymentVerified', False) else 'No',
                date_created,
                t.get('pickupLocation', 'N/A')[:50],
                t.get('dropOffLocation', 'N/A')[:50],
            ])
        
        return response
        
    except Exception as e:
        logger.error(f"Error exporting transactions: {str(e)}")
        messages.error(request, f"Error exporting: {str(e)}")
        return redirect('transactions_list')
