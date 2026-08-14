handled_contract_ids = []
# handled_contract_ids = فهرست قراردادهایی که رویدادشان پردازش شده


sent_sms_contract_ids = []
# sent_sms_contract_ids = فهرست قراردادهایی که پیامک برایشان ارسال شده


sent_email_contract_ids = []
# sent_email_contract_ids = فهرست قراردادهایی که ایمیل برایشان ارسال شده


def handle_contract_created(event):
    # handle_contract_created = پردازشگر عمومی رویداد ایجاد قرارداد
    # event = رویداد دریافتی

    handled_contract_ids.append(
        event.contract_id
    )
    # contract_id = شناسه قرارداد


def send_contract_sms(event):
    # send_contract_sms = ارسال پیامک ایجاد قرارداد
    # event = رویداد دریافتی

    sent_sms_contract_ids.append(
        event.contract_id
    )
    # ثبت شناسه قراردادی که پیامک برای آن ارسال شده


def send_contract_email(event):
    # send_contract_email = ارسال ایمیل ایجاد قرارداد
    # event = رویداد دریافتی

    sent_email_contract_ids.append(
        event.contract_id
    )
    # ثبت شناسه قراردادی که ایمیل برای آن ارسال شده