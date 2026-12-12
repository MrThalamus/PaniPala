from rest_framework import serializers

from .models import SmsMessage


class SmsMessageSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = SmsMessage
        fields = ["id", "direction", "phone", "body", "status", "delivery_status", "kind", "mode", "error",
                  "retries", "user_name", "created_at"]

    def get_user_name(self, obj) -> str:
        return obj.user.name if obj.user_id and obj.user else ""
