"""Shared serializer helpers."""

import copy

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import ValidationError


class ModelValidationMixin:
    """Run existing Django model.clean()/full_clean() via DRF validation.

    DRF ModelSerializer does not call Model.clean() automatically.
    This mixin bridges model-level validation (choices, indicator value
    format, date order, relationship rules, unique constraints) into DRF
    error responses, without duplicating validation logic.
    """

    def validate(self, attrs):
        model = self.Meta.model
        concrete_names = {
            field.name
            for field in model._meta.concrete_fields
            if field.editable and not field.primary_key
        }
        values = {key: value for key, value in attrs.items() if key in concrete_names}

        if self.instance is not None:
            # Work on a copy so a failed validation does not mutate the instance
            # that DRF would otherwise save.
            instance = copy.copy(self.instance)
            for key, value in values.items():
                setattr(instance, key, value)
        else:
            instance = model(**values)

        try:
            instance.full_clean()
        except DjangoValidationError as exc:
            message_dict = getattr(exc, "message_dict", None)
            if message_dict:
                errors = {
                    ("non_field_errors" if key == "__all__" else key): messages
                    for key, messages in message_dict.items()
                }
                raise ValidationError(errors) from exc
            raise ValidationError(exc.messages) from exc

        # Propagate any normalization done by Model.clean() (e.g. lowercased
        # domains/hashes) back into DRF's validated data.
        for key in values:
            attrs[key] = getattr(instance, key)

        return attrs
