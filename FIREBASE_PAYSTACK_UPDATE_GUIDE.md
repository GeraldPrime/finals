# Firebase & Paystack Configuration Update Guide

## Summary
This document outlines the necessary changes to sync the Django admin backend with the updated Firebase account and Paystack keys used in the Flutter customer and driver apps.

---

## Current Configuration Status

### Flutter Apps (Customer & Driver)
- **Firebase Project ID**: `swiftrun-c5bb0`
- **Firebase Project Number**: `897008302996`
- **Paystack Secret Key**: `sk_test_05334fd652c93fec30a7f789eceaf5957a5e61fb`
- **Paystack Public Key**: `pk_test_46913ef1bd8d5436c1421905ce256d15a5fa01e0`

### Django Admin Backend (Current - OLD)
- **Firebase Project ID**: `vlogx-f4c1f` ❌ (OUTDATED)
- **Firebase Credentials File**: `firebase-key.json` (contains old project credentials)
- **Paystack Configuration**: Not directly used (Django reads payment data from Firebase)

---

## Required Updates

### 1. Update Firebase Credentials File ⚠️ CRITICAL

The Django backend needs a new Firebase service account key file for the `swiftrun-c5bb0` project.

#### Steps:
1. **Download New Firebase Service Account Key**:
   - Go to [Firebase Console](https://console.firebase.google.com/)
   - Select project: `swiftrun-c5bb0`
   - Navigate to: Project Settings → Service Accounts
   - Click "Generate New Private Key"
   - Save the downloaded JSON file

2. **Replace the Credentials File**:
   - Replace `/Users/admin/Desktop/FinalYearProject/vlogxadmin/firebase-key.json`
   - The new file should contain:
     - `project_id`: `swiftrun-c5bb0`
     - `client_email`: `firebase-adminsdk-xxxxx@swiftrun-c5bb0.iam.gserviceaccount.com`
     - Updated private key and other credentials

3. **Verify the Update**:
   - The Django settings.py already references this file correctly:
     ```python
     FIREBASE_CREDENTIALS_PATH = os.path.join(BASE_DIR, 'firebase-key.json')
     ```
   - No code changes needed in `settings.py`

### 2. Paystack Configuration

**Good News**: The Django backend does NOT need Paystack keys directly because:
- Django reads payment data from Firebase Firestore (where payment status is stored)
- Payment verification happens via Firebase Cloud Functions webhook
- The Flutter apps handle direct Paystack API calls

**However**, if you need Django to verify payments via Paystack API in the future:
- Add Paystack keys to Django settings (optional):
  ```python
  # In vloxadmin/settings.py
  PAYSTACK_SECRET_KEY = os.environ.get('PAYSTACK_SECRET_KEY', 'sk_test_05334fd652c93fec30a7f789eceaf5957a5e61fb')
  PAYSTACK_PUBLIC_KEY = os.environ.get('PAYSTACK_PUBLIC_KEY', 'pk_test_46913ef1bd8d5436c1421905ce256d15a5fa01e0')
  ```

### 3. Firebase Cloud Functions (Already Updated)

The Firebase Cloud Functions in `/vlogx/functions/index.js` already use:
- Paystack secret key from Firebase Secrets: `PAYSTACK_SECRET_KEY`
- The webhook handler is configured correctly

**Action Required**: Ensure the Firebase Secret is set:
```bash
cd /Users/admin/Desktop/FinalYearProject/vlogx/functions
firebase functions:secrets:set PAYSTACK_SECRET_KEY
# Enter: sk_test_05334fd652c93fec30a7f789eceaf5957a5e61fb
```

---

## Files That Need Updates

### ✅ Already Correct (No Changes Needed)
- `vloxadmin/settings.py` - Correctly references `firebase-key.json`
- `app/firebase_service.py` - Uses Firebase Admin SDK (will work with new credentials)
- `app/views_payments.py` - Reads from Firebase (no Paystack API calls)

### ⚠️ Needs Update
- `firebase-key.json` - **MUST BE REPLACED** with new project credentials
- `vlogx/lib/services/location/get_service_key.dart` - **HARDCODED SERVICE ACCOUNT** credentials need updating (if used for FCM)

### ✅ Already Updated
- `vlogx/lib/services/location/location_service.dart` - FCM URL updated to `swiftrun-c5bb0`
- `vlogx/functions/index.js` - Webhook URL comment updated

---

## Verification Steps

After updating `firebase-key.json`:

1. **Test Firebase Connection**:
   ```bash
   cd /Users/admin/Desktop/FinalYearProject/vlogxadmin
   python manage.py shell
   ```
   ```python
   from app.firebase_service import FirebaseService
   firebase = FirebaseService()
   if firebase.db:
       print("✅ Firebase connected successfully")
       # Test query
       drivers = firebase.get_all_drivers()
       print(f"Found {len(drivers)} drivers")
   else:
       print("❌ Firebase connection failed")
   ```

2. **Check Django Admin Panel**:
   - Start Django server: `python manage.py runserver`
   - Access admin dashboard
   - Verify you can see drivers, customers, and orders from the new Firebase project

3. **Verify Payment Data**:
   - Navigate to Payments section in admin panel
   - Check that payment transactions are visible
   - Verify payment verification status

---

## Important Notes

1. **Backup Old Credentials**: Keep a backup of the old `firebase-key.json` in case you need to rollback
2. **Environment Variables**: If using environment variables for sensitive data, update them accordingly
3. **Firebase Collections**: Ensure the new Firebase project (`swiftrun-c5bb0`) has the same collection structure:
   - `Drivers`
   - `Customers`
   - `DeliveryRequests`
   - `ScheduleRequest`
   - `ChatMessages`
   - `PaymentSettings`
   - etc.

4. **Firebase Cloud Functions**: The webhook URL in the functions code references the old project:
   - Current: `https://us-central1-vlogx-f4c1f.cloudfunctions.net/paystackWebhook`
   - Should be: `https://us-central1-swiftrun-c5bb0.cloudfunctions.net/paystackWebhook` (if different region, adjust)
   - Update Paystack webhook URL in Paystack dashboard to point to the new function URL

---

## Additional Flutter App Updates

### `get_service_key.dart` - Service Account Credentials

The file `vlogx/lib/services/location/get_service_key.dart` contains hardcoded Firebase service account credentials for the old project. If your app uses this for FCM token generation, you need to update it:

1. Get new service account credentials for `swiftrun-c5bb0` project
2. Update the hardcoded JSON in `get_service_key.dart`:
   - `project_id`: `swiftrun-c5bb0`
   - `client_email`: `firebase-adminsdk-xxxxx@swiftrun-c5bb0.iam.gserviceaccount.com`
   - `private_key`: New private key
   - Other credential fields

**Note**: Consider moving these credentials to environment variables or secure storage instead of hardcoding them.

---

## Quick Checklist

### Django Backend
- [ ] Download new Firebase service account key for `swiftrun-c5bb0`
- [ ] Replace `vlogxadmin/firebase-key.json` with new credentials
- [ ] Verify Django can connect to Firebase
- [ ] Test admin panel functionality
- [ ] Verify payment data is visible in Django admin

### Firebase Cloud Functions
- [ ] Update Firebase Cloud Functions secret: `PAYSTACK_SECRET_KEY`
- [ ] Update Paystack webhook URL in Paystack dashboard to point to new Firebase function URL
- [ ] Deploy updated functions if needed

### Flutter Apps (if needed)
- [ ] Update `get_service_key.dart` with new service account credentials (if used)
- [ ] Verify FCM notifications work correctly

---

## Support

If you encounter issues:
1. Check Django logs: `firebase_sync.log`
2. Verify Firebase service account has proper permissions
3. Ensure Firebase project has Firestore enabled
4. Check that collections exist in the new Firebase project
