import sys
import requests
from bs4 import BeautifulSoup
import markdownify
import os

urls = {
    "datalab": "https://developers.naver.com/products/service-api/datalab/datalab.md",
    "shopping_insight": "https://developers.naver.com/docs/serviceapi/datalab/shopping/shopping.md",
    "non_login_api": "https://developers.naver.com/docs/common/openapiguide/apilist.md",
    "search_shopping": "https://developers.naver.com/docs/serviceapi/search/shopping/shopping.md"
}

os.makedirs("C:/Project/st_naverapisearch/docs", exist_ok=True)

for name, url in urls.items():
    print(f"Fetching {name} from {url}...")
    try:
        response = requests.get(url)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, "html.parser")
        content_div = soup.find("div", id="ssrContent")
        if not content_div:
             content_div = soup.find("body")
             
        # Extract markdown from the content div
        md_text = markdownify.markdownify(str(content_div), heading_style="ATX", strip=["script", "style"])
        
        output_path = os.path.join("C:/Project/st_naverapisearch/docs", f"{name}.md")
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(md_text.strip())
            
        print(f"Saved {name}.md")
    except Exception as e:
        print(f"Failed to fetch {name}: {e}")
