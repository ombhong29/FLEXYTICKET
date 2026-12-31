from django import forms
from .models import Feedback


class FeedbackForm(forms.ModelForm):

    class Meta:
        model = Feedback
        fields = [
            "feedback_type",
            "movie",
            "event",
            "rating",
            "comment",
        ]

        widgets = {
            "rating": forms.Select(
                choices=[
                    (0, "0 - Not rated"),
                    (1, "1 - Poor"),
                    (2, "2 - Fair"),
                    (3, "3 - Good"),
                    (4, "4 - Very Good"),
                    (5, "5 - Excellent"),
                ],
                attrs={"class": "form-select"},
            ),

            "comment": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "Share your feedback...",
                }
            ),

            "feedback_type": forms.Select(
                attrs={"class": "form-select"}
            ),

            "movie": forms.Select(
                attrs={"class": "form-select"}
            ),

            "event": forms.Select(
                attrs={"class": "form-select"}
            ),
        }


    def clean(self):
        cleaned_data = super().clean()

        feedback_type = cleaned_data.get("feedback_type")
        movie = cleaned_data.get("movie")
        event = cleaned_data.get("event")

        if feedback_type == Feedback.FeedbackType.PLATFORM:
            cleaned_data["movie"] = None
            cleaned_data["event"] = None

        elif feedback_type == Feedback.FeedbackType.MOVIE:
            if not movie:
                self.add_error("movie", "Please select a movie.")

            cleaned_data["event"] = None

        elif feedback_type == Feedback.FeedbackType.EVENT:
            if not event:
                self.add_error("event", "Please select an event.")

            cleaned_data["movie"] = None

        return cleaned_data
