"""Authorized investigation case, note, evidence-link and activity APIs."""

from django.contrib.auth import get_user_model
from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import filters, generics, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.viewsets import filter_exact_param

from .models import (
    CaseActivity,
    CaseActivityAction,
    CaseEvidence,
    CaseNote,
    CasePriority,
    CaseStatus,
    InvestigationCase,
)
from .permissions import CaseAccessPermission, authorized_cases
from .serializers import (
    CaseActivitySerializer,
    CaseDetailSerializer,
    CaseEvidenceSerializer,
    CaseNoteSerializer,
    CaseSerializer,
)

try:
    from apps.notifications.services import (
        notify_case_assigned,
        notify_case_important_update,
        notify_case_status_changed,
    )
except Exception:  # pragma: no cover
    notify_case_assigned = notify_case_important_update = notify_case_status_changed = None


def _case_queryset(user):
    return authorized_cases(user).annotate(
        evidence_count=Count("case_evidence", distinct=True),
        note_count=Count("notes", distinct=True),
        activity_count=Count("activity_log", distinct=True),
    )


def log_case_activity(case, user, action, description=""):
    return CaseActivity.objects.create(
        case=case,
        performed_by=user if user and user.is_authenticated else None,
        action=action,
        description=description,
    )


class CaseViewSet(viewsets.ModelViewSet):
    """CRUD for investigation cases with object-level authorization."""

    permission_classes = [CaseAccessPermission]
    serializer_class = CaseSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["case_id", "title", "description"]
    ordering_fields = [
        "case_id",
        "title",
        "priority",
        "status",
        "created_at",
        "updated_at",
        "due_date",
    ]
    ordering = ["-updated_at", "-pk"]

    def get_queryset(self):
        queryset = _case_queryset(self.request.user)
        for param in ("status", "priority", "assigned_to", "created_by"):
            queryset = filter_exact_param(queryset, self.request.query_params, param)
        return queryset

    def get_serializer_class(self):
        if self.action == "retrieve":
            return CaseDetailSerializer
        return CaseSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["request"] = self.request
        return context

    def perform_create(self, serializer):
        user = self.request.user
        assigned_to = serializer.validated_data.get("assigned_to")
        if assigned_to is None and not user.is_staff:
            assigned_to = user
        case = serializer.save(created_by=user, assigned_to=assigned_to)
        log_case_activity(
            case,
            user,
            CaseActivityAction.CREATED,
            f"Created case {case.case_id}.",
        )
        if case.assigned_to_id and notify_case_assigned:
            notify_case_assigned(case, actor=user)

    def perform_update(self, serializer):
        instance = serializer.instance
        previous = {
            "status": instance.status,
            "priority": instance.priority,
            "assigned_to_id": instance.assigned_to_id,
            "title": instance.title,
            "description": instance.description,
            "due_date": instance.due_date,
        }
        case = serializer.save()
        user = self.request.user

        if case.status != previous["status"]:
            log_case_activity(
                case,
                user,
                CaseActivityAction.STATUS_CHANGED,
                f"Status changed from {previous['status']} to {case.status}.",
            )
            if notify_case_status_changed:
                notify_case_status_changed(case, previous_status=previous["status"], actor=user)
        if case.priority != previous["priority"]:
            log_case_activity(
                case,
                user,
                CaseActivityAction.PRIORITY_CHANGED,
                f"Priority changed from {previous['priority']} to {case.priority}.",
            )
            if notify_case_important_update:
                notify_case_important_update(
                    case,
                    summary=f"Priority changed from {previous['priority']} to {case.priority}",
                    actor=user,
                )
        if case.assigned_to_id != previous["assigned_to_id"]:
            log_case_activity(
                case,
                user,
                CaseActivityAction.ASSIGNED,
                f"Assigned to {case.assigned_to.username if case.assigned_to else 'unassigned'}.",
            )
            if case.assigned_to_id and notify_case_assigned:
                notify_case_assigned(case, actor=user)
        if any(
            getattr(case, key) != previous[key]
            for key in ("title", "description", "due_date")
        ):
            log_case_activity(
                case,
                user,
                CaseActivityAction.UPDATED,
                "Case details were updated.",
            )


