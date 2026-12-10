#!/usr/bin/env python3
"""Refresh the Media Mail prices in index.html from USPS Notice 123."""
import re, sys, urllib.request
from html.parser import HTMLParser

URL = "https://pe.usps.com/Text/DMM300/Notice123.htm"
PAGE = "index.html"


class Rates(HTMLParser):
    def __init__(self):
        super().__init__()
        self.heading = self.cell = None
        self.row, self.inside, self.prices = [], False, {}

    def handle_starttag(self, tag, attrs):
        if re.fullmatch(r"h[1-6]", tag):
            self.heading = ""
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.cell = ""

    def handle_data(self, data):
        if self.heading is not None:
            self.heading += data
        if self.cell is not None:
            self.cell += data

    def handle_endtag(self, tag):
        if re.fullmatch(r"h[1-6]", tag) and self.heading is not None:
            key = re.sub(r"[^a-z]", "", self.heading.lower())
            if key == "mediamailretail":
                self.inside = True
            elif key == "librarymailretail":
                self.inside = False
            self.heading = None
        elif tag in ("td", "th") and self.cell is not None:
            self.row.append(self.cell.strip())
            self.cell = None
        elif tag == "tr" and self.inside and len(self.row) >= 2:
            lb, price = self.row[0], self.row[1].lstrip("$")
            if lb.isdigit() and re.fullmatch(r"\d+\.\d\d", price):
                self.prices[int(lb)] = float(price)


def parse(html):
    p = Rates()
    p.feed(html)
    prices = [p.prices.get(i) for i in range(1, 71)]
    if None in prices or prices != sorted(prices):
        sys.exit(f"Rates look wrong ({len(p.prices)} found); page left unchanged.")
    date = re.search(r"Effective\s+([A-Z][a-z]+\s+\d{1,2},\s+\d{4})", html)
    if not date:
        sys.exit("No effective date found; page left unchanged.")
    return prices, " ".join(date.group(1).split())


def build(prices, date):
    block = """<!--rates-->
<div class="mm">
<label for="lb">Weight in pounds</label>
<input id="lb" type="number" min="0" max="70" step="any" inputmode="decimal">
<output id="price" for="lb" aria-live="polite"></output>
</div>
<script>
(function () {
  var rates = __RATES__;
  var input = document.getElementById("lb"), out = document.getElementById("price");
  function show() {
    var w = parseFloat(input.value);
    if (!(w > 0)) out.textContent = "";
    else if (w > 70) out.textContent = "Over the 70 lb limit";
    else out.textContent = "$" + rates[Math.ceil(w) - 1].toFixed(2);
  }
  input.addEventListener("input", show);
  show();
})();
</script>
<p>USPS retail price effective __DATE__. <a href="__URL__" target="_blank" rel="noopener">Source</a></p>
<!--/rates-->"""
    return (block.replace("__RATES__", str(prices))
            .replace("__DATE__", date).replace("__URL__", URL))


def main():
    request = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(request, timeout=60).read().decode("utf-8", "replace")
    block = build(*parse(html))
    page = open(PAGE, encoding="utf-8").read()
    new, n = re.subn(r"<!--rates-->.*?<!--/rates-->", lambda m: block, page, flags=re.S)
    if n != 1:
        sys.exit("Rate markers not found in " + PAGE)
    open(PAGE, "w", encoding="utf-8").write(new)


if __name__ == "__main__":
    main()
