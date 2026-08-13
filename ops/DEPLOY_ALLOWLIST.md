# Deploy allowlist

Only these artifacts may ship to Firebase / Cloud Run.

| Artifact | Destination | Command |
|---|---|---|
| `products/chat/web` build | Hosting `chat` → `deploy/firebase/public-chat` | `npm run build` in `products/chat/web` |
| `products/chat` Node | Cloud Run `krushi-api-node` | `scripts/release_chat_prod.ps1` |
| `products/marketing` build | Hosting `www` → `deploy/firebase/public` | `npm run build` in `products/marketing` |
| `checkpoint_sft_final.pt` + tokenizer | **GCS** (not Hosting, not Functions) | Phase-2 infer only |
| `serve.infer.app:app` | Cloud Run `krushi-infer` | same routes as `factory.server_hardened` |

**Never deploy**

- `products/farmer` (parked)
- `factory/` lake, train, `factory/eval`
- `internal/`
- `data/`
- `apps/qa_eval_app` leftover path
- Firebase Function `api` (legacy — do not re-enable)

HTTP URLs do **not** change when folders move:

- `https://chat.aikrushimitra.in` and `/api/**` still Hosting → `krushi-api-node`
- `https://aikrushimitra.in` still Hosting `www`
- Infer still `/infer`, `/health`
