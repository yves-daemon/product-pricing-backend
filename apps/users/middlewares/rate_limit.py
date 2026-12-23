import time
from django.core.cache import cache
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin

class RateLimitMiddleware(MiddlewareMixin):
    RATE_LIMIT = 300          # Max requests
    TIME_WINDOW = 60          # Time in seconds (e.g., 60s = 1 minute)

    def get_client_ip(self, request):
        """Extract the real IP address."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip

    def process_request(self, request):
        """Check rate limit before processing the request."""
        ip = self.get_client_ip(request)
        now = int(time.time())
        key = f"rate_limit_{ip}"

        # Get request history for this IP
        data = cache.get(key, [])

        # Filter out timestamps older than TIME_WINDOW
        data = [t for t in data if now - t < self.TIME_WINDOW]

        if len(data) >= self.RATE_LIMIT:
            # Too many requests
            return JsonResponse(
                {"success": False,"info": "Too many requests. Try again later."},
                status=429
            )

        # Add current timestamp and save back
        data.append(now)
        cache.set(key, data, timeout=self.TIME_WINDOW)

        # Continue request
        return None
