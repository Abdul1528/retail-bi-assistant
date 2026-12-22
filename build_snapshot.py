"""Build the public aggregate snapshot from the processed UCI retail CSV."""
import csv
from collections import defaultdict
from decimal import Decimal
import gzip
import io
import sys


def build(source):
    # Orders can only be added across months and countries if each belongs to one.
    owners = {}
    seen = set()
    totals = defaultdict(lambda: [0, 0, 0])
    with open(source, encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            kind = row["transaction_type"]
            if row["duplicate_flag"] not in ("False", "0") or kind not in ("sale", "cancellation"):
                continue
            month = row["InvoiceDate"][:7]
            country = row["Country"]
            sku = row["StockCode"].upper()
            invoice = row["InvoiceNo"]
            amount = Decimal(row["amount"]) * 10000
            if amount != int(amount):
                raise ValueError("Unexpected precision")
            if kind == "sale" and owners.setdefault(invoice, (month, country)) != (month, country):
                raise ValueError("Invoice spans multiple groups")
            codes = [""]
            if sku and sku not in {"POST","DOT","M","C2","BANK CHARGES","AMAZONFEE","S","B"} and not sku.startswith("GIFT_"):
                codes.append(sku)
            for product in codes:
                bucket = totals[month, country, product]
                if kind == "sale":
                    bucket[0] += int(amount)
                    if (invoice, product) not in seen:
                        seen.add((invoice, product))
                        bucket[2] += 1
                else:
                    bucket[1] -= int(amount)
    if sum(g-c for (_, _, sku), (g,c,_) in totals.items() if not sku) != 97481310740:
        raise ValueError("Snapshot mismatch")
    with gzip.GzipFile("retail.csv.gz", "wb", mtime=0) as stream:

        with io.TextIOWrapper(stream, encoding="utf-8", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(["month","market","product","gross","cancelled","orders"])
            for key, values in sorted(totals.items()):
                writer.writerow([*key, *values])
    print(len(totals), "aggregate groups", len(owners), "orders")


if __name__ == "__main__":
    build(sys.argv[1])

