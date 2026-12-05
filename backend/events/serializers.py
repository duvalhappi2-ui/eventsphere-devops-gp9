from rest_framework import serializers
from .models import Event


class EventSerializer(serializers.ModelSerializer):

    class Meta:
        model = Event

        fields = [
            "id",
            "title",
            "image",
            "location",
            "start_date",
            "end_date",
            "capacity",
            "price",
            "event_type",
            "status",
            "organizer",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "organizer",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        start_date = attrs.get("start_date", getattr(self.instance, "start_date", None))

        end_date = attrs.get("end_date", getattr(self.instance, "end_date", None))

        if start_date and end_date and end_date <= start_date:
            raise serializers.ValidationError(
                "The event end date must be after the start date."
            )

        if attrs.get("capacity", getattr(self.instance, "capacity", 1)) <= 0:
            raise serializers.ValidationError(
                "Event capacity must be greater than zero."
            )

        if attrs.get("price", 0) < 0:
            raise serializers.ValidationError("Event price cannot be negative.")

        return attrs
