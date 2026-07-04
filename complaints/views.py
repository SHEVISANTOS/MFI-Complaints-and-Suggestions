from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Q, Avg
from django.shortcuts import render, redirect, get_object_or_404

from .forms import TicketSubmissionForm, StaffReviewForm
from .models import Ticket
from .ai_service import analyze_ticket_with_gemini


# ---------------------------------------------------------------------------
# Public-facing views (Objective 2/3/4: front-end + back-end + integration)
# ---------------------------------------------------------------------------

def submit_ticket(request):
    """Public form where customers submit a complaint or suggestion.

    The Gemini call is made synchronously here (Simple/SQLite prototype
    setup). The ticket is always saved first, so even if the AI call fails
    the customer's message is never lost - the fallback values in
    ai_service.py keep the flow working.
    """
    if request.method == "POST":
        form = TicketSubmissionForm(request.POST)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.status = "PENDING"
            ticket.save()

            ai_result = analyze_ticket_with_gemini(ticket.message_text)
            ticket.category = ai_result["category"]
            ticket.department = ai_result["department"]
            ticket.priority = ai_result["priority"]
            ticket.ai_draft_reply = ai_result["draft_reply"]
            ticket.ai_response_time_ms = ai_result["response_time_ms"]
            ticket.ai_raw_error = ai_result["error"]
            ticket.status = "ANALYZED"
            ticket.save()

            return redirect("ticket_success", ticket_id=ticket.id)
    else:
        form = TicketSubmissionForm()

    return render(request, "complaints/submit_ticket.html", {"form": form})


def ticket_success(request, ticket_id):
    ticket = get_object_or_404(Ticket, id=ticket_id)
    return render(request, "complaints/success.html", {"ticket": ticket})


# ---------------------------------------------------------------------------
# Staff-facing views (login required)
# ---------------------------------------------------------------------------

@login_required
def dashboard(request):
    tickets = Ticket.objects.all()

    status = request.GET.get("status")
    category = request.GET.get("category")
    priority = request.GET.get("priority")
    department = request.GET.get("department")
    search = request.GET.get("q")

    if status:
        tickets = tickets.filter(status=status)
    if category:
        tickets = tickets.filter(category=category)
    if priority:
        tickets = tickets.filter(priority=priority)
    if department:
        tickets = tickets.filter(department=department)
    if search:
        tickets = tickets.filter(
            Q(customer_name__icontains=search)
            | Q(message_text__icontains=search)
            | Q(phone_number__icontains=search)
        )

    summary = Ticket.objects.aggregate(
        total=Count("id"),
        pending=Count("id", filter=Q(status="PENDING")),
        analyzed=Count("id", filter=Q(status="ANALYZED")),
        in_progress=Count("id", filter=Q(status="IN_PROGRESS")),
        resolved=Count("id", filter=Q(status="RESOLVED")),
        high_priority_open=Count(
            "id", filter=Q(priority="HIGH") & ~Q(status="RESOLVED")
        ),
    )

    context = {
        "tickets": tickets,
        "summary": summary,
        "status_choices": Ticket.STATUS_CHOICES,
        "category_choices": Ticket.CATEGORY_CHOICES,
        "priority_choices": Ticket.PRIORITY_CHOICES,
        "department_choices": Ticket.DEPARTMENT_CHOICES,
        "filters": {
            "status": status or "", "category": category or "",
            "priority": priority or "", "department": department or "",
            "q": search or "",
        },
    }
    return render(request, "complaints/dashboard.html", context)


@login_required
def ticket_detail(request, ticket_id):
    ticket = get_object_or_404(Ticket, id=ticket_id)

    if request.method == "POST":
        form = StaffReviewForm(request.POST, instance=ticket)
        if form.is_valid():
            form.save()
            messages.success(request, f"Ticket #{ticket.id} updated.")
            return redirect("ticket_detail", ticket_id=ticket.id)
    else:
        form = StaffReviewForm(instance=ticket)

    return render(request, "complaints/ticket_detail.html", {"ticket": ticket, "form": form})


@login_required
def evaluation(request):
    """Objective 5: To evaluate the system performance.

    Reports AI classification accuracy (based on staff review), average
    Gemini response time, error rate, and category/department distribution.
    """
    tickets = Ticket.objects.all()
    total = tickets.count()
    reviewed = tickets.filter(is_ai_reviewed=True)
    reviewed_count = reviewed.count()

    def accuracy(field):
        qs = reviewed.exclude(**{field: None})
        n = qs.count()
        if n == 0:
            return None
        correct = qs.filter(**{field: True}).count()
        return round((correct / n) * 100, 1)

    category_accuracy = accuracy("is_category_correct")
    department_accuracy = accuracy("is_department_correct")
    priority_accuracy = accuracy("is_priority_correct")

    perf = tickets.exclude(ai_response_time_ms__isnull=True).aggregate(
        avg_ms=Avg("ai_response_time_ms")
    )
    error_count = tickets.exclude(ai_raw_error="").count()
    error_rate = round((error_count / total) * 100, 1) if total else 0

    category_breakdown = tickets.values("category").annotate(count=Count("id"))
    department_breakdown = tickets.values("department").annotate(count=Count("id"))
    priority_breakdown = tickets.values("priority").annotate(count=Count("id"))

    context = {
        "total": total,
        "reviewed_count": reviewed_count,
        "category_accuracy": category_accuracy,
        "department_accuracy": department_accuracy,
        "priority_accuracy": priority_accuracy,
        "avg_response_ms": round(perf["avg_ms"], 0) if perf["avg_ms"] else None,
        "error_count": error_count,
        "error_rate": error_rate,
        "category_breakdown": category_breakdown,
        "department_breakdown": department_breakdown,
        "priority_breakdown": priority_breakdown,
    }
    return render(request, "complaints/evaluation.html", context)
