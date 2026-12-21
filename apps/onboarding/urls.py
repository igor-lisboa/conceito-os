from django.urls import path

from . import views

urlpatterns = [
    path("", views.OnboardingView.as_view(), name="onboarding"),
    path("start/", views.ChecklistStartView.as_view(), name="onboarding_start"),
    path("checklists/<uuid:pk>/steps/", views.StepAddView.as_view(), name="onboarding_step_add"),
    path("steps/<uuid:pk>/tick/", views.StepTickView.as_view(), name="onboarding_step_tick"),
    path("steps/<uuid:pk>/note/", views.StepNoteView.as_view(), name="onboarding_step_note"),
    path("steps/<uuid:pk>/hide/", views.StepHideView.as_view(), name="onboarding_step_hide"),
    path("steps/<uuid:pk>/delete/", views.StepDeleteView.as_view(), name="onboarding_step_delete"),
]
