import time
import pandas as pd
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

def scrape_new_cairo_bulletproof(max_pages=2):
    all_properties = []
    
    with sync_playwright() as p:
        browser = p.firefox.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0"
        )
        page = context.new_page()
        
        for page_num in range(1, max_pages + 1):
            url = f"https://aqarmap.com.eg/en/for-sale/apartment/cairo/el-haram/?page={page_num}"
            print(f"🚀 Scraping Page {page_num}: {url}")
            
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(3000)
                page.evaluate("window.scrollTo(0, document.body.scrollHeight / 3)")
                page.wait_for_timeout(2000)
                
                html_content = page.content()
            except Exception as e:
                print(f"❌ Error loading page {page_num}: {e}")
                continue
            
            soup = BeautifulSoup(html_content, "html.parser")
            articles = soup.select("article.listing-card")
            
            valid_page_listings = 0
            for article in articles:
                # 1. Extract Title
                title_el = article.find("h2") or article.find("h3") or article.find("p")
                title = title_el.text.strip() if title_el else "N/A"
                
                # 2. Extract & Clean Price (Fixed Deprecation Warning)
                price_text = "N/A"
                price_el = article.find(string=lambda t: t and "EGP" in t)
                if price_el:
                    price_text = price_el.strip().split("–")[0].strip()
                
                # 3. Extract Listing Absolute URL Path
                listing_url = "N/A"
                link_el = article.select_one("header a[href*='/en/listing/']")
                if link_el and link_el.has_attr('href'):
                    listing_url = f"https://aqarmap.com.eg{link_el['href']}"
                
                # 4. Extract Locations Structurally by scanning for "Cairo" text content
                main_location = " El Haram"
                sub_location = "N/A"
                
                # Scan all link groups inside the article to find the one containing real estate region text
                all_divs = article.find_all("div")
                for div in all_divs:
                    div_links = div.find_all("a", recursive=False)
                    # If this specific div wrapper has our location link elements...
                    if div_links and any("El Haram" in link.text or "El Haram" in link.text or "El Haram" in link.text for link in div_links):
                        if len(div_links) > 0:
                            main_location = div_links[0].text.strip()
                        if len(div_links) > 1:
                            sub_location = div_links[1].text.strip().replace(">", "").strip()
                        break # Found it, exit div search loop for this card
                
                # 5. Extract Features List (Size, Beds, Baths)
                size, beds, baths = "N/A", "N/A", "N/A"
                ul_element = article.find("ul", class_=lambda x: x and "list-none" in x)
                if ul_element:
                    li_items = ul_element.find_all("li", recursive=False)
                    if len(li_items) > 0:
                        size = " ".join(li_items[0].text.split())
                    if len(li_items) > 1:
                        beds = li_items[1].text.strip()
                    if len(li_items) > 2:
                        baths = li_items[2].text.strip()
                
                if title != "N/A" or price_text != "N/A":
                    if not any(p['Title'] == title and p['Price'] == price_text for p in all_properties):
                        all_properties.append({
                            "Title": title,
                            "Price": price_text,
                            "Main Location": main_location,
                            "Sub Location / Street": sub_location,
                            "Size": size,
                            "Bedrooms": beds,
                            "Bathrooms": baths,
                            "Listing URL": listing_url,
                            "Page": page_num
                        })
                        valid_page_listings += 1
                        
            print(f"✅ Successfully collected {valid_page_listings} items from Page {page_num}.")
            
        browser.close()
        
    if all_properties:
        df = pd.DataFrame(all_properties)
        df.to_csv("aqarmap_elharam_sample.csv", index=False, encoding="utf-8-sig")
        print(f"\n🎉 Success! Saved {len(df)} properties with complete columns to 'aqarmap_elharam_sample.csv'")
    else:
        print("\n❌ Extraction complete, but records list array turned up blank.")

if __name__ == "__main__":
    scrape_new_cairo_bulletproof(max_pages=678)
