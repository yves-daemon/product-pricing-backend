import os
import time
import csv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup

# Setup directories
SCRAPERS_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(SCRAPERS_DIR, 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)

print(f"Results directory: {RESULTS_DIR}")

def setup_selenium_driver():
    """Setup Chrome driver with options for Jiji"""
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--window-size=1920,1080')
    chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36')
    
    driver = webdriver.Chrome(options=chrome_options)
    return driver

def scrape_jiji_electronics():
    """Scrape electronics products from Jiji Ghana - returns only name, description, price"""
    
    # Target categories for electronics
    electronics_categories = {
        'mobile-phones': 'https://jiji.com.gh/mobile-phones',
        'computers-and-laptops': 'https://jiji.com.gh/computers-and-laptops', 
        'tv-dvd-equipment': 'https://jiji.com.gh/tv-dvd-equipment',
        'tablets': 'https://jiji.com.gh/tablets'
    }
    
    all_products = []
    
    for category_name, category_url in electronics_categories.items():
        print(f"\nScraping {category_name}...")
        products = scrape_jiji_category(category_url, category_name)
        all_products.extend(products)
        print(f"Found {len(products)} products in {category_name}")
        
        # Small delay between categories
        time.sleep(2)
    
    return all_products

def scrape_jiji_category(category_url, category_name):
    """Scrape products from a specific Jiji category"""
    driver = setup_selenium_driver()
    category_products = []
    
    try:
        print(f"  Loading category: {category_url}")
        driver.get(category_url)
        
        # Wait for products to load
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".b-list-advert-base, .b-advert-list-item"))
        )
        
        page_count = 1
        max_pages = 3  # Limit pages per category
        
        while page_count <= max_pages:
            print(f"    Scraping page {page_count}...")
            
            # Parse current page
            soup = BeautifulSoup(driver.page_source, 'html.parser')
            products = extract_electronics_from_page(soup, category_name)
            category_products.extend(products)
            
            print(f"    Found {len(products)} products on page {page_count}")
            
            # Try to find and click next page
            if not click_next_page(driver):
                print("    No more pages found")
                break
                
            page_count += 1
            time.sleep(2)  # Delay between pages
        
        return category_products
        
    except Exception as e:
        print(f"  Error scraping category {category_name}: {e}")
        return category_products
    finally:
        driver.quit()

def click_next_page(driver):
    """Click next page button if available"""
    try:
        # Method 1: Look for next page button
        next_buttons = driver.find_elements(By.CSS_SELECTOR, ".b-pagination__next, .b-pagination__item--next, .js-pagination-next")
        for button in next_buttons:
            if button.is_displayed() and button.is_enabled():
                print("    Clicking next page button...")
                driver.execute_script("arguments[0].click();", button)
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, ".b-list-advert-base"))
                )
                return True
    except:
        pass
    
    try:
        # Method 2: Look for pagination numbers
        pagination_links = driver.find_elements(By.CSS_SELECTOR, ".b-pagination__item:not(.b-pagination__item--active)")
        for link in pagination_links:
            if link.is_displayed() and link.is_enabled():
                page_text = link.text.strip()
                if page_text.isdigit() and int(page_text) > 1:
                    print(f"    Clicking page {page_text}...")
                    driver.execute_script("arguments[0].click();", link)
                    WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, ".b-list-advert-base"))
                    )
                    return True
    except:
        pass
    
    return False

def extract_electronics_from_page(soup, category_name):
    """Extract only product name, description, and price from electronics page"""
    products = []
    
    # Find all product listings
    product_elements = soup.find_all('a', class_='b-list-advert-base')
    
    for product in product_elements:
        try:
            product_data = {
                'name': '',
                'description': '',
                'price': '',
                'category': category_name
            }
            
            # Extract product name
            title_element = product.select_one('.b-advert-title-inner, .qa-advert-title, .b-list-advert-base__item-title')
            if title_element:
                product_data['name'] = title_element.get_text(strip=True)
            
            # Extract price
            price_element = product.select_one('.qa-advert-price, .b-list-advert__price-base, .b-list-advert-base__data__price')
            if price_element:
                product_data['price'] = price_element.get_text(strip=True)
            
            # Extract description
            desc_element = product.select_one('.b-list-advert-base__description-text, .b-advert-card__description')
            if desc_element:
                product_data['description'] = desc_element.get_text(strip=True)
            
            # Filter for relevant electronics (phones, laptops, TVs, computers)
            if is_relevant_electronics(product_data['name'], category_name):
                products.append(product_data)
                
        except Exception as e:
            continue
    
    return products

