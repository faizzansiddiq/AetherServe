"""Example: give an expensive tool a stricter, per-client rate limit than
the rest of the server.

Run with:
    pip install aetherserve mcp
    python examples/rate_limited_server.py
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from aetherserve import AetherServeConfig, AetherServer
from aetherserve.core.exceptions import RateLimitExceeded
from aetherserve.ratelimit.policies import RateLimitScope

raw_server = FastMCP("image-generation-server")
server = AetherServer(raw_server, AetherServeConfig(service_name="image-generation-server"))

# The default policy (see AetherServeConfig.rate_limit_defaults) allows a
# generous burst for cheap tools. This expensive tool gets its own,
# stricter, per-client policy: 2 calls, refilling at 1 every 10 seconds.
server.set_rate_limit(
    "generate_image",
    capacity=2,
    refill_rate=0.1,
    scope=RateLimitScope.PER_CLIENT,
)


@server.tool(client_key=lambda client_id, prompt: client_id)
def generate_image(client_id: str, prompt: str) -> str:
    """Pretend to generate an image for ``prompt`` on behalf of ``client_id``.

    In a real tool, ``client_id`` might come from session/auth context
    rather than being passed explicitly; the ``client_key`` callable just
    needs to derive a stable identifier from whatever arguments the tool
    actually receives.
    """
    return f"generated an image for '{prompt}' (requested by {client_id})"


if __name__ == "__main__":
    server.run()
