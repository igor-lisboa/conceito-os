from django.urls import path

from . import control_views, views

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
    path("invoices/", control_views.InvoiceListView.as_view(), name="finance_invoices"),
    path("invoices/new/", control_views.InvoiceCreateView.as_view(), name="finance_invoice_create"),
    path("invoices/<uuid:pk>/cancel/", control_views.InvoiceCancelView.as_view(), name="finance_invoice_cancel"),
    path("margin/", control_views.MarginView.as_view(), name="finance_margin"),
    path("margin/<uuid:pk>/", control_views.ClientMarginView.as_view(), name="finance_client_margin"),
    path("rates/", control_views.RatesView.as_view(), name="finance_rates"),
    path("settings/", views.FinanceSettingsView.as_view(), name="finance_settings"),
    path("categories/", views.CategoryListView.as_view(), name="finance_categories"),
    path("categories/new/", views.CategoryCreateView.as_view(), name="finance_category_create"),
    path("categories/<uuid:pk>/rename/", views.CategoryRenameView.as_view(), name="finance_category_rename"),
    path("categories/<uuid:pk>/archive/", views.CategoryArchiveView.as_view(), name="finance_category_archive"),
]
