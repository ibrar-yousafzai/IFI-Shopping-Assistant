import re

CATEGORY_KEYWORDS = {
    "watch straps": "Watch Straps",
    "strap": "Watch Straps",
    "sunglasses": "Eyewear",
    "glasses": "Eyewear",
    "eyewear": "Eyewear",
    "watches": "Watches",
    "watche": "Watches",
    "watch": "Watches",
    "waches": "Watches",
    "perfums": "Perfumes",
    "perfumes": "Perfumes",
    "perfume": "Perfumes",
    "fragrance": "Perfumes",
    "scent": "Perfumes",
    "attar": "Perfumes",
    "rings": "Rings & Accessories",
    "ring": "Rings & Accessories",
    "accessories": "Rings & Accessories",
    "accessory": "Rings & Accessories",
    "jewel": "Rings & Accessories",
    "bags": "Fashion",
    "bag": "Fashion",
    "shoes": "Fashion",
    "shirt": "Fashion",
    "fashion": "Fashion",
    "clothes": "Fashion",
    "clothing": "Fashion",
    "gadgets": "Mobile Gadgets",
    "gadget": "Mobile Gadgets",
    "mobile": "Mobile Gadgets",
    "phone": "Mobile Gadgets",
    "tech": "Tech Products",
}

STORE_INFO = {
    "about": """IFI Lifestyle is a Pakistani multi-vendor lifestyle marketplace.
We sell watches, eyewear, perfumes, fashion, accessories, mobile gadgets, and more.
Our mission is to bring quality lifestyle products to customers across Pakistan at great prices.
Website: https://www.ifilifestyle.com""",

    "contact": """You can reach IFI Lifestyle at:
Email: support@ifilifestyle.com
Website: https://www.ifilifestyle.com/contact
We are available 7 days a week to assist you.""",

    "vendor": """Want to sell on IFI Lifestyle? Become a vendor!
- Register as a seller at: https://www.ifilifestyle.com/register
- List your products and reach thousands of customers
- Manage your store through our seller dashboard
- We handle payments and platform support
Join hundreds of sellers already growing their business on IFI Lifestyle!""",

    "services": """IFI Lifestyle offers:
- Multi-vendor marketplace with verified sellers
- Wide range of lifestyle products: watches, eyewear, perfumes, fashion, accessories
- Secure payments and buyer protection
- Easy returns and customer support
- Seller dashboard for vendors to manage listings
- Featured drops and best seller highlights
- Flash sales and discount offers""",

    "standards": """Our store standards:
- All sellers are verified before listing products
- Products require admin approval before going live
- We maintain quality checks on all listings
- Customer reviews and ratings system
- Secure checkout and payment processing
- Privacy protection for all users"""
}


def extract_intent(message):
    msg = message.lower()

    if any(w in msg for w in ["trending", "popular", "top products", "most popular", "hot products"]):
        return {"special": "trending", "category": None, "max_price": None, "min_price": None}

    if any(w in msg for w in ["on sale", "sale", "discount", "discounted", "offer", "deals", "clearance"]):
        return {"special": "sale", "category": None, "max_price": None, "min_price": None}

    if any(w in msg for w in ["best seller", "bestseller", "best selling", "top seller"]):
        return {"special": "best_sellers", "category": None, "max_price": None, "min_price": None}

    if any(w in msg for w in ["featured", "feature", "featured drops", "new arrival", "new arrivals"]):
        return {"special": "featured", "category": None, "max_price": None, "min_price": None}

    if any(w in msg for w in ["about", "who are you", "what is ifi", "about ifi", "about store"]):
        return {"special": "about", "category": None, "max_price": None, "min_price": None}

    if any(w in msg for w in ["contact", "email", "reach you", "support", "help desk"]):
        return {"special": "contact", "category": None, "max_price": None, "min_price": None}

    if any(w in msg for w in ["vendor", "sell", "become seller", "selling", "open shop", "create account", "register as"]):
        return {"special": "vendor", "category": None, "max_price": None, "min_price": None}

    if any(w in msg for w in ["services", "what do you offer", "offerings"]):
        return {"special": "services", "category": None, "max_price": None, "min_price": None}

    if any(w in msg for w in ["standard", "quality", "trust", "verified", "safe", "secure"]):
        return {"special": "standards", "category": None, "max_price": None, "min_price": None}

    name_match = re.search(r"(?:my name is|i am|i'm|call me)\s+([a-zA-Z]+)", msg)
    if name_match:
        return {"special": "name", "name": name_match.group(1).capitalize(), "category": None, "max_price": None, "min_price": None}

    category = None
    for keyword in sorted(CATEGORY_KEYWORDS.keys(), key=len, reverse=True):
        if keyword in msg:
            category = CATEGORY_KEYWORDS[keyword]
            break

    max_price = None
    min_price = None

    under_match = re.search(r"(?:under|below|less than|max|maximum|upto|up to)\s*(?:rs\.?|pkr|/-|rupees?)?\s*(\d+)", msg)
    if under_match:
        max_price = int(under_match.group(1))

    over_match = re.search(r"(?:above|over|more than|min|minimum|atleast|at least)\s*(?:rs\.?|pkr|/-|rupees?)?\s*(\d+)", msg)
    if over_match:
        min_price = int(over_match.group(1))

    between_match = re.search(r"between\s*(?:rs\.?|pkr)?\s*(\d+)\s*(?:and|to|-)\s*(?:rs\.?|pkr)?\s*(\d+)", msg)
    if between_match:
        min_price = int(between_match.group(1))
        max_price = int(between_match.group(2))

    range_match = re.search(r"(?:in range|range of|in the range of|budget|baget|budgt|budgit)\s*(?:rs\.?|pkr|of|/-|rupees?)?\s*(\d+)", msg)
    if range_match and max_price is None:
        base = int(range_match.group(1))
        min_price = int(base * 0.85)
        max_price = int(base * 1.15)

    range_first_match = re.search(r"(\d+)\s*(?:range|budget|baget|price range)", msg)
    if range_first_match and max_price is None and min_price is None:
        base = int(range_first_match.group(1))
        min_price = int(base * 0.85)
        max_price = int(base * 1.15)

    return {
        "special": None,
        "category": category,
        "max_price": max_price,
        "min_price": min_price
    }