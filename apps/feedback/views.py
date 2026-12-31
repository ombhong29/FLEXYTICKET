
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from .models import Feedback
from .forms import FeedbackForm
from apps.movies.models import Movie
from apps.events.models import Event

@login_required
def submit_feedback(request):
    if request.method == "POST":
        form = FeedbackForm(request.POST)

        if form.is_valid():
            feedback = form.save(commit=False)

            # Associate feedback with the logged-in user.
            feedback.user = request.user

            feedback.save()

            messages.success(
                request,
                "Thank you! Your feedback has been submitted."
            )

            return redirect("submit-feedback")

    else:
        form = FeedbackForm()

    return render(
        request,
        "feedback/submit_feedback.html",
        {"form": form}
    )


@login_required
def my_feedback(request):
    feedbacks = Feedback.objects.filter(
        user=request.user
    ).select_related(
        "movie",
        "event"
    ).order_by("-created_at")

    return render(
        request,
        "feedback/my_feedback.html",
        {"feedbacks": feedbacks}
    )



@login_required
def submit_movie_review(request, movie_id):
    movie = get_object_or_404(
        Movie,
        id=movie_id,
        is_active=True
    )

    if request.method == "POST":
        form = FeedbackForm(request.POST)

        # These fields are assigned by the view, not the user.
        form.fields["feedback_type"].required = False
        form.fields["movie"].required = False
        form.fields["event"].required = False

        if form.is_valid():
            feedback = form.save(commit=False)

            feedback.user = request.user
            feedback.feedback_type = Feedback.FeedbackType.MOVIE
            feedback.movie = movie
            feedback.event = None
            feedback.status = Feedback.Status.PENDING

            feedback.save()

            messages.success(
                request,
                "Your movie review has been submitted for approval."
            )

            return redirect(
                "movie-detail",
                movie_id=movie.id
            )

    else:
        form = FeedbackForm()

    return render(
        request,
        "feedback/submit_movie_review.html",
        {
            "form": form,
            "movie": movie,
        }
    )


@login_required
def submit_event_review(request, event_id):
    event = get_object_or_404(
        Event,
        id=event_id,
        is_published=True
    )

    if request.method == "POST":
        form = FeedbackForm(request.POST)

        # Assigned automatically by this view.
        form.fields["feedback_type"].required = False
        form.fields["movie"].required = False
        form.fields["event"].required = False

        if form.is_valid():
            feedback = form.save(commit=False)

            feedback.user = request.user
            feedback.feedback_type = Feedback.FeedbackType.EVENT
            feedback.event = event
            feedback.movie = None
            feedback.status = Feedback.Status.PENDING

            feedback.save()

            messages.success(
                request,
                "Your event review has been submitted for approval."
            )

            return redirect(
                "event-detail",
                event_id=event.id
            )

    else:
        form = FeedbackForm()

    return render(
        request,
        "feedback/submit_event_review.html",
        {
            "form": form,
            "event": event,
        }
    )
