from backend.services import reports


def handler(event, context):
    n = reports.expire_old()
    print(f"expired {n} reports")
    return {"expired": n}
