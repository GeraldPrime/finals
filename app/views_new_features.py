# views_new_features.py - New feature views for admin panel
from django.shortcuts import render, redirect
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.contrib import messages
from .firebase_service import FirebaseService
import logging

logger = logging.getLogger(__name__)
firebase_service = FirebaseService()


# ============================================
# SCHEDULED REQUESTS
# ============================================

@staff_member_required(login_url='signin')
def scheduled_requests_list(request):
    """List all scheduled delivery requests"""
    status_filter = request.GET.get('status', '')
    
    if status_filter:
        scheduled_requests = firebase_service.get_all_scheduled_requests(status=status_filter)
    else:
        scheduled_requests = firebase_service.get_all_scheduled_requests()
    
    # Resolve User Names
    customer_map = firebase_service.get_all_customers_map()
    for req in scheduled_requests:
        user_id = req.get('userID')
        if user_id and user_id in customer_map:
            req['userName'] = customer_map[user_id]['name']
        else:
            req['userName'] = req.get('senderName', 'Unknown')
    
    context = {
        'scheduled_requests': scheduled_requests,
        'status_filter': status_filter,
        'total_count': len(scheduled_requests),
    }
    return render(request, 'scheduled_requests/list.html', context)


@staff_member_required(login_url='signin')
def scheduled_request_detail(request, request_id):
    """View details of a scheduled request"""
    scheduled_request = firebase_service.get_scheduled_request_by_id(request_id)
    
    if not scheduled_request:
        messages.error(request, 'Scheduled request not found')
        return redirect('scheduled_requests')
    
    # Get customer and driver info if available
    customer = None
    driver = None
    if scheduled_request.get('userID'):
        customer = firebase_service.get_customer_by_id(scheduled_request['userID'])
    if scheduled_request.get('driverID'):
        driver = firebase_service.get_driver_by_id(scheduled_request['driverID'])
    
    context = {
        'request': scheduled_request,
        'customer': customer,
        'driver': driver,
    }
    return render(request, 'scheduled_requests/detail.html', context)


@staff_member_required(login_url='signin')
def cancel_scheduled_request(request, request_id):
    """Cancel a scheduled request"""
    if request.method == 'POST':
        success = firebase_service.update_scheduled_request(request_id, {'status': 'cancelled'})
        if success:
            messages.success(request, 'Scheduled request cancelled successfully')
        else:
            messages.error(request, 'Failed to cancel scheduled request')
    return redirect('scheduled_requests')


# ============================================
# CHAT MESSAGES
# ============================================

@staff_member_required(login_url='signin')
def chat_messages_list(request):
    """List all chat conversations grouped by driver"""
    drivers_with_chats = firebase_service.get_grouped_chat_drivers()
    
    # Calculate totals
    total_drivers = len(drivers_with_chats)
    total_conversations = sum(len(d['conversations']) for d in drivers_with_chats)
    
    context = {
        'drivers': drivers_with_chats,
        'total_drivers': total_drivers,
        'total_conversations': total_conversations,
    }
    return render(request, 'chat_messages/list.html', context)


@staff_member_required(login_url='signin')
def chat_conversation_detail(request, conversation_id):
    """View messages in a conversation"""
    messages_list = firebase_service.get_chat_messages(conversation_id)
    # Sort by time ASCENDING (Oldest -> Newest) so chat reads top-to-bottom
    messages_list.sort(key=lambda x: x.get('addtime'), reverse=False)
    
    # Identify participants
    parts = conversation_id.split('_')
    driver_id = None
    customer_id = None
    driver_name = "Driver"
    customer_name = "Customer"
    
    if len(parts) >= 2:
        driver_map = firebase_service.get_all_drivers_map()
        customer_map = firebase_service.get_all_customers_map()
        
        for part in parts:
            if part in driver_map:
                driver_id = part
                driver_name = driver_map[part]['name']
                # The other is the customer
                customer_id = next((p for p in parts if p != driver_id), None)
                if customer_id and customer_id in customer_map:
                    customer_name = customer_map[customer_id]['name']
                break
        
        # Fallback if no driver found
        if not driver_id:
            driver_id = parts[0]
            customer_id = parts[1]

    context = {
        'conversation_id': conversation_id,
        'chat_messages': messages_list,
        'driver_id': driver_id,
        'driver_name': driver_name,
        'customer_id': customer_id,
        'customer_name': customer_name,
    }
    context = {
        'conversation_id': conversation_id,
        'chat_messages': messages_list,
        'driver_id': driver_id,
        'driver_name': driver_name,
        'customer_id': customer_id,
        'customer_name': customer_name,
    }
    return render(request, 'chat_messages/detail.html', context)


# ============================================
# SUPPORT MESSAGES (INBOX)
# ============================================

