from rest_framework import serializers
from accounts.models import User

class OTPRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

class OTPVerifySerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6, min_length=6)

class TokenResponseSerializer(serializers.Serializer):
    refresh = serializers.CharField()
    access = serializers.CharField()
    user = serializers.SerializerMethodField()
    
    def get_user(self, obj):
        return {
            "id": str(obj["user"].id),
            "email": obj["user"].email,
            "user_type": obj["user"].user_type
        }
