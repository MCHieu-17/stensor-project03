"""Department roles: members use the API, reviewers take decisions, others see nothing."""

import pytest
from django.core.management import call_command
from org.models import Department
from org.permissions import group_name, has_role, roles_of
from rest_framework.test import APIClient
from workflows.models import ReviewGate

from tests.conftest import make_user
from tests.test_marketing_flow import create_planned_project

pytestmark = pytest.mark.django_db


def client_for(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_outsiders_get_403_and_an_empty_inbox(api, agents):
    create_planned_project(api)  # created by the reviewer fixture user
    outsider = client_for(make_user("outsider"))
    res = outsider.get("/api/v1/marketing/projects")
    assert res.status_code == 403 and "marketing" in res.json()["error"]
    assert outsider.get("/api/v1/gates").json()["gates"] == []
    assert outsider.get("/api/v1/tasks").json()["tasks"] == []
    assert outsider.get("/api/v1/media?f=projects/x/video.mp4").status_code == 403


def test_members_work_but_only_reviewers_decide(api, agents):
    pid = create_planned_project(api)
    member = client_for(make_user("member", "member"))
    assert member.get(f"/api/v1/marketing/projects/{pid}").status_code == 200
    assert len(member.get("/api/v1/gates").json()["gates"]) == 1  # sees the inbox
    attempt = api.get(f"/api/v1/marketing/projects/{pid}").json()["project"]["activeAttemptId"]
    denied = member.post(
        f"/api/v1/marketing/projects/{pid}/select", {"attemptId": attempt, "indexes": [0]}, format="json"
    )
    assert denied.status_code == 403
    allowed = api.post(
        f"/api/v1/marketing/projects/{pid}/select", {"attemptId": attempt, "indexes": [0]}, format="json"
    )
    assert allowed.status_code == 200
    assert ReviewGate.objects.get(name="plan_review").status == "approved"


def test_projects_record_their_creator(api, agents):
    pid = create_planned_project(api)
    assert api.get(f"/api/v1/marketing/projects/{pid}").json()["project"]["createdBy"] == "tester"
    assert api.get("/api/v1/marketing/projects").json()["projects"][0]["createdBy"] == "tester"


def test_roles_helpers_and_me_endpoint(db):
    Department.objects.create(slug="marketing", name="Marketing")
    reviewer = make_user("rev", "reviewer")
    assert has_role(reviewer, "marketing", "member") and has_role(reviewer, "marketing", "reviewer")
    assert not has_role(reviewer, "sales")
    assert roles_of(reviewer) == {"marketing": ["member", "reviewer"]}
    me = client_for(reviewer).get("/api/v1/auth/me").json()
    assert me["roles"] == {"marketing": ["member", "reviewer"]}


def test_grant_role_command(db):
    Department.objects.create(slug="marketing", name="Marketing")
    user = make_user("newbie")
    call_command("grant_role", "newbie", "marketing", "member")
    assert user.groups.filter(name=group_name("marketing", "member")).exists()
    call_command("grant_role", "newbie", "marketing", "member", "--revoke")
    assert not user.groups.exists()
