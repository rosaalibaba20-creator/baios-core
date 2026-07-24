def send_sms(event):

    print(
        f"SMS sent for Contract {event.contract_id}"
    )


def send_email(event):

    print(
        f"Email sent for Contract {event.contract_id}"
    )