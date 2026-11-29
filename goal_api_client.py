
import requests


BASE_URL = "https://api.goal-api.com/v1"


class GoalAPIError(Exception):
    pass


class GoalAPIClient:
    def __init__(self, api_key):
        if not api_key:
            raise GoalAPIError("Missing GOAL API key.")

        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
        })

        self.rate_limit = {}

    def get(self, endpoint, params=None):
        url = f"{BASE_URL}{endpoint}"

        try:
            response = self.session.get(
                url,
                params=params,
                timeout=20
            )

            self.rate_limit = {
                "limit": response.headers.get("X-RateLimit-Limit"),
                "remaining": response.headers.get("X-RateLimit-Remaining"),
                "reset": response.headers.get("X-RateLimit-Reset"),
                "type": response.headers.get("X-RateLimit-Type"),
            }

            if response.status_code == 429:
                raise GoalAPIError(
                    "API rate limit reached. Please wait before retrying."
                )

            response.raise_for_status()

            result = response.json()

            if isinstance(result, dict):
                if result.get("success") is False:
                    raise GoalAPIError(
                        result.get("error")
                        or result.get("message")
                        or "API request failed."
                    )

            return result

        except requests.exceptions.Timeout:
            raise GoalAPIError("The API request timed out.")

        except requests.exceptions.RequestException as error:
            message = str(error)

            try:
                body = error.response.json()
                message = (
                    body.get("error")
                    or body.get("message")
                    or message
                )
            except Exception:
                pass

            raise GoalAPIError(message)

    def get_coverage(self):
        return self.get("/public/coverage")

    def get_live_fixtures(self):
        return self.get("/fixtures/live")

    
def get_results(self, start_date, end_date, limit=100, offset=0):
    return self.get(
        "/results",
        params={
            "from": start_date,
            "to": end_date,
            "limit": min(limit, 500),
            "offset": offset,
        }
    )

    def get_fixture(self, fixture_id):
        return self.get(f"/fixtures/{fixture_id}")

    def get_statistics(self, fixture_id, half="full"):
        return self.get(
            f"/fixtures/{fixture_id}/statistics",
            params={"half": half}
        )

    def get_cards(self, fixture_id):
        return self.get(f"/fixtures/{fixture_id}/cards")

    def get_events(self, fixture_id):
        return self.get(f"/fixtures/{fixture_id}/events")
