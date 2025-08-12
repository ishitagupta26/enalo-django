from django.db import models

# Dummy model definitions for standalone testing
class Contacts(models.Model):
    name = models.CharField(max_length=100)

class Transaction(models.Model):
    reference = models.CharField(max_length=100)

class RecurringInvoice(models.Model):
    name = models.CharField(max_length=100)

class DeliveryChallan(models.Model):
    note = models.TextField()

class Estimate(models.Model):
    summary = models.TextField()

class ProformaInvoice(models.Model):
    details = models.TextField()

class Item(models.Model):
    title = models.CharField(max_length=100)

from django.core.validators import MinValueValidator, FileExtensionValidator

# Dummy related models (for testing only)
class Organization(models.Model):
    name = models.CharField(max_length=100)



class Contacts(models.Model):
    name = models.CharField(max_length=100)

class Transaction(models.Model):
    reference = models.CharField(max_length=100)






# Choice Constants
RECEIVE_TYPE_CHOICES = (
    ('cash','CASH'),
    ('upi','UPI'),
    ('card','CARD'),
    ('bank_transfer','BANK TRANSFER'),
    ('cheque','CHEQUE'),
    ('emi','EMI'),
    ('credit_card','CREDIT CARD'),
    ('debit_card','DEBIT CARD'),
    ('net_banking','NET BANKING'),
    ('bnpl','PAY LATER'),
    ('wallet','WALLET'),
    ('cc_emi','EMI'),
    ('others','Others')
)

CURRENCY_CHOICES = ( 
    ('USD', 'United States Dollar'),
    ('EUR','Euro'),
    ('JPY','Japanese Yen'),
    ('GBP','British Pound Sterling'),
    ('AUD','Australian Dollar'),
    ('CAD','Canadian Dollar'),
    ('CHF','Swiss Franc'),
    ('CNY','Chinese Yuan'),
    ('HKD','Hong Kong Dollar'),
    ('NZD','New Zealand Dollar'),
    ('SGD','Singapore Dollar'),
    ('SEK','Swedish Krona'),
    ('KRW','South Korean Won'),
    ('NOK','Norwegian Krone'),
    ('INR','Indian Rupee'),
    ('TWD','New Taiwan Dollar'),
    ('RUB','Russian Ruble'),
    ('MXN','Mexican Peso'),
    ('BRL','Brazilian Real'),
    ('ILS','Israeli New Shekel'),
    ('IDR','Indonesian Rupiah'),
    ('AED','United Arab Emirates Dirham'),
    ('SAR','Saudi Riyal')
)

INVOICE_PAID_STATUS = (
    ('draft', 'DRAFT'),
    ('due', 'PAYMENT DUE'),
    ('success', 'SUCCESS'),
    ('failed', 'FAILED'),
    ('partially_paid', 'PARTIALLY PAID'),
    ('paid', 'PAID'),
    ('uncollectable', 'UNCOLLECTABLE'),
    ('cancelled', 'CANCELLED')
)

DISCOUNT_TYPE_CHOICES = (
    ("percentage", "Percentage"),
    ("flat", "Flat")
)

TAX_RATE_CHOICES = (
    (0,'0'),
    (0.1,'0.1'),
    (0.25,'0.25'),
    (1.5,'1.5'),
    (2.5,'2.5'),
    (3,'3'),
    (5,'5'),
    (6,'6'),
    (7.5,'7.5'),
    (12,'12'),
    (13.8,'13.8'),
    (18,'18'),
    (28,'28'),
    ('Exempted', 'Exempted'),
    ('No Tax Applicable', 'No Tax Applicable')
)

def get_next_invoice_number(organization):
    # Dummy logic for now: fallback invoice number
    org_id = organization.id if organization else 1
    return f"INV-{org_id:05d}"

