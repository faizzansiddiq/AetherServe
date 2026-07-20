# Third-Party Notices

AetherServe is an original project authored by Faizan Siddiq. It does not
fork, vendor, or embed the source code of the Model Context Protocol
Python SDK. Instead, it takes an instance of a server built with that SDK
(`mcp.server.fastmcp.FastMCP`) as a constructor argument and wraps it —
the same relationship a WSGI middleware has to the WSGI app it wraps.

**Model Context Protocol Python SDK**
- Project: https://github.com/modelcontextprotocol/python-sdk
- Package: `mcp` on PyPI
- License: MIT
- This project depends on it as an ordinary pip dependency (see
  `pyproject.toml`) and claims no authorship over it.

If you redistribute AetherServe, you are still bound by the license terms
of every dependency listed in `pyproject.toml`, including the SDK above.
