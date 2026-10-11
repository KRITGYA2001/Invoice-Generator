from __future__ import annotations

from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.dateparse import parse_date
from django.utils.decorators import method_decorator
from django.views import View

from core.views import OnboardingCheckMixin
from customers.models import Customer
from invoices.models import Quotation
from invoices.pdf_service import InvoicePDFService
from invoices.services import QuotationService
from invoices.views_ui import (
    ALLOWED_ORDERING,
    _apply_form_to_document,
    _document_lines_json,
    _invoice_form_context,
    _invoice_from_post,
    _invoice_from_post_for_template,
    _lines_to_json,
    _parse_lines_from_post,
)


def _quotation_form_context(company, **kwargs) -> dict:
    return _invoice_form_context(company, is_quotation=True, **kwargs)


@method_decorator(login_required, name="dispatch")
class QuotationListView(OnboardingCheckMixin, View):
    template_name = "quotations_ui/quotation_list.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        company = request.user.company_profile
        queryset = Quotation.objects.filter(company=company).select_related("customer")

        search = (request.GET.get("search") or "").strip()
        date_from_raw = (request.GET.get("date_from") or "").strip()
        date_to_raw = (request.GET.get("date_to") or "").strip()
        financial_year = (request.GET.get("financial_year") or "").strip()
        ordering = (request.GET.get("ordering") or "-invoice_date").strip()

        if search:
            queryset = queryset.filter(
                Q(invoice_number__icontains=search)
                | Q(customer_name__icontains=search)
                | Q(customer__name__icontains=search)
                | Q(customer__display_name__icontains=search)
            )

        date_from = parse_date(date_from_raw) if date_from_raw else None
        date_to = parse_date(date_to_raw) if date_to_raw else None
        if date_from:
            queryset = queryset.filter(invoice_date__gte=date_from)
        if date_to:
            queryset = queryset.filter(invoice_date__lte=date_to)
        if financial_year:
            queryset = queryset.filter(financial_year=financial_year)

        if ordering not in ALLOWED_ORDERING:
            ordering = "-invoice_date"
        queryset = queryset.order_by(ordering, "-created_at")

        paginator = Paginator(queryset, 20)
        page_obj = paginator.get_page(request.GET.get("page") or 1)

        summary_qs = Quotation.objects.filter(company=company)
        if financial_year:
            summary_qs = summary_qs.filter(financial_year=financial_year)
        summary = {
            "total": summary_qs.count(),
            "total_value": summary_qs.aggregate(v=Sum("grand_total")).get("v") or Decimal("0"),
        }

        financial_years = (
            Quotation.objects.filter(company=company)
            .exclude(financial_year="")
            .values_list("financial_year", flat=True)
            .distinct()
            .order_by("-financial_year")
        )

        context = {
            "quotations": page_obj.object_list,
            "page_obj": page_obj,
            "financial_years": financial_years,
            "summary": summary,
            "current_filters": {
                "search": search,
                "date_from": date_from_raw,
                "date_to": date_to_raw,
                "financial_year": financial_year,
                "ordering": ordering,
            },
            "page_title": "Quotations",
        }
        if request.headers.get("HX-Request"):
            return render(request, "quotations_ui/_quotation_table.html", context)
        return render(request, self.template_name, context)


@method_decorator(login_required, name="dispatch")
class QuotationCreateView(OnboardingCheckMixin, View):
    template_name = "invoices_ui/invoice_form.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        company = request.user.company_profile
        return render(request, self.template_name, _quotation_form_context(company))

    def post(self, request: HttpRequest) -> HttpResponse:
        company = request.user.company_profile
        lines = _parse_lines_from_post(request)

        if not lines:
            context = _quotation_form_context(
                company,
                invoice=_invoice_from_post_for_template(request.POST),
                error_message="At least one line item is required.",
            )
            return render(request, self.template_name, context, status=400)

        customer = None
        customer_id = (request.POST.get("customer_id") or "").strip()
        if customer_id:
            customer = get_object_or_404(Customer, company=company, pk=customer_id)

        try:
            quotation = QuotationService.create_quotation(
                company=company,
                customer=customer,
                quotation_data=_invoice_from_post(request.POST),
                line_items_data=lines,
                user=request.user,
            )
            messages.success(request, f"Quotation {quotation.invoice_number} created")
            return redirect("quotations_ui:quotation-detail", pk=quotation.pk)
        except Exception as exc:
            context = _quotation_form_context(
                company,
                invoice=_invoice_from_post_for_template(request.POST),
                existing_lines_json=_lines_to_json(lines),
                error_message=str(exc),
            )
            return render(request, self.template_name, context, status=400)


