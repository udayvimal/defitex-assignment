import pytest
from rest_framework.test import APIClient

from core.models import User
from recruiting.models import Candidate, Job


@pytest.fixture
def users(db):
    def make(username, role):
        return User.objects.create_user(username=username, password="pw", role=role, first_name=username.title())

    return {
        "riya": make("riya", User.Role.RECRUITER),
        "meera": make("meera", User.Role.RECRUITER),
        "arjun": make("arjun", User.Role.HIRING_MANAGER),
        "guest": make("guest", User.Role.VIEWER),
    }


@pytest.fixture
def jobs(users):
    backend = Job.objects.create(
        title="Senior Backend Engineer", recruiter=users["riya"], hiring_manager=users["arjun"]
    )
    design = Job.objects.create(title="Product Designer", recruiter=users["meera"], hiring_manager=users["arjun"])
    closed = Job.objects.create(
        title="QA Engineer", status=Job.Status.CLOSED, recruiter=users["meera"], hiring_manager=users["arjun"]
    )
    return {"backend": backend, "design": design, "closed": closed}


@pytest.fixture
def candidate(jobs):
    return Candidate.objects.create(
        full_name="Aarav Sharma",
        email="aarav@example.com",
        job=jobs["backend"],
        stage="screening",
        notice_period_days=30,
    )


@pytest.fixture
def design_candidate(jobs):
    return Candidate.objects.create(
        full_name="Nisha Reddy",
        email="nisha@example.com",
        job=jobs["design"],
        stage="interview",
        notice_period_days=0,
    )


@pytest.fixture
def client_for(users):
    def make(username):
        client = APIClient()
        client.force_authenticate(users[username])
        return client

    return make
