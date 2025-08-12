from django.contrib import admin
from .models import (
    Invoice,
    InvoiceEntry,
    InvoiceAdditionalCharges,
    InvoiceAdvancePayments,
    InvoiceAttachments,
    Contacts,
    Organization,
    Transaction,
    Estimate,
    ProformaInvoice,
    DeliveryChallan,
    RecurringInvoice,
    Item
)

admin.site.register(Invoice)
admin.site.register(InvoiceEntry)
admin.site.register(InvoiceAdditionalCharges)
admin.site.register(InvoiceAdvancePayments)
admin.site.register(InvoiceAttachments)

# Register dummy models for testing too
admin.site.register(Contacts)
admin.site.register(Organization)
admin.site.register(Transaction)
admin.site.register(Estimate)
admin.site.register(ProformaInvoice)
admin.site.register(DeliveryChallan)
admin.site.register(RecurringInvoice)
admin.site.register(Item)
