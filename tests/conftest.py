"""Safe, placeholder-only settings for importing the existing TMS client."""

import os


os.environ["TMS_BASE_URL"] = "https://tms.invalid"
os.environ["TMS_API_KEY"] = "test-placeholder-key"
os.environ["TMS_RATE_LIMIT"] = "30"
os.environ["TMS_TIMEOUT_SECONDS"] = "1"
os.environ["TMS_MAX_RETRIES"] = "5"
os.environ["OPS_API_TOKEN"] = "test-placeholder-ops-token"
os.environ["WORKFLOW_SCHEDULER_ENABLED"] = "false"

from backend.app.integrations.tms import client as tms_client

tms_client._ensure_tms_config()
