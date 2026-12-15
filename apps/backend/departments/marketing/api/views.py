from core.errors import DomainError, NotFoundError
from django.http import HttpResponse
from media.views import file_response
from org.permissions import department_role
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from workflows import engine
from workflows.models import TaskRun

from ..models import FormatDraft, FormatVersion, Project, ResearchRecord, Sample
from ..services import formats, projects, samples, signals, voices
from ..services.projects import lock_project  # noqa: F401  (re-exported for tests)
from . import serializers as out

DEPARTMENT = "marketing"


def marketing_api(methods: list[str], *, role: str = "member"):
    """``@api_view`` restricted to the marketing department (``reviewer`` for human decisions)."""

    def decorate(view):
        return api_view(methods)(permission_classes([department_role(DEPARTMENT, role)])(view))

    return decorate


def _project_or_404(project_id: str) -> Project:
    project = Project.objects.select_related("created_by").filter(pk=project_id).first()
    if project is None:
        raise NotFoundError("Không tìm thấy project.")
    return project


def _detail(project_id: str) -> Response:
    return Response({"project": out.project_json(_project_or_404(project_id))})


# ---- projects ----------------------------------------------------------------------------------


class CreateProject(serializers.Serializer):
    idea = serializers.CharField(
        min_length=6,
        max_length=600,
        trim_whitespace=True,
        error_messages={"min_length": "Ý tưởng cần ít nhất 6 ký tự."},
    )
    researchPolicy = serializers.ChoiceField(choices=["auto", "always", "off"], default="auto")


@marketing_api(["GET", "POST"])
def project_list(request):
    if request.method == "POST":
        data = CreateProject(data=request.data)
        data.is_valid(raise_exception=True)
        project = projects.create_project(
            data.validated_data["idea"], data.validated_data["researchPolicy"], user=request.user
        )
        return Response({"project": out.project_json(project)}, status=201)
    queryset = Project.objects.select_related("created_by").prefetch_related("attempts", "posts")
    return Response({"projects": [out.project_summary(p) for p in queryset]})


@marketing_api(["GET", "DELETE"])
def project_detail(request, project_id):
    if request.method == "DELETE":
        removed = projects.delete_project(project_id)
        return Response({"ok": True, "id": project_id, "acceptedDirs": removed})
    return _detail(project_id)


@marketing_api(["GET"])
def project_research(request, project_id):
    project = _project_or_404(project_id)
    attempt_id = request.query_params.get("attemptId") or project.active_attempt_id
    row = ResearchRecord.objects.filter(project=project, attempt_id=attempt_id).first()
    return Response({"record": row.record if row else None})


class ReplanBody(serializers.Serializer):
    feedback = serializers.CharField(required=False, allow_blank=True, max_length=2000, default="")


@marketing_api(["POST"])
def project_plan(request, project_id):
    data = ReplanBody(data=request.data or {})
    data.is_valid(raise_exception=True)
    projects.request_replan(project_id, data.validated_data["feedback"])
    return _detail(project_id)


class SelectBody(serializers.Serializer):
    attemptId = serializers.CharField()
    indexes = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=8), max_length=9, default=list
    )
    feedback = serializers.CharField(required=False, allow_blank=True, max_length=2000, default="")


@marketing_api(["POST"], role="reviewer")
def project_select(request, project_id):
    data = SelectBody(data=request.data)
    data.is_valid(raise_exception=True)
    v = data.validated_data
    _, post_ids = projects.select_variants(project_id, v["attemptId"], v["indexes"], v["feedback"])
    project = out.project_json(_project_or_404(project_id))
    return Response({"replanned": not post_ids, "postIds": post_ids, "project": project})


class ReviewBody(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["approved", "rejected"])
    mode = serializers.ChoiceField(choices=["quick_fix", "replan"], required=False)
    feedback = serializers.CharField(required=False, allow_blank=True, max_length=2000, default="")


@marketing_api(["POST"], role="reviewer")
def post_review(request, project_id, post_id):
    data = ReviewBody(data=request.data)
    data.is_valid(raise_exception=True)
    v = data.validated_data
    projects.review_post(
        project_id, post_id, v["decision"], v.get("mode"), v["feedback"], request.user
    )
    return _detail(project_id)


@marketing_api(["POST"])
def post_retry(request, project_id, post_id):
    projects.retry_post(project_id, post_id)
    return _detail(project_id)


@marketing_api(["POST"])
def post_cancel(request, project_id, post_id):
    projects.cancel_post(project_id, post_id)
    return _detail(project_id)


# ---- voices ------------------------------------------------------------------------------------


@marketing_api(["GET"])
def voice_catalog(request):
    catalog = voices.fetch_catalog()
    payload = {"online": catalog is not None, **(catalog or {"engines": []})}
    return Response({"catalog": payload, "settings": {"tts": voices.get_setting()}})


class VoiceBody(serializers.Serializer):
    provider = serializers.ChoiceField(choices=["local", "elevenlabs"], default="local")
    engine = serializers.CharField(max_length=40)
    voice = serializers.CharField(max_length=120)
    speed = serializers.FloatField(min_value=0.5, max_value=2, default=1)


