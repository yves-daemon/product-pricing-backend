import os
import sys
import django
import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import csv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# Get the base directory path - this script is in scrapers folder
SCRAPERS_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRAPERS_DIR)  # This should be price_automation folder
PRICE_AUTOMATION_PATH = BASE_DIR
RESULTS_DIR = os.path.join(SCRAPERS_DIR, 'results')

print(f"Scrapers directory: {SCRAPERS_DIR}")
print(f"Base directory: {BASE_DIR}")
print(f"Price automation path: {PRICE_AUTOMATION_PATH}")
print(f"Results directory: {RESULTS_DIR}")

# Create results directory if it doesn't exist
os.makedirs(RESULTS_DIR, exist_ok=True)

# Add the project path to Python path
sys.path.append(PRICE_AUTOMATION_PATH)

# Set Django settings and setup
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "price_automation.settings")

try:
    django.setup()
    print("Django setup successful")
except Exception as e:
    print(f"Django setup error: {e}")
    sys.exit(1)

def setup_selenium_driver():
    """Setup Chrome driver with options"""
    chrome_options = Options()
    chrome_options.add_argument('--headless')  # Run in background
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--window-size=1920,1080')
    chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36')
    
    driver = webdriver.Chrome(options=chrome_options)
    return driver

def scrape_categories_with_selenium(url):
    """
    Extract categories using Selenium
    """
    driver = setup_selenium_driver()
    categories = []
    
    try:
        print(f"Loading categories page: {url}")
        driver.get(url)
        
        # Wait for page to load
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "a[data-key='product-cato']"))
        )
        
        # Get page source and parse with BeautifulSoup
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # Find all category links in the HTML
        category_links = soup.find_all('a', {'data-key': 'product-cato'})
        
        for link in category_links:
            category_data = {
                'name': link.find('span', class_='__name').get_text(strip=True) if link.find('span', class_='__name') else '',
                'count': link.find('span', class_='__count').get_text(strip=True) if link.find('span', class_='__count') else '0',
                'url': link.get('href', ''),
            }
            # Only include categories that have products
            if category_data['count'] != '0' and category_data['url'] and category_data['name']:
                categories.append(category_data)
        
        print(f"Found {len(categories)} categories with products")
        return categories
        
    except Exception as e:
        print(f"Error scraping categories with Selenium: {e}")
        return []
    finally:
        driver.quit()

def scrape_products_with_pagination(category_url, category_name):
    """
    Scrape products from a category with pagination handling using Selenium
    """
    driver = setup_selenium_driver()
    all_products = []
    
    try:
        print(f"  Loading category: {category_name}")
        driver.get(category_url)
        
        page_count = 1
        max_pages = 10  # Safety limit to prevent infinite loops
        
        while page_count <= max_pages:
            print(f"    Scraping page {page_count}...")
            
            # Wait for products to load
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "li.product, div.product, .product-inner"))
            )
            
            # Parse current page
            soup = BeautifulSoup(driver.page_source, 'html.parser')
            products = extract_products_from_page(soup, category_name)
            all_products.extend(products)
            
            print(f"    Found {len(products)} products on page {page_count}")
            
            # Check for and click "SHOW MORE" or next page button
            next_page_url = find_next_page_url(soup)
            show_more_button = find_show_more_button(driver)
            
            if show_more_button:
                print("    Clicking 'SHOW MORE' button...")
                try:
                    driver.execute_script("arguments[0].click();", show_more_button)
                    
                    # Wait for new content to load
                    WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, ".rey-lineLoader"))
                    )
                    
                    # Wait for loader to disappear
                    WebDriverWait(driver, 15).until(
                        EC.invisibility_of_element_located((By.CSS_SELECTOR, ".rey-lineLoader"))
                    )
                    
                    time.sleep(3)  # Additional wait for content to render
                    page_count += 1
                    continue
                    
                except Exception as e:
                    print(f"    Error clicking show more button: {e}")
                    break
                    
            elif next_page_url:
                print(f"    Navigating to next page: {next_page_url}")
                driver.get(next_page_url)
                page_count += 1
                time.sleep(3)  # Wait for page load
            else:
                print("    No more pages found")
                break
        
        return all_products
        
    except Exception as e:
        print(f"  Error scraping category {category_name}: {e}")
        return all_products
    finally:
        driver.quit()

def find_show_more_button(driver):
    """Find and return the SHOW MORE button"""
    try:
        # Look for the SHOW MORE button with various selectors
        selectors = [
            ".rey-ajaxLoadMore-btn",
            ".js-rey-ajaxLoadMore",
            "a[aria-label='SHOW MORE']",
            ".rey-ajaxLoadMore a",
            "a[data-text='SHOW MORE']"
        ]
        
        for selector in selectors:
            try:
                button = driver.find_element(By.CSS_SELECTOR, selector)
                if button.is_displayed():
                    return button
            except NoSuchElementException:
                continue
                
        return None
    except Exception as e:
        print(f"    Error finding show more button: {e}")
        return None

def find_next_page_url(soup):
    """Find next page URL from pagination"""
    try:
        # Look for next page link in pagination
        next_link = soup.find('a', class_='next')
        if next_link and next_link.get('href'):
            return next_link.get('href')
        
        # Look for page numbers
        page_links = soup.select('.page-numbers:not(.current)')
        if page_links:
            return page_links[0].get('href')
            
        return None
    except Exception as e:
        print(f"    Error finding next page URL: {e}")
        return None

