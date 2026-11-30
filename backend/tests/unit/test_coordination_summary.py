from datetime import date

from sqlalchemy.dialects import postgresql


class Rows(list):
    def all(self):
        return self


class SummarySession:
    def __init__(self):
        self.scalar_results = iter([3, 1, 1, 172800, 432000])
        self.execute_calls = 0
        self.sql = []

    def execute(self, statement):
        self.sql.append(str(statement.compile(dialect=postgresql.dialect())))
        self.execute_calls += 1
        if self.execute_calls == 1:
            return Rows([("Submitted", 1), ("Response Submitted", 1), ("Closed", 1)])
        return Rows([("Synthetic Department", 2, 1)])

    def scalar(self, statement):
        self.sql.append(str(statement.compile(dialect=postgresql.dialect())))
        return next(self.scalar_results)


def test_coordination_summary_uses_request_counts_and_calendar_turnaround():
    from app.services.coordination import coordination_summary

    session = SummarySession()
    summary = coordination_summary(
        session, "synthetic-user", {"coordination.request.view_all"},
        user_category="EFM", start_date=date(2026, 1, 1), end_date=date(2026, 3, 31),
    )

    assert summary.request_count == 3
    assert summary.incident_count == 3
    assert summary.open_request_count == 2
    assert summary.overdue_request_count == 1
    assert summary.awaiting_department_response_count == 1
    assert summary.awaiting_efm_review_count == 1
    assert summary.closed_request_count == 1
    assert summary.reassigned_request_count == 1
    assert summary.average_first_response_days == "2.00"
    assert summary.average_closure_days == "5.00"
    assert summary.by_department[0].request_count == 2
    assert summary.by_department[0].overdue_count == 1


def test_department_user_coordination_summary_remains_membership_scoped_even_with_view_all():
    from app.services.coordination import coordination_summary

    session = SummarySession()
    coordination_summary(session, "synthetic-user", {"coordination.request.view_all"},
        user_category="DEPARTMENT")

    assert session.sql
    assert all("department_memberships" in sql for sql in session.sql)
    assert all("departments.is_active" in sql for sql in session.sql)
