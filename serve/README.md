# serve — slim infer runtime

Cloud Run `krushi-infer` imports this lane plus serving libraries from `core`.

```bash
uvicorn serve.infer.app:app --host 0.0.0.0 --port 8080
```

The runtime exposes `/health`, `/ready`, and `/infer`. Evaluation and factory
routes are intentionally absent. Do not copy `factory`, the lake, or `products/`
into this image.
