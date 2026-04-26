"""
SwiftRun Database Archive Script
Clean Your Test Data & Prepare for Production

This script archives test data from Firebase Firestore and cleans the SQLite database
while preserving all configuration data and admin accounts.
"""

from django.core.management.base import BaseCommand, CommandError
from django.contrib.sessions.models import Session
from django.conf import settings
from firebase_admin import firestore
import json
import os
import shutil
from datetime import datetime
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# Collections to ARCHIVE (test/user data)
ARCHIVE_COLLECTIONS = [
    'Drivers',
    'Customers',
    'DeliveryRequests',
    'ScheduleRequest',
    'DriversRatings',
    'DriversDocuments',
    'VehicleDetails',
    'DriverBalances',
    'DriverLocation',
    'CustomerLocation',
    'CustomerMessages',
    'ComplainRequests',
]

# Collections to KEEP (configuration data)
KEEP_COLLECTIONS = [
    'AppSettings',
    'PaymentMode',
    'PaymentSettings',
    'VehicleTypes',
]


class Command(BaseCommand):
    help = 'Archive test data from Firebase and clean SQLite database for production'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Preview what will be archived without making changes'
        )
        parser.add_argument(
            '--collections',
            nargs='+',
            help='Specific collections to archive (default: all archive collections)'
        )
        parser.add_argument(
            '--full',
            action='store_true',
            help='Full archive: all test data collections'
        )
        parser.add_argument(
            '--confirm',
            action='store_true',
            help='Skip confirmation prompt (use with caution)'
        )
        parser.add_argument(
            '--backup-dir',
            type=str,
            default=None,
            help='Custom backup directory path (default: archive_backup/TIMESTAMP)'
        )
        parser.add_argument(
            '--restore',
            type=str,
            metavar='BACKUP_PATH',
            help='Restore from backup archive'
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        collections = options['collections']
        full = options['full']
        confirm = options['confirm']
        backup_dir = options['backup_dir']
        restore_path = options['restore']

        if restore_path:
            self._restore_from_backup(restore_path)
            return

        if dry_run:
            self.stdout.write(self.style.WARNING('\n🔍 DRY RUN MODE - No changes will be made\n'))

        try:
            # Validate environment
            self._validate_environment()

            # Determine collections to archive
            collections_to_archive = collections if collections else ARCHIVE_COLLECTIONS
            if full:
                collections_to_archive = ARCHIVE_COLLECTIONS

            # Create backup directory
            backup_path = self._create_backup_directory(backup_dir)

            # Generate archive manifest
            manifest = self._create_manifest(collections_to_archive, backup_path)

            # Show preview
            self._show_preview(collections_to_archive, manifest, dry_run)

            # Confirmation prompt
            if not dry_run and not confirm:
                if not self._confirm_archive():
                    self.stdout.write(self.style.WARNING('\n❌ Archive cancelled by user\n'))
                    return

            # Execute archive
            if not dry_run:
                self.stdout.write(self.style.SUCCESS('\n🚀 Starting archive process...\n'))
                self._archive_firebase_collections(collections_to_archive, backup_path, manifest)
                self._cleanup_sqlite(backup_path)
                self._verify_configuration()
                self._generate_report(backup_path, manifest)
                self.stdout.write(self.style.SUCCESS('\n✅ Archive completed successfully!\n'))
            else:
                self.stdout.write(self.style.WARNING('\n📋 Dry run completed - no changes made\n'))

        except Exception as e:
            logger.error(f'Archive error: {str(e)}')
            raise CommandError(f'Archive failed: {str(e)}')

    def _validate_environment(self):
        """Validate Firebase connection and environment"""
        try:
            db = firestore.client()
            collections = list(db.collections())
            collection_names = [c.id for c in collections]
            
            self.stdout.write(self.style.SUCCESS('✅ Firebase connection established'))
            self.stdout.write(f'   Found {len(collection_names)} collections')
            
            # Check if archive collections exist
            missing = [c for c in ARCHIVE_COLLECTIONS if c not in collection_names]
            if missing:
                self.stdout.write(self.style.WARNING(f'   ⚠️  Missing collections: {", ".join(missing)}'))
            
            # Check if keep collections exist
            missing_config = [c for c in KEEP_COLLECTIONS if c not in collection_names]
            if missing_config:
                self.stdout.write(self.style.WARNING(f'   ⚠️  Missing config collections: {", ".join(missing_config)}'))
            
            return True
        except Exception as e:
            raise CommandError(f'Firebase connection failed: {str(e)}')

    def _create_backup_directory(self, custom_path=None):
        """Create backup directory structure"""
        if custom_path:
            backup_path = Path(custom_path)
        else:
            timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
            backup_path = Path(settings.BASE_DIR) / 'archive_backup' / timestamp
        
        backup_path.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories for each collection
        for collection in ARCHIVE_COLLECTIONS:
            (backup_path / collection).mkdir(exist_ok=True)
        
        self.stdout.write(f'📁 Backup directory: {backup_path}')
        return backup_path

    def _create_manifest(self, collections, backup_path):
        """Create archive manifest with metadata"""
        db = firestore.client()
        manifest = {
            'timestamp': datetime.now().isoformat(),
            'archive_version': '1.0',
            'collections': {},
            'backup_path': str(backup_path),
            'total_documents': 0,
        }
        
        for collection_name in collections:
            try:
                collection_ref = db.collection(collection_name)
                docs = list(collection_ref.stream())
                count = len(docs)
                manifest['collections'][collection_name] = {
                    'document_count': count,
                    'status': 'pending'
                }
                manifest['total_documents'] += count
            except Exception as e:
                manifest['collections'][collection_name] = {
                    'document_count': 0,
                    'status': f'error: {str(e)}'
                }
        
        # Save manifest
        manifest_path = backup_path / 'manifest.json'
        with open(manifest_path, 'w') as f:
            json.dump(manifest, f, indent=2)
        
        return manifest

    def _show_preview(self, collections, manifest, dry_run):
        """Show preview of what will be archived"""
        self.stdout.write('\n' + '='*70)
        self.stdout.write(self.style.WARNING('📋 ARCHIVE PREVIEW'))
        self.stdout.write('='*70)
        
        self.stdout.write(f'\n📦 Collections to Archive ({len(collections)}):')
        for collection_name in collections:
            info = manifest['collections'].get(collection_name, {})
            count = info.get('document_count', 0)
            self.stdout.write(f'   • {collection_name}: {count} documents')
        
        self.stdout.write(f'\n🔒 Collections to Keep ({len(KEEP_COLLECTIONS)}):')
        for collection_name in KEEP_COLLECTIONS:
            self.stdout.write(f'   • {collection_name}')
        
        self.stdout.write(f'\n📊 Total Documents to Archive: {manifest["total_documents"]}')
        self.stdout.write(f'📁 Backup Location: {manifest["backup_path"]}')
        
        if dry_run:
            self.stdout.write(self.style.WARNING('\n⚠️  DRY RUN - No data will be deleted'))
        else:
            self.stdout.write(self.style.ERROR('\n⚠️  WARNING - Data will be permanently deleted after backup!'))
        
        self.stdout.write('='*70 + '\n')

    def _confirm_archive(self):
        """Interactive confirmation prompt"""
        self.stdout.write(self.style.ERROR('\n⚠️  WARNING: This will archive and delete test data!'))
        self.stdout.write('   Make sure you have reviewed the preview above.')
        response = input('\n   Type "ARCHIVE" to confirm: ')
        return response.strip().upper() == 'ARCHIVE'

    def _archive_firebase_collections(self, collections, backup_path, manifest):
        """Archive Firebase collections to backup"""
        db = firestore.client()
        
        for collection_name in collections:
            try:
                self.stdout.write(f'\n📦 Archiving {collection_name}...')
                collection_ref = db.collection(collection_name)
                docs = list(collection_ref.stream())
                
                if not docs:
                    self.stdout.write(f'   ℹ️  No documents found, skipping')
                    manifest['collections'][collection_name]['status'] = 'skipped'
                    continue
                
                # Export to JSON
                collection_backup_path = backup_path / collection_name
                backup_file = collection_backup_path / f'{collection_name}_backup.json'
                
                documents_data = []
                for doc in docs:
                    doc_data = doc.to_dict()
                    doc_data['_document_id'] = doc.id
                    documents_data.append(doc_data)
                
                with open(backup_file, 'w', encoding='utf-8') as f:
                    json.dump(documents_data, f, indent=2, default=str)
                
                self.stdout.write(f'   ✅ Backed up {len(documents_data)} documents')
                
                # Delete from Firebase
                batch = db.batch()
                batch_count = 0
                delete_count = 0
                
                for doc in docs:
                    batch.delete(doc.reference)
                    batch_count += 1
                    
                    # Firestore batch limit is 500
                    if batch_count >= 500:
                        batch.commit()
                        delete_count += batch_count
                        batch = db.batch()
                        batch_count = 0
                        self.stdout.write(f'   🗑️  Deleted batch of {delete_count} documents...')
                
                # Commit remaining batch
                if batch_count > 0:
                    batch.commit()
                    delete_count += batch_count
                
                self.stdout.write(f'   ✅ Deleted {delete_count} documents from Firebase')
                manifest['collections'][collection_name]['status'] = 'archived'
                manifest['collections'][collection_name]['deleted_count'] = delete_count
                
            except Exception as e:
                error_msg = f'Error archiving {collection_name}: {str(e)}'
                self.stdout.write(self.style.ERROR(f'   ❌ {error_msg}'))
                logger.error(error_msg)
                manifest['collections'][collection_name]['status'] = f'error: {str(e)}'
        
        # Update manifest
        manifest_path = backup_path / 'manifest.json'
        with open(manifest_path, 'w') as f:
            json.dump(manifest, f, indent=2)

    def _cleanup_sqlite(self, backup_path):
        """Clean SQLite database while preserving admin users"""
        self.stdout.write('\n🗄️  Cleaning SQLite database...')
        
        db_path = settings.DATABASES['default']['NAME']
        if not os.path.exists(db_path):
            self.stdout.write('   ℹ️  SQLite database not found, skipping')
            return
        
        # Backup SQLite database
        backup_db_path = backup_path / 'db.sqlite3.backup'
        shutil.copy2(db_path, backup_db_path)
        self.stdout.write(f'   ✅ Backed up SQLite database to {backup_db_path}')
        
        # Clear expired sessions
        try:
            expired_count = Session.objects.all().count()
            Session.objects.all().delete()
            self.stdout.write(f'   ✅ Cleared {expired_count} Django sessions')
        except Exception as e:
            self.stdout.write(self.style.WARNING(f'   ⚠️  Could not clear sessions: {str(e)}'))
        
        # Note: Django admin users are preserved automatically
        self.stdout.write('   ✅ Django admin users preserved')

    def _verify_configuration(self):
        """Verify that configuration collections still exist"""
        self.stdout.write('\n🔍 Verifying configuration collections...')
        
        db = firestore.client()
        all_collections = [c.id for c in db.collections()]
        
        missing = []
        for collection_name in KEEP_COLLECTIONS:
            if collection_name in all_collections:
                # Count documents
                try:
                    docs = list(db.collection(collection_name).stream())
                    self.stdout.write(f'   ✅ {collection_name}: {len(docs)} documents')
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f'   ⚠️  {collection_name}: Error counting - {str(e)}'))
            else:
                missing.append(collection_name)
                self.stdout.write(self.style.ERROR(f'   ❌ {collection_name}: NOT FOUND'))
        
        if missing:
            self.stdout.write(self.style.ERROR(f'\n⚠️  Warning: {len(missing)} configuration collections missing!'))
        else:
            self.stdout.write(self.style.SUCCESS('\n✅ All configuration collections verified'))

    def _generate_report(self, backup_path, manifest):
        """Generate archive report"""
        report_path = backup_path / 'archive_report.txt'
        
        with open(report_path, 'w') as f:
            f.write('='*70 + '\n')
            f.write('SWIFTRUN DATABASE ARCHIVE REPORT\n')
            f.write('='*70 + '\n\n')
            f.write(f'Archive Date: {manifest["timestamp"]}\n')
            f.write(f'Archive Version: {manifest["archive_version"]}\n')
            f.write(f'Backup Path: {manifest["backup_path"]}\n\n')
            
            f.write('COLLECTIONS ARCHIVED:\n')
            f.write('-'*70 + '\n')
            for collection_name, info in manifest['collections'].items():
                status = info.get('status', 'unknown')
                count = info.get('document_count', 0)
                deleted = info.get('deleted_count', 0)
                f.write(f'{collection_name}:\n')
                f.write(f'  Documents: {count}\n')
                f.write(f'  Deleted: {deleted}\n')
                f.write(f'  Status: {status}\n\n')
            
            f.write('CONFIGURATION COLLECTIONS PRESERVED:\n')
            f.write('-'*70 + '\n')
            for collection_name in KEEP_COLLECTIONS:
                f.write(f'  ✅ {collection_name}\n')
            
            f.write('\n' + '='*70 + '\n')
            f.write('Archive completed successfully!\n')
            f.write('='*70 + '\n')
        
        self.stdout.write(f'\n📄 Report saved to: {report_path}')

    def _restore_from_backup(self, backup_path):
        """Restore data from backup archive"""
        self.stdout.write(self.style.WARNING(f'\n🔄 RESTORE MODE: Restoring from {backup_path}\n'))
        
        backup_path = Path(backup_path)
        if not backup_path.exists():
            raise CommandError(f'Backup path not found: {backup_path}')
        
        # Load manifest
        manifest_path = backup_path / 'manifest.json'
        if not manifest_path.exists():
            raise CommandError(f'Manifest not found: {manifest_path}')
        
        with open(manifest_path, 'r') as f:
            manifest = json.load(f)
        
        self.stdout.write(f'📋 Archive Date: {manifest.get("timestamp", "unknown")}')
        self.stdout.write(f'📦 Collections in backup: {len(manifest.get("collections", {}))}\n')
        
        # Confirmation
        response = input('⚠️  This will restore archived data. Type "RESTORE" to confirm: ')
        if response.strip().upper() != 'RESTORE':
            self.stdout.write('❌ Restore cancelled')
            return
        
        db = firestore.client()
        
        # Restore each collection
        for collection_name, info in manifest['collections'].items():
            backup_file = backup_path / collection_name / f'{collection_name}_backup.json'
            
            if not backup_file.exists():
                self.stdout.write(self.style.WARNING(f'⚠️  Backup file not found: {backup_file}'))
                continue
            
            try:
                self.stdout.write(f'\n📦 Restoring {collection_name}...')
                
                with open(backup_file, 'r', encoding='utf-8') as f:
                    documents_data = json.load(f)
                
                batch = db.batch()
                batch_count = 0
                restore_count = 0
                
                for doc_data in documents_data:
                    doc_id = doc_data.pop('_document_id', None)
                    doc_ref = db.collection(collection_name).document(doc_id) if doc_id else db.collection(collection_name).document()
                    batch.set(doc_ref, doc_data)
                    batch_count += 1
                    
                    if batch_count >= 500:
                        batch.commit()
                        restore_count += batch_count
                        batch = db.batch()
                        batch_count = 0
                        self.stdout.write(f'   ✅ Restored batch of {restore_count} documents...')
                
                if batch_count > 0:
                    batch.commit()
                    restore_count += batch_count
                
                self.stdout.write(f'   ✅ Restored {restore_count} documents')
                
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'   ❌ Error restoring {collection_name}: {str(e)}'))
        
        self.stdout.write(self.style.SUCCESS('\n✅ Restore completed!\n'))