class Invoice(models.Model):
    TRANSACTION_TYPE_CHOICES = (
        ('1', 'Regular'),
        ('2', 'Bill To - Ship To'),
        ('3', 'Bill From - Dispatch From'),
        ('4', 'Combination of 2 and 3')
    )

    contact = models.ForeignKey(Contacts, on_delete=models.CASCADE, null=True, related_name="invoices")
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="invoice", null=True)
    order = models.ForeignKey(Transaction, on_delete=models.CASCADE, null=True)
    reference_estimate = models.ForeignKey(Estimate, on_delete=models.CASCADE, null=True)
    reference_proforma_invoice = models.ForeignKey(ProformaInvoice, on_delete=models.CASCADE, null=True)
    reference_delivery_challan = models.ForeignKey(DeliveryChallan, on_delete=models.CASCADE, null=True)
    recurring_invoice = models.ForeignKey(RecurringInvoice, on_delete=models.CASCADE, null=True, related_name="invoices")
    recurring_invoice_created_manually = models.BooleanField(default=False)
    contact_email = models.EmailField(default='', null=True)
    contact_legal_name = models.CharField(default='', max_length=150)
    contact_phone = models.CharField(max_length=20, null=True, blank=True)
    billing_address = models.TextField(max_length=255, null=True)#
    billing_address_city = models.CharField(max_length=100, null=True)#
    billing_address_pin_code = models.CharField(max_length=10, null=True)#
    billing_address_state = models.CharField(max_length=50, null=True)#
    
    # shipping from
    shipping_from_address = models.TextField(max_length=255, null=True)
    shipping_from_address_city = models.CharField(max_length=100, null=True)
    shipping_from_address_pin_code = models.CharField(max_length=10, null=True)
    shipping_from_address_state = models.CharField(max_length=50, null=True)
    
    # shipping to
    shipping_address = models.TextField(max_length=255, null=True, verbose_name='shipping_to_address')#
    shipping_address_city = models.CharField(max_length=100, null=True, verbose_name='shipping_to_address_city')#
    shipping_address_pin_code = models.CharField(max_length=10, null=True, verbose_name='shipping_to_address_pin_code')#
    shipping_address_state = models.CharField(max_length=50, null=True, verbose_name='shipping_to_address_state')#
    
    cc_notifier = models.CharField(default='', max_length=900, null=True)
    invoice_number = models.CharField(max_length=30)
    po_number = models.CharField(max_length=30, blank=True)
    reference_no = models.CharField(max_length=30,blank=True,null=True)
    stripe_invoice_id = models.CharField(max_length=100, blank=True, null=True)
    # invoice_amount = models.FloatField()
    sub_total = models.FloatField()#
    invoice_amount = models.DecimalField(decimal_places=2, max_digits=18, verbose_name="TOTAL (AFTER TAX)")#
    discount_type = models.CharField(max_length=16, blank=True)#discount available at itemlevel
    discount_rate = models.FloatField(null=True)#discount available at itemlevel
    discount_amount = models.FloatField(null=True)#discount available at itemlevel
    extra_discount = models.FloatField(default=0)
    extra_discount_rate = models.FloatField(default=0)
    extra_discount_type = models.CharField(max_length=10, choices=DISCOUNT_TYPE_CHOICES, default="percentage")
    invoice_issue_date = models.DateField(null=True,blank=True)#billcreation,date,billdate
    invoice_due_date = models.DateField(null=True,blank=True)
    payment_terms = models.CharField(max_length=100)#BILLCREDITPERIOD
    seller_gstin = models.CharField(max_length=15, verbose_name='Seller GSTIN', default='', blank=True, null=True)
    seller_pan = models.CharField(max_length=10, verbose_name='Seller PAN', default='', blank=True, null=True)
    buyer_gstin = models.CharField(max_length=15, verbose_name='Buyer GSTIN', default='', blank=True, null=True)
    buyer_pan = models.CharField(max_length=10, verbose_name='Buyer PAN', default='', blank=True, null=True)
    place_of_supply = models.CharField(max_length=150, default='', null=True)#shipto,billto in tally(state name and code)
    payment_link = models.CharField(max_length=200, verbose_name='Payment Link')
    invoice_payment_status = models.CharField(default="due", choices=INVOICE_PAID_STATUS, max_length=100)#findout in tally
    invoice_reference_file = models.FileField(upload_to='invoice_reference/', default='', blank=True)
    buyer_name = models.TextField(max_length=255, null=True)
    PAYMENT_MODE_CHOICE = (
        ('cash', 'CASH'),
        ('transfer', 'Bank Transfer'),
        ('credit_card', 'Credit Card'),
        ('credit_card_emi', 'Credit Card EMI'),
        ('debit_card', 'Debit Card'),
        ('prepaid_card', 'Prepaid Card'),
        ('net_banking', 'Net Banking'),
        ('upi', 'UPI'),
        ('wallet', 'WALLET'),
        ('paypal', 'PayPal'),
        ('phonepe', 'PhonePe'),
        ('paytm', 'Paytm'),
        ('amazonpay', 'AmazonPay'),
        ('airtel_money', 'Airtel Money Wallet'),
        ('freecharge', 'Freecharge Wallet'),
        ('mobikwik', 'MobiKwik Wallet'),
        ('ola', 'Ola Wallet'),
        ('olapostpaid', 'Ola Postpaid'),
        ('zestmoney', 'ZestMoney'),
    )
    payment_mode = models.CharField(default="", #choices=PAYMENT_MODE_CHOICE,
                                    verbose_name='Payment Mode', max_length=75)
    payment_modes_enabled = models.CharField(max_length=75, default='CREDIT_CARD,DEBIT_CARD,NET_BANKING,UPI,WALLET,BNPL,CC_EMI')
    convenience_fee = models.BooleanField(default=False, verbose_name="Convenience_Fee",
                                          help_text="Whether to accept convenience fee or not")
    txn_reference_id = models.CharField(max_length=50, default='', blank=True)
    tax_type = models.CharField(max_length=16, blank=True)
    tax_rate = models.FloatField(null=True)
    tax_amount = models.FloatField(null=True, default=0.0)
    cgst = models.FloatField(default=0.0)#
    igst = models.FloatField(default=0.0)#
    sgst = models.FloatField(default=0.0)#
    total_cess_amount = models.FloatField(default=0.0)#to check with consultant
    amount_received = models.FloatField(null=True, default=0.0)#to check with consultant
    is_fully_paid = models.BooleanField(default=False)#to check with consultant
    additional_charges = models.FloatField(null=True,blank=True)#to figureout from tally
    label = models.CharField(max_length=100, blank=True, null=True)#to be removed from vouchertypename
    round_off_amount = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    round_off_action = models.CharField(choices=(("add","Add"), ("reduce", "Reduce")), max_length=6, blank=True, null=True)
    round_off_type = models.CharField(choices=(("auto","Auto"), ("manual", "Manual")), max_length=6, blank=True, default="auto")
    receive_type = models.CharField(max_length=20,blank=True,choices=RECEIVE_TYPE_CHOICES)
    balance_due = models.FloatField(default=0.0)#to check with consultant
    total_taxable_amount = models.FloatField(default=0.0)#figureout from tally
    
    same_billing_shipping_address = models.BooleanField(default=False)
    service_charge = models.FloatField(null=True, help_text='txn service charge')
    charges_gst = models.FloatField(null=True, help_text='txn charge gst')
    total_fee = models.FloatField(null=True, help_text='txn total fee')
    net_settlement_amount = models.FloatField(null=True, help_text='net settlement amount')
    payment_date_time = models.CharField(max_length=50, default='', blank=True)
    self_notes = models.TextField(default="", blank=True, max_length=500)  
    customer_notes = models.TextField(default="", blank=True, max_length=500)  # narration
    tally_shipping_note = models.CharField(max_length=220, null=True, blank=True)

    amount_receiving_notes = models.CharField(null=True, blank=True, max_length=220)  # Notes for amount received during marking as paid
    invoice_file = models.FileField(upload_to="invoices", null=True)
    invoice_duplicate_file = models.FileField(upload_to="invoices", null=True)
    invoice_triplicate_file = models.FileField(upload_to="invoices", null=True)
    invoice_quadruplicate_file = models.FileField(upload_to="invoices", null=True)
    delivery_challan = models.FileField(upload_to="invoices_delivery_challan", null=True)
    signature = models.CharField(max_length=800, null=True, blank=True)
    upi_qr = models.ImageField(upload_to='invoice_qr',null=True,blank=True)
    account_holder_name = models.CharField(max_length=100, null=True, blank=True)
    account_number = models.CharField(max_length=35, null=True, blank=True)
    ifsc_code = models.CharField(max_length=11, null=True, blank=True)
    bank_name = models.CharField(max_length=100, null=True, blank=True)
    upi_id = models.CharField(max_length=100, null=True, blank=True)
    terms_and_conditions = models.TextField(max_length=650, null=True, blank=True)
    show_terms_and_conditions=models.BooleanField(default=False)
    declaration = models.TextField(max_length=330, null=True, blank=True)#declaration from invoice
    show_customer_note=models.BooleanField(default=False)
    auto_remainder = models.BooleanField(default=False)
    is_sms_remainder = models.BooleanField(default=False)
    is_email_remainder = models.BooleanField(default=False)
    is_whatsapp_remainder = models.BooleanField(default=False)
    REVERSE_CHARGE_CHOICE = (
        ('Yes', 'Yes'),
        ('No', 'No')
    )
    reverse_charge = models.CharField(null=True, blank=True, max_length=5, choices=REVERSE_CHARGE_CHOICE)
    show_cess_info = models.BooleanField(default=False)
    show_item_level_discount = models.BooleanField(default=False)
    show_item_level_hsn=models.BooleanField(default=False)
    
    # new inserted field for e-invoice
    tax_scheme = models.CharField(max_length= 10, default="GST")
    SUPPLY_TYPE_CHOICE = (
        ('B2B','B2B'),
        ('B2C','B2C'),
    )
    supply_type = models.CharField(max_length=10, choices=SUPPLY_TYPE_CHOICE, default="B2C")
    seller_state_code = models.CharField(max_length=2, null=True, blank=True)#see invoice for state code 2 digit
    buyer_state_code = models.CharField(max_length=2, null=True, blank=True)#see invoice for state code 2 digit

    #E-invoice fields
    ack_no = models.CharField(max_length=50, blank=True, null=True)
    ack_date = models.DateTimeField(blank=True, null=True)
    irn_no = models.CharField(max_length=255, blank=True, null=True)
    STATUS_CHOICES = (
        ('YTB', 'Yet To Be Pushed'),
        ('FLD', 'Failed'),
        ('ACT', 'Active'),
        ('CNL', 'Cancel')
    )
    irn_status = models.CharField(max_length=3, choices=STATUS_CHOICES, default="YTB", blank=True)
    e_invoice_qr = models.ImageField(upload_to='e_invoice_qr',null=True,blank=True)
    is_einvoice_cancelled = models.BooleanField(null=True, blank=True)
    einvoice_generate_at = models.DateTimeField(null=True, blank=True)
    einvoice_cancel_date = models.DateTimeField(null=True, blank=True)
    transaction_type = models.CharField(max_length=1, choices=TRANSACTION_TYPE_CHOICES, null=True, blank=True)
    custom_fields = models.TextField(blank=True, null=True)
    currency = models.CharField(blank=True, choices=CURRENCY_CHOICES, max_length=3, default="INR")
    created_at = models.DateTimeField(auto_now_add=True)#billcreationdate,date,billdate
    updated_at = models.DateTimeField(auto_now=True)
    archived_flag = models.BooleanField(default=False)  # whether invoice has been deleted(archived)


    # 🚚 Dispatch fields
    tally_dispatch_doc_no = models.CharField(max_length=50, null=True, blank=True)           
    tally_dispatch_through = models.CharField(max_length=100, null=True, blank=True)           
    tally_final_destination = models.CharField(max_length=100, null=True, blank=True)        
    tally_carrier_agent = models.CharField(max_length=100, null=True, blank=True)            
    tally_bill_of_lading_no = models.CharField(max_length=100, null=True, blank=True)        
    tally_bill_of_lading_date = models.DateField(null=True, blank=True)                     
    tally_motor_vehicle_no = models.CharField(max_length=50, null=True, blank=True)
    tally_terms_of_delivery = models.TextField(null=True, blank=True, verbose_name='Terms of Delivery')


    class Meta:
        permissions = (
            ('read_only', 'read only'),
        )
        indexes = [
            # Improve performance for common queries
            models.Index(fields=['-created_at'], name='invoice_created_idx'),
            models.Index(fields=['invoice_number'], name='invoice_number_idx'),
            models.Index(fields=['invoice_payment_status'], name='invoice_status_idx'),
            models.Index(fields=['contact_legal_name'], name='invoice_contact_name_idx'),
            models.Index(fields=['contact_email'], name='invoice_contact_email_idx'),
            models.Index(fields=['buyer_gstin'], name='invoice_gstin_idx'),
            # Composite indexes for common filter combinations
            models.Index(fields=['organization', '-created_at'], name='invoice_org_date_idx'),
            models.Index(fields=['invoice_payment_status', '-created_at'], name='invoice_status_date_idx'),
        ]
        # Add ordering by default
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.invoice_number:
            new_invoice_number = get_next_invoice_number(self.organization)
            self.invoice_number = new_invoice_number
        super().save(*args, **kwargs)

    

    def update(self, *args, **kwargs):
        super().save(*args, **kwargs)

    def __str__(self):
        return str(self.invoice_number)


