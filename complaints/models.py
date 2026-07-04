from django.db import models
from django.contrib.auth.models import User


class Ticket(models.Model):
    CATEGORY_CHOICES = [
        ("COMPLAINT", "Complaint"),
        ("SUGGESTION", "Suggestion"),
    ]
    DEPARTMENT_CHOICES = [
        ("LOANS", "Loans"),
        ("SAVINGS", "Savings"),
        ("MOBILE_BANKING", "Mobile Banking"),
        ("GENERAL", "General"),
    ]
    PRIORITY_CHOICES = [
        ("HIGH", "High"),
        ("MEDIUM", "Medium"),
        ("LOW", "Low"),
    ]
    STATUS_CHOICES = [
        ("PENDING", "Pending AI Analysis"),
        ("ANALYZED", "Analyzed by AI"),
        ("IN_PROGRESS", "In Progress"),
        ("RESOLVED", "Resolved"),
    ]

    # --- Submitted by customer ---
    customer_name = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=20)
    message_text = models.TextField(help_text="Original complaint/suggestion text (English or Swahili)")

    # --- AI generated fields ---
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, blank=True)
    department = models.CharField(max_length=20, choices=DEPARTMENT_CHOICES, blank=True)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, blank=True)
    ai_draft_reply = models.TextField(blank=True)
    ai_response_time_ms = models.IntegerField(null=True, blank=True, help_text="Time Gemini took to respond")
    ai_raw_error = models.TextField(blank=True, help_text="Stores error info if Gemini call failed")

    # --- Staff workflow ---
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")
    assigned_to = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="tickets")
    staff_notes = models.TextField(blank=True)

    # --- Evaluation objective (5): let staff confirm/correct AI output for accuracy tracking ---
    is_ai_reviewed = models.BooleanField(default=False)
    is_category_correct = models.BooleanField(null=True, blank=True)
    is_department_correct = models.BooleanField(null=True, blank=True)
    is_priority_correct = models.BooleanField(null=True, blank=True)
    corrected_category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, blank=True)
    corrected_department = models.CharField(max_length=20, choices=DEPARTMENT_CHOICES, blank=True)
    corrected_priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Ticket #{self.pk} - {self.customer_name} ({self.category or 'unclassified'})"

    @property
    def final_category(self):
        return self.corrected_category or self.category

    @property
    def final_department(self):
        return self.corrected_department or self.department

    @property
    def final_priority(self):
        return self.corrected_priority or self.priority
