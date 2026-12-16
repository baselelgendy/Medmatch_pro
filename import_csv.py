"""حوّل ملف CSV فيه أدوية كتير لملف JSON داخل data/ (التطبيق بيحمّله لوحده).

الاستخدام:  python import_csv.py medicines.csv
أعمدة الملف: id,name,arabic,aliases,ingredients,form,route,page,uses
مثال صف:    cetal-500,Cetal 500 mg,سيتال ٥٠٠ مجم,سيتال;cetal,paracetamol:500 mg,tablet,oral,12,صداع;حمى
(القيم المتعددة بينها ; والمادة والتركيز بينهم :)
"""
import csv
import json
import sys
from pathlib import Path


def split(text):
    return [part.strip() for part in (text or "").split(";") if part.strip()]


def convert(csv_path, json_path):
    rows = []
    with open(csv_path, encoding="utf-8-sig", newline="") as file:
        for r in csv.DictReader(file):
            ingredients = {}
            for part in split(r["ingredients"]):
                name, strength = part.split(":", 1)
                ingredients[name.strip()] = strength.strip()
            rows.append({
                "id": r["id"].strip(), "name": r["name"].strip(), "arabic": r["arabic"].strip(),
                "aliases": split(r["aliases"]), "ingredients": ingredients,
                "form": r["form"].strip(), "route": r["route"].strip(),
                "page": int(r["page"]) if r.get("page") else None, "uses": split(r.get("uses")),
            })
    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(rows, file, ensure_ascii=False, indent=2)
    print(f"تم حفظ {len(rows)} دواء في {json_path}")


if __name__ == "__main__":
    convert(sys.argv[1], Path(__file__).parent / "data" / "imported.json")
