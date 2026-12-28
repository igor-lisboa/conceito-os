from django.urls import path

from . import views

urlpatterns = [
    path("", views.EntriesView.as_view(), name="finance_entries"),
    path("entries/new/", views.EntryCreateView.as_view(), name="finance_entry_create"),
    path("entries/<uuid:pk>/edit/", views.EntryUpdateView.as_view(), name="finance_entry_edit"),
    path("entries/<uuid:pk>/delete/", views.EntryDeleteView.as_view(), name="finance_entry_delete"),
    path("entries/<uuid:pk>/stop-repeating/", views.StopRepeatingView.as_view(), name="finance_entry_stop"),
    path("entries/<uuid:pk>/status/", views.EntryStatusView.as_view(), name="finance_entry_status"),
    path("annual/", views.AnnualView.as_view(), name="finance_annual"),
    path("cash-flow/", views.CashFlowView.as_view(), name="finance_cash_flow"),
    path("cash-flow/opening-balance/", views.OpeningBalanceView.as_view(), name="finance_opening_balance"),
    path("settings/", views.FinanceSettingsView.as_view(), name="finance_settings"),
    path("categories/", views.CategoryListView.as_view(), name="finance_categories"),
    path("categories/new/", views.CategoryCreateView.as_view(), name="finance_category_create"),
    path("categories/<uuid:pk>/rename/", views.CategoryRenameView.as_view(), name="finance_category_rename"),
    path("categories/<uuid:pk>/archive/", views.CategoryArchiveView.as_view(), name="finance_category_archive"),
]