@staff_member_required(login_url='signin')
def support_messages_list(request):
    """List all support messages from customers and drivers"""
    support_msgs = firebase_service.get_support_messages()
    
    # Filter logic
    msg_type = request.GET.get('type')
    if msg_type:
        support_msgs = [m for m in support_msgs if m['type'] == msg_type]
    
    # Calculate counts
    total_count = len(support_msgs)
    customer_count = sum(1 for m in support_msgs if m['type'] == 'customer')
    driver_count = sum(1 for m in support_msgs if m['type'] == 'driver')
    
    context = {
        'support_msgs': support_msgs,
        'total_count': total_count,
        'customer_count': customer_count,
        'driver_count': driver_count,
        'current_filter': msg_type,
    }
    return render(request, 'support_messages/list.html', context)



# ============================================
# USER SESSIONS
# ============================================

@staff_member_required(login_url='signin')
def sessions_list(request):
    """List all active user sessions"""
    sessions = firebase_service.get_all_sessions(limit=200)
    
    # Count by user type
    customer_count = sum(1 for s in sessions if s.get('userType') == 'customer')
    driver_count = sum(1 for s in sessions if s.get('userType') == 'driver')
    
    # Filter by type
    user_type = request.GET.get('type')
    if user_type:
        sessions = [s for s in sessions if s.get('userType') == user_type]
    
    context = {
        'sessions': sessions,
        'total_count': customer_count + driver_count,
        'customer_count': customer_count,
        'driver_count': driver_count,
        'current_filter': user_type,
    }
    return render(request, 'sessions/list.html', context)


@staff_member_required(login_url='signin')
def delete_session(request, session_id):
    """Delete/invalidate a session (force logout)"""
    if request.method == 'POST':
        success = firebase_service.delete_session(session_id)
        if success:
            messages.success(request, 'Session terminated successfully')
        else:
            messages.error(request, 'Failed to terminate session')
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': success})
    return redirect('sessions_list')


@staff_member_required(login_url='signin')
def delete_user_sessions(request, user_id):
    """Delete all sessions for a user"""
    if request.method == 'POST':
        count = firebase_service.delete_user_all_sessions(user_id)
        messages.success(request, f'Terminated {count} sessions for user')
    
    return redirect('sessions_list')


# ============================================
# RATINGS MODERATION
# ============================================

@staff_member_required(login_url='signin')
def ratings_list(request):
    """List all ratings for moderation"""
    # Get all drivers for filter dropdown
    drivers = firebase_service.get_all_drivers()
    drivers.sort(key=lambda x: (x.get('firstName', '') + x.get('lastName', '')).lower())
    
    # Filter by Driver if requested
    driver_id = request.GET.get('driver_id')
    if driver_id:
        # Use optimized method for specific driver
        ratings = firebase_service.get_driver_ratings(driver_id, limit=None)
    else:
        # Get global recent ratings
        ratings = firebase_service.get_all_ratings(limit=100)
    
    # Enrich with driver and customer names
    for rating in ratings:
        if rating.get('driverId'):
            # Optimization: could use the drivers list we already fetched if we map it
            # But get_driver_by_id checks cache anyway
            driver = firebase_service.get_driver_by_id(rating['driverId'])
            if driver:
                rating['driver_name'] = f"{driver.get('firstName', '')} {driver.get('lastName', '')}".strip()
        if rating.get('customerId') or rating.get('userId'):
            customer_id = rating.get('customerId') or rating.get('userId')
            customer = firebase_service.get_customer_by_id(customer_id)
            if customer:
                rating['customer_name'] = f"{customer.get('firstName', '')} {customer.get('lastName', '')}".strip()
                
        # Normalize rating value for sorting
        if 'rating' not in rating:
             rating['rating'] = rating.get('driverRating', 0)
    
    # Sorting Logic
    sort_by = request.GET.get('sort_by', 'date')
    order = request.GET.get('order', 'desc')
    reverse = order == 'desc'
    
    if sort_by == 'date':
        # Already sorted by date desc from DB, so only reverse if asc needed
        ratings.sort(key=lambda x: str(x.get('dateCreated', '')), reverse=reverse)
    elif sort_by == 'rating':
        ratings.sort(key=lambda x: float(x.get('rating', 0)), reverse=reverse)
    elif sort_by == 'driver_name':
        ratings.sort(key=lambda x: x.get('driver_name', '').lower(), reverse=reverse)
    elif sort_by == 'customer_name':
        ratings.sort(key=lambda x: x.get('customer_name', '').lower(), reverse=reverse)

    context = {
        'ratings': ratings,
        'drivers': drivers,
        'selected_driver_id': driver_id,
        'total_count': len(ratings),
        'sort_by': sort_by,
        'order': order
    }
    return render(request, 'ratings/list.html', context)


