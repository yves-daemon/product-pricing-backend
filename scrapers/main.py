import os
import sys
import django
import csv
from decimal import Decimal
import re

# Setup Django environment
SCRAPERS_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRAPERS_DIR)
PRICE_AUTOMATION_PATH = BASE_DIR
RESULTS_DIR = os.path.join(SCRAPERS_DIR, 'results')

print(f"Scrapers directory: {SCRAPERS_DIR}")
print(f"Base directory: {BASE_DIR}")
print(f"Results directory: {RESULTS_DIR}")

# Add the project path to Python path
sys.path.append(PRICE_AUTOMATION_PATH)

# Set Django settings
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "price_automation.settings")

try:
    django.setup()
    print("Django setup successful")
except Exception as e:
    print(f"Django setup error: {e}")
    sys.exit(1)

# Import Django models after setup
from django.apps import apps

def get_products_model():
    """
    Get the Products model from Django apps
    """
    try:
        return apps.get_model('your_app_name', 'Product')  # Replace 'your_app_name' with your actual app name
    except LookupError:
        print("Error: Could not find Product model. Make sure:")
        print("1. The app containing Product model is in INSTALLED_APPS")
        print("2. You replace 'your_app_name' with your actual app name")
        print("3. The model is named 'Product'")
        return None

def extract_price_value(price_string):
    """
    Extract numeric price value from price string
    Handles formats like: "₵ 150.00", "GHS 150.00", "150.00", etc.
    """
    if not price_string:
        return Decimal('0.00')
    
    # Remove currency symbols and extra text
    price_string = str(price_string).strip()
    
    # Remove common currency symbols and text
    price_string = re.sub(r'[₵GHS¢]', '', price_string, flags=re.IGNORECASE)
    price_string = price_string.replace(' ', '')
    
    # Extract numbers and decimal points
    match = re.search(r'(\d+\.?\d*)', price_string)
    if match:
        try:
            return Decimal(match.group(1))
        except:
            return Decimal('0.00')
    
    return Decimal('0.00')

def clean_description(description):
    """
    Clean and format description
    """
    if not description:
        return ""
    
    # Remove extra whitespace and newlines
    description = ' '.join(str(description).split())
    
    # Limit length to avoid database issues
    if len(description) > 500:
        description = description[:497] + "..."
    
    return description

def process_csv_file(file_path, ProductModel):
    """
    Process a single CSV file and create Product objects
    """
    products_created = 0
    products_updated = 0
    errors = []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, row in enumerate(reader, start=2):  # start=2 because of header
                try:
                    name = row.get('name', '').strip()
                    price_str = row.get('price', '')
                    description = clean_description(row.get('description', ''))
                    category = row.get('category', '').strip()
                    
                    # Skip if no name
                    if not name:
                        errors.append(f"Row {row_num}: Missing product name")
                        continue
                    
                    # Extract price value
                    price_value = extract_price_value(price_str)
                    
                    # Check if product already exists (by name)
                    # You might want to use a different unique identifier
                    existing_product = ProductModel.objects.filter(name=name).first()
                    
                    if existing_product:
                        # Update existing product
                        existing_product.price = price_value
                        existing_product.description = description
                        existing_product.category = category
                        existing_product.save()
                        products_updated += 1
                        print(f"  Updated: {name}")
                    else:
                        # Create new product
                        ProductModel.objects.create(
                            name=name,
                            price=price_value,
                            description=description,
                            category=category
                        )
                        products_created += 1
                        print(f"  Created: {name}")
                        
                except Exception as e:
                    error_msg = f"Row {row_num}: Error processing product - {str(e)}"
                    errors.append(error_msg)
                    print(f"  ❌ {error_msg}")
                    continue
        
        return products_created, products_updated, errors
        
    except Exception as e:
        error_msg = f"Error reading file {file_path}: {str(e)}"
        return 0, 0, [error_msg]

def import_all_csv_files():
    """
    Main function to import all CSV files from results folder
    """
    # Get the Product model
    ProductModel = get_products_model()
    if not ProductModel:
        return
    
    # Check if results directory exists
    if not os.path.exists(RESULTS_DIR):
        print(f"❌ Results directory not found: {RESULTS_DIR}")
        return
    
    # Find all CSV files in results directory
    csv_files = [f for f in os.listdir(RESULTS_DIR) if f.endswith('.csv')]
    
    if not csv_files:
        print("❌ No CSV files found in results directory")
        return
    
    print(f"Found {len(csv_files)} CSV file(s) in results directory:")
    for file in csv_files:
        print(f"  📁 {file}")
    
    total_created = 0
    total_updated = 0
    all_errors = []
    
    for csv_file in csv_files:
        file_path = os.path.join(RESULTS_DIR, csv_file)
        print(f"\n{'='*50}")
        print(f"Processing: {csv_file}")
        print(f"{'='*50}")
        
        created, updated, errors = process_csv_file(file_path, ProductModel)
        
        total_created += created
        total_updated += updated
        all_errors.extend(errors)
        
        print(f"✅ File completed: {created} created, {updated} updated")
    
    # Print final summary
    print(f"\n{'='*60}")
    print("IMPORT SUMMARY")
    print(f"{'='*60}")
    print(f"📁 Files processed: {len(csv_files)}")
    print(f"✅ Products created: {total_created}")
    print(f"🔄 Products updated: {total_updated}")
    print(f"❌ Errors: {len(all_errors)}")
    
    if all_errors:
        print(f"\nErrors encountered:")
        for error in all_errors[:10]:  # Show first 10 errors
            print(f"  • {error}")
        if len(all_errors) > 10:
            print(f"  ... and {len(all_errors) - 10} more errors")

def get_model_structure():
    """
    Helper function to check the expected Product model structure
    """
    print("\nExpected Product model structure:")
    print("class Product(models.Model):")
    print("    name = models.CharField(max_length=255)")
    print("    price = models.DecimalField(max_digits=10, decimal_places=2)")
    print("    description = models.TextField(blank=True)")
    print("    category = models.CharField(max_length=100, blank=True)")
    print("    # ... other fields ...")

if __name__ == "__main__":
    print("Starting CSV to Django Products Import")
    print("=" * 50)
    
    # Show expected model structure
    get_model_structure()
    
    # Run the import
    import_all_csv_files()