def is_relevant_electronics(product_name, category_name):
    """Check if product is relevant electronics (phones, laptops, TVs, computers)"""
    if not product_name:
        return False
    
    product_lower = product_name.lower()
    
    # Mobile phones & tablets
    if category_name in ['mobile-phones', 'tablets']:
        keywords = ['iphone', 'samsung', 'tecno', 'infinix', 'xiaomi', 'redmi', 'nokia', 
                   'huawei', 'oppo', 'vivo', 'realme', 'oneplus', 'google pixel', 'phone',
                   'smartphone', 'mobile', 'tablet', 'ipad', 'galaxy tab']
        return any(keyword in product_lower for keyword in keywords)
    
    # Computers & laptops
    elif category_name == 'computers-and-laptops':
        keywords = ['laptop', 'notebook', 'macbook', 'dell', 'hp', 'lenovo', 'asus', 
                   'acer', 'msi', 'computer', 'pc', 'desktop', 'intel', 'core i5', 
                   'core i7', 'core i3', 'ryzen', 'windows', 'mac']
        return any(keyword in product_lower for keyword in keywords)
    
    # TV & equipment
    elif category_name == 'tv-dvd-equipment':
        keywords = ['tv', 'television', 'smart tv', 'led tv', 'samsung tv', 'lg tv',
                   'sony tv', 'hisense', 'panasonic', 'tcl', 'android tv', 'curved tv',
                   'ultra hd', '4k tv', 'uhd']
        return any(keyword in product_lower for keyword in keywords)
    
    return True

def save_products_to_csv(products, filename):
    """Save products data to CSV file with only name, description, and price"""
    try:
        filepath = os.path.join(RESULTS_DIR, filename)
        with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['name', 'description', 'price', 'category']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for product in products:
                writer.writerow({
                    'name': product.get('name', ''),
                    'description': product.get('description', ''),
                    'price': product.get('price', ''),
                    'category': product.get('category', '')
                })
            
            print(f"Products saved to: {filepath}")
            return True
    except Exception as e:
        print(f"Error saving to CSV: {e}")
        return False

def main():
    """Main function to scrape Jiji Ghana electronics"""
    try:
        print("Starting Jiji Ghana Electronics Scraper")
        print("Target categories: Mobile Phones, Laptops, Computers, TVs")
        print("=" * 60)
        
        # Scrape electronics products
        products = scrape_jiji_electronics()
        
        # Save to CSV
        if products:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"jiji_electronics_{timestamp}.csv"
            
            if save_products_to_csv(products, filename):
                print(f"\n✅ Successfully saved {len(products)} electronics products")
                
                # Print summary by category
                categories = {}
                for product in products:
                    cat = product.get('category', 'unknown')
                    categories[cat] = categories.get(cat, 0) + 1
                
                print(f"\nProducts by category:")
                for cat, count in categories.items():
                    print(f"  {cat}: {count} products")
                
                # Print sample of products
                print(f"\nSample of products:")
                print("-" * 60)
                for i, product in enumerate(products[:8]):
                    name_preview = product['name'][:60] + "..." if len(product['name']) > 60 else product['name']
                    price_preview = product['price'][:25] if product['price'] else "No price"
                    category = product.get('category', 'unknown')
                    print(f"{i+1}. [{category}] {name_preview}")
                    print(f"   Price: {price_preview}")
                    if product['description']:
                        desc_preview = product['description'][:70] + "..." if len(product['description']) > 70 else product['description']
                        print(f"   Desc: {desc_preview}")
                    print()
            else:
                print("\n❌ Failed to save products file")
        else:
            print("\n❌ No electronics products were found")
        
        # Final summary
        print("\n" + "=" * 60)
        print("SCRAPING SUMMARY")
        print("=" * 60)
        print(f"Total electronics products scraped: {len(products)}")
        print(f"Results saved in: {RESULTS_DIR}")
        
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    # Check if Chrome driver is available
    try:
        from selenium import webdriver
        print("✅ Selenium and Chrome driver are available")
    except ImportError:
        print("❌ Selenium not installed. Install with: pip install selenium")
        exit(1)
    
    main()