@staff_member_required(login_url='signin')
def delete_rating(request, rating_id):
    """Delete a rating (moderation)"""
    if request.method == 'POST':
        success = firebase_service.delete_rating(rating_id)
        if success:
            messages.success(request, 'Rating deleted successfully')
        else:
            messages.error(request, 'Failed to delete rating')
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': success})
    return redirect('ratings_list')


# ============================================
# APPROVAL WORKFLOWS
# ============================================

@staff_member_required(login_url='signin')
def approvals_dashboard(request):
    """Dashboard showing pending approvals"""
    pending_drivers = firebase_service.get_pending_driver_documents()
    pending_vehicles = firebase_service.get_pending_vehicles()
    
    context = {
        'pending_drivers': pending_drivers,
        'pending_vehicles': pending_vehicles,
        'driver_count': len(pending_drivers),
        'vehicle_count': len(pending_vehicles),
    }
    return render(request, 'approvals/dashboard.html', context)


@staff_member_required(login_url='signin')
def pending_driver_approvals(request):
    """List drivers pending approval"""
    pending_drivers = firebase_service.get_pending_driver_documents()
    
    context = {
        'pending_drivers': pending_drivers,
        'total_count': len(pending_drivers),
    }
    return render(request, 'approvals/drivers.html', context)


@staff_member_required(login_url='signin')
def approve_driver(request, driver_id):
    """Approve or reject a driver"""
    if request.method == 'POST':
        action = request.POST.get('action', 'approve')
        approved = action == 'approve'
        
        success = firebase_service.approve_driver_documents(driver_id, approved)
        if success:
            messages.success(request, f'Driver {"approved" if approved else "rejected"} successfully')
        else:
            messages.error(request, 'Failed to update driver approval status')
    
    return redirect('pending_driver_approvals')


@staff_member_required(login_url='signin')
def pending_vehicle_approvals(request):
    """List vehicles pending approval"""
    pending_vehicles = firebase_service.get_pending_vehicles()
    
    context = {
        'pending_vehicles': pending_vehicles,
        'total_count': len(pending_vehicles),
    }
    return render(request, 'approvals/vehicles.html', context)


@staff_member_required(login_url='signin')
def approve_vehicle(request, vehicle_id):
    """Approve or reject a vehicle"""
    if request.method == 'POST':
        action = request.POST.get('action', 'approve')
        approved = action == 'approve'
        
        success = firebase_service.approve_vehicle(vehicle_id, approved)
        if success:
            messages.success(request, f'Vehicle {"approved" if approved else "rejected"} successfully')
        else:
            messages.error(request, 'Failed to update vehicle approval status')
    
    return redirect('pending_vehicle_approvals')


# ============================================
# DRIVER BALANCE MANAGEMENT
# ============================================

@staff_member_required(login_url='signin')
def driver_balance(request, driver_id):
    """View driver balance details"""
    driver = firebase_service.get_driver_by_id(driver_id)
    if not driver:
        messages.error(request, 'Driver not found')
        return redirect('drivers_management')
    
    balance_info = firebase_service.get_driver_balance_info(driver_id)
    transactions = firebase_service.get_balance_transactions(driver_id=driver_id, limit=20)
    
    context = {
        'driver': driver,
        'balance_info': balance_info,
        'transactions': transactions,
    }
    return render(request, 'drivers/balance.html', context)


@staff_member_required(login_url='signin')
def update_driver_balance(request, driver_id):
    """Update driver balance (credit/debit)"""
    if request.method == 'POST':
        try:
            amount = float(request.POST.get('amount', 0))
            operation = request.POST.get('operation', 'credit')
            reason = request.POST.get('reason', 'Admin adjustment')
            
            if amount <= 0:
                messages.error(request, 'Amount must be greater than 0')
            else:
                success = firebase_service.update_driver_balance(driver_id, amount, operation, reason)
                if success:
                    messages.success(request, f'Successfully {operation}ed ₦{amount:,.2f} to driver balance')
                else:
                    messages.error(request, 'Failed to update balance')
        except ValueError:
            messages.error(request, 'Invalid amount')
    
    return redirect('driver_balance', driver_id=driver_id)


@staff_member_required(login_url='signin')
def balance_transactions(request):
    """View all balance transactions"""
    driver_id = request.GET.get('driver_id', '')
    
    if driver_id:
        transactions = firebase_service.get_balance_transactions(driver_id=driver_id)
    else:
        transactions = firebase_service.get_balance_transactions()
    
    # Get all drivers for filter dropdown
    drivers = firebase_service.get_all_drivers()
    
    context = {
        'transactions': transactions,
        'drivers': drivers,
        'selected_driver': driver_id,
        'total_count': len(transactions),
    }
    return render(request, 'transactions/list.html', context)
