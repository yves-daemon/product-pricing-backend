from functools import wraps
import json
from rest_framework.response import Response
from rest_framework import status

import logging

logger = logging.getLogger(__name__)


def check_fields(required_fields, methods=None):
    """
    Decorator to check for required fields in DRF ViewSets.

    Args:
        required_fields (list): List of required field names
        methods (list, optional): HTTP methods to check. Defaults to ['POST', 'PUT', 'PATCH']
    """
    if methods is None:
        methods = ["POST", "PUT", "PATCH"]

    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(self, request, *args, **kwargs):
            # Skip validation if method not in checked methods
            if request.method not in methods:
                return view_func(self, request, *args, **kwargs)

            # Get request data based on content type
            if hasattr(request, "data"):
                request_data = request.data
            else:
                try:
                    request_data = json.loads(request.body)
                except Exception as e:
                    logger.warning(f"JSON parse error: {str(e)}")
                    return Response(
                        {"success": False, "info": "Invalid JSON data"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            # Check required fields
            missing_fields = [
                field
                for field in required_fields
                if field not in request_data or request_data[field] in [None, ""]
            ]

            if missing_fields:
                fields_str = ", ".join(missing_fields)
                return Response(
                    {
                        "success": False,
                        "info": f"The following fields are required: {fields_str}",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            return view_func(self, request, *args, **kwargs)

        return wrapped_view

    return decorator