class InvoiceEntry(models.Model):
    """
    Entry for one product, service or item included in one invoice.
    """
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='invoice_entries', null=True)
    item = models.ForeignKey(Item,on_delete=models.SET_NULL,null=True,blank=True,related_name='item_id')
    item_name = models.CharField(verbose_name='Item Name', max_length=400)
    description = models.CharField(verbose_name='Item Description', max_length=350, null=True, blank=True)
    item_type = models.CharField(verbose_name='Item Type', max_length=8)
    quantity = models.FloatField(validators=[MinValueValidator(0.0)], default=1.0)
    unit_price = models.FloatField('unit price', default=0.0)
    unit = models.CharField(max_length=20, blank=True)
    hsn_sac = models.CharField(max_length=10, blank=True, null=True)
    tax_rate = models.CharField(null=True, choices=TAX_RATE_CHOICES, max_length=20)
    tax_amount = models.FloatField(null=True)
    discount_rate = models.FloatField(null=True)
    discount_amount = models.FloatField(null=True)
    discount_type = models.CharField(choices=(("percentage", "Percentage"), ("flat", "Flat")), default="percentage", max_length=10)
    cess_percentage = models.FloatField(null=True, blank=True)
    # cess_amount = models.FloatField(null=True, blank=True)
    taxable_amount = models.FloatField(null=True)
    total_amount = models.FloatField(null=True)
    cgst = models.FloatField(null=True, default=0.0)
    igst = models.FloatField(null=True, default=0.0)
    sgst = models.FloatField(null=True, default=0.0)
    # tally_igst_amount = models.FloatField(default=0.0)  
    # tally_delivery_charges = models.FloatField(default=0.0)
    cgst_amount = models.FloatField(default=0)  # CGST value
    sgst_amount = models.FloatField(default=0)  # SGST value
    igst_amount = models.FloatField(default=0)
    expiry_date = models.DateField(null=True)
    custom_fields = models.TextField(blank=True, null=True, help_text="For product/services")
    
    @property
    def total(self):
        return self.quantity * self.unit_price

    def __str__(self):
        return "%s %s %d %s %s" % (self.item_name, self.description, self.quantity, self.unit, self.invoice_id)


class InvoiceAdditionalCharges(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='additional_charge_entries',null=True, verbose_name="Invoice Multiple Additional Charges")
    description = models.CharField(max_length=100)
    charge = models.FloatField(default=0)
    total_charge = models.FloatField(default=0)
    tax_rate = models.CharField(choices=TAX_RATE_CHOICES, max_length=20) # type: ignore
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class InvoiceAdvancePayments(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='advance_payment_entries', null=True)
    description = models.CharField(max_length=100)
    amount = models.FloatField(default=0)
    receive_type = models.CharField(choices=RECEIVE_TYPE_CHOICES, max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
 
class InvoiceAttachments(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="invoice_attachments",blank=True,null=True)
    attachments = models.FileField(upload_to="invoice_payment_attachment", blank=True, null=True, verbose_name="Attachment File", validators=[FileExtensionValidator(allowed_extensions=['doc', 'docx', 'pdf', 'jpeg', 'jpg', 'png'])])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)