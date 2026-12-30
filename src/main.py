import asyncio
import httpx
from apify import Actor

API_29CM = "https://api.musinsa.com/api2/dp/v1/search/cross-platform/29cm"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Referer": "https://www.musinsa.com/",
}


def extract_items(payload: dict) -> list[dict]:
    data = payload.get("data")
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("items", "list", "goods", "products", "contents"):
            val = data.get(key)
            if isinstance(val, list):
                return val
    return []


def normalize_item(item: dict, usd_rate: float) -> dict:
    final_krw = item.get("finalPrice") or item.get("price") or item.get("salePrice") or 0
    sale_rate = item.get("saleRate") or item.get("discountRate") or 0
    normal_krw = item.get("normalPrice") or item.get("consumerPrice") or final_krw
    name = (
        item.get("title")
        or item.get("goodsName")
        or item.get("itemName")
        or item.get("name")
    )
    goods_no = item.get("itemNo") or item.get("goodsNo") or item.get("id")
    return {
        "id": goods_no,
        "name": name,
        "brand": item.get("brandName") or item.get("brand"),
        "priceKrw": final_krw,
        "normalPriceKrw": normal_krw,
        "priceUsdApprox": round(final_krw / usd_rate, 2) if usd_rate > 0 and final_krw else None,
        "discountRatePct": sale_rate,
        "isPlusDelivery": item.get("isPlusDelivery"),
        "imageUrl": item.get("imageUrl") or item.get("thumbnail"),
        "productUrl": item.get("linkUrl") or item.get("goodsLinkUrl") or item.get("url"),
        "brandUrl": item.get("brandLinkUrl"),
    }


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}
        keyword = str(actor_input.get("keyword", "hoodie")).strip()
        max_items = max(1, min(int(actor_input.get("maxItems", 20)), 50))
        sort_code = str(actor_input.get("sort", "POPULAR")).strip()
        usd_rate = float(actor_input.get("usdRate", 1400))

        params = {
            "gf": "A",
            "keyword": keyword,
            "sortCode": sort_code,
            "size": max_items,
        }

        async with httpx.AsyncClient(follow_redirects=True) as client:
            resp = await client.get(API_29CM, params=params, headers=HEADERS, timeout=20.0)
            resp.raise_for_status()
            payload = resp.json()

        raw_items = extract_items(payload)
        total = payload.get("data", {}).get("totalCount") if isinstance(payload.get("data"), dict) else None
        Actor.log.info(f"29CM endpoint returned {len(raw_items)} items (totalCount={total}) for keyword='{keyword}'")

        if not raw_items:
            Actor.log.warning(f"0 items returned. Payload keys={list(payload.keys())}")
            return

        results = [normalize_item(item, usd_rate) for item in raw_items[:max_items]]
        await Actor.push_data(results)
        Actor.log.info(f"Done. Pushed {len(results)} 29CM products.")


if __name__ == "__main__":
    asyncio.run(main())