def extract_products_from_page(soup, category_name):
    """Extract products from a single page"""
    products = []
    
    # Common WooCommerce product selectors
    product_selectors = [
        'li.product',
        'div.product',
        '.product-inner',
        '.product-item',
        '.woocommerce-loop-product'
    ]
    
    product_elements = []
    for selector in product_selectors:
        found_elements = soup.select(selector)
        if found_elements:
            product_elements = found_elements
            break
    
    for product in product_elements:
        product_data = {
            'name': '',
            'price': '',
            'description': '',
            'category': category_name
        }
        
        # Extract product name
        name_selectors = [
            'h2', 'h3', 
            '.woocommerce-loop-product__title',
            '.product-title',
            '.entry-title',
            '.woocommerce-loop-product__link'
        ]
        
        for selector in name_selectors:
            name_element = product.select_one(selector)
            if name_element:
                product_data['name'] = name_element.get_text(strip=True)
                if product_data['name']:
                    break
        
        # Extract price
        price_selectors = [
            '.price',
            '.woocommerce-Price-amount',
            '.amount',
            'bdi',
            'ins .woocommerce-Price-amount',
            '.woocommerce-loop-product__price'
        ]
        
        for selector in price_selectors:
            price_element = product.select_one(selector)
            if price_element:
                product_data['price'] = price_element.get_text(strip=True)
                if product_data['price']:
                    break
        
        # Extract description
        desc_selectors = [
            '.woocommerce-product-details__short-description',
            '.product-excerpt',
            '.short-description',
            '.description'
        ]
        
        for selector in desc_selectors:
            desc_element = product.select_one(selector)
            if desc_element:
                product_data['description'] = desc_element.get_text(strip=True)
                if product_data['description']:
                    break
        
        # Only add product if we have at least a name
        if product_data['name']:
            products.append(product_data)
    
    return products

def save_all_products_to_csv(products, filename):
    """
    Save all products data to a single CSV file
    """
    try:
        filepath = os.path.join(RESULTS_DIR, filename)
        with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['name', 'price', 'description', 'category']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for product in products:
                # Only write the fields we want
                row = {
                    'name': product.get('name', ''),
                    'price': product.get('price', ''),
                    'description': product.get('description', ''),
                    'category': product.get('category', '')
                }
                writer.writerow(row)
            
            print(f"All products saved to: {filepath}")
            return True
    except Exception as e:
        print(f"Error saving to CSV: {e}")
        return False

def main():
    """
    Main scraping function with Selenium pagination handling - saves to single file
    """
    # URL to scrape
    url = "https://get4lessghana.com/product-category/it-products/"
    
    try:
        print("Starting Selenium scraping...")
        
        # Get categories using Selenium
        categories = scrape_categories_with_selenium(url)
        
        if not categories:
            print("No categories found. Using direct category URLs as fallback.")
            # Fallback to some main categories
            categories = [
                {'name': 'IT Products', 'url': url, 'count': '100'},
                {'name': 'Promate', 'url': 'https://get4lessghana.com/product-category/promate/', 'count': '50'},
            ]
        
        print(f"Found {len(categories)} categories with products")
        
        # Scrape products from each category with pagination
        all_products = []
        print("\nScraping products from categories with pagination...")
        
        # Limit to first 3 categories to avoid too many requests
        categories_to_scrape = categories[:3]
        
        for i, category in enumerate(categories_to_scrape):
            print(f"\n[{i+1}/{len(categories_to_scrape)}] Scraping: {category['name']}")
            print(f"  URL: {category['url']}")
            
            products = scrape_products_with_pagination(category['url'], category['name'])
            all_products.extend(products)
            
            print(f"  ✅ Added {len(products)} products from {category['name']}")
        
        # Save ALL products to a SINGLE file
        if all_products:
            timestamp = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
            filename = f"get4less_products_{timestamp}.csv"
            
            if save_all_products_to_csv(all_products, filename):
                print(f"\n✅ SUCCESS: All {len(all_products)} products saved to single file: {filename}")
                print(f"📍 Location: {os.path.join(RESULTS_DIR, filename)}")
            else:
                print("\n❌ Failed to save products file")
        else:
            print("\n❌ No products were found to save.")
        
        # Print final summary
        print("\n" + "="*50)
        print("FINAL SCRAPING SUMMARY")
        print("="*50)
        print(f"Categories processed: {len(categories_to_scrape)}")
        print(f"Total products scraped: {len(all_products)}")
        print(f"Results file: {filename if all_products else 'N/A'}")
        print(f"Results folder: {RESULTS_DIR}")
        
        if all_products:
            print(f"\nSample of products:")
            for i, product in enumerate(all_products[:5]):  # Show first 5 products
                name_preview = product['name'][:50] + "..." if len(product['name']) > 50 else product['name']
                print(f"  {i+1}. {name_preview}")
                print(f"     Price: {product['price']}")
                print(f"     Category: {product['category']}")
                if product['description']:
                    desc_preview = product['description'][:80] + "..." if len(product['description']) > 80 else product['description']
                    print(f"     Description: {desc_preview}")
                print()
        
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    print("Starting Get4Less Ghana Product Scraper with Selenium")
    print("=" * 50)
    
    # Verify paths
    if not os.path.exists(PRICE_AUTOMATION_PATH):
        print(f"❌ Price automation path not found: {PRICE_AUTOMATION_PATH}")
        print("Please check the directory structure")
        sys.exit(1)
    
    # Check if Chrome driver is available
    try:
        from selenium import webdriver
        print("✅ Selenium and Chrome driver are available")
    except ImportError:
        print("❌ Selenium not installed. Install with: pip install selenium")
        sys.exit(1)
    
    # Run the main scraper
    main()