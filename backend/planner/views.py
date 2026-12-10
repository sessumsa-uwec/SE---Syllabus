from datetime import date, timezone

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
import json

from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_http_methods, require_safe
from django.views.decorators.csrf import ensure_csrf_cookie
from icalendar import Calendar, Event

from .models import (
    Assignment,
    CalendarSubscription,
    CanvasIntegration,
    PlannerEvent,
    SyllabusDocument,
    StudyPreferences,
    new_calendar_token,
)
from .syllabus_parser import parse_assignments


def _canvas_get(integration, path):
    from urllib.request import Request, urlopen

    request = Request(
        f"{integration.base_url.rstrip('/')}/api/v1/{path.lstrip('/')}",
        headers={"Authorization": f"Bearer {integration.api_token}"},
    )
    with urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def _assignment_json(assignment):
    from .scheduler import estimated_hours

    return {
        "id": assignment.id,
        "name": assignment.name,
        "assignment_type": assignment.assignment_type,
        "due": assignment.due.isoformat() if assignment.due else "",
        "weight": float(assignment.weight) if assignment.weight is not None else None,
        "hours": float(assignment.hours) if assignment.hours is not None else None,
        "estimated_hours": estimated_hours(assignment),
        "suggested_start": assignment.suggested_start.isoformat() if assignment.suggested_start else "",
        "suggested_start_at": assignment.suggested_start_at.isoformat() if assignment.suggested_start_at else "",
    }


@ensure_csrf_cookie
@login_required
@require_safe
def home(request):
    return render(request, "planner/index.html")


