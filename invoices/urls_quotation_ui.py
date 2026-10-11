from django.urls import path

from invoices.views_quotation_ui import (
	QuotationCreateView,
	QuotationDeleteView,
	QuotationDetailView,
	QuotationListView,
	QuotationPDFView,
	QuotationUpdateView,
)

app_name = "quotations_ui"
urlpatterns = [
	path("", QuotationListView.as_view(), name="quotation-list"),
	path("create/", QuotationCreateView.as_view(), name="quotation-create"),
	path("<uuid:pk>/", QuotationDetailView.as_view(), name="quotation-detail"),
	path("<uuid:pk>/edit/", QuotationUpdateView.as_view(), name="quotation-edit"),
	path("<uuid:pk>/delete/", QuotationDeleteView.as_view(), name="quotation-delete"),
	path("<uuid:pk>/pdf/", QuotationPDFView.as_view(), name="quotation-pdf"),
]
