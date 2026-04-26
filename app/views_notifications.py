from django.shortcuts import render, redirect
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from app.firebase_service import FirebaseService
import json

firebase_service = FirebaseService()


@staff_member_required
def customer_push_notifications(request):
    """View for sending push notifications to customers"""
    success = error = None
    customers = firebase_service.get_all_customers()
    
    # Count customers with FCM tokens (userToken is the field used by SwiftRun)
    customers_with_tokens = len([c for c in customers if c.get('userToken') or c.get('fcmToken') or c.get('deviceToken') or c.get('token')])
    total_customers = len(customers)
    
    # Get recent notification history
    history = firebase_service.get_notification_history(limit=10)
    customer_history = [h for h in history if h.get('type') == 'customer']
    
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        body = request.POST.get('message', '').strip()
        target = request.POST.get('target', 'all')
        selected_customers = request.POST.getlist('selected_customers')  # Multiple selection
        
        if not title or not body:
            error = 'Title and message are required.'
        else:
            # Prepare data payload
            data = {
                'type': 'admin_notification',
                'click_action': 'FLUTTER_NOTIFICATION_CLICK',
            }
            
            if target == 'selected' and selected_customers:
                # Send to selected customers
                result = firebase_service.send_push_to_selected_customers(selected_customers, title, body, data)
                if result.get('success'):
                    sent = result.get("sent", 0)
                    failed = result.get("failed", 0)
                    if failed > 0:
                        success = f'Push notification sent to {sent} customers! ({failed} failed - expired/invalid tokens)'
                    else:
                        success = f'Push notification sent to {sent} customers successfully!'
                else:
                    error = f'Failed to send: {result.get("error", "Unknown error")}'
                
                # Save history
                firebase_service.save_notification_history('customer', f'{len(selected_customers)} selected', title, body, result)
            else:
                # Send to all customers
                result = firebase_service.send_push_to_all_customers(title, body, data)
                if result.get('success'):
                    sent = result.get("sent", 0)
                    failed = result.get("failed", 0)
                    if failed > 0:
                        success = f'Push notification sent to {sent} customers! ({failed} failed - likely expired/invalid tokens from users who uninstalled the app or haven\'t opened it recently)'
                    else:
                        success = f'Push notification sent to {sent} customers successfully!'
                else:
                    error = f'Failed to send: {result.get("error", "Unknown error")}'
                
                # Save history
                firebase_service.save_notification_history('customer', 'all', title, body, result)
    
    # Prepare customer list with token info (userToken is the main field)
    customer_list = [
        {
            'id': c.get('id'),
            'name': f"{c.get('firstName', '')} {c.get('lastName', '')}".strip() or 'Unknown',
            'email': c.get('email', 'No email'),
            'phone': c.get('phoneNumber', ''),
            'has_token': bool(c.get('userToken') or c.get('fcmToken') or c.get('deviceToken') or c.get('token'))
        }
        for c in customers
    ]
    
    return render(request, 'notifications/customer_push.html', {
        'success': success,
        'error': error,
        'total_customers': total_customers,
        'customers_with_tokens': customers_with_tokens,
        'customer_list': customer_list,
        'history': customer_history[:5],
    })


