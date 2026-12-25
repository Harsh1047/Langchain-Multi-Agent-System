from src.tools.tools import web_search, scrape_url

result = scrape_url.invoke("http://reddit.com/r/artificial")
print(result)