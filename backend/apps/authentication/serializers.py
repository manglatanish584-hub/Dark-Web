"""Validation for JSON session login requests."""

from rest_framework import serializers


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, required=True, allow_blank=False)
    password = serializers.CharField(
        max_length=256, required=True, allow_blank=False, write_only=True
    )

    def validate(self, attrs):
        attrs["username"] = attrs["username"].strip()
        if not attrs["username"]:
            raise serializers.ValidationError({"username": "Username is required."})
        return attrs
