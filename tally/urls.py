from django.urls import path
from .views import * 

urlpatterns = [
    path("tally/import/", import_tally_invoice),
    path("invoice/<int:invoice_id>/", get_invoice_by_id, name="get_invoice_by_id"),
    # path("invoices/all/", get_all_invoices, name="get_all_invoices"),
    path("tally/import/all/",import_tally_all_sales_invoices, name="import_tally_all_sales_invoices"),
    path("tally/ledgers/customers/", import_tally_customer_ledgers, name="import_tally_customer_ledgers"),
    path('tally/import/sales_and_ledgers/', import_tally_sales_and_ledgers, name='import_tally_sales_and_ledgers'),
    path("tally/sales/create/", create_tally_sales_voucher, name="create_tally_sales_voucher"),
]