class CaseSummaryView(APIView):
    """Authorized dashboard counts and recently updated cases."""

    permission_classes = [CaseAccessPermission]

    def get(self, request):
        queryset = _case_queryset(request.user)
        recent = queryset.order_by("-updated_at", "-pk")[:5]
        return Response(
            {
                "total_cases": queryset.count(),
                "open_cases": queryset.filter(status=CaseStatus.OPEN).count(),
                "in_progress_cases": queryset.filter(status=CaseStatus.IN_PROGRESS).count(),
                "critical_cases": queryset.filter(priority=CasePriority.CRITICAL).count(),
                "recently_updated": CaseSerializer(recent, many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class CaseAssigneesView(APIView):
    """Minimal user choices for case assignment (no personal data exposed)."""

    permission_classes = [CaseAccessPermission]

    def get(self, request):
        users = get_user_model().objects.filter(is_active=True).order_by("username")
        if not request.user.is_staff:
            users = users.filter(pk=request.user.pk)
        return Response(
            {
                "results": [
                    {"id": user.pk, "username": user.username, "is_staff": user.is_staff}
                    for user in users
                ]
            },
            status=status.HTTP_200_OK,
        )


class CaseScopedMixin:
    """Resolve an authorized case once per nested-resource request."""

    permission_classes = [CaseAccessPermission]

    def get_case(self):
        if not hasattr(self, "_case"):
            case = get_object_or_404(_case_queryset(self.request.user), pk=self.kwargs["pk"])
            self.check_object_permissions(self.request, case)
            self._case = case
        return self._case


class CaseNotesView(CaseScopedMixin, generics.ListCreateAPIView):
    """List or add analyst notes on an authorized case."""

    serializer_class = CaseNoteSerializer

    def get_queryset(self):
        return CaseNote.objects.filter(case=self.get_case()).select_related("author")

    def perform_create(self, serializer):
        case = self.get_case()
        note = serializer.save(case=case, author=self.request.user)
        log_case_activity(
            case,
            self.request.user,
            CaseActivityAction.NOTE_ADDED,
            f"Added note: {note.note[:120]}",
        )
        if notify_case_important_update:
            notify_case_important_update(
                case,
                summary="A new analyst note was added",
                actor=self.request.user,
            )


class CaseEvidenceListView(CaseScopedMixin, generics.ListCreateAPIView):
    """List or link existing Evidence records to an authorized case."""

    serializer_class = CaseEvidenceSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["case"] = self.get_case()
        return context

    def get_queryset(self):
        return CaseEvidence.objects.filter(case=self.get_case()).select_related(
            "evidence", "added_by"
        )

    def perform_create(self, serializer):
        case = self.get_case()
        link = serializer.save(case=case, added_by=self.request.user)
        log_case_activity(
            case,
            self.request.user,
            CaseActivityAction.EVIDENCE_ADDED,
            f"Linked existing evidence: {link.evidence.title}",
        )
        if notify_case_important_update:
            notify_case_important_update(
                case,
                summary=f"Evidence linked: {link.evidence.title}",
                actor=self.request.user,
            )


class CaseEvidenceRemoveView(CaseScopedMixin, APIView):
    """Unlink a single CaseEvidence row without deleting the Evidence record."""

    def delete(self, request, pk, evidence_id):
        case = self.get_case()
        link = get_object_or_404(CaseEvidence, case=case, evidence_id=evidence_id)
        title = link.evidence.title
        link.delete()
        log_case_activity(
            case,
            request.user,
            CaseActivityAction.EVIDENCE_REMOVED,
            f"Unlinked evidence: {title}",
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class CaseActivityListView(CaseScopedMixin, generics.ListAPIView):
    """Read the audit trail for an authorized case."""

    serializer_class = CaseActivitySerializer

    def get_queryset(self):
        return CaseActivity.objects.filter(case=self.get_case()).select_related(
            "performed_by"
        )
