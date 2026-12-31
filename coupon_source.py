import json
import re
import urllib.request

SITE_URL = "https://raellen.github.io/wherewindsmeet-coupon/"

DATA_BLOCK = re.compile(r"const DATA\s*=\s*\[(.*?)\];", re.S)
CODES_ARRAY = re.compile(r"codes:\s*(\[.*?\])", re.S)


def parse_codes(html):
    block = DATA_BLOCK.search(html)
    if not block:
        raise ValueError("找不到網站的兌換碼資料，網站格式可能已變更。")

    codes = []
    for array in CODES_ARRAY.findall(block.group(1)):
        for raw in json.loads(array):
            code = raw.split("｜")[0].strip()
            if code:
                codes.append(code)

    if not codes:
        raise ValueError("網站的兌換碼資料是空的，網站格式可能已變更。")
    return codes


def fetch_codes(timeout=10):
    request = urllib.request.Request(SITE_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        html = response.read().decode("utf-8")
    return parse_codes(html)
