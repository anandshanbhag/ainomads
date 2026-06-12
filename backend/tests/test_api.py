from unittest.mock import patch


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"


def test_list_employees(client):
    response = client.get("/api/employees")
    assert response.status_code == 200
    assert len(response.json()["employees"]) >= 1


def test_chat_rag_response(client):
    sample_chunks = [
        {
            "chunk_id": "leave-policy-v1-0000",
            "policy_id": "leave-policy",
            "text": "Employees receive 20 days of paid leave.",
            "section_title": "Annual Leave",
            "source_filename": "leave-policy.pdf",
            "score": 0.92,
        }
    ]

    with (
        patch("app.agents.nodes.retrieve_policy_chunks", return_value=sample_chunks),
        patch("app.services.llm.get_bedrock_client") as mock_bedrock_client,
    ):
        mock_bedrock_client.return_value.converse.return_value = {
            "output": {
                "message": {
                    "content": [{"text": "You receive 20 days of paid leave per year [1]."}]
                }
            }
        }
        response = client.post(
            "/api/chat",
            json={"message": "What is my leave balance?", "employee_id": "emp-001"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["employee_id"] == "emp-001"
    assert len(body["agent_path"]) == 7
    assert "20 days" in body["response"]
    assert len(body["citations"]) == 1


def test_login_hr_admin(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "hr@company.com", "password": "hrpass"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["role"] == "admin"
    assert body["user"]["persona"] == "hr_admin"
    assert "access_token" in body


def test_login_employee(client):
    response = client.post( 
        "/api/auth/login",
        json={"email": "employee@company.com", "password": "emppass"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["role"] == "employee"
    assert body["user"]["persona"] == "employee"


def test_login_invalid_credentials(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "hr@company.com", "password": "wrong"},
    )
    assert response.status_code == 401


def test_auth_me(client):
    login = client.post(
        "/api/auth/login",
        json={"email": "hr@company.com", "password": "hrpass"},
    )
    token = login.json()["access_token"]
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["email"] == "hr@company.com"


def test_auth_me_unauthorized(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401


@patch("app.api.routes.chat.generate_presigned_download_url", return_value="https://example.com/presigned")
def test_chat_download_url(mock_presign, client):
    response = client.post(
        "/api/chat/download-url",
        json={"s3_key": "policies/leave-policy/v1/leave-policy.pdf"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["url"] == "https://example.com/presigned"
    assert body["expires_in"] == 300
    assert body["filename"] == "leave-policy.pdf"
    mock_presign.assert_called_once_with(s3_key="policies/leave-policy/v1/leave-policy.pdf")


def test_chat_download_url_rejects_invalid_key(client):
    response = client.post(
        "/api/chat/download-url",
        json={"s3_key": "secrets/file.pdf"},
    )
    assert response.status_code == 400
