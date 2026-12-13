from datetime import date
import pytest
from app import create_app
from app.auth import issue_access_token
from app.config import TestConfig
from app.extensions import cache, db
from app.models import Employee, LeaveRequest


@pytest.fixture()
def app():
    flask_app = create_app(TestConfig)
    with flask_app.app_context():
        db.create_all()
        cache.clear()
        yield flask_app
        db.session.remove()
        db.drop_all()
        cache.clear()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def users(app):
    admin = Employee(
        full_name="Alice Admin",
        email="alice.admin@test.local",
        role="Admin",
        is_active=True,
    )
    admin.set_password("AdminPass!123")

    emp_one = Employee(
        full_name="Bob Employee",
        email="bob.emp@test.local",
        role="Employee",
        is_active=True,
    )
    emp_one.set_password("EmpPass!123")

    emp_two = Employee(
        full_name="Charlie Employee",
        email="charlie.emp@test.local",
        role="Employee",
        is_active=True,
    )
    emp_two.set_password("EmpPass!456")

    db.session.add_all([admin, emp_one, emp_two])
    db.session.commit()

    return {
        "admin": admin,
        "emp_one": emp_one,
        "emp_two": emp_two,
        "admin_token": issue_access_token(admin),
        "emp_one_token": issue_access_token(emp_one),
        "emp_two_token": issue_access_token(emp_two),
    }


@pytest.fixture()
def sample_leaves(app, users):
    leave_bob = LeaveRequest(
        employee_id=users["emp_one"].id,
        leave_type="Casual",
        start_date=date(2026, 12, 20),
        end_date=date(2026, 12, 22),
        reason="Family event",
        status="Pending",
    )
    leave_charlie = LeaveRequest(
        employee_id=users["emp_two"].id,
        leave_type="Sick",
        start_date=date(2026, 12, 21),
        end_date=date(2026, 12, 21),
        reason="Medical checkup",
        status="Pending",
    )
    db.session.add_all([leave_bob, leave_charlie])
    db.session.commit()
    return {"bob_leave": leave_bob, "charlie_leave": leave_charlie}
