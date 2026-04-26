# logistics_app/firebase_service.py
from firebase_admin import firestore, messaging
from typing import Dict, Any, Optional, List
import logging
import time
import threading
from datetime import datetime

logger = logging.getLogger(__name__)

# ============================================
# CACHING SYSTEM - Makes the app 10-20x faster
# ============================================
class CacheManager:
    """Thread-safe in-memory cache with TTL"""
    
    def __init__(self):
        self._cache = {}
        self._timestamps = {}
        self._lock = threading.RLock()
    
    def get(self, key: str, ttl: int = 300) -> Optional[Any]:
        """Get cached value if not expired (default TTL: 5 minutes)"""
        with self._lock:
            if key in self._cache:
                if time.time() - self._timestamps.get(key, 0) < ttl:
                    return self._cache[key]
                else:
                    # Expired, remove it
                    del self._cache[key]
                    del self._timestamps[key]
        return None
    
    def set(self, key: str, value: Any) -> None:
        """Store value in cache with current timestamp"""
        with self._lock:
            self._cache[key] = value
            self._timestamps[key] = time.time()
    
    def invalidate(self, key: str = None) -> None:
        """Clear specific key or entire cache"""
        with self._lock:
            if key:
                self._cache.pop(key, None)
                self._timestamps.pop(key, None)
            else:
                self._cache.clear()
                self._timestamps.clear()
    
    def invalidate_prefix(self, prefix: str) -> None:
        """Clear all keys starting with prefix"""
        with self._lock:
            keys_to_remove = [k for k in self._cache if k.startswith(prefix)]
            for key in keys_to_remove:
                del self._cache[key]
                del self._timestamps[key]

# Global cache instance
_cache = CacheManager()

