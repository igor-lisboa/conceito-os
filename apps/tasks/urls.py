from django.urls import path

from . import views

urlpatterns = [
    path("", views.TaskListView.as_view(), name="task_list"),
    path("new/", views.TaskCreateView.as_view(), name="task_create"),
    path("<uuid:pk>/edit/", views.TaskUpdateView.as_view(), name="task_edit"),
    path("<uuid:pk>/complete/", views.TaskToggleView.as_view(), name="task_toggle"),
    path("<uuid:pk>/delete/", views.TaskDeleteView.as_view(), name="task_delete"),
    path("deleted/", views.DeletedTaskListView.as_view(), name="task_deleted"),
    path("deleted/<uuid:pk>/restore/", views.TaskRestoreView.as_view(), name="task_restore"),
]
