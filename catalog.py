"""Read verified label fields and compare products with plain Python."""
import json
import re
import unicodedata
from pathlib import Path

from langchain_core.documents import Document

DATA_DIR = Path(__file__).parent / "data"
CATALOG_PATH = DATA_DIR / "medicines.json"
EDA_LIST = "https://edaegypt.gov.eg/media/pdzgaksr/otc-list-11-3-2026.pdf"
INGREDIENTS = {
    "paracetamol": ("باراسيتامول", "أسيتامينوفين", "acetaminophen"),
    "ibuprofen": ("إيبوبروفين", "ايبوبروفن"),
    "caffeine": ("كافيين", "الكافيين"),
}
# عامة وتعليمية: الأعراض اللي بيُستخدم فيها كل مادة (لو الدواء مفيهوش حقل "uses")
USES = {
    "paracetamol": ["صداع", "حمى", "سخونية", "برد", "الم", "اعراض"],
    "ibuprofen": ["الم", "التهاب", "حمى", "سخونية", "صداع", "برد"],
    "caffeine": ["صداع"],
}
FORMS = {
    "tablet": "أقراص",
    "film-coated tablet": "أقراص مغلفة بفيلم",
    "sugar-coated tablet": "أقراص مغلفة بالسكر",
    "suspension": "معلّق",
    "suppository": "لبوس",
    "soft capsule": "كبسولات جيلاتينية رخوة",
}
ROUTES = {"oral": "عن طريق الفم", "rectal": "عن طريق المستقيم"}
DIGITS_AND_LETTERS = str.maketrans(
    "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹أإآٱى", "01234567890123456789ااااي"
)


def normalize(text):
    """Make Arabic and Latin catalog names easier to look up."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = text.translate(DIGITS_AND_LETTERS).replace("ـ", "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"(?<=\d)(?=[a-z\u0621-\u064a])", " ", text)
    text = re.sub(r"(?<=[a-z\u0621-\u064a])(?=\d)", " ", text)
    text = re.sub(r"\bمجم\b", "mg", text)
    text = re.sub(r"\bمل\b", "ml", text)
    return " ".join(re.findall(r"[^\W_]+", text))


class Medicine:
    def __init__(self, row):
        self.id = row["id"]
        self.name = row["name"]
        self.arabic = row["arabic"]
        self.aliases = {normalize(name) for name in [self.name, self.arabic, *row["aliases"]]}
        self.ingredients = row["ingredients"]
        self.form = row["form"]
        self.route = row["route"]
        self.page = row.get("page")  # اختياري
        self.note = row.get("note")
        self.leaflet = row.get("leaflet")
        # لو الحقل "uses" مش موجود نشتقه من المواد الفعّالة
        self.uses = row.get("uses") or [u for name in self.ingredients for u in USES.get(name, [])]

    @property
    def composition(self):
        # .get عشان أي مادة جديدة في البيانات متعملش KeyError
        return [(INGREDIENTS.get(name, (name,))[0], strength) for name, strength in self.ingredients.items()]

    @property
    def form_label(self):
        return FORMS.get(self.form, self.form)

    @property
    def route_label(self):
        return ROUTES.get(self.route, self.route)

    @property
    def source(self):
        return f"{EDA_LIST}#page={self.page}" if self.page else EDA_LIST

    @property
    def ingredient_text(self):
        return "، ".join(name for name, _ in self.composition)

    def describe(self):
        """سطر واحد بيتبعت للموديل كسياق."""
        strengths = "، ".join(f"{name} {value}" for name, value in self.composition)
        return (f"- {self.name} ({self.arabic}): {strengths}. {self.form_label}، {self.route_label}. "
                f"بيُستخدم في: {'، '.join(self.uses)}")

    def differences(self, other):
        differences = []
        if self.ingredients.keys() != other.ingredients.keys():
            differences.append("المواد الفعّالة")
        elif self.ingredients != other.ingredients:
            differences.append("التركيز")
        if self.form != other.form:
            differences.append("الشكل الدوائي")
        if self.route != other.route:
            differences.append("طريقة الاستخدام")
        return differences

    def to_document(self):
        strength = ", ".join(f"{name} {value}" for name, value in self.ingredients.items())
        return Document(
            page_content=f"{self.name}. Active ingredients and strengths: {strength}. "
                         f"Dosage form: {self.form}. Route: {self.route}.",
            metadata={"id": self.id, "source": self.source, "page": self.page},
        )

    def __str__(self):
        return self.name


class MedicineCatalog:
    """بيقرأ كل ملفات data/*.json. لو ضفت ملف أو عدّلت ملف الداتا بتتحمّل تلقائيًا."""

    def __init__(self, path=DATA_DIR):
        self.path = Path(path)
        self._products = {}
        self._stamp = None
        self.refresh()

    def _files(self):
        return [self.path] if self.path.is_file() else sorted(self.path.glob("*.json"))

    def refresh(self):
        files = self._files()
        stamp = [(file.name, file.stat().st_mtime) for file in files]
        if stamp == self._stamp:  # مفيش تغيير في الملفات
            return
        rows = []
        for file in files:
            with file.open(encoding="utf-8") as f:
                rows += json.load(f)
        products = {row["id"]: Medicine(row) for row in rows}
        if len(products) != len(rows):
            raise ValueError("Duplicate catalog product ID")
        self._products, self._stamp = products, stamp

    @property
    def products(self):
        self.refresh()
        return self._products

    def find(self, user_input):
        query = normalize(user_input)
        if not query:
            return []
        substance = next(
            (name for name, aliases in INGREDIENTS.items()
             if query in {normalize(alias) for alias in (name, *aliases)}),
            None,
        )
        if substance:
            return [product for product in self.products.values() if substance in product.ingredients]
        return [
            product for product in self.products.values()
            if any(alias == query or alias.startswith(query + " ") for alias in product.aliases)
        ]

    def by_symptoms(self, text, limit=5):
        """رتّب الأدوية حسب عدد الأعراض المذكورة في النص."""
        text = normalize(text)
        scored = []
        for product in self.products.values():
            score = sum(1 for word in product.uses if normalize(word) in text)
            if score:
                scored.append((score, product))
        scored.sort(key=lambda item: -item[0])
        return [product for _, product in scored[:limit]]

    def retrieve(self, product_id):
        reference = self.products[product_id]
        matches = []
        excluded = []
        for product in self.products.values():
            if product.id == product_id or not reference.ingredients.keys() & product.ingredients.keys():
                continue
            differences = reference.differences(product)
            if differences:
                excluded.append((product, differences))
            else:
                matches.append(product)
        excluded.sort(key=lambda item: len(item[1]))
        return {
            "reference": reference,
            "matches": matches,
            "excluded": excluded,
            "documents": [product.to_document() for product in [reference, *matches]],
        }