def signup(request):
    if request.user.is_authenticated:
        return redirect("planner:home")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        return redirect("planner:home")
    return render(request, "registration/signup.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def account(request):
    documents = SyllabusDocument.objects.filter(user=request.user).order_by("-uploaded_at")
    canvas = CanvasIntegration.objects.filter(user=request.user).first()
    preferences, _ = StudyPreferences.objects.get_or_create(user=request.user)
    if request.method == "POST":
        for field in ("weekday_start", "weekday_end", "saturday_start", "saturday_end", "sunday_start", "sunday_end"):
            value = request.POST.get(field)
            if value:
                setattr(preferences, field, value)
        preferences.save()
        return redirect("planner:account")
    schedule_values = {
        field: str(getattr(preferences, field))[:5]
        for field in ("weekday_start", "weekday_end", "saturday_start", "saturday_end", "sunday_start", "sunday_end")
    }
    return render(request, "planner/account.html", {"documents": documents, "canvas": canvas, "preferences": preferences, "schedule_values": schedule_values})


@login_required
@require_http_methods(["GET", "POST"])
def canvas_settings(request):
    integration = CanvasIntegration.objects.filter(user=request.user).first()
    if request.method == "POST":
        base_url = request.POST.get("base_url", "").strip().rstrip("/")
        api_token = request.POST.get("api_token", "").strip()
        if base_url and api_token:
            CanvasIntegration.objects.update_or_create(
                user=request.user,
                defaults={"base_url": base_url, "api_token": api_token},
            )
            return redirect("planner:account")
    return render(request, "planner/canvas_settings.html", {"canvas": integration})


@login_required
@require_POST
def canvas_sync(request):
    integration = get_object_or_404(CanvasIntegration, user=request.user)
    try:
        courses = _canvas_get(integration, "courses?enrollment_state=active&per_page=100")
        imported = 0
        for course in courses:
            course_id = course.get("id")
            if not course_id:
                continue
            canvas_assignments = _canvas_get(
                integration, f"courses/{course_id}/assignments?per_page=100"
            )
            for item in canvas_assignments:
                due_at = item.get("due_at")
                due = due_at[:10] if due_at else None
                name = f"{course.get('name', 'Canvas')}: {item.get('name', 'Assignment')}"
                _, created = Assignment.objects.update_or_create(
                    user=request.user,
                    source="canvas",
                    external_id=str(item.get("id")),
                    defaults={"name": name, "due": due},
                )
                imported += int(created)
    except Exception as exc:
        return redirect("planner:account")
    return redirect("planner:account")


@ensure_csrf_cookie
@login_required
@require_safe
def import_page(request):
    return render(request, "planner/import.html")


@ensure_csrf_cookie
@login_required
@require_safe
def edit_page(request):
    return render(request, "planner/edit.html")


@ensure_csrf_cookie
@login_required
@require_safe
def view_page(request):
    return render(request, "planner/view.html")


@login_required
@require_http_methods(["GET", "POST"])
def assignments_api(request):
    if request.method == "GET":
        assignments = Assignment.objects.filter(user=request.user).order_by("due", "id")
        return JsonResponse([_assignment_json(item) for item in assignments], safe=False)

    try:
        data = json.loads(request.body)
        due_text = data.get("due")
        assignment_type = data.get("assignment_type", Assignment.Type.TASK)
        if assignment_type not in Assignment.Type.values:
            raise ValueError("Invalid assignment type.")
        assignment = Assignment.objects.create(
            user=request.user,
            name=str(data.get("name", "")).strip(),
            assignment_type=assignment_type,
            due=date.fromisoformat(due_text) if due_text else None,
            weight=data.get("weight"),
            hours=data.get("hours"),
        )
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse(_assignment_json(assignment), status=201)


@login_required
@require_http_methods(["PUT", "DELETE"])
def assignment_detail_api(request, assignment_id):
    assignment = get_object_or_404(Assignment, id=assignment_id, user=request.user)

    if request.method == "DELETE":
        assignment.delete()
        return JsonResponse({}, status=204)

    try:
        data = json.loads(request.body)
        assignment.name = str(data.get("name", assignment.name)).strip()
        assignment_type = data.get(
            "assignment_type", assignment.assignment_type
        )
        if assignment_type not in Assignment.Type.values:
            raise ValueError("Invalid assignment type.")
        assignment.assignment_type = assignment_type
        due_text = data.get("due")
        assignment.due = date.fromisoformat(due_text) if due_text else None
        assignment.weight = data.get("weight")
        assignment.hours = data.get("hours")
        assignment.save()
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse(_assignment_json(assignment))


@login_required
@require_safe
def events_api(request):
    events = PlannerEvent.objects.filter(user=request.user).order_by("starts_at")
    return JsonResponse([
        {
            "id": event.id,
            "title": event.title,
            "date": event.starts_at.date().isoformat(),
            "start": event.starts_at.strftime("%H:%M"),
            "end": event.ends_at.strftime("%H:%M") if event.ends_at else "",
        }
        for event in events
    ], safe=False)


def _extract_syllabus_text(uploaded_file):
    filename = uploaded_file.name.lower()
    if filename.endswith(".pdf"):
        from pypdf import PdfReader

        return "\n".join(page.extract_text() or "" for page in PdfReader(uploaded_file).pages)
    if filename.endswith(".docx"):
        from docx import Document

        document = Document(uploaded_file)
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        paragraphs.extend(cell.text for table in document.tables for row in table.rows for cell in row.cells)
        return "\n".join(paragraphs)
    if filename.endswith(".txt"):
        return uploaded_file.read().decode("utf-8", errors="replace")
    raise ValueError("Only PDF, DOCX, and TXT files are supported.")


def _read_syllabus_document(document):
    document.file.open("rb")
    try:
        return _extract_syllabus_text(document.file)
    finally:
        document.file.close()


def _replace_document_assignments(document, extracted_text):
    """Replace only assignments previously imported from this document."""
    source = f"syllabus:{document.id}"
    Assignment.objects.filter(user=document.user, source=source).delete()
    assignments = []
    for item in parse_assignments(extracted_text):
        assignment = Assignment.objects.create(
            user=document.user,
            name=item["name"],
            due=item["due"],
            weight=item["weight"],
            hours=item["hours"],
            source=source,
        )
        assignments.append(_assignment_json(assignment))
    return assignments


@login_required
@require_http_methods(["GET", "POST"])
def syllabi_api(request):
    if request.method == "GET":
        documents = SyllabusDocument.objects.filter(user=request.user).order_by("-uploaded_at")
        return JsonResponse([
            {"id": item.id, "name": item.file.name.split("/")[-1], "uploaded_at": item.uploaded_at.isoformat()}
            for item in documents
        ], safe=False)

    uploaded_file = request.FILES.get("file")
    if not uploaded_file:
        return JsonResponse({"error": "Choose a syllabus file first."}, status=400)
    if uploaded_file.size > 10 * 1024 * 1024:
        return JsonResponse({"error": "The syllabus must be smaller than 10 MB."}, status=400)

    try:
        extracted_text = _extract_syllabus_text(uploaded_file)
    except (ImportError, ValueError, OSError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    document = SyllabusDocument.objects.create(
        user=request.user, file=uploaded_file, extracted_text=extracted_text
    )
    assignments = _replace_document_assignments(document, extracted_text)

    return JsonResponse({
        "name": uploaded_file.name,
        "document_id": document.id,
        "preview_url": reverse("planner:document_preview", args=[document.id]),
        "characters_read": len(extracted_text),
        "assignments": assignments,
    }, status=201)


@login_required
@require_safe
def documents_api(request):
    documents = SyllabusDocument.objects.filter(user=request.user).order_by("-uploaded_at")
    return JsonResponse([
        {
            "id": item.id,
            "name": item.file.name.split("/")[-1],
            "uploaded_at": item.uploaded_at.isoformat(),
            "preview_url": reverse("planner:document_preview", args=[item.id]),
            "download_url": reverse("planner:document_download", args=[item.id]),
        }
        for item in documents
    ], safe=False)


@login_required
@require_POST
def reread_document_api(request, document_id):
    document = get_object_or_404(SyllabusDocument, id=document_id, user=request.user)
    try:
        extracted_text = _read_syllabus_document(document)
    except (ImportError, ValueError, OSError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    document.extracted_text = extracted_text
    document.save(update_fields=["extracted_text"])
    assignments = _replace_document_assignments(document, extracted_text)
    return JsonResponse({
        "document_id": document.id,
        "characters_read": len(extracted_text),
        "assignments": assignments,
    })


@login_required
@require_safe
def document_preview(request, document_id):
    document = get_object_or_404(SyllabusDocument, id=document_id, user=request.user)
    return JsonResponse({
        "id": document.id,
        "name": document.file.name.split("/")[-1],
        "text": document.extracted_text,
    })


@login_required
@require_safe
def document_download(request, document_id):
    document = get_object_or_404(SyllabusDocument, id=document_id, user=request.user)
    response = HttpResponse(document.file.open("rb"), content_type="application/octet-stream")
    response["Content-Disposition"] = f'attachment; filename="{document.file.name.split("/")[-1]}"'
    return response


@login_required
@require_safe
def upcoming(request):
    events = PlannerEvent.objects.filter(
        user=request.user, starts_at__gte=now()
    ).order_by("starts_at")
    return render(request, "planner/upcoming.html", {"events": events})


@never_cache
@login_required
@require_safe
def calendar_settings(request):
    subscription, _ = CalendarSubscription.objects.get_or_create(user=request.user)
    feed_path = reverse("planner:calendar_feed", kwargs={"token": subscription.token})
    return render(
        request,
        "planner/calendar_settings.html",
        {"feed_url": request.build_absolute_uri(feed_path)},
    )


@login_required
@require_POST
def reset_calendar_link(request):
    subscription, _ = CalendarSubscription.objects.get_or_create(user=request.user)
    subscription.token = new_calendar_token()
    subscription.save(update_fields=["token"])
    return redirect("planner:calendar_settings")


@never_cache
@require_safe
def calendar_feed(request, token):
    subscription = get_object_or_404(CalendarSubscription, token=token)
    calendar = Calendar()
    calendar.add("prodid", "-//SE Syllabus//Planner//EN")
    calendar.add("version", "2.0")
    calendar.add("x-wr-calname", "Syllabus Planner")

    events = PlannerEvent.objects.filter(user_id=subscription.user_id).order_by("pk")
    for planner_event in events:
        event = Event()
        event.add("uid", f"planner-event-{planner_event.pk}@se-syllabus")
        event.add("summary", planner_event.title)
        event.add("dtstamp", planner_event.updated_at.astimezone(timezone.utc))
        event.add("last-modified", planner_event.updated_at.astimezone(timezone.utc))
        event.add("dtstart", planner_event.starts_at.astimezone(timezone.utc))
        if planner_event.ends_at:
            event.add("dtend", planner_event.ends_at.astimezone(timezone.utc))
        calendar.add_component(event)

    assignments = Assignment.objects.filter(user_id=subscription.user_id, due__isnull=False)
    for assignment in assignments:
        if assignment.suggested_start_at:
            start_event = Event()
            start_event.add("uid", f"assignment-start-{assignment.pk}@se-syllabus")
            start_event.add("summary", f"Start: {assignment.name}")
            start_event.add("dtstamp", now().astimezone(timezone.utc))
            start_event.add("dtstart", assignment.suggested_start_at)
            calendar.add_component(start_event)
        event = Event()
        event.add("uid", f"assignment-{assignment.pk}@se-syllabus")
        event.add("summary", assignment.name)
        event.add("dtstamp", now().astimezone(timezone.utc))
        event.add("dtstart", assignment.due)
        calendar.add_component(event)

    return HttpResponse(calendar.to_ical(), content_type="text/calendar; charset=utf-8")
