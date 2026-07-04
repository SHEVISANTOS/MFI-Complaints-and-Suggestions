from django import forms
from .models import Ticket


class TicketSubmissionForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ["customer_name", "phone_number", "message_text"]
        widgets = {
            "customer_name": forms.TextInput(attrs={
                "class": "form-control", "placeholder": "e.g. Juma Mwakalinga"
            }),
            "phone_number": forms.TextInput(attrs={
                "class": "form-control", "placeholder": "e.g. 0765 000 000"
            }),
            "message_text": forms.Textarea(attrs={
                "class": "form-control", "rows": 5,
                "placeholder": "Andika malalamiko au pendekezo lako hapa... / "
                               "Write your complaint or suggestion here..."
            }),
        }
        labels = {
            "customer_name": "Jina Lako / Your Name",
            "phone_number": "Namba ya Simu / Phone Number",
            "message_text": "Ujumbe / Message",
        }


class StaffReviewForm(forms.ModelForm):
    """Lets staff correct the AI's classification (feeds Objective 5 evaluation)."""

    class Meta:
        model = Ticket
        fields = [
            "status", "assigned_to", "staff_notes",
            "is_category_correct", "corrected_category",
            "is_department_correct", "corrected_department",
            "is_priority_correct", "corrected_priority",
        ]
        widgets = {
            "status": forms.Select(attrs={"class": "form-select"}),
            "assigned_to": forms.Select(attrs={"class": "form-select"}),
            "staff_notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "is_category_correct": forms.Select(
                choices=[(True, "Correct"), (False, "Incorrect")],
                attrs={"class": "form-select"},
            ),
            "is_department_correct": forms.Select(
                choices=[(True, "Correct"), (False, "Incorrect")],
                attrs={"class": "form-select"},
            ),
            "is_priority_correct": forms.Select(
                choices=[(True, "Correct"), (False, "Incorrect")],
                attrs={"class": "form-select"},
            ),
            "corrected_category": forms.Select(attrs={"class": "form-select"}),
            "corrected_department": forms.Select(attrs={"class": "form-select"}),
            "corrected_priority": forms.Select(attrs={"class": "form-select"}),
        }

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.is_ai_reviewed = True
        if commit:
            instance.save()
        return instance
