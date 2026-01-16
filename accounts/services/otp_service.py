from django.conf import settings
from django.core.cache import cache
from services.util import Util
from services.log import AppLogger
from accounts.models import User
import logging

logger = logging.getLogger(__name__)

class OTPService:
    OTP_TTL = 300  # 5 minutes
    
    # Rate Limits
    MAX_REQUESTS_EMAIL = 3
    RATE_LIMIT_EMAIL_WINDOW = 600  # 10 minutes
    
    MAX_REQUESTS_IP = 10
    RATE_LIMIT_IP_WINDOW = 3600  # 1 hour
    
    # Verification Limits
    MAX_FAILED_ATTEMPTS = 5
    LOCKOUT_DURATION = 900  # 15 minutes

    @staticmethod
    def _get_cache_key(prefix, identifier):
        return f"{prefix}:{identifier}"

        return f"{prefix}:{identifier}"

    def request_otp(self, email, ip_address):
        # Check atomic rate limits
        email_limit_reached = self._increment_and_check_limit(
            "rate_limit_email", email, self.RATE_LIMIT_EMAIL_WINDOW, self.MAX_REQUESTS_EMAIL
        )
        if email_limit_reached:
             return False, "Too many requests. Please try again later.", None

        ip_limit_reached = self._increment_and_check_limit(
            "rate_limit_ip", ip_address, self.RATE_LIMIT_IP_WINDOW, self.MAX_REQUESTS_IP
        )
        if ip_limit_reached:
             return False, "Too many requests. Please try again later.", None

        otp = Util.generate_digits(6)
        
        otp_key = self._get_cache_key("otp", email)
        cache.set(otp_key, otp, timeout=self.OTP_TTL)
        
        return True, "OTP generated successfully", otp

    def verify_otp(self, email, otp):
        lockout_key = self._get_cache_key("lockout", email)
        if cache.get(lockout_key):
             ttl = cache.ttl(lockout_key)
             if ttl is None: ttl = 0
             return False, f"Account locked. Try again in {ttl} seconds.", None

        otp_key = self._get_cache_key("otp", email)
        stored_otp = cache.get(otp_key)
        
        if not stored_otp:
            return False, "OTP expired or invalid.", None
            
        if stored_otp != otp:
            attempt_count = self._increment_failed_attempts(email)
            remaining = self.MAX_FAILED_ATTEMPTS - attempt_count
            if remaining <= 0:
                 return False, f"Account locked for {self.LOCKOUT_DURATION // 60} minutes.", None
            return False, f"Invalid OTP. {remaining} attempts remaining.", None
            
        # Success
        cache.delete(otp_key)
        failed_attempts_key = self._get_cache_key("failed_attempts", email)
        cache.delete(failed_attempts_key)
        
        user, created = User.objects.get_or_create(email=email)
        if created:
            user.set_unusable_password()
            user.save()
            
        return True, "Verification successful", user

    def _increment_and_check_limit(self, prefix, identifier, window, limit):
        key = self._get_cache_key(prefix, identifier)
        try:
            val = cache.incr(key)
        except ValueError:
            # Key missing, set init value
            val = None

        if val is None:
            # Atomic add (SETNX) to handle race conditions
            added = cache.add(key, 1, timeout=window)
            if added:
                val = 1
            else:
                # Concurrent add succeeded, so we incr
                val = cache.incr(key)
        
        return val > limit

    def _increment_failed_attempts(self, email):
        key = self._get_cache_key("failed_attempts", email)
        try:
            val = cache.incr(key)
        except ValueError:
            added = cache.add(key, 1, timeout=self.LOCKOUT_DURATION)
            if added:
                val = 1
            else:
                val = cache.incr(key)
        
        if val >= self.MAX_FAILED_ATTEMPTS:
            lockout_key = self._get_cache_key("lockout", email)
            cache.set(lockout_key, 1, timeout=self.LOCKOUT_DURATION)
            
        return val
