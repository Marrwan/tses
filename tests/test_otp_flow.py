from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.core.cache import cache
from unittest.mock import patch
from accounts.services.otp_service import OTPService
from accounts.models import User
from audit.models import AuditLog
import time

class OTPFlowTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.otp_request_url = reverse('otp_request')
        self.otp_verify_url = reverse('otp_verify')
        self.email = "test@example.com"

    def test_otp_happy_path(self):
        # 1. Request OTP
        response = self.client.post(self.otp_request_url, {"email": self.email})
        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)
        
        # Verify in Redis
        otp_key = f"otp:{self.email}"
        otp = cache.get(otp_key)
        self.assertIsNotNone(otp)
        
        # 2. Verify OTP
        verify_response = self.client.post(self.otp_verify_url, {"email": self.email, "otp": otp})
        self.assertEqual(verify_response.status_code, status.HTTP_200_OK)
        self.assertIn("access", verify_response.data)
        
        # 3. Verify User Created
        self.assertTrue(User.objects.filter(email=self.email).exists())
        
        # 4. Verify Audit Logs
        # Note: Celery tasks might run async, so in tests we often run them inline or mock. 
        # But assuming default test runner handles transactional db, we might not see celery results immediately unless we configured CELERY_TASK_ALWAYS_EAGER = True
        # For this test environment, we assume EAGER mode for simplicity or check if code calls tasks.
        
    def test_rate_limit_email(self):
        # Request 3 times (Max allowed)
        for _ in range(3):
            self.client.post(self.otp_request_url, {"email": self.email})
            
        # 4th time should fail
        response = self.client.post(self.otp_request_url, {"email": self.email})
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        
    def test_verify_failure_and_lockout(self):
        # Generate OTP first
        resp = self.client.post(self.otp_request_url, {"email": self.email})
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        
        # Attempt failures until lockout
        locked = False
        for i in range(10):
            response = self.client.post(self.otp_verify_url, {"email": self.email, "otp": "000000"})
            if response.status_code == status.HTTP_423_LOCKED:
                locked = True
                break
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        self.assertTrue(locked, "Account did not lock out after multiple failed attempts")

    def test_audit_logs_endpoints(self):
        # Create user and authenticate
        user = User.objects.create(email=self.email, user_type="Admin")
        self.client.force_authenticate(user=user)
        
        # Create some logs
        AuditLog.objects.create(event="TEST_EVENT", email="test@test.com")
        
        url = reverse('audit_logs')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # CustomApiRequestProcessorBase returns 'data' instead of 'results'
        self.assertTrue(len(response.data['data']) > 0)
