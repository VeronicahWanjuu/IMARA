from rest_framework.views import exception_handler
from rest_framework.response import Response


def custom_exception_handler(exc, context):
    # I defined the error shape here once so every endpoint returns the same format.
    # From the feedback i got from previous blueprint assignment.
    response = exception_handler(exc, context)

    if response is not None:
        errors = response.data

        if isinstance(errors, dict):
            first_field = next(iter(errors))
            first_msg = errors[first_field]
            if isinstance(first_msg, list):
                first_msg = first_msg[0]
            response.data = {
                "error": str(first_msg),
                "field": first_field,
                "code": response.status_code,
            }
        elif isinstance(errors, list):
            response.data = {
                "error": str(errors[0]),
                "field": "non_field_errors",
                "code": response.status_code,
            }

    return response