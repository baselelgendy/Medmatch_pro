"""شات الأعراض من الطرفية."""
from dotenv import load_dotenv

from catalog import MedicineCatalog
from chat import reply

load_dotenv()
catalog = MedicineCatalog()
history = []
print("اكتب مشكلتك (اكتب exit للخروج).")
while True:
    message = input("أنت: ").strip()
    if message.lower() in ("exit", "خروج", ""):
        break
    answer = reply(catalog, history, message)
    print("المساعد:", answer, "\n")
    history += [("human", message), ("ai", answer)]
    history = history[-10:]