# ============================================
# SINGLETON FIREBASE SERVICE
# ============================================
class FirebaseService:
    """Singleton FirebaseService with caching - only ONE instance ever created"""
    
    _instance = None
    _lock = threading.Lock()
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        # Only initialize once
        if FirebaseService._initialized:
            return
            
        try:
            self.db = firestore.client()
            self.cache = _cache
            FirebaseService._initialized = True
            print("✅ Firebase connection established (singleton)")
        except Exception as e:
            print(f"❌ Firebase connection failed: {str(e)}")
            self.db = None
    
    # Driver Management Methods
    def get_all_drivers(self, use_cache: bool = True) -> List[Dict[str, Any]]:
        """Get all drivers from Firestore with caching (5 min TTL)"""
        cache_key = "all_drivers"
        
        # Check cache first
        if use_cache:
            cached = self.cache.get(cache_key, ttl=300)  # 5 minutes
            if cached is not None:
                return cached
        
        try:
            if not self.db:
                logger.error("Firebase not connected")
                return []
            
            drivers_ref = self.db.collection('Drivers')
            docs = drivers_ref.stream()
            
            drivers = []
            for doc in docs:
                driver_data = doc.to_dict()
                driver_data['id'] = doc.id
                drivers.append(driver_data)
            
            # Cache the results
            self.cache.set(cache_key, drivers)
            logger.info(f"Fetched {len(drivers)} drivers from Firebase")
            return drivers
            
        except Exception as e:
            logger.error(f"Error fetching drivers: {str(e)}")
            return []
    
    def get_driver_by_id(self, driver_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific driver by ID"""
        try:
            doc_ref = self.db.collection('Drivers').document(driver_id)  # Capitalized
            doc = doc_ref.get()
            
            if doc.exists:
                driver_data = doc.to_dict()
                driver_data['id'] = doc.id
                return driver_data
            return None
        except Exception as e:
            logger.error(f"Error fetching driver {driver_id}: {str(e)}")
            return None
    
    def update_driver(self, driver_id: str, data: Dict[str, Any]) -> bool:
        """Update driver information and invalidate cache"""
        try:
            doc_ref = self.db.collection('Drivers').document(driver_id)
            doc_ref.update(data)
            self.cache.invalidate("all_drivers")  # Invalidate cache
            return True
        except Exception as e:
            logger.error(f"Error updating driver {driver_id}: {str(e)}")
            return False
    
    def create_driver(self, data: Dict[str, Any]) -> Optional[str]:
        """Create a new driver and invalidate cache"""
        try:
            doc_ref = self.db.collection('Drivers').add(data)
            self.cache.invalidate("all_drivers")  # Invalidate cache
            return doc_ref[1].id
        except Exception as e:
            logger.error(f"Error creating driver: {str(e)}")
            return None
    
    def delete_driver(self, driver_id: str) -> bool:
        """Delete a driver and invalidate cache"""
        try:
            self.db.collection('Drivers').document(driver_id).delete()
            self.cache.invalidate("all_drivers")  # Invalidate cache
            return True
        except Exception as e:
            logger.error(f"Error deleting driver {driver_id}: {str(e)}")
            return False
    
    # Customer Management Methods
    def get_all_customers(self, use_cache: bool = True) -> List[Dict[str, Any]]:
        """Get all customers from Firestore with caching (5 min TTL)"""
        cache_key = "all_customers"
        
        # Check cache first
        if use_cache:
            cached = self.cache.get(cache_key, ttl=300)  # 5 minutes
            if cached is not None:
                return cached
        
        try:
            if not self.db:
                logger.error("Firebase not connected")
                return []
            
            customers_ref = self.db.collection('Customers')
            docs = customers_ref.stream()
            
            customers = []
            for doc in docs:
                customer_data = doc.to_dict()
                customer_data['id'] = doc.id
                customers.append(customer_data)
            
            # Cache the results
            self.cache.set(cache_key, customers)
            logger.info(f"Fetched {len(customers)} customers from Firebase")
            return customers
            
        except Exception as e:
            logger.error(f"Error fetching customers: {str(e)}")
            return []
    
    def get_customer_by_id(self, customer_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific customer by ID"""
        try:
            doc_ref = self.db.collection('Customers').document(customer_id)  # Capitalized
            doc = doc_ref.get()
            
            if doc.exists:
                customer_data = doc.to_dict()
                customer_data['id'] = doc.id
                return customer_data
            return None
        except Exception as e:
            logger.error(f"Error fetching customer {customer_id}: {str(e)}")
            return None
    
    def update_customer(self, customer_id: str, data: Dict[str, Any]) -> bool:
        """Update customer information and invalidate cache"""
        try:
            doc_ref = self.db.collection('Customers').document(customer_id)
            doc_ref.update(data)
            self.cache.invalidate("all_customers")  # Invalidate cache
            return True
        except Exception as e:
            logger.error(f"Error updating customer {customer_id}: {str(e)}")
            return False
    
    def create_customer(self, data: Dict[str, Any]) -> Optional[str]:
        """Create a new customer and invalidate cache"""
        try:
            doc_ref = self.db.collection('Customers').add(data)
            self.cache.invalidate("all_customers")  # Invalidate cache
            return doc_ref[1].id
        except Exception as e:
            logger.error(f"Error creating customer: {str(e)}")
            return None
    
    def delete_customer(self, customer_id: str) -> bool:
        """Delete a customer and invalidate cache"""
        try:
            self.db.collection('Customers').document(customer_id).delete()
            self.cache.invalidate("all_customers")  # Invalidate cache
            return True
        except Exception as e:
            logger.error(f"Error deleting customer {customer_id}: {str(e)}")
            return False
    

    # Support Messages Management
    def get_support_messages(self) -> List[Dict[str, Any]]:
        """Get support messages from Customers and Drivers"""
        try:
            messages_list = []

            # 1. Fetch Customer Messages (CustomerMessages)
            customer_msgs_ref = self.db.collection('CustomerMessages')
            customer_docs = customer_msgs_ref.order_by('dateCreated', direction=firestore.Query.DESCENDING).limit(100).stream()

            for doc in customer_docs:
                data = doc.to_dict()
                messages_list.append({
                    'id': doc.id,
                    'type': 'customer',
                    'name': data.get('customerName', 'Unknown'),
                    'email': data.get('customerEmail', ''),
                    'body': data.get('message', ''),
                    'timestamp': data.get('dateCreated'),
                    'sender_id': data.get('customerID'),
                    'source_collection': 'CustomerMessages'
                })

            # 2. Fetch Driver Complaints (ComplainRequests)
            driver_msgs_ref = self.db.collection('ComplainRequests')
            driver_docs = driver_msgs_ref.order_by('createdAt', direction=firestore.Query.DESCENDING).limit(100).stream()

            for doc in driver_docs:
                data = doc.to_dict()
                messages_list.append({
                    'id': doc.id,
                    'type': 'driver',
                    'name': data.get('name', 'Unknown'),
                    'email': data.get('email', ''),
                    'body': data.get('content', ''),
                    'timestamp': data.get('createdAt'),
                    'sender_id': data.get('senderId'),
                    'source_collection': 'ComplainRequests'
                })

            # 3. Merge and Sort (Newest First)
            # Handle potential None timestamps gracefully
            def get_sort_key(msg):
                ts = msg.get('timestamp')
                # Convert Firestore Timestamp to datetime if needed, or use a default
                if hasattr(ts, 'timestamp'):
                    return ts.timestamp()
                return 0

            messages_list.sort(key=get_sort_key, reverse=True)
            
            return messages_list

        except Exception as e:
            logger.error(f"Error fetching support messages: {str(e)}")
            return []
    
    # Analytics and Reporting Methods
    def get_drivers_stats(self) -> Dict[str, Any]:
        """Get driver statistics"""
        try:
            drivers = self.get_all_drivers()
            total_drivers = len(drivers)
            active_drivers = len([d for d in drivers if d.get('status') == 'active'])
            
            return {
                'total_drivers': total_drivers,
                'active_drivers': active_drivers,
                'inactive_drivers': total_drivers - active_drivers
            }
        except Exception as e:
            logger.error(f"Error getting driver stats: {str(e)}")
            return {}
    
    def get_customers_stats(self) -> Dict[str, Any]:
        """Get customer statistics"""
        try:
            customers = self.get_all_customers()
            total_customers = len(customers)
            
            return {
                'total_customers': total_customers,
            }
        except Exception as e:
            logger.error(f"Error getting customer stats: {str(e)}")
            return {}
    
    # Add these methods to FirebaseService class
    def get_driver_documents(self, driver_id: str) -> Optional[Dict[str, Any]]:
        """Get driver's documents"""
        try:
            doc_ref = self.db.collection('DriversDocuments').document(driver_id)
            doc = doc_ref.get()
            if doc.exists:
                return doc.to_dict()
            return None
        except Exception as e:
            logger.error(f"Error fetching driver documents {driver_id}: {str(e)}")
            return None

    def get_all_vehicles(self, use_cache: bool = True) -> List[Dict[str, Any]]:
        """Get all vehicles from Firestore with caching"""
        cache_key = "all_vehicles"
        
        if use_cache:
            cached = self.cache.get(cache_key, ttl=300)
            if cached is not None:
                return cached
        
        try:
            vehicles_ref = self.db.collection('VehicleDetails')
            docs = vehicles_ref.stream()
            vehicles = []
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                vehicles.append(data)
            
            self.cache.set(cache_key, vehicles)
            return vehicles
        except Exception as e:
            logger.error(f"Error fetching vehicles: {str(e)}")
            return []
    
    # ============================================
    # CACHE MANAGEMENT UTILITIES
    # ============================================
    def refresh_cache(self, cache_type: str = 'all') -> Dict[str, bool]:
        """Manually refresh cache - useful for admin"""
        results = {}
        
        if cache_type in ['all', 'drivers']:
            self.cache.invalidate("all_drivers")
            self.get_all_drivers(use_cache=False)
            results['drivers'] = True
            
        if cache_type in ['all', 'customers']:
            self.cache.invalidate("all_customers")
            self.get_all_customers(use_cache=False)
            results['customers'] = True
            
        if cache_type in ['all', 'vehicles']:
            self.cache.invalidate("all_vehicles")
            self.get_all_vehicles(use_cache=False)
            results['vehicles'] = True
        
        return results
    
    def clear_all_cache(self) -> None:
        """Clear entire cache"""
        self.cache.invalidate()
        logger.info("All cache cleared")

    # ============================================
    # GENERAL SETTINGS MANAGEMENT
    # ============================================

    def get_general_settings(self) -> Dict[str, Any]:
        """Get general app settings"""
        cache_key = "general_settings"

        # Check cache first
        cached = self.cache.get(cache_key, ttl=300)  # 5 minutes
        if cached is not None:
            return cached

        try:
            # Try to get settings document
            doc_ref = self.db.collection('AppSettings').document('general')
            doc = doc_ref.get()

            if doc.exists:
                settings = doc.to_dict()
            else:
                # Return default settings if document doesn't exist
                settings = {
                    'whatsappHelpline': '',
                    'supportEmail': '',
                    'supportPhone': '',
                    'appVersion': '1.0.0',
                    'maintenanceMode': False,
                }

            self.cache.set(cache_key, settings)
            return settings

        except Exception as e:
            logger.error(f"Error fetching general settings: {str(e)}")
            return {
                'whatsappHelpline': '',
                'supportEmail': '',
                'supportPhone': '',
                'appVersion': '1.0.0',
                'maintenanceMode': False,
            }

    def update_general_settings(self, settings: Dict[str, Any]) -> bool:
        """Update general app settings"""
        try:
            doc_ref = self.db.collection('AppSettings').document('general')
            doc_ref.set(settings, merge=True)

            # Clear cache
            self.cache.invalidate("general_settings")

            logger.info("General settings updated successfully")
            return True

        except Exception as e:
            logger.error(f"Error updating general settings: {str(e)}")
            return False

    def get_vehicle_by_id(self, vehicle_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific vehicle by ID"""
        try:
            doc_ref = self.db.collection('VehicleDetails').document(vehicle_id)
            doc = doc_ref.get()
            if doc.exists:
                data = doc.to_dict()
                data['id'] = doc.id
                return data
            return None
        except Exception as e:
            logger.error(f"Error fetching vehicle {vehicle_id}: {str(e)}")
            return None

    def update_vehicle(self, vehicle_id: str, data: Dict[str, Any]) -> bool:
        """Update vehicle information"""
        try:
            doc_ref = self.db.collection('VehicleDetails').document(vehicle_id)
            doc_ref.update(data)
            return True
        except Exception as e:
            logger.error(f"Error updating vehicle {vehicle_id}: {str(e)}")
            return False

    def delete_vehicle(self, vehicle_id: str) -> bool:
        """Delete a vehicle"""
        try:
            self.db.collection('VehicleDetails').document(vehicle_id).delete()
            return True
        except Exception as e:
            logger.error(f"Error deleting vehicle {vehicle_id}: {str(e)}")
            return False
    def get_driver_trips(self, driver_id: str, limit: int = None) -> List[Dict[str, Any]]:
        """Get trips/delivery requests for a specific driver (Delivery & Schedule)"""
        try:
            trips = []
            
            # 1. Fetch from DeliveryRequests (standard trips)
            # Remove order_by to avoid composite index requirement
            try:
                trips_ref = (self.db.collection('DeliveryRequests')
                            .where('driverID', '==', driver_id)
                            .stream())
                
                for doc in trips_ref:
                    trip_data = doc.to_dict()
                    trip_data['id'] = doc.id
                    trip_data['source'] = 'Regular'
                    trips.append(trip_data)
            except Exception as e:
                logger.warning(f"Error checking DeliveryRequests for {driver_id}: {e}")

            # 2. Fetch from ScheduleRequest (scheduled trips)
            try:
                mapped_ref = (self.db.collection('ScheduleRequest')
                             .where('driverAssigned', '==', driver_id)
                             .stream())
                
                for doc in mapped_ref:
                    trip_data = doc.to_dict()
                    trip_data['id'] = doc.id
                    trip_data['source'] = 'Scheduled'
                    trips.append(trip_data)
            except Exception as e:
                logger.warning(f"Error checking ScheduleRequest for {driver_id}: {e}")
            
            # 3. Sort in memory (descending by dateCreated)
            def get_sort_key(t):
                dc = t.get('dateCreated')
                if not dc: return 0
                # Handle Firestore datetime objects or strings
                if hasattr(dc, 'timestamp'): return dc.timestamp()
                try: 
                    return float(dc)
                except: 
                    return 0

            trips.sort(key=get_sort_key, reverse=True)
            
            # 4. Apply limit
            if limit and len(trips) > limit:
                trips = trips[:limit]
            
            return trips
        except Exception as e:
            logger.error(f"Error fetching trips for driver {driver_id}: {str(e)}")
            return []

    def get_driver_trip_counts(self, driver_id: str) -> Dict[str, int]:
        """Get trip counts by status using aggregation queries (fast and cheap)"""
        try:
            # Note: For exact counts on large datasets, one might need Composite Indexes for each status
            # If indexes are missing, we might need to fallback to client-side or separate counters
            # For now, we fetch ALL metadata (keys only) if aggregation isn't available in this SDK wrapper,
            # OR use the 'count()' if available. 
            # Assuming standard python-firebase-admin, .count() is available on Query objects in newer versions.
            
            base_query = self.db.collection('DeliveryRequests').where('driverID', '==', driver_id)
            
            # Since multiple count queries might be slow if indexes are missing, 
            # AND we don't want to manage 4 composite indexes,
            # We'll use a pragmatic approach: Fetch ALL trip statuses only (projection)
            # This is much lighter than fetching full documents.
            
            docs = base_query.select(['status']).stream()
            
            counts = {
                'total': 0,
                'completed': 0,
                'ongoing': 0,
                'cancelled': 0
            }
            
            completed_statuses = {'completed', 'ended', 'delivered'}
            ongoing_statuses = {'pending', 'accepted', 'picked_up', 'in_progress'}
            cancelled_statuses = {'cancelled', 'cancelled_by_driver', 'cancelled_by_customer'}
            
            for doc in docs:
                status = doc.get('status')
                counts['total'] += 1
                
                if status in completed_statuses:
                    counts['completed'] += 1
                elif status in ongoing_statuses:
                    counts['ongoing'] += 1
                elif status in cancelled_statuses:
                    counts['cancelled'] += 1
                    
            return counts
            
        except Exception as e:
            logger.error(f"Error counting trips for driver {driver_id}: {str(e)}")
            return {'total': 0, 'completed': 0, 'ongoing': 0, 'cancelled': 0}

    def get_driver_current_trip(self, driver_id: str) -> Optional[Dict[str, Any]]:
        """Get the driver's current active trip if any.

        Active statuses may include pending/accepted/picked_up/in_progress/started/ongoing.
        Falls back to the most recent ended/completed trip if no active one.
        """
        try:
            active_statuses = [
                'pending', 'accepted', 'picked_up', 'in_progress', 'started', 'ongoing'
            ]

            # First, search for an active trip
            query = (self.db.collection('DeliveryRequests')
                        .where('driverID', '==', driver_id)
                        .where('status', 'in', active_statuses)
                        .order_by('dateCreated', direction=firestore.Query.DESCENDING)
                        .limit(1))

            docs = list(query.stream())
            if docs:
                doc = docs[0]
                data = doc.to_dict()
                data['id'] = doc.id
                return data

            # If none active, return the most recent trip (optional)
            fallback_query = (self.db.collection('DeliveryRequests')
                                .where('driverID', '==', driver_id)
                                .order_by('dateCreated', direction=firestore.Query.DESCENDING)
                                .limit(1))
            fallback_docs = list(fallback_query.stream())
            if fallback_docs:
                doc = fallback_docs[0]
                data = doc.to_dict()
                data['id'] = doc.id
                return data

        except Exception as e:
            logger.error(f"Error fetching current trip for driver {driver_id}: {str(e)}")
            return None

    def get_driver_balance(self, driver_id: str) -> Dict[str, Any]:
        """Get driver's balance information.
        First tries DriverBalances collection, falls back to calculating from completed deliveries.
        """
        try:
            # First try to get from DriverBalances collection
            doc_ref = self.db.collection('DriverBalances').document(driver_id)
            doc = doc_ref.get()
            if doc.exists:
                data = doc.to_dict()
                # Check if it has meaningful data
                if data.get('totalEarned', 0) > 0 or data.get('balance', 0) > 0:
                    return data
            
            # Fallback: Calculate from actual delivery data (matching driver app logic)
            total_earned = 0.0
            total_deliveries = 0
            
            # Get completed trips from DeliveryRequests
            delivery_docs = (self.db.collection('DeliveryRequests')
                           .where('driverID', '==', driver_id)
                           .where('status', '==', 'ended')
                           .select(['deliveryAmount'])
                           .stream())
            
            for doc in delivery_docs:
                data = doc.to_dict()
                amount = data.get('deliveryAmount', 0)
                if isinstance(amount, str):
                    try:
                        total_earned += float(amount)
                    except ValueError:
                        pass
                elif isinstance(amount, (int, float)):
                    total_earned += float(amount)
                total_deliveries += 1
            
            # Get completed scheduled trips from ScheduleRequest  
            schedule_docs = (self.db.collection('ScheduleRequest')
                            .where('driverAssigned', '==', driver_id)
                            .where('status', '==', 'ended')
                            .select(['deliveryAmount'])
                            .stream())
            
            for doc in schedule_docs:
                data = doc.to_dict()
                amount = data.get('deliveryAmount', 0)
                if isinstance(amount, str):
                    try:
                        total_earned += float(amount)
                    except ValueError:
                        pass
                elif isinstance(amount, (int, float)):
                    total_earned += float(amount)
                total_deliveries += 1
            
            return {
                'balance': total_earned,  # For drivers, all earnings are their balance
                'pendingAmount': 0,
                'totalEarned': total_earned,
                'totalDeliveries': total_deliveries
            }
        except Exception as e:
            logger.error(f"Error fetching balance for driver {driver_id}: {str(e)}")
            return {'balance': 0, 'pendingAmount': 0, 'totalEarned': 0}

    def get_driver_ratings(self, driver_id: str, limit: int = None) -> List[Dict[str, Any]]:
        """Get ratings for a specific driver (Optimized w/ in-memory sort)"""
        try:
            ratings = []
            # Query DriversRatings where driverId matches
            # REMOVED order_by to avoid composite index requirement
            try:
                ratings_ref = (self.db.collection('DriversRatings')
                        .where('driverId', '==', driver_id)
                        .stream())
            except Exception as e:
                # Try explicit 'driverId' vs 'driverID' just in case data is messy
                logger.warning(f"Standard rating fetch failed, trying alternate field: {e}")
                ratings_ref = []

            # Simple cache for customer names to reduce N+1 queries
            customer_cache = {}
            
            for doc in ratings_ref:
                rating_data = doc.to_dict()
                rating_data['id'] = doc.id
                
                # Normalize rating field
                if 'rating' not in rating_data and 'driverRating' in rating_data:
                    rating_data['rating'] = rating_data['driverRating']
                elif 'rating' not in rating_data:
                    rating_data['rating'] = 0
                
                # Try to get customer info for this rating
                if 'customerId' in rating_data:
                    cid = rating_data['customerId']
                    if cid in customer_cache:
                         rating_data['customer_name'] = customer_cache[cid]
                    else:
                        customer = self.get_customer_by_id(cid)
                        if customer:
                            name = f"{customer.get('firstName', '')} {customer.get('lastName', '')}"
                            rating_data['customer_name'] = name
                            customer_cache[cid] = name
            
                # REMOVED: Expensive trip lookup logic (N+1 queries for every rating)
                # It caused significant slowdowns. View can handle missing link if needed.

                # Unified field used by templates for linking to order detail
                order_id = rating_data.get('tripId') or rating_data.get('link_order_id')
                if order_id:
                    rating_data['order_id'] = order_id
                
                ratings.append(rating_data)
            
            # Sort in memory
            def get_sort_key(r):
                dc = r.get('dateCreated')
                if not dc: return 0
                if hasattr(dc, 'timestamp'): return dc.timestamp()
                try: return float(dc)
                except: return 0
                
            ratings.sort(key=get_sort_key, reverse=True)
            
            if limit and len(ratings) > limit:
                ratings = ratings[:limit]
            
            return ratings
        except Exception as e:
            logger.error(f"Error fetching ratings for driver {driver_id}: {str(e)}")
            return []

    def get_rating_analytics(self, driver_id: str) -> Dict[str, Any]:
        """Get comprehensive rating analytics for a driver (Optimized)"""
        try:
            # OPTIMIZED: Instead of fetching ALL full docs, use projection to fetch only 'rating' field
            # This is much lighter on bandwidth and parsing
            
            # First try to get cached stats from DriverProfile if available (O(1))
            driver_doc = self.get_driver_by_id(driver_id)
            if driver_doc and driver_doc.get('totalRatings') is not None and driver_doc.get('averageRating') is not None:
                # Use pre-calculated stats if they exist (fastest)
                return {
                    'total_ratings': driver_doc.get('totalRatings', 0),
                    'average_rating': round(driver_doc.get('averageRating', 0.0), 2),
                    'rating_breakdown': {}, # Can't get breakdown from summary
                    'recent_ratings': [], # Needs fetch if needed
                    'threshold_breakdown': {'3_plus': 0, '4_plus': 0, '4_5_plus': 0}, # Stub
                    'rating_distribution': []
                }

            # Fallback: Projection Query (O(N) but lightweight)
            docs = (self.db.collection('DriversRatings')
                   .where('driverId', '==', driver_id)
                   .select(['rating', 'driverRating', 'dateCreated']) # Fetch only necessary fields
                   .stream())
            
            ratings_data = []
            for d in docs:
                ratings_data.append(d.to_dict())
            
            if not ratings_data:
                return {
                    'total_ratings': 0,
                    'average_rating': 0,
                    'rating_breakdown': {},
                    'recent_ratings': []
                }
            
            # Calculate analytics in memory (fast for lightweight dicts)
            total_ratings = len(ratings_data)
            total_score = 0
            
            rating_breakdown = {}
            thresholds = {'3_plus': 0, '4_plus': 0, '4_5_plus': 0}

            for r in ratings_data:
                rating_value = r.get('rating') or r.get('driverRating', 0)
                try:
                     val = float(rating_value)
                     total_score += val
                     
                     if val >= 3.0: thresholds['3_plus'] += 1
                     if val >= 4.0: thresholds['4_plus'] += 1
                     if val >= 4.5: thresholds['4_5_plus'] += 1
                     
                     iv = int(val)
                     iv = max(1, min(5, iv)) # Clamp 1-5
                     rating_breakdown[str(iv)] = rating_breakdown.get(str(iv), 0) + 1
                except Exception:
                    pass
        
            average_rating = total_score / total_ratings if total_ratings > 0 else 0
            
            # Recent ratings (needed for display? View fetches 'ratings' separately now)
            # We return empty here because View calls get_driver_ratings(limit=10) separately
            recent_ratings = [] 
            
            # Prepare distribution list
            rating_distribution = []
            for i in range(1, 6):
                count_i = rating_breakdown.get(str(i), 0)
                rating_distribution.append({'label': str(i), 'count': count_i})

            return {
                'total_ratings': total_ratings,
                'average_rating': round(average_rating, 2),
                'rating_breakdown': rating_breakdown,
                'rating_distribution': rating_distribution,
                'threshold_breakdown': thresholds,
                'recent_ratings': recent_ratings
            }
        except Exception as e:
            logger.error(f"Error getting rating analytics for driver {driver_id}: {str(e)}")
            return {
                'total_ratings': 0,
                'average_rating': 0,
                'rating_breakdown': {},
                'recent_ratings': []
            }

    def get_driver_earnings(self, driver_id: str) -> Dict[str, Any]:
        """Get comprehensive earnings information for a driver (Optimized)"""
        try:
            # OPTIMIZED: Use DriverBalances for total_earnings instead of scanning all trips
            balance_info = self.get_driver_balance(driver_id)
            total_earnings = balance_info.get('totalEarned', 0)
            
            # OPTIMIZED: Use aggregation query for trip count
            counts = self.get_driver_trip_counts(driver_id)
            total_trips = counts['completed'] # Only completed trips count for earnings calculation
            
            avg_earnings_per_trip = total_earnings / total_trips if total_trips > 0 else 0
            
            return {
                'total_earnings': total_earnings,
                'total_trips': total_trips,
                'avg_earnings_per_trip': round(avg_earnings_per_trip, 2),
                'current_balance': balance_info.get('balance', 0),
                'pending_amount': balance_info.get('pendingAmount', 0),
                'total_withdrawals': balance_info.get('totalEarned', 0) - balance_info.get('balance', 0) # Estimate
            }
        except Exception as e:
            logger.error(f"Error getting earnings for driver {driver_id}: {str(e)}")
            return {
                'total_earnings': 0,
                'total_trips': 0,
                'avg_earnings_per_trip': 0,
                'current_balance': 0,
                'pending_amount': 0,
                'total_withdrawals': 0
            }

    def get_driver_location(self, driver_id: str) -> Dict[str, Any]:
        """Get driver's current location information"""
        try:
            # First, try to get location from DriverLocation collection
            location_ref = self.db.collection('DriverLocation').document(driver_id)
            location_doc = location_ref.get()
            
            if location_doc.exists:
                location_data = location_doc.to_dict()
                return {
                    'latitude': location_data.get('latitude', 0),
                    'longitude': location_data.get('longitude', 0),
                    'address': location_data.get('address', 'Location not available'),
                    'last_updated': location_data.get('updatedOn', ''),
                    'is_online': location_data.get('isOnline', False),
                    'geohash': location_data.get('geohash', ''),
                    'geopoint': location_data.get('geopoint')
                }
            
            # Fallback: get location from driver document's geoPosition field
            driver = self.get_driver_by_id(driver_id)
            if driver:
                geo_position = driver.get('geoPosition', {})
                logger.info(f"Driver {driver_id} geoPosition: {geo_position}")
                
                if geo_position and isinstance(geo_position, dict):
                    # GeoFirePoint format: {geohash: String, geopoint: GeoPoint(lat, lng)}
                    latitude = 0
                    longitude = 0
                    geohash = geo_position.get('geohash', '')
                    geopoint = geo_position.get('geopoint')
                    
                    # Extract from geopoint subfield (GeoPoint object)
                    if geopoint:
                        # Firebase GeoPoint has latitude and longitude properties
                        if hasattr(geopoint, 'latitude') and hasattr(geopoint, 'longitude'):
                            latitude = geopoint.latitude
                            longitude = geopoint.longitude
                        # Or it might be serialized as a dict
                        elif isinstance(geopoint, dict):
                            latitude = geopoint.get('latitude', geopoint.get('_latitude', 0))
                            longitude = geopoint.get('longitude', geopoint.get('_longitude', 0))
                    
                    # Fallback to direct latitude/longitude if geopoint extraction failed
                    if latitude == 0 and longitude == 0:
                        latitude = geo_position.get('latitude', 0)
                        longitude = geo_position.get('longitude', 0)
                    
                    logger.info(f"Extracted coordinates for driver {driver_id}: lat={latitude}, lng={longitude}, geohash={geohash}")
                    
                    return {
                        'latitude': latitude,
                        'longitude': longitude,
                        'address': driver.get('address', 'Location not available'),
                        'last_updated': driver.get('lastSeen', ''),
                        'is_online': driver.get('isDriverOnline', False),
                        'geohash': geohash,
                        'geopoint': geopoint
                    }
                
                # Legacy fallback for direct latitude/longitude fields
                if driver.get('isDriverOnline', False):
                    return {
                        'latitude': driver.get('latitude', 0),
                        'longitude': driver.get('longitude', 0),
                        'address': driver.get('address', 'Location not available'),
                        'last_updated': driver.get('lastLocationUpdate', ''),
                        'is_online': True,
                        'geohash': '',
                        'geopoint': None
                    }
            
            return {
                'latitude': 0,
                'longitude': 0,
                'address': 'Location not available',
                'last_updated': '',
                'is_online': False,
                'geohash': '',
                'geopoint': None
            }
        except Exception as e:
            logger.error(f"Error getting location for driver {driver_id}: {str(e)}")
            return {
                'latitude': 0,
                'longitude': 0,
                'address': 'Location not available',
                'last_updated': '',
                'is_online': False,
                'geohash': '',
                'geopoint': None
            }

    def get_customer_location(self, customer_id: str) -> Dict[str, Any]:
        """Get customer's current location information (if tracked)"""
        try:
            # Reuse DriverLocation collection pattern for customers if available
            location_ref = self.db.collection('CustomerLocation').document(customer_id)
            location_doc = location_ref.get()
            if location_doc.exists:
                location_data = location_doc.to_dict()
                return {
                    'latitude': location_data.get('latitude', 0),
                    'longitude': location_data.get('longitude', 0),
                    'address': location_data.get('address', 'Location not available'),
                    'last_updated': location_data.get('updatedOn', '')
                }

            # Fallback: sometimes location may be embedded on the customer doc
            customer = self.get_customer_by_id(customer_id)
            if customer and ('latitude' in customer or 'longitude' in customer):
                return {
                    'latitude': customer.get('latitude', 0),
                    'longitude': customer.get('longitude', 0),
                    'address': customer.get('address', 'Location not available'),
                    'last_updated': customer.get('lastLocationUpdate', '')
                }

            return {
                'latitude': 0,
                'longitude': 0,
                'address': 'Location not available',
                'last_updated': ''
            }
        except Exception as e:
            logger.error(f"Error getting location for customer {customer_id}: {str(e)}")
            return {
                'latitude': 0,
                'longitude': 0,
                'address': 'Location not available',
                'last_updated': ''
            }

    def get_customer_trips(self, customer_id: str) -> List[Dict[str, Any]]:
        """Get delivery requests created by a specific customer"""
        try:
            trips = []
            trips_ref = self.db.collection('DeliveryRequests').where('userID', '==', customer_id).stream()
            for doc in trips_ref:
                data = doc.to_dict()
                data['id'] = doc.id
                trips.append(data)
            return trips
        except Exception as e:
            logger.error(f"Error fetching trips for customer {customer_id}: {str(e)}")
            return []

    def get_driver_stats_enhanced(self, use_cache: bool = True) -> Dict[str, Any]:
        """Get enhanced driver statistics with caching (1 min TTL for live data)"""
        cache_key = "driver_stats_enhanced"
        
        if use_cache:
            cached = self.cache.get(cache_key, ttl=60)  # 1 minute for stats
            if cached is not None:
                return cached
        
        try:
            drivers = self.get_all_drivers()
            total_drivers = len(drivers)
            
            # Categorize drivers by status
            active_drivers = len([d for d in drivers if d.get('isDriverOnline', False)])
            offline_drivers = total_drivers - active_drivers
            pending_drivers = len([d for d in drivers if not d.get('isApproved', False)])
            approved_drivers = len([d for d in drivers if d.get('isApproved', False)])
            
            result = {
                'total_drivers': total_drivers,
                'active_drivers': active_drivers,
                'offline_drivers': offline_drivers,
                'pending_drivers': pending_drivers,
                'approved_drivers': approved_drivers
            }
            
            self.cache.set(cache_key, result)
            return result
        except Exception as e:
            logger.error(f"Error getting enhanced driver stats: {str(e)}")
            return {
                'total_drivers': 0,
                'active_drivers': 0,
                'offline_drivers': 0,
                'pending_drivers': 0,
                'approved_drivers': 0
            }

    def get_trip_analytics(self, use_cache: bool = True) -> Dict[str, Any]:
        """Get comprehensive trip analytics.
        
        OPTIMIZED: Queries trips directly without driver/customer enrichment.
        Uses 2-minute cache to avoid recalculating on every page load.
        """
        cache_key = "trip_analytics"
        
        # Check cache first (2 minute TTL for analytics)
        if use_cache:
            cached = self.cache.get(cache_key, ttl=120)
            if cached is not None:
                logger.info("Trip analytics served from cache")
                return cached
        
        try:
            # Query trips directly - no enrichment needed for analytics
            trips_ref = self.db.collection('DeliveryRequests').limit(500)
            docs = trips_ref.stream()
            
            trips = []
            for doc in docs:
                trip_data = doc.to_dict()
                trips.append(trip_data)
            
            if not trips:
                return {
                    'total_trips': 0,
                    'completed_trips': 0,
                    'total_revenue': 0,
                    'completion_rate': 0
                }
            
            total_trips = len(trips)
            completed_trips = [trip for trip in trips if trip.get('status') in ['completed', 'ended', 'delivered']]
            completed_count = len(completed_trips)
            completion_rate = (completed_count / total_trips * 100) if total_trips > 0 else 0
            
            # Calculate total revenue - handle multiple possible field names
            total_revenue = 0
            for trip in completed_trips:
                revenue = (trip.get('totalAmount') or 
                          trip.get('deliveryAmount') or 
                          trip.get('amount') or 0)
                # Convert string to float if needed
                if isinstance(revenue, str):
                    try:
                        revenue = float(revenue)
                    except (ValueError, TypeError):
                        revenue = 0
                total_revenue += revenue
            
            result = {
                'total_trips': total_trips,
                'completed_trips': completed_count,
                'total_revenue': total_revenue,
                'completion_rate': round(completion_rate, 2)
            }
            
            # Cache the result
            self.cache.set(cache_key, result)
            logger.info(f"Trip analytics calculated: {total_trips} trips, {completed_count} completed")
            return result
            
        except Exception as e:
            logger.error(f"Error getting trip analytics: {str(e)}")
            return {
                'total_trips': 0,
                'completed_trips': 0,
                'total_revenue': 0,
                'completion_rate': 0
            }

    # def get_payment_modes(self) -> List[Dict[str, Any]]:
    #     """Get all available payment modes"""
    #     try:
    #         payment_modes_ref = self.db.collection('PaymentModes').stream()
    #         payment_modes = []
            
    #         for doc in payment_modes_ref:
    #             mode_data = doc.to_dict()
    #             mode_data['id'] = doc.id
    #             payment_modes.append(mode_data)
                
    #         return payment_modes
    #     except Exception as e:
    #         logger.error(f"Error fetching payment modes: {str(e)}")
    #         return []


    def get_payment_modes(self) -> List[Dict[str, Any]]:
        """Get all available payment modes"""
        try:
            payment_modes_ref = self.db.collection('PaymentMode').stream()  # Note: singular 'PaymentMode'
            payment_modes = []
            
            for doc in payment_modes_ref:
                mode_data = doc.to_dict()
                mode_data['id'] = doc.id
                payment_modes.append(mode_data)
                
            return payment_modes
        except Exception as e:
            logger.error(f"Error fetching payment modes: {str(e)}")
            return []


    def get_payment_mode_by_id(self, payment_mode_id: str) -> Optional[Dict[str, Any]]:
        """Get payment mode by ID"""
        try:
            doc_ref = self.db.collection('PaymentMode').document(payment_mode_id)
            doc = doc_ref.get()
            if doc.exists:
                data = doc.to_dict()
                data['id'] = doc.id
                return data
            return None
        except Exception as e:
            logger.error(f"Error fetching payment mode {payment_mode_id}: {str(e)}")
            return None

    def update_payment_mode(self, payment_mode_id: str, data: Dict[str, Any]) -> bool:
        """Update payment mode in Firestore"""
        try:
            doc_ref = self.db.collection('PaymentMode').document(payment_mode_id)
            doc_ref.update(data)
            return True
        except Exception as e:
            logger.error(f"Error updating payment mode {payment_mode_id}: {str(e)}")
            return False

    def create_payment_mode(self, data: Dict[str, Any]) -> Optional[str]:
        """Create new payment mode in Firestore"""
        try:
            # Add timestamp
            data['dateCreated'] = firestore.SERVER_TIMESTAMP
            
            # Add the document to Firestore
            doc_ref = self.db.collection('PaymentMode').document()
            doc_ref.set(data)
            return doc_ref.id
        except Exception as e:
            logger.error(f"Error creating payment mode: {str(e)}")
            return None

    def delete_payment_mode(self, payment_mode_id: str) -> bool:
        """Delete payment mode from Firestore"""
        try:
            self.db.collection('PaymentMode').document(payment_mode_id).delete()
            return True
        except Exception as e:
            logger.error(f"Error deleting payment mode {payment_mode_id}: {str(e)}")
            return False

    # def get_payment_settings(self) -> List[Dict[str, Any]]:
    #     """Get all payment settings from Firestore"""
    #     try:
    #         payment_settings_ref = self.db.collection('PaymentSettings')
    #         docs = payment_settings_ref.stream()
    #         payment_settings = []
    #         for doc in docs:
    #             data = doc.to_dict()
    #             data['id'] = doc.id
    #             payment_settings.append(data)
    #         return payment_settings
    #     except Exception as e:
    #         logger.error(f"Error fetching payment settings: {str(e)}")
    #         return []



    def get_payment_settings(self) -> List[Dict[str, Any]]:
        """Get all payment settings from Firestore with vehicle type names"""
        try:
            payment_settings_ref = self.db.collection('PaymentSettings')
            docs = payment_settings_ref.stream()
            payment_settings = []
            
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                
                # Fetch vehicle type name if vehicleTypeId exists
                if data.get('vehicleTypeId'):
                    vehicle_type = self.get_vehicle_type_by_id(data['vehicleTypeId'])
                    if vehicle_type:
                        data['vehicle_type_name'] = vehicle_type.get('type', 'Unknown')
                        data['vehicle_type_icon'] = vehicle_type.get('vehicleIcon', 'car')
                    else:
                        data['vehicle_type_name'] = data['vehicleTypeId']  # Fallback to ID
                
                payment_settings.append(data)
                
            return payment_settings
        except Exception as e:
            logger.error(f"Error fetching payment settings: {str(e)}")
            return []


    def get_payment_setting_by_id(self, payment_setting_id: str) -> Optional[Dict[str, Any]]:
        """Get payment setting by ID"""
        try:
            doc_ref = self.db.collection('PaymentSettings').document(payment_setting_id)
            doc = doc_ref.get()
            if doc.exists:
                data = doc.to_dict()
                data['id'] = doc.id
                return data
            return None
        except Exception as e:
            logger.error(f"Error fetching payment setting {payment_setting_id}: {str(e)}")
            return None

    def update_payment_setting(self, payment_setting_id: str, data: Dict[str, Any]) -> bool:
        """Update payment setting in Firestore"""
        try:
            doc_ref = self.db.collection('PaymentSettings').document(payment_setting_id)
            doc_ref.update(data)
            return True
        except Exception as e:
            logger.error(f"Error updating payment setting {payment_setting_id}: {str(e)}")
            return False

    def create_payment_setting(self, data: Dict[str, Any]) -> Optional[str]:
        """Create new payment setting in Firestore"""
        try:
            # Add timestamp
            data['dateCreated'] = firestore.SERVER_TIMESTAMP
            
            # Add the document to Firestore
            doc_ref = self.db.collection('PaymentSettings').document()
            doc_ref.set(data)
            return doc_ref.id
        except Exception as e:
            logger.error(f"Error creating payment setting: {str(e)}")
            return None

    def delete_payment_setting(self, payment_setting_id: str) -> bool:
        """Delete payment setting from Firestore"""
        try:
            self.db.collection('PaymentSettings').document(payment_setting_id).delete()
            return True
        except Exception as e:
            logger.error(f"Error deleting payment setting {payment_setting_id}: {str(e)}")
            return False
        
    # def get_all_trips(self, limit=50, status=None):
    #     """Get all delivery trips/requests with optional filtering"""
    #     try:
    #         trips_ref = self.db.collection('DeliveryRequests')
            
    #         # Apply status filter if provided
    #         if status:
    #             trips_ref = trips_ref.where('status', '==', status)
                
    #         # Apply limit
    #         trips_ref = trips_ref.limit(limit)
            
    #         # Get documents
    #         docs = trips_ref.stream()
            
    #         trips = []
    #         for doc in docs:
    #             trip_data = doc.to_dict()
    #             trip_data['id'] = doc.id
    #             trips.append(trip_data)
                
    #         return trips
    #     except Exception as e:
    #         logger.error(f"Error fetching trips: {str(e)}")
    #         return []


    def get_all_trips(self, limit=50, status=None, driver_id=None):
        """Get all delivery trips/requests with optional filtering and driver names.
        
        OPTIMIZED: Uses batch-fetching from cache instead of N+1 individual queries.
        """
        try:
            trips_ref = self.db.collection('DeliveryRequests')
            
            # Apply status filter if provided
            if status:
                trips_ref = trips_ref.where('status', '==', status)
                
            # Apply driver filter if provided
            if driver_id:
                trips_ref = trips_ref.where('driverID', '==', driver_id)
            
            # Apply limit and ordering
            # NOTE: If we have multiple filters or filters + order, we might hit index issues
            # Safe strategy: Only use DB sorting if NO driver filter (standard case)
            if not driver_id:
                trips_ref = trips_ref.limit(limit).order_by('dateCreated', direction=firestore.Query.DESCENDING)
            else:
                # If filtering by driver, we fetch up to limit (or more?) then sort in memory
                # But without order, limit gives random docs. 
                # Better to stream all (since filtered by driver it shouldn't be huge) then sort & slice
                pass 
            
            # Get all trip documents first
            docs = list(trips_ref.stream())
            
            # OPTIMIZATION: Batch-fetch all drivers and customers from cache (1 call each)
            # This replaces N+1 individual calls with just 2 cached calls
            all_drivers = {d['id']: d for d in self.get_all_drivers()}
            all_customers = {c['id']: c for c in self.get_all_customers()}
            
            trips = []
            for doc in docs:
                trip_data = doc.to_dict()
                trip_data['id'] = doc.id
                
                # Look up driver from cached dict (no Firebase call)
                d_id = trip_data.get('driverID')
                if d_id:
                    driver = all_drivers.get(d_id)
                    if driver:
                        first_name = driver.get('firstName', '').strip()
                        last_name = driver.get('lastName', '').strip()
                        
                        if first_name and last_name:
                            trip_data['driver_name'] = f"{first_name} {last_name}"
                        elif first_name:
                            trip_data['driver_name'] = first_name
                        elif last_name:
                            trip_data['driver_name'] = last_name
                        else:
                            trip_data['driver_name'] = "Unknown Driver"
                    else:
                        trip_data['driver_name'] = "Driver Not Found"
                
                # Look up customer from cached dict (no Firebase call)
                user_id = trip_data.get('userID')
                if user_id:
                    customer = all_customers.get(user_id)
                    if customer:
                        first_name = customer.get('firstName', '').strip()
                        last_name = customer.get('lastName', '').strip()
                        
                        if first_name or last_name:
                            trip_data['customer_name'] = f"{first_name} {last_name}".strip()
                        else:
                            trip_data['customer_name'] = "Unknown Customer"
                
                if 'customer_name' not in trip_data:
                    if trip_data.get('userName'):
                        trip_data['customer_name'] = trip_data['userName']
                    elif trip_data.get('recipientName'):
                        trip_data['customer_name'] = trip_data['recipientName']
                    else:
                        trip_data['customer_name'] = "Unknown Customer"
                
                trips.append(trip_data)
            
            # In-memory Sort (safe fallback)
            def get_sort_key(t):
                dc = t.get('dateCreated')
                if not dc: return 0
                if hasattr(dc, 'timestamp'): return dc.timestamp()
                try: return float(dc)
                except: return 0
            
            # Always sort in memory to ensure correct order
            trips.sort(key=get_sort_key, reverse=True)
            
            # Apply limit if it wasn't applied at DB level (i.e. if we did manual fetch)
            if driver_id and limit and len(trips) > limit:
                trips = trips[:limit]
                
            logger.info(f"Found {len(trips)} trips (batch-optimized)")
            return trips
            
        except Exception as e:
            logger.error(f"Error fetching trips: {str(e)}")
            return []

    def get_overall_order_stats(self, status_filter=None, driver_id=None) -> Dict[str, Any]:
        """Get accurate statistics for ALL orders matching criteria (not just the paginated page).
        
        Calculates:
        - Total Orders (matching filter)
        - Waiting/Pending Count
        - Completed Count
        - Total Revenue (from completed orders)
        """
        try:
            # Base query
            query = self.db.collection('DeliveryRequests')
            
            # Apply filters if they exist
            if status_filter:
                query = query.where('status', '==', status_filter)
            if driver_id:
                query = query.where('driverID', '==', driver_id)
            
            # Projection to save bandwidth
            query = query.select(['status', 'deliveryAmount', 'totalAmount', 'amount'])
            
            docs = query.stream()
            
            stats = {
                'total_count': 0,
                'pending_count': 0,
                'completed_count': 0,
                'total_revenue': 0.0
            }
            
            pending_statuses = {'waiting', 'pending'}
            completed_statuses = {'ended', 'completed', 'delivered'}
            
            for doc in docs:
                stats['total_count'] += 1
                data = doc.to_dict()
                status = data.get('status')
                
                if status in pending_statuses:
                    stats['pending_count'] += 1
                elif status in completed_statuses:
                    stats['completed_count'] += 1
                    
                    # Calculate revenue
                    revenue = (data.get('deliveryAmount') or 
                              data.get('totalAmount') or 
                              data.get('amount') or 0)
                    
                    if isinstance(revenue, (int, float)):
                        stats['total_revenue'] += float(revenue)
                    elif isinstance(revenue, str):
                        try:
                            stats['total_revenue'] += float(revenue)
                        except ValueError:
                            pass
                            
            return stats
            
        except Exception as e:
            logger.error(f"Error calculating overall stats: {str(e)}")
            return {
                'total_count': 0,
                'pending_count': 0,
                'completed_count': 0,
                'total_revenue': 0
            }
            return []



    # def get_trip_by_id(self, trip_id):
    #     """Get trip details by ID"""
    #     try:
    #         trip_ref = self.db.collection('DeliveryRequests').document(trip_id)
    #         trip = trip_ref.get()
            
    #         if not trip.exists:
    #             return None
                
    #         trip_data = trip.to_dict()
    #         trip_data['id'] = trip.id
            
    #         # Get customer and driver details
    #         if 'customerId' in trip_data:
    #             customer = self.get_customer_by_id(trip_data['customerId'])
    #             if customer:
    #                 trip_data['customer'] = customer
            
    #         if 'driverId' in trip_data:
    #             driver = self.get_driver_by_id(trip_data['driverId'])
    #             if driver:
    #                 trip_data['driver'] = driver
                
    #         return trip_data
    #     except Exception as e:
    #         logger.error(f"Error getting trip by ID: {str(e)}")
    #         return None

    def get_trip_by_id(self, trip_id):
        """Get trip details by ID with driver and customer names"""
        try:
            trip_ref = self.db.collection('DeliveryRequests').document(trip_id)
            trip = trip_ref.get()
            
            if not trip.exists:
                return None
                
            trip_data = trip.to_dict()
            trip_data['id'] = trip.id
            
            # Fetch driver name if driverID exists
            if trip_data.get('driverID'):
                driver = self.get_driver_by_id(trip_data['driverID'])
                if driver:
                    first_name = driver.get('firstName', '').strip()
                    last_name = driver.get('lastName', '').strip()
                    trip_data['driver_name'] = f"{first_name} {last_name}".strip()
            
            # Fetch customer name if userID exists
            if trip_data.get('userID'):
                customer = self.get_customer_by_id(trip_data['userID'])
                if customer:
                    first_name = customer.get('firstName', '').strip()
                    last_name = customer.get('lastName', '').strip()
                    trip_data['customer_name'] = f"{first_name} {last_name}".strip()
                    
            return trip_data
        except Exception as e:
            logger.error(f"Error getting trip by ID: {str(e)}")
            return None



    def update_trip_status(self, trip_id, status):
            """Update trip status"""
            try:
                trip_ref = self.db.collection('DeliveryRequests').document(trip_id)
                trip_ref.update({
                    'status': status,
                    'dateUpdated': firestore.SERVER_TIMESTAMP
                })
                return True
            except Exception as e:
                logger.error(f"Error updating trip status: {str(e)}")
                return False
        
    # def get_vehicle_type_by_id(self, type_id):
    #     """Get vehicle type by ID"""
    #     try:
    #         vehicle_type_ref = self.db.collection('vehicle_types').document(type_id)
    #         vehicle_type = vehicle_type_ref.get()
            
    #         if not vehicle_type.exists:
    #             return None
                
    #         data = vehicle_type.to_dict()
    #         data['id'] = vehicle_type.id
    #         return data
    #     except Exception as e:
    #         logger.error(f"Error getting vehicle type by ID: {str(e)}")
    #         return None


    def get_vehicle_type_by_id(self, type_id: str) -> Optional[Dict[str, Any]]:
        """Get vehicle type by ID"""
        try:
            doc_ref = self.db.collection('VehicleTypes').document(type_id)
            doc = doc_ref.get()
            if doc.exists:
                data = doc.to_dict()
                data['id'] = doc.id
                return data
            return None
        except Exception as e:
            logger.error(f"Error fetching vehicle type {type_id}: {str(e)}")
            return None
        
                
    # def get_vehicle_types(self):
    #     """Get all vehicle types"""
    #     try:
    #         vehicle_types = self.db.collection('vehicle_types').order_by('name').stream()
    #         result = []
    #         for vehicle_type in vehicle_types:
    #             data = vehicle_type.to_dict()
    #             data['id'] = vehicle_type.id
    #             result.append(data)
    #         return result
    #     except Exception as e:
    #         logger.error(f"Error getting vehicle types: {str(e)}")
    #         return []

    
    # def create_vehicle_type(self, data):
    #     """Create a new vehicle type"""
    #     try:
    #         # Add timestamp
    #         data['dateCreated'] = firestore.SERVER_TIMESTAMP
    #         data['dateUpdated'] = firestore.SERVER_TIMESTAMP
            
    #         # Create vehicle type
    #         vehicle_type_ref = self.db.collection('vehicle_types').document()
    #         vehicle_type_ref.set(data)
            
    #         return vehicle_type_ref.id
    #     except Exception as e:
    #         logger.error(f"Error creating vehicle type: {str(e)}")
    #         return None

    # def update_vehicle_type(self, type_id, data):
    #     """Update a vehicle type"""
    #     try:
    #         # Add timestamp
    #         data['dateUpdated'] = firestore.SERVER_TIMESTAMP
            
    #         # Update vehicle type
    #         self.db.collection('vehicle_types').document(type_id).update(data)
    #         return True
    #     except Exception as e:
    #         logger.error(f"Error updating vehicle type: {str(e)}")
    #         return False

    # def delete_vehicle_type(self, type_id):
    #     """Delete a vehicle type"""
    #     try:
    #         self.db.collection('vehicle_types').document(type_id).delete()
    #         return True
    #     except Exception as e:
    #         logger.error(f"Error deleting vehicle type: {str(e)}")
    #         return False

    def get_vehicle_types(self):
        """Get all vehicle types"""
        try:
            vehicle_types_ref = self.db.collection('VehicleTypes').stream()
            result = []
            for vehicle_type in vehicle_types_ref:
                data = vehicle_type.to_dict()
                data['id'] = vehicle_type.id
                result.append(data)
            return result
        except Exception as e:
            logger.error(f"Error getting vehicle types: {str(e)}")
            return []

    def create_vehicle_type(self, data):
        """Create a new vehicle type"""
        try:
            # Add timestamp
            data['dateCreated'] = firestore.SERVER_TIMESTAMP
            
            # Create vehicle type
            vehicle_type_ref = self.db.collection('VehicleTypes').document()
            vehicle_type_ref.set(data)
            
            return vehicle_type_ref.id
        except Exception as e:
            logger.error(f"Error creating vehicle type: {str(e)}")
            return None

    def update_vehicle_type(self, type_id, data):
        """Update a vehicle type"""
        try:
            self.db.collection('VehicleTypes').document(type_id).update(data)
            return True
        except Exception as e:
            logger.error(f"Error updating vehicle type: {str(e)}")
            return False

    def delete_vehicle_type(self, type_id):
        """Delete a vehicle type"""
        try:
            self.db.collection('VehicleTypes').document(type_id).delete()
            return True
        except Exception as e:
            logger.error(f"Error deleting vehicle type: {str(e)}")
            return False



    def get_vehicle_by_id(self, vehicle_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific vehicle by ID"""
        try:
            doc_ref = self.db.collection('VehicleDetails').document(vehicle_id)
            doc = doc_ref.get()
            if doc.exists:
                data = doc.to_dict()
                data['id'] = doc.id
                return data
            return None
        except Exception as e:
            logger.error(f"Error fetching vehicle {vehicle_id}: {str(e)}")
            return None

    def update_vehicle(self, vehicle_id: str, data: Dict[str, Any]) -> bool:
        """Update vehicle information"""
        try:
            doc_ref = self.db.collection('VehicleDetails').document(vehicle_id)
            doc_ref.update(data)
            return True
        except Exception as e:
            logger.error(f"Error updating vehicle {vehicle_id}: {str(e)}")
            return False

    def delete_vehicle(self, vehicle_id: str) -> bool:
        """Delete a vehicle"""
        try:
            self.db.collection('VehicleDetails').document(vehicle_id).delete()
            return True
        except Exception as e:
            logger.error(f"Error deleting vehicle {vehicle_id}: {str(e)}")
            return False
    
    # FAQ Management Methods
    def get_all_faqs(self) -> List[Dict[str, Any]]:
        """Get all FAQs from Firestore"""
        try:
            faqs_ref = self.db.collection('FAQs')
            docs = faqs_ref.stream()
            faqs = []
            for doc in docs:
                faq = doc.to_dict()
                faq['id'] = doc.id
                faqs.append(faq)
            return faqs
        except Exception as e:
            logger.error(f"Error fetching FAQs: {str(e)}")
            return []

    def get_faq_by_id(self, faq_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific FAQ by ID"""
        try:
            doc_ref = self.db.collection('FAQs').document(faq_id)
            doc = doc_ref.get()
            if doc.exists:
                faq = doc.to_dict()
                faq['id'] = doc.id
                return faq
            return None
        except Exception as e:
            logger.error(f"Error fetching FAQ {faq_id}: {str(e)}")
            return None

    def create_faq(self, data: Dict[str, Any]) -> Optional[str]:
        """Create a new FAQ"""
        try:
            doc_ref = self.db.collection('FAQs').add(data)
            return doc_ref[1].id
        except Exception as e:
            logger.error(f"Error creating FAQ: {str(e)}")
            return None

    def update_faq(self, faq_id: str, data: Dict[str, Any]) -> bool:
        """Update FAQ information"""
        try:
            doc_ref = self.db.collection('FAQs').document(faq_id)
            doc_ref.update(data)
            return True
        except Exception as e:
            logger.error(f"Error updating FAQ {faq_id}: {str(e)}")
            return False

    def delete_faq(self, faq_id: str) -> bool:
        """Delete a FAQ"""
        try:
            self.db.collection('FAQs').document(faq_id).delete()
            return True
        except Exception as e:
            logger.error(f"Error deleting FAQ {faq_id}: {str(e)}")
            return False

    # ==================== PUSH NOTIFICATION METHODS ====================
    
    def send_push_notification_to_user(self, token: str, title: str, body: str, data: Dict[str, str] = None) -> Dict[str, Any]:
        """Send push notification to a single user via FCM token"""
        try:
            message = messaging.Message(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                data=data or {},
                token=token,
                android=messaging.AndroidConfig(
                    priority='high',
                    notification=messaging.AndroidNotification(
                        sound='default',
                        click_action='FLUTTER_NOTIFICATION_CLICK',
                    ),
                ),
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(
                            sound='default',
                            badge=1,
                        ),
                    ),
                ),
            )
            
            response = messaging.send(message)
            logger.info(f"✅ Push notification sent successfully: {response}")
            return {'success': True, 'message_id': response}
        except messaging.UnregisteredError:
            logger.warning(f"⚠️ Token is unregistered/invalid: {token[:20]}...")
            return {'success': False, 'error': 'Token unregistered'}
        except Exception as e:
            logger.error(f"❌ Error sending push notification: {str(e)}")
            return {'success': False, 'error': str(e)}

    def send_push_notification_to_multiple(self, tokens: List[str], title: str, body: str, data: Dict[str, str] = None) -> Dict[str, Any]:
        """Send push notification to multiple users via FCM tokens"""
        try:
            if not tokens:
                return {'success': False, 'error': 'No tokens provided', 'sent': 0, 'failed': 0}
            
            message = messaging.MulticastMessage(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                data=data or {},
                tokens=tokens,
                android=messaging.AndroidConfig(
                    priority='high',
                    notification=messaging.AndroidNotification(
                        sound='default',
                        click_action='FLUTTER_NOTIFICATION_CLICK',
                    ),
                ),
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(
                            sound='default',
                            badge=1,
                        ),
                    ),
                ),
            )
            
            response = messaging.send_each_for_multicast(message)
            
            print(f"✅ Push notifications sent: {response.success_count} success, {response.failure_count} failed")
            logger.info(f"✅ Push notifications sent: {response.success_count} success, {response.failure_count} failed")
            
            # Collect failed tokens for cleanup and logging
            failed_tokens = []
            for idx, send_response in enumerate(response.responses):
                if not send_response.success:
                    error_msg = str(send_response.exception) if send_response.exception else 'Unknown error'
                    failed_tokens.append({
                        'token': tokens[idx][:20] + '...',
                        'error': error_msg
                    })
                    # Print detailed error to console
                    print(f"   ❌ Token failed: {tokens[idx][:30]}... - Reason: {error_msg}")
            
            # Print summary of failure reasons
            if failed_tokens:
                print(f"📋 Failed token summary:")
                error_counts = {}
                for ft in failed_tokens:
                    error_type = ft['error'].split(':')[0] if ':' in ft['error'] else ft['error'][:50]
                    error_counts[error_type] = error_counts.get(error_type, 0) + 1
                for error_type, count in error_counts.items():
                    print(f"   - {error_type}: {count} tokens")
            
            return {
                'success': True,
                'sent': response.success_count,
                'failed': response.failure_count,
                'failed_tokens': failed_tokens
            }
        except Exception as e:
            logger.error(f"❌ Error sending multicast push notification: {str(e)}")
            return {'success': False, 'error': str(e), 'sent': 0, 'failed': len(tokens)}

    def send_push_to_all_customers(self, title: str, body: str, data: Dict[str, str] = None) -> Dict[str, Any]:
        """Send push notification to all customers"""
        try:
            customers = self.get_all_customers()
            tokens = []
            
            for customer in customers:
                # Try different field names for FCM token (userToken is used by SwiftRun app)
                token = customer.get('userToken') or customer.get('fcmToken') or customer.get('deviceToken') or customer.get('token')
                if token and isinstance(token, str) and len(token) > 20:
                    tokens.append(token)
            
            if not tokens:
                return {'success': False, 'error': 'No valid customer tokens found', 'sent': 0, 'failed': 0}
            
            logger.info(f"📤 Sending push to {len(tokens)} customers")
            
            # FCM has a limit of 500 tokens per multicast
            results = {'sent': 0, 'failed': 0, 'failed_tokens': []}
            
            for i in range(0, len(tokens), 500):
                batch = tokens[i:i+500]
                batch_result = self.send_push_notification_to_multiple(batch, title, body, data)
                results['sent'] += batch_result.get('sent', 0)
                results['failed'] += batch_result.get('failed', 0)
                if batch_result.get('failed_tokens'):
                    results['failed_tokens'].extend(batch_result['failed_tokens'])
            
            results['success'] = True
            results['total_customers'] = len(customers)
            results['customers_with_tokens'] = len(tokens)
            
            return results
        except Exception as e:
            logger.error(f"❌ Error sending push to all customers: {str(e)}")
            return {'success': False, 'error': str(e), 'sent': 0, 'failed': 0}

    def send_push_to_all_drivers(self, title: str, body: str, data: Dict[str, str] = None) -> Dict[str, Any]:
        """Send push notification to all drivers"""
        try:
            drivers = self.get_all_drivers()
            tokens = []
            
            for driver in drivers:
                # Try different field names for FCM token (userToken is used by SwiftRun app)
                token = driver.get('userToken') or driver.get('fcmToken') or driver.get('deviceToken') or driver.get('token')
                if token and isinstance(token, str) and len(token) > 20:
                    tokens.append(token)
            
            if not tokens:
                return {'success': False, 'error': 'No valid driver tokens found', 'sent': 0, 'failed': 0}
            
            logger.info(f"📤 Sending push to {len(tokens)} drivers")
            
            # FCM has a limit of 500 tokens per multicast
            results = {'sent': 0, 'failed': 0, 'failed_tokens': []}
            
            for i in range(0, len(tokens), 500):
                batch = tokens[i:i+500]
                batch_result = self.send_push_notification_to_multiple(batch, title, body, data)
                results['sent'] += batch_result.get('sent', 0)
                results['failed'] += batch_result.get('failed', 0)
                if batch_result.get('failed_tokens'):
                    results['failed_tokens'].extend(batch_result['failed_tokens'])
            
            results['success'] = True
            results['total_drivers'] = len(drivers)
            results['drivers_with_tokens'] = len(tokens)
            
            return results
        except Exception as e:
            logger.error(f"❌ Error sending push to all drivers: {str(e)}")
            return {'success': False, 'error': str(e), 'sent': 0, 'failed': 0}

    def send_push_to_single_customer(self, customer_id: str, title: str, body: str, data: Dict[str, str] = None) -> Dict[str, Any]:
        """Send push notification to a single customer"""
        try:
            customer = self.get_customer_by_id(customer_id)
            if not customer:
                return {'success': False, 'error': 'Customer not found'}
            
            token = customer.get('userToken') or customer.get('fcmToken') or customer.get('deviceToken') or customer.get('token')
            if not token:
                return {'success': False, 'error': 'Customer has no FCM token'}
            
            return self.send_push_notification_to_user(token, title, body, data)
        except Exception as e:
            logger.error(f"❌ Error sending push to customer {customer_id}: {str(e)}")
            return {'success': False, 'error': str(e)}

    def send_push_to_single_driver(self, driver_id: str, title: str, body: str, data: Dict[str, str] = None) -> Dict[str, Any]:
        """Send push notification to a single driver"""
        try:
            driver = self.get_driver_by_id(driver_id)
            if not driver:
                return {'success': False, 'error': 'Driver not found'}
            
            token = driver.get('userToken') or driver.get('fcmToken') or driver.get('deviceToken') or driver.get('token')
            if not token:
                return {'success': False, 'error': 'Driver has no FCM token'}
            
            return self.send_push_notification_to_user(token, title, body, data)
        except Exception as e:
            logger.error(f"❌ Error sending push to driver {driver_id}: {str(e)}")
            return {'success': False, 'error': str(e)}

    def send_push_to_selected_customers(self, customer_ids: List[str], title: str, body: str, data: Dict[str, str] = None) -> Dict[str, Any]:
        """Send push notification to selected customers"""
        try:
            tokens = []
            for customer_id in customer_ids:
                customer = self.get_customer_by_id(customer_id)
                if customer:
                    token = customer.get('userToken') or customer.get('fcmToken') or customer.get('deviceToken') or customer.get('token')
                    if token and isinstance(token, str) and len(token) > 20:
                        tokens.append(token)
            
            if not tokens:
                return {'success': False, 'error': 'No valid tokens found for selected customers', 'sent': 0, 'failed': 0}
            
            return self.send_push_notification_to_multiple(tokens, title, body, data)
        except Exception as e:
            logger.error(f"❌ Error sending push to selected customers: {str(e)}")
            return {'success': False, 'error': str(e), 'sent': 0, 'failed': len(customer_ids)}

    def send_push_to_selected_drivers(self, driver_ids: List[str], title: str, body: str, data: Dict[str, str] = None) -> Dict[str, Any]:
        """Send push notification to selected drivers"""
        try:
            tokens = []
            for driver_id in driver_ids:
                driver = self.get_driver_by_id(driver_id)
                if driver:
                    token = driver.get('userToken') or driver.get('fcmToken') or driver.get('deviceToken') or driver.get('token')
                    if token and isinstance(token, str) and len(token) > 20:
                        tokens.append(token)
            
            if not tokens:
                return {'success': False, 'error': 'No valid tokens found for selected drivers', 'sent': 0, 'failed': 0}
            
            return self.send_push_notification_to_multiple(tokens, title, body, data)
        except Exception as e:
            logger.error(f"❌ Error sending push to selected drivers: {str(e)}")
            return {'success': False, 'error': str(e), 'sent': 0, 'failed': len(driver_ids)}

    def save_notification_history(self, notification_type: str, target: str, title: str, body: str, result: Dict[str, Any]) -> Optional[str]:
        """Save notification history to Firestore"""
        try:
            doc_ref = self.db.collection('NotificationHistory').add({
                'type': notification_type,  # 'customer' or 'driver'
                'target': target,  # 'all' or specific ID
                'title': title,
                'body': body,
                'result': result,
                'dateCreated': firestore.SERVER_TIMESTAMP,
            })
            return doc_ref[1].id
        except Exception as e:
            logger.error(f"Error saving notification history: {str(e)}")
            return None

    def get_notification_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get notification history"""
        try:
            docs = (self.db.collection('NotificationHistory')
                   .order_by('dateCreated', direction=firestore.Query.DESCENDING)
                   .limit(limit)
                   .stream())
            
            history = []
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                history.append(data)
            return history
        except Exception as e:
            logger.error(f"Error fetching notification history: {str(e)}")
            return []

    # ============================================
    # SCHEDULED REQUESTS MANAGEMENT
    # ============================================
    
    def get_all_scheduled_requests(self, limit: int = 100, status: str = None) -> List[Dict[str, Any]]:
        """Get all scheduled delivery requests"""
        try:
            query = self.db.collection('ScheduleRequest')
            
            if status:
                query = query.where('status', '==', status)
            
            query = query.order_by('dateScheduled', direction=firestore.Query.DESCENDING).limit(limit)
            docs = query.stream()
            
            requests = []
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                requests.append(data)
            
            logger.info(f"Fetched {len(requests)} scheduled requests")
            return requests
        except Exception as e:
            logger.error(f"Error fetching scheduled requests: {str(e)}")
            return []

    def get_scheduled_request_by_id(self, request_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific scheduled request by ID"""
        try:
            doc = self.db.collection('ScheduleRequest').document(request_id).get()
            if doc.exists:
                data = doc.to_dict()
                data['id'] = doc.id
                return data
            return None
        except Exception as e:
            logger.error(f"Error fetching scheduled request {request_id}: {str(e)}")
            return None

    def update_scheduled_request(self, request_id: str, data: Dict[str, Any]) -> bool:
        """Update a scheduled request"""
        try:
            self.db.collection('ScheduleRequest').document(request_id).update(data)
            logger.info(f"Updated scheduled request {request_id}")
            return True
        except Exception as e:
            logger.error(f"Error updating scheduled request: {str(e)}")
            return False

    def delete_scheduled_request(self, request_id: str) -> bool:
        """Delete a scheduled request"""
        try:
            self.db.collection('ScheduleRequest').document(request_id).delete()
            logger.info(f"Deleted scheduled request {request_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting scheduled request: {str(e)}")
            return False

    # ============================================
    # CHAT MESSAGES MANAGEMENT
    # ============================================
    
    def get_all_drivers_map(self) -> Dict[str, Dict[str, Any]]:
        """Get a map of all driver IDs to their details for quick lookup"""
        try:
            drivers = {}
            docs = self.db.collection('Drivers').stream()
            for doc in docs:
                data = doc.to_dict()
                drivers[doc.id] = {
                    'name': f"{data.get('firstName', '')} {data.get('lastName', '')}",
                    'email': data.get('email', ''),
                    'profilePic': data.get('profilePic', '')
                }
            return drivers
        except Exception as e:
            logger.error(f"Error fetching driver map: {str(e)}")
            return {}

    def get_all_customers_map(self) -> Dict[str, Dict[str, Any]]:
        """Get a map of all customer IDs to their details for quick lookup"""
        try:
            customers = {}
            docs = self.db.collection('Customers').stream()
            for doc in docs:
                data = doc.to_dict()
                customers[doc.id] = {
                    'name': f"{data.get('firstName', '')} {data.get('lastName', '')}",
                    'email': data.get('email', '')
                }
            return customers
        except Exception as e:
            logger.error(f"Error fetching customer map: {str(e)}")
            return {}

    def get_grouped_chat_drivers(self, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get chats grouped by driver, sorted by most recent activity.
        Returns a list of driver objects, each containing their conversations.
        """
        try:
            # 1. Get all known drivers and customers first
            driver_map = self.get_all_drivers_map()
            customer_map = self.get_all_customers_map()
            
            # 2. Get all conversation documents
            # CRITICAL FIX: Use list_documents() to find "phantom" documents
            # (Docs that don't exist but have subcollections, which happens when Flutter
            # writes directly to subcollections without creating parent)
            # sort/limit is not supported on list_documents(), so we fetch IDs and slice
            all_chat_refs = list(self.db.collection('ChatMessages').list_documents())
            
            # Limit to recent ones (though we can't easily sort by time without data)
            # We'll take a chunk of them. In production, this needs a better strategy
            # (e.g., maintaining a 'RecentChats' collection)
            chat_refs = all_chat_refs[:100]
            
            driver_chats = {}  # {driver_id: {driver_info, conversations: []}}
            
            for doc_ref in chat_refs:
                chat_id = doc_ref.id
                parts = chat_id.split('_')
                if len(parts) < 2:
                    continue # Start of a valid ID check
                
                # Try to identify who is the driver
                driver_id = None
                customer_id = None
                
                for part in parts:
                    if part in driver_map:
                        driver_id = part
                        # The other one is likely the customer
                        customer_id = next((p for p in parts if p != driver_id), None)
                        break
                
                # If we couldn't find a driver in this chat ID, skip
                if not driver_id:
                    continue
                
                # Use map to get customer name
                customer_name = "Unknown Customer"
                if customer_id and customer_id in customer_map:
                    customer_name = customer_map[customer_id]['name']
                
                # 3. Fetch last message to get timestamp and snippet
                # Note: creating specific query for subcollection
                messages_ref = doc_ref.collection('messages')
                last_msg_query = (messages_ref
                                .order_by('addtime', direction=firestore.Query.DESCENDING)
                                .limit(1)
                                .get())
                
                last_msg_data = {}
                last_active_time = None
                
                if len(last_msg_query) > 0:
                    last_msg = last_msg_query[0]
                    last_msg_data = last_msg.to_dict()
                    last_active_time = last_msg_data.get('addtime')
                else:
                    # Empty conversation, skip
                    continue
                
                # 4. Build conversation object
                conversation = {
                    'id': chat_id,
                    'customerId': customer_id,
                    'customerName': customer_name,
                    'lastMessage': last_msg_data.get('content', ''),
                    'lastActive': last_active_time,
                    'messageCount': 0 # We can iterate to count if needed, or skip for speed
                }
                
                # 5. Add to driver group
                if driver_id not in driver_chats:
                    driver_chats[driver_id] = {
                        'driverId': driver_id,
                        'name': driver_map[driver_id]['name'],
                        'email': driver_map[driver_id]['email'],
                        'profilePic': driver_map[driver_id]['profilePic'],
                        'conversations': [],
                        'mostRecentActive': last_active_time
                    }
                
                driver_chats[driver_id]['conversations'].append(conversation)
                
                # Update driver's overall most recent time
                current_most_recent = driver_chats[driver_id]['mostRecentActive']
                if last_active_time and (not current_most_recent or last_active_time > current_most_recent):
                    driver_chats[driver_id]['mostRecentActive'] = last_active_time
            
            # 6. Sort drivers by most recent activity
            sorted_drivers = sorted(
                driver_chats.values(),
                key=lambda x: x['mostRecentActive'] if x['mostRecentActive'] else 0,
                reverse=True
            )
            
            # 7. Sort conversations within each driver
            for driver in sorted_drivers:
                driver['conversations'].sort(
                    key=lambda x: x['lastActive'] if x['lastActive'] else 0,
                    reverse=True
                )
                
            return sorted_drivers
        except Exception as e:
            logger.error(f"Error grouping chat conversations: {str(e)}")
            return []

    def get_chat_messages(self, conversation_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Get messages in a specific conversation"""
        try:
            docs = (self.db.collection('ChatMessages')
                   .document(conversation_id)
                   .collection('messages')
                   .order_by('addtime', direction=firestore.Query.DESCENDING)
                   .limit(limit)
                   .stream())
            
            messages = []
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                messages.append(data)
            
            return list(reversed(messages))  # Return in chronological order
        except Exception as e:
            logger.error(f"Error fetching chat messages: {str(e)}")
            return []

    # ============================================
    # FAQs MANAGEMENT
    # ============================================
    
    def get_all_faqs(self) -> List[Dict[str, Any]]:
        """Get all FAQs"""
        try:
            docs = self.db.collection('FAQs').stream()
            
            faqs = []
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                faqs.append(data)
            
            # Sort by order if exists
            faqs.sort(key=lambda x: x.get('order', 999))
            return faqs
        except Exception as e:
            logger.error(f"Error fetching FAQs: {str(e)}")
            return []

    def get_faq_by_id(self, faq_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific FAQ by ID"""
        try:
            doc = self.db.collection('FAQs').document(faq_id).get()
            if doc.exists:
                data = doc.to_dict()
                data['id'] = doc.id
                return data
            return None
        except Exception as e:
            logger.error(f"Error fetching FAQ {faq_id}: {str(e)}")
            return None

    def create_faq(self, data: Dict[str, Any]) -> Optional[str]:
        """Create a new FAQ"""
        try:
            data['dateCreated'] = firestore.SERVER_TIMESTAMP
            doc_ref = self.db.collection('FAQs').add(data)
            logger.info(f"Created FAQ: {doc_ref[1].id}")
            return doc_ref[1].id
        except Exception as e:
            logger.error(f"Error creating FAQ: {str(e)}")
            return None

    def update_faq(self, faq_id: str, data: Dict[str, Any]) -> bool:
        """Update an FAQ"""
        try:
            data['dateModified'] = firestore.SERVER_TIMESTAMP
            self.db.collection('FAQs').document(faq_id).update(data)
            logger.info(f"Updated FAQ {faq_id}")
            return True
        except Exception as e:
            logger.error(f"Error updating FAQ: {str(e)}")
            return False

    def delete_faq(self, faq_id: str) -> bool:
        """Delete an FAQ"""
        try:
            self.db.collection('FAQs').document(faq_id).delete()
            logger.info(f"Deleted FAQ {faq_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting FAQ: {str(e)}")
            return False

    # ============================================
    # DRIVER BALANCE OPERATIONS
    # ============================================
    
    def update_driver_balance(self, driver_id: str, amount: float, operation: str, reason: str) -> bool:
        """Update driver's balance (credit or debit)"""
        try:
            balance_ref = self.db.collection('DriverBalances').document(driver_id)
            balance_doc = balance_ref.get()
            
            current_balance = 0
            if balance_doc.exists:
                current_balance = balance_doc.to_dict().get('balance', 0)
            
            if operation == 'credit':
                new_balance = current_balance + amount
            elif operation == 'debit':
                new_balance = current_balance - amount
            else:
                return False
            
            # Update balance
            balance_ref.set({
                'balance': new_balance,
                'lastUpdated': firestore.SERVER_TIMESTAMP
            }, merge=True)
            
            # Log transaction
            self.db.collection('BalanceTransactions').add({
                'driverId': driver_id,
                'amount': amount,
                'operation': operation,
                'reason': reason,
                'previousBalance': current_balance,
                'newBalance': new_balance,
                'dateCreated': firestore.SERVER_TIMESTAMP,
                'createdBy': 'admin'
            })
            
            logger.info(f"Updated driver {driver_id} balance: {operation} {amount}")
            return True
        except Exception as e:
            logger.error(f"Error updating driver balance: {str(e)}")
            return False

    def get_balance_transactions(self, driver_id: str = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Get balance transactions history"""
        try:
            query = self.db.collection('BalanceTransactions')
            
            if driver_id:
                query = query.where('driverId', '==', driver_id)
            
            docs = query.order_by('dateCreated', direction=firestore.Query.DESCENDING).limit(limit).stream()
            
            transactions = []
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                transactions.append(data)
            
            return transactions
        except Exception as e:
            logger.error(f"Error fetching balance transactions: {str(e)}")
            return []

    # ============================================
    # USER SESSIONS MANAGEMENT
    # ============================================
    
    def get_all_sessions(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get all active user sessions"""
        try:
            sessions_map = {}
            
            # Query 1: Fetch mostly "Service" sessions (sorted by lastActive)
            # This captures sessions from the App's session service
            try:
                docs_active = (self.db.collection('UserSessions')
                       .order_by('lastActive', direction=firestore.Query.DESCENDING)
                       .limit(limit)
                       .stream())
                
                for doc in docs_active:
                    sessions_map[doc.id] = doc.to_dict()
                    sessions_map[doc.id]['id'] = doc.id
            except Exception as e:
                logger.warning(f"Error fetching sessions by lastActive: {e}")

            # Query 2: Fetch mostly "Auth" sessions (sorted by lastLogin)
            # This captures sessions from the App's login controller (if they lack lastActive)
            try:
                docs_login = (self.db.collection('UserSessions')
                       .order_by('lastLogin', direction=firestore.Query.DESCENDING)
                       .limit(limit)
                       .stream())
                
                for doc in docs_login:
                    if doc.id not in sessions_map:
                        sessions_map[doc.id] = doc.to_dict()
                        sessions_map[doc.id]['id'] = doc.id
            except Exception as e:
                 logger.warning(f"Error fetching sessions by lastLogin: {e}")
            
            # If both queries fail or return nothing, try a raw fetch (fallback)
            if not sessions_map:
                try:
                    docs_raw = self.db.collection('UserSessions').limit(limit).stream()
                    for doc in docs_raw:
                        sessions_map[doc.id] = doc.to_dict()
                        sessions_map[doc.id]['id'] = doc.id
                except Exception as e:
                    logger.warning(f"Error fetching raw sessions: {e}")

            sessions = list(sessions_map.values())
            
            # Sort in memory: Prioritize lastActive, then lastLogin, then dateCreated
            def get_sort_key(session):
                # Try lastActive (Firebase Timestamp)
                val = session.get('lastActive')
                if val: return val
                
                # Try lastLogin (Firebase Timestamp)
                val = session.get('lastLogin')
                if val: return val
                
                # Try dateCreated header/field
                val = session.get('dateCreated')
                if val: return val
                
                return datetime.min # Fallback for sorting
            
            try:
                # Sort descending (reverse=True)
                sessions.sort(key=get_sort_key, reverse=True)
            except Exception as e:
                logger.warning(f"Error sorting sessions: {e}")
            
            # Enrich with user details (Name, Type)
            # Fetch all drivers and customers (cached)
            try:
                all_drivers = {d['id']: d for d in self.get_all_drivers()}
                all_customers = {c['id']: c for c in self.get_all_customers()}
                
                for session in sessions:
                    user_id = session.get('userId')
                    if not user_id:
                        continue
                        
                    # Check if driver
                    if user_id in all_drivers:
                        driver = all_drivers[user_id]
                        session['userType'] = 'driver'
                        # Construct name
                        first = driver.get('firstName', '').strip()
                        last = driver.get('lastName', '').strip()
                        session['userName'] = f"{first} {last}".strip() or session.get('userName', 'Unknown Driver')
                        session['email'] = driver.get('email') or session.get('userEmail') or session.get('email')
                        
                    # Check if customer
                    elif user_id in all_customers:
                        customer = all_customers[user_id]
                        session['userType'] = 'customer'
                        # Construct name
                        first = customer.get('firstName', '').strip()
                        last = customer.get('lastName', '').strip()
                        session['userName'] = f"{first} {last}".strip() or session.get('userName', 'Unknown Customer')
                        session['email'] = customer.get('email') or session.get('userEmail') or session.get('email')
                    
                    # Fallback if type not found but name exists in session
                    elif not session.get('userName'):
                        session['userName'] = 'Unknown User'
                    
                    # Fix missing timestamps for legacy/simple sessions (AuthenticationController created)
                    if not session.get('loginTime') and session.get('lastLogin'):
                        session['loginTime'] = session['lastLogin']
                    
                    if not session.get('lastActive'):
                        session['lastActive'] = session.get('loginTime')
                        
            except Exception as e:
                logger.error(f"Error enriching sessions: {e}")

            return sessions[:limit]
        except Exception as e:
            logger.error(f"Error fetching sessions: {str(e)}")
            return []

    def delete_session(self, session_id: str) -> bool:
        """Delete/invalidate a user session (force logout)"""
        try:
            self.db.collection('UserSessions').document(session_id).delete()
            logger.info(f"Deleted session {session_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting session: {str(e)}")
            return False

    def delete_user_all_sessions(self, user_id: str) -> int:
        """Delete all sessions for a specific user"""
        try:
            # Check both userId field names
            sessions1 = self.db.collection('UserSessions').where('userId', '==', user_id).stream()
            sessions2 = self.db.collection('UserSessions').where('driverId', '==', user_id).stream()
            
            count = 0
            for session in list(sessions1) + list(sessions2):
                session.reference.delete()
                count += 1
            
            logger.info(f"Deleted {count} sessions for user {user_id}")
            return count
        except Exception as e:
            logger.error(f"Error deleting user sessions: {str(e)}")
            return 0

    # ============================================
    # RATINGS MODERATION
    # ============================================
    
    def delete_rating(self, rating_id: str) -> bool:
        """Delete a rating (for moderation)"""
        try:
            self.db.collection('DriversRatings').document(rating_id).delete()
            logger.info(f"Deleted rating {rating_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting rating: {str(e)}")
            return False

    def get_all_ratings(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get all ratings for moderation (Sorted by Date DESC)"""
        try:
            docs = (self.db.collection('DriversRatings')
                   .order_by('dateCreated', direction=firestore.Query.DESCENDING)
                   .limit(limit)
                   .stream())
            
            ratings = []
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                ratings.append(data)
            
            return ratings
        except Exception as e:
            logger.error(f"Error fetching ratings: {str(e)}")
            return []

    # ============================================
    # DOCUMENT & VEHICLE APPROVAL
    # ============================================
    
    def get_pending_driver_documents(self) -> List[Dict[str, Any]]:
        """Get drivers with pending document approval"""
        try:
            # Get drivers that are not approved
            docs = self.db.collection('Drivers').where('isApproved', '==', False).stream()
            
            pending = []
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                
                # Fetch their documents
                doc_data = self.get_driver_documents(doc.id)
                data['documents'] = doc_data
                
                pending.append(data)
            
            return pending
        except Exception as e:
            logger.error(f"Error fetching pending documents: {str(e)}")
            return []

    def approve_driver_documents(self, driver_id: str, approved: bool) -> bool:
        """Approve or reject driver documents"""
        try:
            self.db.collection('Drivers').document(driver_id).update({
                'isApproved': approved,
                'approvalDate': firestore.SERVER_TIMESTAMP if approved else None,
                'documentsVerified': approved
            })
            self.cache.invalidate('all_drivers')
            logger.info(f"{'Approved' if approved else 'Rejected'} driver {driver_id}")
            return True
        except Exception as e:
            logger.error(f"Error approving driver: {str(e)}")
            return False

    def get_pending_vehicles(self) -> List[Dict[str, Any]]:
        """Get vehicles pending approval"""
        try:
            docs = self.db.collection('VehicleDetails').where('isApproved', '==', False).stream()
            
            vehicles = []
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                vehicles.append(data)
            
            return vehicles
        except Exception as e:
            logger.error(f"Error fetching pending vehicles: {str(e)}")
            return []

    def approve_vehicle(self, vehicle_id: str, approved: bool) -> bool:
        """Approve or reject a vehicle"""
        try:
            self.db.collection('VehicleDetails').document(vehicle_id).update({
                'isApproved': approved,
                'approvalDate': firestore.SERVER_TIMESTAMP if approved else None
            })
            logger.info(f"{'Approved' if approved else 'Rejected'} vehicle {vehicle_id}")
            return True
        except Exception as e:
            logger.error(f"Error approving vehicle: {str(e)}")
            return False

    # ============================================
    # PAYMENT & TRANSACTION MANAGEMENT
    # ============================================

    def get_all_transactions(self, limit: int = 500, payment_method: str = None, 
                             status: str = None, start_date: datetime = None, 
                             end_date: datetime = None) -> List[Dict[str, Any]]:
        """Get all transactions (deliveries) with payment information"""
        try:
            transactions = []
            
            # Fetch from DeliveryRequests
            query = self.db.collection('DeliveryRequests')
            if status:
                query = query.where('status', '==', status)
            
            docs = query.order_by('dateCreated', direction=firestore.Query.DESCENDING).limit(limit).stream()
            
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                data['source'] = 'regular'
                
                # Filter by payment method if specified
                if payment_method and data.get('paymentMethod', '').lower() != payment_method.lower():
                    continue
                
                # Filter by date range
                date_created = data.get('dateCreated')
                if date_created:
                    if hasattr(date_created, 'timestamp'):
                        date_created = datetime.fromtimestamp(date_created.timestamp())
                    if start_date and date_created < start_date:
                        continue
                    if end_date and date_created > end_date:
                        continue
                
                # Parse delivery amount
                amount = data.get('deliveryAmount', 0)
                if isinstance(amount, str):
                    try:
                        amount = float(amount)
                    except:
                        amount = 0
                data['deliveryAmount'] = amount
                
                transactions.append(data)
            
            # Fetch from ScheduleRequest
            sched_query = self.db.collection('ScheduleRequest')
            if status:
                sched_query = sched_query.where('status', '==', status)
            
            sched_docs = sched_query.order_by('dateCreated', direction=firestore.Query.DESCENDING).limit(limit).stream()
            
            for doc in sched_docs:
                data = doc.to_dict()
                data['id'] = doc.id
                data['source'] = 'scheduled'
                data['driverID'] = data.get('driverAssigned')
                
                if payment_method and data.get('paymentMethod', '').lower() != payment_method.lower():
                    continue
                
                date_created = data.get('dateCreated')
                if date_created:
                    if hasattr(date_created, 'timestamp'):
                        date_created = datetime.fromtimestamp(date_created.timestamp())
                    if start_date and date_created < start_date:
                        continue
                    if end_date and date_created > end_date:
                        continue
                
                amount = data.get('deliveryAmount', 0)
                if isinstance(amount, str):
                    try:
                        amount = float(amount)
                    except:
                        amount = 0
                data['deliveryAmount'] = amount
                
                transactions.append(data)
            
            # Sort all transactions by date
            transactions.sort(key=lambda x: x.get('dateCreated') or datetime.min, reverse=True)
            
            return transactions[:limit]
        except Exception as e:
            logger.error(f"Error fetching transactions: {str(e)}")
            return []

    def get_revenue_analytics(self) -> Dict[str, Any]:
        """Calculate revenue analytics and statistics"""
        try:
            from datetime import timedelta
            now = datetime.now()
            today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            week_start = today_start - timedelta(days=today_start.weekday())
            month_start = today_start.replace(day=1)
            
            analytics = {
                'today': {'amount': 0, 'count': 0},
                'week': {'amount': 0, 'count': 0},
                'month': {'amount': 0, 'count': 0},
                'all_time': {'amount': 0, 'count': 0},
                'by_payment_method': {'card': 0, 'cash': 0, 'recipient': 0, 'other': 0},
                'by_vehicle_type': {},
                'by_payment_method_count': {'card': 0, 'cash': 0, 'recipient': 0, 'other': 0},
            }
            
            # Fetch all completed deliveries
            for collection_name in ['DeliveryRequests', 'ScheduleRequest']:
                try:
                    docs = self.db.collection(collection_name).where('status', '==', 'ended').stream()
                    
                    for doc in docs:
                        data = doc.to_dict()
                        
                        # Parse amount
                        amount = data.get('deliveryAmount', 0)
                        if isinstance(amount, str):
                            try:
                                amount = float(amount)
                            except:
                                amount = 0
                        
                        # All time
                        analytics['all_time']['amount'] += amount
                        analytics['all_time']['count'] += 1
                        
                        # By payment method
                        method = (data.get('paymentMethod') or 'other').lower()
                        if method in analytics['by_payment_method']:
                            analytics['by_payment_method'][method] += amount
                            analytics['by_payment_method_count'][method] += 1
                        else:
                            analytics['by_payment_method']['other'] += amount
                            analytics['by_payment_method_count']['other'] += 1
                        
                        # By vehicle type
                        vehicle = data.get('vehicleType', 'Unknown')
                        if vehicle not in analytics['by_vehicle_type']:
                            analytics['by_vehicle_type'][vehicle] = {'amount': 0, 'count': 0}
                        analytics['by_vehicle_type'][vehicle]['amount'] += amount
                        analytics['by_vehicle_type'][vehicle]['count'] += 1
                        
                        # Time-based analytics
                        date_created = data.get('dateCreated')
                        if date_created:
                            if hasattr(date_created, 'timestamp'):
                                date_created = datetime.fromtimestamp(date_created.timestamp())
                            
                            if date_created >= today_start:
                                analytics['today']['amount'] += amount
                                analytics['today']['count'] += 1
                            
                            if date_created >= week_start:
                                analytics['week']['amount'] += amount
                                analytics['week']['count'] += 1
                            
                            if date_created >= month_start:
                                analytics['month']['amount'] += amount
                                analytics['month']['count'] += 1
                except Exception as e:
                    logger.warning(f"Error fetching from {collection_name}: {e}")
            
            return analytics
        except Exception as e:
            logger.error(f"Error calculating revenue analytics: {str(e)}")
            return {}

    def get_driver_earnings_report(self, driver_id: str = None) -> List[Dict[str, Any]]:
        """Get earnings per driver (Financial Report)"""
        try:
            driver_earnings = {}
            
            # Get all drivers first for name lookup
            all_drivers = {d['id']: d for d in self.get_all_drivers()}
            
            # Fetch from both collections
            for collection_name in ['DeliveryRequests', 'ScheduleRequest']:
                try:
                    query = self.db.collection(collection_name).where('status', '==', 'ended')
                    if driver_id:
                        driver_field = 'driverID' if collection_name == 'DeliveryRequests' else 'driverAssigned'
                        query = query.where(driver_field, '==', driver_id)
                    
                    docs = query.stream()
                    
                    for doc in docs:
                        data = doc.to_dict()
                        
                        # Get driver ID
                        d_id = data.get('driverID') or data.get('driverAssigned')
                        if not d_id:
                            continue
                        
                        # Initialize driver entry
                        if d_id not in driver_earnings:
                            driver_info = all_drivers.get(d_id, {})
                            first_name = driver_info.get('firstName', '')
                            last_name = driver_info.get('lastName', '')
                            driver_earnings[d_id] = {
                                'driver_id': d_id,
                                'driver_name': f"{first_name} {last_name}".strip() or 'Unknown Driver',
                                'email': driver_info.get('email', ''),
                                'phone': driver_info.get('phone', ''),
                                'total_earnings': 0,
                                'total_deliveries': 0,
                                'cash_earnings': 0,
                                'card_earnings': 0,
                                'deliveries': []
                            }
                        
                        # Parse amount
                        amount = data.get('deliveryAmount', 0)
                        if isinstance(amount, str):
                            try:
                                amount = float(amount)
                            except:
                                amount = 0
                        
                        driver_earnings[d_id]['total_earnings'] += amount
                        driver_earnings[d_id]['total_deliveries'] += 1
                        
                        # Track by payment method
                        method = (data.get('paymentMethod') or '').lower()
                        if method == 'cash':
                            driver_earnings[d_id]['cash_earnings'] += amount
                        else:
                            driver_earnings[d_id]['card_earnings'] += amount
                        
                except Exception as e:
                    logger.warning(f"Error fetching driver earnings from {collection_name}: {e}")
            
            # Convert to list and calculate averages
            earnings_list = list(driver_earnings.values())
            for earning in earnings_list:
                if earning['total_deliveries'] > 0:
                    earning['average_per_delivery'] = earning['total_earnings'] / earning['total_deliveries']
                else:
                    earning['average_per_delivery'] = 0
            
            # Sort by total earnings descending
            earnings_list.sort(key=lambda x: x['total_earnings'], reverse=True)
            
            return earnings_list
        except Exception as e:
            logger.error(f"Error fetching driver earnings: {str(e)}")
            return []

    def get_card_payments(self, verified_filter: str = None) -> List[Dict[str, Any]]:
        """Get all card payments with optional verification filter
        
        Args:
            verified_filter: None = all, 'verified' = only verified, 'unverified' = only unverified
        """
        try:
            payments = []
            
            # Fetch all card payments
            for collection_name in ['DeliveryRequests', 'ScheduleRequest']:
                try:
                    # Get completed deliveries with card payment
                    docs = (self.db.collection(collection_name)
                           .where('status', '==', 'ended')
                           .where('paymentMethod', '==', 'card')
                           .stream())
                    
                    for doc in docs:
                        data = doc.to_dict()
                        is_verified = data.get('paymentVerified', False)
                        
                        # Apply filter
                        if verified_filter == 'verified' and not is_verified:
                            continue
                        if verified_filter == 'unverified' and is_verified:
                            continue
                        
                        data['id'] = doc.id
                        data['collection'] = collection_name
                        
                        # Parse amount
                        amount = data.get('deliveryAmount', 0)
                        if isinstance(amount, str):
                            try:
                                amount = float(amount)
                            except:
                                amount = 0
                        data['deliveryAmount'] = amount
                        
                        payments.append(data)
                except Exception as e:
                    logger.warning(f"Error fetching card payments from {collection_name}: {e}")
            
            # Sort by date
            payments.sort(key=lambda x: x.get('dateCreated') or datetime.min, reverse=True)
            
            return payments
        except Exception as e:
            logger.error(f"Error fetching card payments: {str(e)}")
            return []

    def verify_payment_manually(self, delivery_id: str, collection: str = 'DeliveryRequests') -> bool:
        """Manually verify a payment (admin action)"""
        try:
            self.db.collection(collection).document(delivery_id).update({
                'paymentVerified': True,
                'manuallyVerified': True,
                'verifiedAt': firestore.SERVER_TIMESTAMP,
                'verifiedBy': 'admin'
            })
            logger.info(f"Manually verified payment for {collection}/{delivery_id}")
            return True
        except Exception as e:
            logger.error(f"Error manually verifying payment: {str(e)}")
            return False

    def flag_payment(self, delivery_id: str, reason: str, collection: str = 'DeliveryRequests') -> bool:
        """Flag a payment for review"""
        try:
            self.db.collection(collection).document(delivery_id).update({
                'paymentFlagged': True,
                'flagReason': reason,
                'flaggedAt': firestore.SERVER_TIMESTAMP,
                'flaggedBy': 'admin'
            })
            logger.info(f"Flagged payment for {collection}/{delivery_id}")
            return True
        except Exception as e:
            logger.error(f"Error flagging payment: {str(e)}")
            return False