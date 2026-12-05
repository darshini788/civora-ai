from django.shortcuts import render
from .rag import answer_citizen_question


def _get_source_obj(source_id):
    if not source_id:
        return None
    try:
        from government_sources.models import GovernmentSource
        if str(source_id).strip().isdigit():
            return GovernmentSource.objects.filter(pk=int(str(source_id).strip())).first()
    except Exception:
        return None
    return None


def _get_assistant_quick_questions(source_id=None):
    qs = []
    src = _get_source_obj(source_id)
    if src:
        qs.append(f"Give complete details and eligibility for {src.name}")
    else:
        qs.append("What are the eligibility criteria and income limit?")

    qs.extend([
        "What documents are required to apply?",
        "How to apply and what is the last date / deadline?",
        "Is there any application fee?",
    ])
    return qs[:4]


def assistant_view(request):
    result = None
    source_id = (request.GET.get("source_id") or request.POST.get("source_id") or "").strip() or None
    source_obj = _get_source_obj(source_id)
    asked_question = (request.GET.get("q") or request.POST.get("question") or "").strip()

    if request.method == "POST":
        selected_lang = request.POST.get("reply_lang") or request.session.get("ui_lang", "en")
    else:
        selected_lang = request.GET.get("lang") or request.session.get("ui_lang", "en")

    if selected_lang not in ("en", "kn", "hi"):
        selected_lang = "en"
    request.session["ui_lang"] = selected_lang

    if request.method == "POST" and asked_question:
        result = answer_citizen_question(asked_question, lang=selected_lang, source_id=source_id)
        if isinstance(result, dict):
            result["answer"] = (result.get("answer") or "").replace("**", "")

    return render(
        request,
        "citizen/assistant.html",
        {
            "result": result,
            "asked_question": asked_question,
            "selected_lang": selected_lang,
            "quick_questions": _get_assistant_quick_questions(source_id),
            "source_id": source_id,
            "selected_source": source_obj,
        },
    )
