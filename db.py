from pymongo import MongoClient
from dotenv import load_dotenv
import os

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

MONGO_URI = os.getenv("MONGO_URI")
client = MongoClient(MONGO_URI)
db = client["test"]
products_collection = db["products"]


def calculate_final_price(price, discount):
    if discount and discount > 0:
        return round(price - (price * discount / 100), 2)
    return price


def format_products(cursor):
    results = []
    for p in cursor:
        price = p.get("price", 0)
        discount = p.get("discount", 0)
        final_price = calculate_final_price(price, discount)

        image_url = ""
        if p.get("images") and len(p["images"]) > 0:
            image_url = p["images"][0]
        elif p.get("colorVariants") and len(p["colorVariants"]) > 0:
            variants = p["colorVariants"][0].get("images", [])
            if variants:
                image_url = variants[0]

        results.append({
            "name": p.get("name", ""),
            "brand": p.get("brand", ""),
            "price": price,
            "discount": discount,
            "final_price": final_price,
            "category": p.get("categories", [""])[0] if p.get("categories") else "",
            "colors": p.get("colors", []),
            "sizes": p.get("sizes", []),
            "description": p.get("description", ""),
            "image_url": image_url,
            "slug": p.get("slug", ""),
            "product_url": f"https://www.ifilifestyle.com/shop/{p.get('slug', '')}",
            "is_best_seller": p.get("isBestSeller", False),
            "is_featured": p.get("isFeatured", False)
        })
    return results


def get_products(category=None, max_price=None, min_price=None, limit=6):
    query = {
        "status": "Published",
        "approvalStatus": "approved",
        "isActive": True,
        "isHidden": False,
        "isArchived": False,
        "inStock": True,
        "stockQuantity": {"$gt": 0}
    }

    if category:
        query["categories"] = {"$regex": f"^{category}$", "$options": "i"}

    if max_price is not None or min_price is not None:
        price_filter = {}
        if max_price is not None:
            price_filter["$lte"] = max_price
        if min_price is not None:
            price_filter["$gte"] = min_price
        query["price"] = price_filter

    cursor = products_collection.find(query).sort("popularityScore", -1).limit(limit)
    return format_products(cursor)


def get_products_with_fallback(category=None, max_price=None, min_price=None, limit=6):
    results = get_products(category=category, max_price=max_price, min_price=min_price, limit=limit)
    if results:
        return results, False

    if max_price is None and min_price is None:
        return [], False

    base_price = max_price if max_price else min_price
    widen_steps = [0.3, 0.6, 1.0]

    for step in widen_steps:
        widen_amount = int(base_price * step) if base_price else 500
        new_max = (max_price + widen_amount) if max_price else None
        new_min = (min_price - widen_amount) if min_price else None
        if new_min is not None and new_min < 0:
            new_min = 0

        results = get_products(category=category, max_price=new_max, min_price=new_min, limit=limit)
        if results:
            return results, True

    if category:
        results = get_products(category=category, limit=limit)
        if results:
            return results, True

    return [], False


def get_trending_products(limit=6):
    query = {
        "status": "Published", "approvalStatus": "approved",
        "isActive": True, "isHidden": False, "isArchived": False,
        "inStock": True, "stockQuantity": {"$gt": 0}
    }
    cursor = products_collection.find(query).sort("popularityScore", -1).limit(limit)
    return format_products(cursor)


def get_sale_products(limit=6):
    query = {
        "status": "Published", "approvalStatus": "approved",
        "isActive": True, "isHidden": False, "isArchived": False,
        "inStock": True, "stockQuantity": {"$gt": 0},
        "discount": {"$gt": 0}
    }
    cursor = products_collection.find(query).sort("discount", -1).limit(limit)
    return format_products(cursor)


def get_best_sellers(limit=6):
    query = {
        "status": "Published", "approvalStatus": "approved",
        "isActive": True, "isHidden": False, "isArchived": False,
        "inStock": True, "stockQuantity": {"$gt": 0},
        "isBestSeller": True
    }
    cursor = products_collection.find(query).sort("popularityScore", -1).limit(limit)
    return format_products(cursor)


def get_featured_products(limit=6):
    query = {
        "status": "Published", "approvalStatus": "approved",
        "isActive": True, "isHidden": False, "isArchived": False,
        "inStock": True, "stockQuantity": {"$gt": 0},
        "isFeatured": True
    }
    cursor = products_collection.find(query).sort("popularityScore", -1).limit(limit)
    return format_products(cursor)


def get_similar_products(category, exclude_slug, limit=4):
    query = {
        "status": "Published", "approvalStatus": "approved",
        "isActive": True, "isHidden": False, "isArchived": False,
        "inStock": True, "stockQuantity": {"$gt": 0},
        "categories": {"$regex": f"^{category}$", "$options": "i"},
        "slug": {"$ne": exclude_slug}
    }
    cursor = products_collection.find(query).limit(limit)
    return format_products(cursor)


def test_connection():
    count = products_collection.count_documents({})
    print(f"Connected! Total products in DB: {count}")


if __name__ == "__main__":
    test_connection()