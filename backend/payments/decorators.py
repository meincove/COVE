# payments/decorators.py
"""
Security decorators and utilities for payment endpoints.
"""
from functools import wraps
from django.http import JsonResponse


def require_https(view_func):
    """
    Decorator to enforce HTTPS on webhooks and sensitive endpoints.
    
    Returns 400 if request is not secure (except in DEBUG mode).
    """
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        from django.conf import settings
        
        # Skip check in development
        if settings.DEBUG:
            return view_func(request, *args, **kwargs)
            
        if not request.is_secure():
            return JsonResponse(
                {"error": "https_required", "details": "This endpoint requires HTTPS"},
                status=400
            )
        return view_func(request, *args, **kwargs)
    return wrapped
