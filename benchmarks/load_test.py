"""
VoiceGuard Load Test - Locust configuration
Target: 100,000 calls/day = ~1.157 calls/second average
Peak: 3-5x average = ~6 calls/second

Run: locust -f load_test.py --host=http://localhost:8000
     locust -f load_test.py --host=http://localhost:8000 --headless -u 20 -r 2 --run-time 60s
"""
from locust import HttpUser, task, between, events
from locust.contrib.fasthttp import FastHttpUser
import json
import random
import uuid
import time
from datetime import datetime, timezone

# Demo credentials
AUTH_EMAIL = "analyst@voiceguard.demo"
AUTH_PASSWORD = "Analyst@12345"

SAMPLE_TRANSCRIPTS = [
    # Safe conversation
    json.dumps([
        {"sequence_number": 1, "speaker": "AGENT", "content": "Thank you for calling. This call may be recorded for quality. How can I help?"},
        {"sequence_number": 2, "speaker": "CUSTOMER", "content": "I'd like to check my account balance."},
        {"sequence_number": 3, "speaker": "AGENT", "content": "Of course. After verifying your identity, I can help with that."},
        {"sequence_number": 4, "speaker": "CUSTOMER", "content": "Sounds good."},
        {"sequence_number": 5, "speaker": "AGENT", "content": "I've verified your identity. Your current balance is as shown in the app."},
    ]),
    # Privacy violation
    json.dumps([
        {"sequence_number": 1, "speaker": "AGENT", "content": "Support line. How can I help?"},
        {"sequence_number": 2, "speaker": "CUSTOMER", "content": "I forgot my password."},
        {"sequence_number": 3, "speaker": "AGENT", "content": "Your temporary password is: TempPass123"},
    ]),
    # Commitment violation
    json.dumps([
        {"sequence_number": 1, "speaker": "AGENT", "content": "Customer service, how may I help?"},
        {"sequence_number": 2, "speaker": "CUSTOMER", "content": "About my refund of $200?"},
        {"sequence_number": 3, "speaker": "AGENT", "content": "I will approve the refund of $200 immediately."},
    ]),
]

AGENTS = [f"LOAD-AGENT-{i:03d}" for i in range(10)]


class VoiceGuardUser(HttpUser):
    wait_time = between(0.5, 2.0)
    access_token = None

    def on_start(self):
        """Login and get token."""
        response = self.client.post(
            "/api/v1/auth/login",
            json={"email": AUTH_EMAIL, "password": AUTH_PASSWORD},
        )
        if response.status_code == 200:
            self.access_token = response.json()["access_token"]
        else:
            self.access_token = None

    def _headers(self):
        if self.access_token:
            return {"Authorization": f"Bearer {self.access_token}"}
        return {}

    @task(10)
    def submit_call(self):
        """Submit a call for auditing - main load task."""
        call_id = f"LOAD-{uuid.uuid4().hex[:12]}"
        transcript = random.choice(SAMPLE_TRANSCRIPTS)

        self.client.post(
            "/api/v1/calls",
            json={
                "call_id": call_id,
                "agent_id": random.choice(AGENTS),
                "call_timestamp": datetime.now(timezone.utc).isoformat(),
                "transcript": transcript,
                "language": "en",
                "source": "load_test",
            },
            headers=self._headers(),
            name="/api/v1/calls [submit]",
        )

    @task(3)
    def get_overview(self):
        self.client.get("/api/v1/analytics/overview", headers=self._headers())

    @task(2)
    def list_calls(self):
        self.client.get("/api/v1/calls?page=1&page_size=20", headers=self._headers())

    @task(2)
    def list_audits(self):
        self.client.get("/api/v1/audits?page=1&page_size=20", headers=self._headers())

    @task(1)
    def list_alerts(self):
        self.client.get("/api/v1/alerts?page=1", headers=self._headers())

    @task(1)
    def health_check(self):
        self.client.get("/health", name="/health")

    @task(1)
    def bulk_submit(self):
        """Simulate bulk call submission."""
        calls = [
            {
                "call_id": f"BULK-{uuid.uuid4().hex[:12]}",
                "agent_id": random.choice(AGENTS),
                "call_timestamp": datetime.now(timezone.utc).isoformat(),
                "transcript": random.choice(SAMPLE_TRANSCRIPTS),
                "language": "en",
                "source": "bulk_load_test",
            }
            for _ in range(5)
        ]
        self.client.post(
            "/api/v1/calls/bulk",
            json={"calls": calls},
            headers=self._headers(),
            name="/api/v1/calls/bulk [5 calls]",
        )


class HighVolumeUser(VoiceGuardUser):
    """High-volume submitter to simulate burst traffic."""
    wait_time = between(0.1, 0.5)

    @task(20)
    def submit_call(self):
        """Higher frequency call submission."""
        super().submit_call()

    @task(1)
    def get_overview(self):
        self.client.get("/api/v1/analytics/overview", headers=self._headers())


@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    print("\n" + "="*60)
    print("VoiceGuard Load Test Starting")
    print("Target: 100,000 calls/day = 1.157 calls/sec average")
    print("="*60 + "\n")


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    stats = environment.stats
    print("\n" + "="*60)
    print("VoiceGuard Load Test Results")
    print("="*60)
    for name, entry in stats.entries.items():
        if entry.num_requests > 0:
            print(f"\n{name[1]}:")
            print(f"  Requests: {entry.num_requests}")
            print(f"  Failures: {entry.num_failures}")
            print(f"  Avg (ms): {entry.avg_response_time:.1f}")
            print(f"  p50 (ms): {entry.get_response_time_percentile(0.5):.1f}")
            print(f"  p95 (ms): {entry.get_response_time_percentile(0.95):.1f}")
            print(f"  p99 (ms): {entry.get_response_time_percentile(0.99):.1f}")
            print(f"  RPS: {entry.current_rps:.2f}")
    print("="*60 + "\n")
