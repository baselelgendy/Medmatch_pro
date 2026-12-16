"""Flask entry point for the Arabic MedMatch interface."""
import os

from dotenv import load_dotenv
from flask import Flask, abort, render_template, request

from catalog import EDA_LIST, MedicineCatalog
from chat import reply as chat_reply
from workflow import FOCUSES, build_workflow

EXAMPLES = ["سيتال ٥٠٠ مجم", "بانادول أدفانس", "بروفين ٤٠٠ مجم"]

load_dotenv()
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32768  # اتزودت عشان تاريخ الشات
catalog = MedicineCatalog()
workflow = build_workflow(catalog)


@app.get("/")
def home():
    query = request.args.get("q", "").strip()[:100]
    product_id = request.args.get("p", "")
    candidates = catalog.find(query)
    result = None

    if product_id:
        if product_id not in catalog.products:
            abort(404)
        result = workflow.invoke({"product_id": product_id})
    elif len(candidates) == 1:
        result = workflow.invoke({"product_id": candidates[0].id})

    return render_search(query, result=result, candidates=candidates)


@app.post("/explain")
def explain():
    product_id = request.form.get("p", "")
    focus = request.form.get("focus", "")
    query = request.form.get("q", "").strip()[:100]
    if product_id not in catalog.products:
        abort(404)
    if focus not in FOCUSES:
        abort(400)
    result = workflow.invoke({"product_id": product_id, "focus": focus})
    return render_search(query, result=result, candidates=catalog.find(query), focus=focus)


def render_search(query, result=None, candidates=None, focus="match"):
    return render_template(
        "index.html",
        query=query,
        result=result,
        candidates=candidates or [],
        focus=focus,
        focuses=FOCUSES,
        examples=EXAMPLES,
        source=EDA_LIST,
        count=len(catalog.products),
    )


@app.get("/catalog")
def directory():
    return render_template("catalog.html", products=catalog.products.values(), source=EDA_LIST)


@app.get("/chat")
def chat_page():
    return render_template("chat.html")


@app.post("/chat")
def chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()[:500]
    if not message:
        abort(400)
    return {"reply": chat_reply(catalog, clean_history(data.get("history")), message)}


def clean_history(raw):
    """نقبل آخر 10 رسايل بس وبالشكل الصحيح."""
    history = []
    for item in (raw if isinstance(raw, list) else [])[-10:]:
        if isinstance(item, list) and len(item) == 2 and item[0] in ("human", "ai") and isinstance(item[1], str):
            history.append((item[0], item[1][:1000]))
    return history


if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")))
