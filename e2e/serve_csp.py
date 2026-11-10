"""Serve frontend/dist on :5173 with the production CSP (local origins) for e2e/full-flow.cjs."""
import http.server, os, sys
ROOT = sys.argv[1]
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; "
       "media-src 'self' blob:; font-src 'self'; connect-src 'self' http://localhost:8000 "
       "http://127.0.0.1:54321; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'; require-trusted-types-for 'script'; trusted-types 'none'")
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def send_head(self):
        if not os.path.exists(os.path.join(ROOT, self.path.split('?')[0].lstrip('/'))) or self.path == '/':
            self.path = '/index.html'  # SPA fallback
        return super().send_head()
    def end_headers(self):
        # Same security headers as frontend/vercel.json (CSP with local origins).
        self.send_header('Content-Security-Policy', CSP)
        for k, v in (("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
                     ("Referrer-Policy", "strict-origin-when-cross-origin"),
                     ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
                     ("Cross-Origin-Opener-Policy", "same-origin"),
                     ("Cross-Origin-Resource-Policy", "same-origin")):
            self.send_header(k, v)
        super().end_headers()
    def version_string(self):
        return "static"
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(('127.0.0.1', 5173), H).serve_forever()
