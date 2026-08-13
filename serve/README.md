# serve — slim infer runtime

Cloud Run `krushi-infer` should import this lane plus `core` and `factory.server_hardened`.

```bash
uvicorn serve.infer.app:app --host 0.0.0.0 --port 8080
# identical HTTP surface to:
uvicorn factory.server_hardened:app --host 0.0.0.0 --port 8080
```

Routes (`/health`, `/infer`, …) are unchanged. Do not copy `factory/data_ops`, lake, or `products/` into this image.
