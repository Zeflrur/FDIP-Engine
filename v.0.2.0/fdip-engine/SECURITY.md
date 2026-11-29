# Security

FDIP runs local web servers bound to `127.0.0.1` and executes plugin JavaScript in your browser.

- Only install plugins you trust. The sandbox validates structure; it does not isolate code.
- If you find a vulnerability (for example a way for a web page to reach the local servers, or a path-traversal in plugin install), please open a **private security advisory** on the GitHub repository, or an issue marked "security" if advisories are unavailable, rather than posting exploit details publicly.
- Supported version: the latest commit on `main`.