@method_decorator(login_required, name="dispatch")
class QuotationDetailView(OnboardingCheckMixin, View):
    template_name = "quotations_ui/quotation_detail.html"

    def get(self, request: HttpRequest, pk) -> HttpResponse:
        company = request.user.company_profile
        quotation = get_object_or_404(Quotation.objects.filter(company=company).prefetch_related("line_items"), pk=pk)
        context = {
            "quotation": quotation,
            "gst_breakdown": InvoicePDFService.get_gst_breakdown(quotation),
            "page_title": quotation.invoice_number,
        }
        return render(request, self.template_name, context)


@method_decorator(login_required, name="dispatch")
class QuotationUpdateView(OnboardingCheckMixin, View):
    template_name = "invoices_ui/invoice_form.html"

    def get(self, request: HttpRequest, pk) -> HttpResponse:
        company = request.user.company_profile
        quotation = get_object_or_404(Quotation.objects.filter(company=company).prefetch_related("line_items"), pk=pk)
        context = _quotation_form_context(
            company,
            invoice=quotation,
            is_edit=True,
            existing_lines_json=_document_lines_json(quotation),
        )
        return render(request, self.template_name, context)

    def post(self, request: HttpRequest, pk) -> HttpResponse:
        company = request.user.company_profile
        quotation = get_object_or_404(Quotation.objects.filter(company=company).prefetch_related("line_items"), pk=pk)

        lines = _parse_lines_from_post(request)
        if not lines:
            context = _quotation_form_context(
                company,
                invoice=_invoice_from_post_for_template(request.POST),
                is_edit=True,
                error_message="At least one line item is required.",
            )
            return render(request, self.template_name, context, status=400)

        customer = None
        customer_id = (request.POST.get("customer_id") or "").strip()
        if customer_id:
            customer = get_object_or_404(Customer, company=company, pk=customer_id)

        try:
            with transaction.atomic():
                _apply_form_to_document(
                    quotation, company, customer, _invoice_from_post(request.POST), lines, request.user
                )
            messages.success(request, "Quotation updated successfully")
            return redirect("quotations_ui:quotation-detail", pk=quotation.pk)
        except Exception as exc:
            context = _quotation_form_context(
                company,
                invoice=_invoice_from_post_for_template(request.POST),
                is_edit=True,
                existing_lines_json=_lines_to_json(lines),
                error_message=str(exc),
            )
            return render(request, self.template_name, context, status=400)


@method_decorator(login_required, name="dispatch")
class QuotationDeleteView(View):
    def post(self, request: HttpRequest, pk) -> HttpResponse:
        company = request.user.company_profile
        quotation = get_object_or_404(Quotation.objects.filter(company=company), pk=pk)
        number = quotation.invoice_number
        quotation.delete()
        messages.success(request, f"Quotation {number} deleted")
        response = HttpResponse("")
        response["HX-Redirect"] = reverse("quotations_ui:quotation-list")
        return response


@method_decorator(login_required, name="dispatch")
class QuotationPDFView(OnboardingCheckMixin, View):
    """
    Generates the quotation PDF (same layout as the invoice PDF).
    GET /quotations/<uuid:pk>/pdf/
    Query params:
      download=true|false (default true; false = view in browser)
    """

    def get(self, request: HttpRequest, pk) -> HttpResponse:
        company = request.user.company_profile
        quotation = get_object_or_404(Quotation.objects.filter(company=company), pk=pk)

        try:
            pdf_bytes = InvoicePDFService.generate_pdf(quotation)
        except Exception as exc:
            messages.error(request, f"PDF generation failed: {str(exc)}")
            return redirect("quotations_ui:quotation-detail", pk=pk)

        filename = InvoicePDFService.get_pdf_filename(quotation)
        disposition = "inline" if request.GET.get("download", "true").lower() == "false" else "attachment"

        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'{disposition}; filename="{filename}"'
        response["Content-Length"] = len(pdf_bytes)
        return response