@marketing_api(["POST"])
def voice_select(request):
    data = VoiceBody(data=request.data)
    data.is_valid(raise_exception=True)
    return Response({"settings": {"tts": voices.save_setting(**data.validated_data)}})


@marketing_api(["GET"])
def voice_preview(request):
    engine_id = request.query_params.get("engine", "").strip()
    if not engine_id:
        raise DomainError("Thiếu engine.")
    try:
        speed = float(request.query_params.get("speed", 1)) or 1.0
    except ValueError:
        speed = 1.0
    wav = voices.preview_wav(
        engine_id,
        request.query_params.get("voice") or None,
        request.query_params.get("text") or None,
        speed,
    )
    response = HttpResponse(wav, content_type="audio/wav")
    response["Cache-Control"] = "private, max-age=3600"
    return response


# ---- formats -----------------------------------------------------------------------------------


@marketing_api(["GET"])
def format_overview(request):
    active = formats.active_version()
    return Response(
        {
            "active": active.profile,
            "versions": [out.version_json(v) for v in FormatVersion.objects.order_by("-id")],
            "samples": [out.sample_json(s) for s in Sample.objects.all()],
            "drafts": [out.draft_json(d) for d in FormatDraft.objects.all()[:10]],
            "signals": [out.signal_json(x) for x in signals.open_signals()[:12]],
            "health": signals.health(),
        }
    )


@marketing_api(["GET"])
def format_versions(request):
    versions = sorted(FormatVersion.objects.all(), key=lambda v: -v.number)
    return Response({"versions": [v.profile for v in versions]})


@marketing_api(["GET"])
def format_version_detail(request, version_id):
    version = FormatVersion.objects.filter(pk=version_id).first()
    if version is None:
        raise NotFoundError("Không tìm thấy phiên bản format.")
    return Response({"profile": version.profile, "checksum": version.checksum})


@marketing_api(["GET", "POST"])
def sample_list(request):
    if request.method == "GET":
        return Response({"samples": [out.sample_json(s) for s in Sample.objects.all()]})
    raw_name = request.headers.get("x-filename", "sample.mp4")
    from urllib.parse import unquote

    name = unquote(raw_name)
    length = request.META.get("CONTENT_LENGTH")
    sample = samples.save_upload(request._request, name, int(length) if length else None)
    return Response({"sample": out.sample_json(sample)}, status=201)


@marketing_api(["POST"])
def sample_scan(request):
    return Response({"samples": [out.sample_json(s) for s in samples.scan_folder()]})


def _sample_or_404(sample_id: str) -> Sample:
    sample = Sample.objects.filter(pk=sample_id).first()
    if sample is None:
        raise NotFoundError("Không tìm thấy video mẫu.")
    return sample


@marketing_api(["GET", "DELETE"])
def sample_detail(request, sample_id):
    if request.method == "DELETE":
        samples.delete(sample_id, remove_file=request.query_params.get("keepFile") != "1")
        return Response({"ok": True})
    return Response({"sample": out.sample_json(_sample_or_404(sample_id))})


@marketing_api(["POST"])
def sample_retry(request, sample_id):
    return Response({"sample": out.sample_json(samples.retry(sample_id))})


@marketing_api(["GET"])
def sample_frame(request, sample_id, index):
    sample = _sample_or_404(sample_id)
    if not 0 <= index < len(sample.frame_files):
        raise NotFoundError("Không có frame này.")
    return file_response(request, sample.frame_files[index])


class DraftBody(serializers.Serializer):
    instruction = serializers.CharField(
        min_length=10,
        max_length=2000,
        error_messages={"min_length": "Hãy mô tả rõ yêu cầu (ít nhất 10 ký tự)."},
    )
    sampleHashes = serializers.ListField(
        child=serializers.RegexField(r"^[a-f0-9]{64}$"), max_length=20, required=False
    )


@marketing_api(["GET", "POST"])
def draft_list(request):
    if request.method == "GET":
        return Response({"drafts": [out.draft_json(d) for d in FormatDraft.objects.all()]})
    data = DraftBody(data=request.data)
    data.is_valid(raise_exception=True)
    draft = formats.create_draft(
        data.validated_data["instruction"], data.validated_data.get("sampleHashes")
    )
    return Response({"draft": out.draft_json(draft)}, status=201)


@marketing_api(["POST"])
def draft_from_feedback(request):
    """Propose rule changes from the reviewer's recent corrections (needs no sample video)."""
    return Response({"draft": out.draft_json(formats.suggest_from_signals())}, status=201)


@marketing_api(["GET", "DELETE"])
def draft_detail(request, draft_id):
    draft = FormatDraft.objects.filter(pk=draft_id).first()
    if draft is None:
        raise NotFoundError("Không tìm thấy bản nháp.")
    if request.method == "DELETE":
        for task in TaskRun.objects.filter(
            handler="marketing.format_draft", context__draftId=draft_id
        ):
            engine.request_cancel(task.id)
        formats.release_signals(draft_id)
        draft.delete()
        return Response({"ok": True})
    return Response({"draft": out.draft_json(draft)})


@marketing_api(["POST"], role="reviewer")
def draft_publish(request, draft_id):
    version = formats.publish_draft(draft_id)
    return Response({"id": version.id, "checksum": version.checksum, "profile": version.profile})
