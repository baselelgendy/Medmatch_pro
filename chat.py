"""شات الأعراض: LangChain + OpenAI. بيسأل عن الأعراض، يشرح دواء، ويقول اسأل دكتور."""
import os

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI

from catalog import normalize

DISCLAIMER = "⚠️ المعلومات دي تعليمية بس، مش تشخيص ولا وصفة. اسأل دكتور أو صيدلي قبل ما تاخد أي دواء."
EMERGENCY_WORDS = ("ضيق تنفس", "ألم في الصدر", "إغماء", "تشنج", "نزيف")
EMERGENCY_TEXT = "الأعراض دي ممكن تكون خطيرة. روح أقرب طوارئ أو اتصل بالإسعاف (123) فورًا. " + DISCLAIMER

PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "أنت مساعد تعليمي بيتكلم مصري بسيط عن الأدوية بدون وصفة.\n"
     "القواعد:\n"
     "1) لو المستخدم قال عنده مرض أو عرض (زي برد) ولسه ماقالش تفاصيل، اسأله عن أعراضه "
     "(سؤال أو اتنين بس: إيه الأعراض؟ بقالك قد إيه؟ فيه سخونية؟).\n"
     "2) بعد ما تعرف الأعراض، اشرح دواء أو اتنين من القائمة اللي تحت بس: "
     "المادة الفعّالة، التركيز، الشكل، وبيُستخدم في إيه.\n"
     "3) ماتشخصش، ومتقولش جرعات، ومتألفش أدوية مش في القائمة.\n"
     "4) لو مفيش دواء مناسب في القائمة قول كده بصراحة.\n"
     "5) اختم ردك بنصيحة إنه يسأل دكتور أو صيدلي.\n"
     "6) خلي الرد قصير.\n\n"
     "الأدوية المتاحة:\n{medicines}"),
    MessagesPlaceholder("history"),   # الرسايل القديمة
    ("human", "{question}"),
])


def make_chain():
    """prompt | model | parser  (نفس LCEL اللي في السكشن)."""
    model = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0.3, max_tokens=400, timeout=30, max_retries=1,
    )  # بيقرا OPENAI_API_KEY من البيئة
    return PROMPT | model | StrOutputParser()


def reply(catalog, history, message, chain=None):
    """history = قائمة (role, text) و role هو "human" أو "ai"."""
    clean = normalize(message)
    if any(normalize(word) in clean for word in EMERGENCY_WORDS):
        return EMERGENCY_TEXT
    if chain is None and not os.getenv("OPENAI_API_KEY", "").strip():
        return "مفتاح OPENAI_API_KEY مش موجود في ملف .env. " + DISCLAIMER

    # RAG بسيط: نختار الأدوية المناسبة للأعراض اللي اتقالت في المحادثة كلها
    said = " ".join([text for role, text in history if role == "human"] + [message])
    medicines = "\n".join(m.describe() for m in catalog.by_symptoms(said)) or "لسه مفيش أعراض واضحة."

    try:
        chain = chain or make_chain()
        answer = chain.invoke({"history": history, "question": message, "medicines": medicines})
    except Exception:
        return "حصلت مشكلة في الاتصال بالموديل، جرّب تاني بعد شوية. " + DISCLAIMER
    return f"{answer}\n\n{DISCLAIMER}"   # التنبيه بيتضاف من بايثون عشان يظهر دايمًا
