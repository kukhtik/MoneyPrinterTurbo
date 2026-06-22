import html
import re
import sys

with open(r'C:\temp\pixabay_api.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Remove all HTML tags
text = re.sub(r'<[^>]+>', ' ', content)
# Decode HTML entities
text = html.unescape(text)
# Clean up whitespace
text = re.sub(r'\s+', ' ', text)

# Search for sections with pricing, rate limits, terms
keywords = ['rate limit', 'pricing', 'free', 'commercial', 'paid', 'terms', 'usage', 'request', 'quota', 'restriction']
print(text)
