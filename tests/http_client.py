import urllib.request, urllib.error, urllib.parse, http.cookiejar, json, time

BASE = "http://127.0.0.1:4192"


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(self.jar)
        )
        self.token = None
        self.csrf()

    def request(self, path, method="GET", body=None, headers=None, expected=200):
        h = dict(headers or {})
        data = None
        if body is not None:
            if isinstance(body, bytes):
                data = body
            else:
                data = json.dumps(body).encode()
                h["Content-Type"] = "application/json"
        if method not in ("GET", "HEAD") and self.token and "X-CSRF-TOKEN" not in h:
            h["X-CSRF-TOKEN"] = self.token
        req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
        try:
            with self.opener.open(req, timeout=120) as r:
                status = r.status
                raw = r.read()
                content = r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            status = e.code
            raw = e.read()
            content = e.headers.get("Content-Type", "")
        try:
            value = json.loads(raw) if raw else None
        except ValueError:
            value = raw
        if status != expected:
            raise AssertionError(
                f"{method} {path}: expected {expected}, got {status}: {str(value)[:350]}"
            )
        return value

    def csrf(self):
        self.token = self.request("/api/csrf")["token"]

    def login(self, u, p):
        value = self.request("/api/login", "POST", {"username": u, "password": p})
        self.csrf()
        return value

    def upload(self, path, data, filename="source.zip", fields=None):
        boundary = "TrustLedgerBoundaryA893E9"
        chunks = []
        for key, value in (fields or {}).items():
            chunks.append(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode()
            )
        chunks.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()
            + data
            + b"\r\n"
        )
        chunks.append(f"--{boundary}--\r\n".encode())
        return self.request(
            path,
            "POST",
            b"".join(chunks),
            {"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )


def wait(fn, predicate, timeout=120):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = fn()
        if predicate(result):
            return result
        time.sleep(0.7)
    raise AssertionError(f"timed out: {str(result)[:300]}")
