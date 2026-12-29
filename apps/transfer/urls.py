from django.urls import path

from .views import TransferClientListView, TransferExportView, TransferImportView, TransferSummaryView

urlpatterns = [
    path("clients/", TransferClientListView.as_view(), name="transfer_clients"),
    path("clients/<uuid:pk>/", TransferSummaryView.as_view(), name="transfer_summary"),
    path("clients/<uuid:pk>/export/", TransferExportView.as_view(), name="transfer_export"),
    path("import/", TransferImportView.as_view(), name="transfer_import"),
]