@staff_member_required
def driver_push_notifications(request):
    """View for sending push notifications to drivers"""
    success = error = None
    drivers = firebase_service.get_all_drivers()
    
    # Count drivers with FCM tokens (userToken is the field used by SwiftRun)
    drivers_with_tokens = len([d for d in drivers if d.get('userToken') or d.get('fcmToken') or d.get('deviceToken') or d.get('token')])
    total_drivers = len(drivers)
    
    # Get recent notification history
    history = firebase_service.get_notification_history(limit=10)
    driver_history = [h for h in history if h.get('type') == 'driver']
    
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        body = request.POST.get('message', '').strip()
        target = request.POST.get('target', 'all')
        selected_drivers = request.POST.getlist('selected_drivers')  # Multiple selection
        
        if not title or not body:
            error = 'Title and message are required.'
        else:
            # Prepare data payload
            data = {
                'type': 'admin_notification',
                'click_action': 'FLUTTER_NOTIFICATION_CLICK',
            }
            
            if target == 'selected' and selected_drivers:
                # Send to selected drivers
                result = firebase_service.send_push_to_selected_drivers(selected_drivers, title, body, data)
                if result.get('success'):
                    sent = result.get("sent", 0)
                    failed = result.get("failed", 0)
                    if failed > 0:
                        success = f'Push notification sent to {sent} drivers! ({failed} failed - expired/invalid tokens)'
                    else:
                        success = f'Push notification sent to {sent} drivers successfully!'
                else:
                    error = f'Failed to send: {result.get("error", "Unknown error")}'
                
                # Save history
                firebase_service.save_notification_history('driver', f'{len(selected_drivers)} selected', title, body, result)
            else:
                # Send to all drivers
                result = firebase_service.send_push_to_all_drivers(title, body, data)
                if result.get('success'):
                    sent = result.get("sent", 0)
                    failed = result.get("failed", 0)
                    if failed > 0:
                        success = f'Push notification sent to {sent} drivers! ({failed} failed - expired/invalid tokens from inactive users)'
                    else:
                        success = f'Push notification sent to {sent} drivers successfully!'
                else:
                    error = f'Failed to send: {result.get("error", "Unknown error")}'
                
                # Save history
                firebase_service.save_notification_history('driver', 'all', title, body, result)
    
    # Prepare driver list with token info (userToken is the main field)
    driver_list = [
        {
            'id': d.get('id'),
            'name': f"{d.get('firstName', '')} {d.get('lastName', '')}".strip() or 'Unknown',
            'email': d.get('email', 'No email'),
            'phone': d.get('phoneNumber', ''),
            'has_token': bool(d.get('userToken') or d.get('fcmToken') or d.get('deviceToken') or d.get('token')),
            'is_online': d.get('isDriverOnline', False)
        }
        for d in drivers
    ]
    
    return render(request, 'notifications/driver_push.html', {
        'success': success,
        'error': error,
        'total_drivers': total_drivers,
        'drivers_with_tokens': drivers_with_tokens,
        'driver_list': driver_list,
        'history': driver_history[:5],
    })


@staff_member_required
def notification_history(request):
    """View notification history"""
    history = firebase_service.get_notification_history(limit=100)
    
    return render(request, 'notifications/history.html', {
        'history': history,
    })


@csrf_exempt
@staff_member_required
def send_push_ajax(request):
    """AJAX endpoint for sending push notifications with progress"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request method'}, status=400)
    
    try:
        data = json.loads(request.body)
        notification_type = data.get('type')  # 'customer' or 'driver'
        target = data.get('target', 'all')
        target_id = data.get('target_id')
        title = data.get('title', '').strip()
        body = data.get('message', '').strip()
        
        if not title or not body:
            return JsonResponse({'error': 'Title and message are required'}, status=400)
        
        payload = {
            'type': 'admin_notification',
            'click_action': 'FLUTTER_NOTIFICATION_CLICK',
        }
        
        if notification_type == 'customer':
            if target == 'single' and target_id:
                result = firebase_service.send_push_to_single_customer(target_id, title, body, payload)
            else:
                result = firebase_service.send_push_to_all_customers(title, body, payload)
        elif notification_type == 'driver':
            if target == 'single' and target_id:
                result = firebase_service.send_push_to_single_driver(target_id, title, body, payload)
            else:
                result = firebase_service.send_push_to_all_drivers(title, body, payload)
        else:
            return JsonResponse({'error': 'Invalid notification type'}, status=400)
        
        # Save history
        firebase_service.save_notification_history(
            notification_type, 
            target_id if target == 'single' else 'all', 
            title, 
            body, 
            result
        )
        
        return JsonResponse(result)
        
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

