from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.permissions import AllowAny

from services.util import CustomApiRequestProcessorBase, CustomAPIResponseUtil
from core.errors.app_errors import OperationError
from accounts.serializers import OTPRequestSerializer, OTPVerifySerializer, TokenResponseSerializer
from accounts.services.otp_service import OTPService
from accounts.tasks import send_otp_email
from audit.tasks import write_audit_log

from rest_framework.views import APIView

class OTPRequestView(APIView, CustomApiRequestProcessorBase):
    permission_classes = [AllowAny]
    serializer_class = OTPRequestSerializer


    def post(self, request):
        return self.process_request(request, self.handle_request)

    def handle_request(self, validated_data):
        email = validated_data['email']
        ip_address = self.context['request'].META.get('REMOTE_ADDR')

        service = OTPService()
        success, message, otp = service.request_otp(email, ip_address)
        print("OTP Requested", success, message, otp)

        if not success:
            return None, OperationError(message=message, status_code=status.HTTP_429_TOO_MANY_REQUESTS)

        # Celery Tasks
        send_otp_email.delay(email, otp)
        write_audit_log.delay(
            event="OTP_REQUESTED",
            email=email,
            ip_address=ip_address,
            user_agent=self.context['request'].META.get('HTTP_USER_AGENT', ''),
            metadata={}
        )

        return {"message": f"OTP sent to {email}. Valid for 5 minutes."}, None, status.HTTP_202_ACCEPTED


class OTPVerifyView(APIView, CustomApiRequestProcessorBase):
    permission_classes = [AllowAny]
    serializer_class = OTPVerifySerializer



    def post(self, request):
        return self.process_request(request, self.handle_verify)

    def handle_verify(self, validated_data):
        email = validated_data['email']
        otp = validated_data['otp']
        ip_address = self.context['request'].META.get('REMOTE_ADDR')

        service = OTPService()
        success, message, user = service.verify_otp(email, otp)

        if not success:
            status_code = status.HTTP_400_BAD_REQUEST
            if "Locked" in message:
                status_code = status.HTTP_423_LOCKED
                write_audit_log.delay(
                    event="OTP_LOCKED", email=email, ip_address=ip_address, user_agent=self.context['request'].META.get('HTTP_USER_AGENT', ''), metadata={}
                )
            else:
                 write_audit_log.delay(
                    event="OTP_FAILED", email=email, ip_address=ip_address, user_agent=self.context['request'].META.get('HTTP_USER_AGENT', ''), metadata={}
                )
            
            return None, OperationError(message=message, status_code=status_code)

        refresh = RefreshToken.for_user(user)
        
        write_audit_log.delay(
            event="OTP_VERIFIED",
            email=email,
            ip_address=ip_address,
            user_agent=self.context['request'].META.get('HTTP_USER_AGENT', ''),
            metadata={}
        )

        data = {
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'user': user
        }
        
        serializer = TokenResponseSerializer(data)
        return serializer.data, None
