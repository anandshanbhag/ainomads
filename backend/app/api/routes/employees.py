from fastapi import APIRouter, HTTPException

from app.services.employee import get_employee, list_employees

router = APIRouter(prefix="/employees", tags=["employees"])


@router.get("")
def get_employees():
    employees = list_employees()
    return {"employees": [employee.__dict__ for employee in employees]}


@router.get("/{employee_id}")
def get_employee_by_id(employee_id: str):
    employee = get_employee(employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    return employee.__dict__
