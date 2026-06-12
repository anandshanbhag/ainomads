from dataclasses import dataclass


@dataclass(frozen=True)
class Employee:
    employee_id: str
    name: str
    email: str
    department: str
    role: str
    region: str
    employment_type: str
    start_date: str


_MOCK_EMPLOYEES: dict[str, Employee] = {
    "emp-001": Employee(
        employee_id="emp-001",
        name="Anita Sharma",
        email="anita.sharma@example.com",
        department="Engineering",
        role="Software Engineer",
        region="IN",
        employment_type="full_time",
        start_date="2023-04-15",
    ),
    "emp-002": Employee(
        employee_id="emp-002",
        name="James Miller",
        email="james.miller@example.com",
        department="Finance",
        role="Payroll Analyst",
        region="US",
        employment_type="full_time",
        start_date="2021-09-01",
    ),
    "emp-003": Employee(
        employee_id="emp-003",
        name="Priya Patel",
        email="priya.patel@example.com",
        department="People Operations",
        role="HR Business Partner",
        region="IN",
        employment_type="full_time",
        start_date="2020-02-10",
    ),
}


def list_employees() -> list[Employee]:
    return list(_MOCK_EMPLOYEES.values())


def get_employee(employee_id: str) -> Employee | None:
    return _MOCK_EMPLOYEES.get(employee_id)
