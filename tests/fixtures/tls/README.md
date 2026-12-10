# Test-only TLS fixture

`untrusted-test.crt` / `untrusted-test.key`: a self-signed certificate for `public.test`, used only by the synthetic
network lab (`tests/netlab.py`) to prove that certificate verification is kept through the network guard. It is never
installed in any trust store. The key is not committed (the repository's `*.key` ignore rule is kept on purpose); the
TLS and browser-isolation tests skip when it is missing. Regenerate (WSL or any OpenSSL):

```
openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=public.test" \
  -addext "subjectAltName=DNS:public.test" -keyout untrusted-test.key -out untrusted-test.crt
```
